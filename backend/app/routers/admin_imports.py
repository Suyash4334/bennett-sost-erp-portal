"""Admin: bulk import (upload -> preview with row errors -> confirm) and the audit log view."""
import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..audit import log_action
from ..database import get_db
from ..importing import service
from ..importing.specs import SPECS
from ..models import AuditLog, ImportBatch, User
from ..permissions import require_admin
from ..schemas_admin import AuditLogOut, ImportBatchDetail, ImportBatchOut, ImportRowOut

router = APIRouter(prefix="/api/admin", tags=["Admin: Bulk Import & Audit"], dependencies=[Depends(require_admin)])


def _iso(dt: Optional[datetime.datetime]) -> Optional[str]:
    return dt.isoformat() + "Z" if dt else None


def _batch_out(b: ImportBatch) -> ImportBatchOut:
    return ImportBatchOut(
        id=b.id, kind=b.kind, filename=b.filename, status=b.status, total_rows=b.total_rows,
        valid_rows=b.valid_rows, error_count=b.error_count, created_by=b.created_by,
        created_by_name=b.creator.name if b.creator else "", created_at=_iso(b.created_at) or "",
        committed_at=_iso(b.committed_at), committed_rows=b.committed_rows,
    )


def _batch_detail(b: ImportBatch) -> ImportBatchDetail:
    base = _batch_out(b).model_dump()
    return ImportBatchDetail(
        **base, columns=SPECS[b.kind].names,
        rows=[ImportRowOut(row=r["row"], data=service.mask_secrets(r["data"]), errors=r["errors"]) for r in b.rows],
    )


def _kind_or_404(kind: str) -> str:
    if kind not in SPECS:
        raise HTTPException(status_code=404, detail=f"Unknown import type '{kind}'. Use one of: {', '.join(SPECS)}")
    return kind


def _batch_or_404(db: Session, batch_id: int) -> ImportBatch:
    batch = db.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return batch


@router.get("/imports/kinds")
def import_kinds() -> list:
    """Column definitions so the UI can describe each template."""
    return [{"kind": s.kind, "label": s.label,
             "columns": [{"name": c.name, "required": c.required, "help": c.help} for c in s.columns]}
            for s in SPECS.values()]


@router.get("/imports/templates/{kind}")
def download_template(kind: str, format: str = Query(default="csv", pattern="^(csv|xlsx)$")) -> Response:
    content, media, filename = service.build_template(_kind_or_404(kind), format)
    return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/imports", response_model=List[ImportBatchOut])
def list_batches(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)) -> List[ImportBatchOut]:
    return [_batch_out(b) for b in db.query(ImportBatch).order_by(ImportBatch.id.desc()).limit(limit)]


@router.get("/imports/{batch_id}", response_model=ImportBatchDetail)
def get_batch(batch_id: int, db: Session = Depends(get_db)) -> ImportBatchDetail:
    return _batch_detail(_batch_or_404(db, batch_id))


@router.post("/imports/{kind}", response_model=ImportBatchDetail, status_code=201)
async def upload_file(
    kind: str,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ImportBatchDetail:
    """Stage a file. Only the staging table is written; real tables are untouched until /confirm."""
    spec = SPECS[_kind_or_404(kind)]
    content = await file.read()
    parsed = service.parse_file(spec, file.filename or "upload", content)
    rows = service.stage_rows(db, kind, parsed)
    error_rows = sum(1 for r in rows if r["errors"])
    batch = ImportBatch(
        kind=kind, filename=(file.filename or "upload")[:255], status="STAGED", total_rows=len(rows),
        valid_rows=len(rows) - error_rows, error_count=error_rows, rows=rows, created_by=admin.id,
    )
    db.add(batch)
    db.flush()
    log_action(db, admin, "IMPORT_UPLOADED", "import_batch",
               f"Uploaded {spec.label} file '{batch.filename}': {len(rows)} rows, {error_rows} with errors",
               batch.id, {"kind": kind, "rows": len(rows), "rows_with_errors": error_rows})
    db.commit()
    db.refresh(batch)
    return _batch_detail(batch)


@router.post("/imports/{batch_id}/confirm", response_model=ImportBatchOut)
def confirm_batch(batch_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> ImportBatchOut:
    """Write every row in ONE transaction (together with the audit entry), or nothing at all."""
    batch = _batch_or_404(db, batch_id)
    if batch.status != "STAGED":
        raise HTTPException(status_code=409, detail=f"This batch is already {batch.status.lower()}.")
    if batch.error_count:
        raise HTTPException(status_code=409, detail=f"{batch.error_count} rows still have errors. Fix the file and upload it again.")
    try:
        created = service.commit_rows(db, batch.kind, batch.rows)
        batch.status = "COMMITTED"
        batch.committed_at = datetime.datetime.utcnow()
        batch.committed_rows = created
        # Do not keep initial passwords once they have been hashed into the users table.
        batch.rows = [{**r, "data": {k: ("" if k in service.SECRET_COLUMNS else v) for k, v in r["data"].items()}}
                      for r in batch.rows]
        log_action(db, admin, "IMPORT_COMMITTED", "import_batch",
                   f"Imported {created} {SPECS[batch.kind].label.lower()} from '{batch.filename}'",
                   batch.id, {"kind": batch.kind, "rows": created})
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:  # any failure leaves the real tables untouched
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Import failed and was rolled back: {exc}")
    db.refresh(batch)
    return _batch_out(batch)


@router.post("/imports/{batch_id}/cancel", response_model=ImportBatchOut)
def cancel_batch(batch_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> ImportBatchOut:
    batch = _batch_or_404(db, batch_id)
    if batch.status != "STAGED":
        raise HTTPException(status_code=409, detail=f"This batch is already {batch.status.lower()}.")
    batch.status = "CANCELLED"
    batch.rows = [{**r, "data": {k: ("" if k in service.SECRET_COLUMNS else v) for k, v in r["data"].items()}}
                  for r in batch.rows]
    log_action(db, admin, "IMPORT_CANCELLED", "import_batch", f"Cancelled import '{batch.filename}'", batch.id)
    db.commit()
    return _batch_out(batch)


# ------------------------------------------------------------------ audit log
@router.get("/audit-logs", response_model=List[AuditLogOut])
def list_audit_logs(
    action: Optional[str] = None,
    actor_id: Optional[int] = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[AuditLogOut]:
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    if actor_id:
        q = q.filter(AuditLog.actor_id == actor_id)
    return [
        AuditLogOut(id=a.id, actor_id=a.actor_id, actor_name=a.actor_name, action=a.action,
                    entity_type=a.entity_type, entity_id=a.entity_id, summary=a.summary,
                    created_at=_iso(a.created_at) or "")
        for a in q.order_by(AuditLog.id.desc()).limit(limit)
    ]
