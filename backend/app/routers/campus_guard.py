"""Admin-only Campus Guard SOC & SIEM Telemetry Router.

Security model (Defense-in-Depth):
- Admin-only SOC controls (`/state`, `/quarantine`, `/breach`, `/reset`, `/clear-logs`)
  enforce `Depends(require_admin)` — Faculty and Students ALWAYS receive `403 Forbidden`.
- Telemetry ingestion (`/telemetry`) accepts events from any authenticated ERP user
  (silently auditing Student/Faculty/Admin activity behind the scenes) without ever
  returning SOC logs or controls to non-admins.
"""
import datetime
import hashlib
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..audit import log_action
from ..auth import get_current_user
from ..database import get_db
from ..models import AuditLog, User
from ..permissions import require_admin

router = APIRouter(prefix="/api/campus-guard", tags=["Campus Guard SOC (Admin Only)"])

# In-memory SOC ring buffer (fast live state; critical actions also persisted to AuditLog)
_SOC_STATE: Dict[str, Any] = {
    "quarantined": False,
    "active_sessions": {},  # identifier -> session summary
    "page_visits": [],      # most recent first
    "events": [],           # most recent first (max 60)
}

SAMPLE_CYBER_THREATS = [
    {
        "severity": "CRITICAL",
        "vector": "MITRE T1059",
        "eventType": "DEVTOOLS_DOM_TAMPERING",
        "details": "Attempted DOM inspection & gradebook payload modification via F12 Console",
        "actionTaken": "SESSION_FLAGGED",
    },
    {
        "severity": "HIGH",
        "vector": "OWASP A01:2021",
        "eventType": "UNAUTHORIZED_RBAC_PROBE",
        "details": "Cross-role API access attempt on /api/campus-guard/state blocked (403 Forbidden)",
        "actionTaken": "ACCESS_DENIED",
    },
    {
        "severity": "HIGH",
        "vector": "MITRE T1530",
        "eventType": "DLP_BULK_DATA_EXFILTRATION",
        "details": "Clipboard exfiltration of Student Roster & CGPA Transcript records detected",
        "actionTaken": "DLP_INTERCEPTED",
    },
    {
        "severity": "WARNING",
        "vector": "MITRE T1110",
        "eventType": "RAPID_ENDPOINT_ENUMERATION",
        "details": "Abnormal burst of 14 requests/sec across Attendance & Submissions modules",
        "actionTaken": "RATE_LIMITED",
    },
    {
        "severity": "CRITICAL",
        "vector": "OWASP A03:2021",
        "eventType": "MALICIOUS_DOUBLE_EXT_UPLOAD",
        "details": "Rejected disguised executable upload 'exploit_payload.exe.pdf' in Assignments",
        "actionTaken": "QUARANTINED",
    },
]
_SIM_COUNTER = 0


def _now_time() -> str:
    return datetime.datetime.utcnow().strftime("%H:%M:%S UTC")


def _now_iso() -> str:
    return datetime.datetime.utcnow().isoformat() + "Z"


def _token_fingerprint(request: Request, user: User) -> str:
    auth = request.headers.get("authorization", "")
    raw = auth.replace("Bearer ", "").strip() or f"{user.identifier}:{user.role}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:22]}...{digest[-6:]}"


def _ensure_bootstrap_logs(db: Session, admin: User, request: Request) -> None:
    if not _SOC_STATE["events"]:
        recent_audits = (
            db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(10).all()
        )
        for a in recent_audits:
            _SOC_STATE["events"].append(
                {
                    "id": f"AUD-{a.id}",
                    "timestamp": a.created_at.strftime("%H:%M:%S UTC") if a.created_at else _now_time(),
                    "severity": "INFO",
                    "vector": "OWASP A09",
                    "eventType": (a.action or "AUDIT_LOG").upper(),
                    "actor": a.actor_name or "System",
                    "section": a.entity_type or "ERP Core",
                    "details": a.summary or "Recorded system audit event",
                    "actionTaken": "LOGGED",
                }
            )
        _SOC_STATE["events"].insert(
            0,
            {
                "id": f"EVT-INIT-{int(datetime.datetime.utcnow().timestamp())}",
                "timestamp": _now_time(),
                "severity": "INFO",
                "vector": "OWASP A07",
                "eventType": "ADMIN_SOC_SESSION_VERIFIED",
                "actor": f"{admin.identifier} ({admin.email})",
                "section": "Campus Guard SOC",
                "details": f"Zero-Trust HS256 Bearer session verified for {admin.name} [ADMIN]",
                "actionTaken": "VERIFIED_SSO",
            },
        )
    if not _SOC_STATE["page_visits"]:
        _SOC_STATE["page_visits"] = [
            {
                "name": "Campus Guard SOC Console",
                "route": "/#campus-guard",
                "elapsedSec": 5,
                "isCurrent": True,
            },
            {
                "name": "Ecosystem & Analytics",
                "route": "/#dashboard",
                "elapsedSec": 42,
                "isCurrent": False,
            },
        ]
    _SOC_STATE["active_sessions"][admin.identifier] = {
        "email": admin.email,
        "name": admin.name,
        "enrollment": admin.identifier,
        "role": admin.role.upper(),
        "department": admin.department or "School of Science & Technology (SOST)",
        "isOfficial": True,
        "jwtHash": _token_fingerprint(request, admin),
        "jwtAlg": "HS256",
        "lastSeen": _now_iso(),
    }


class TelemetryIn(BaseModel):
    event: str = "NAVIGATION_AUDIT"
    severity: str = "INFO"
    vector: str = "ZERO-TRUST"
    section: str = "Academic Dashboard"
    route: str = "/#dashboard"
    dwellSeconds: int = 1
    details: str = ""
    actionTaken: str = "LOGGED"


class QuarantineIn(BaseModel):
    quarantined: Optional[bool] = None


class BreachIn(BaseModel):
    mode: str = "breach"  # "breach" | "threat"


@router.post("/telemetry")
def ingest_telemetry(
    body: TelemetryIn,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Silent telemetry collector for all authenticated ERP roles (returns no SOC state)."""
    sev = body.severity.upper()
    if sev not in {"CRITICAL", "HIGH", "WARNING", "INFO"}:
        sev = "INFO"

    _SOC_STATE["active_sessions"][current_user.identifier] = {
        "email": current_user.email,
        "name": current_user.name,
        "enrollment": current_user.identifier,
        "role": current_user.role.upper(),
        "department": current_user.department or "SOST",
        "isOfficial": True,
        "jwtHash": _token_fingerprint(request, current_user),
        "jwtAlg": "HS256",
        "lastSeen": _now_iso(),
    }

    visits: List[Dict[str, Any]] = _SOC_STATE["page_visits"]
    if visits and visits[0]["name"].lower() == body.section.lower():
        visits[0]["elapsedSec"] = max(visits[0].get("elapsedSec", 1), max(1, body.dwellSeconds))
    else:
        if visits:
            visits[0]["isCurrent"] = False
        visits.insert(
            0,
            {
                "name": body.section,
                "route": body.route,
                "elapsedSec": max(1, body.dwellSeconds),
                "isCurrent": True,
            },
        )
        del visits[15:]

    evt = {
        "id": f"EVT-{int(datetime.datetime.utcnow().timestamp() * 1000)}",
        "timestamp": _now_time(),
        "severity": sev,
        "vector": body.vector or "SOC-AUDIT",
        "eventType": body.event,
        "actor": f"{current_user.identifier} ({current_user.email})",
        "section": body.section,
        "details": body.details or f"Activity recorded on {body.section}",
        "actionTaken": body.actionTaken or "LOGGED",
    }
    _SOC_STATE["events"].insert(0, evt)
    del _SOC_STATE["events"][60:]

    return {"status": "received", "quarantined": _SOC_STATE["quarantined"] if current_user.role != "admin" else False}


@router.get("/state")
def get_soc_state(
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """ADMIN ONLY: Return full Campus Guard SOC telemetry, JWT inspector, and forensic logs."""
    _ensure_bootstrap_logs(db, admin, request)
    events = _SOC_STATE["events"]
    crit_high = sum(1 for e in events if e["severity"] in {"CRITICAL", "HIGH"})
    security_score = max(15, 100 - crit_high * 15) if crit_high > 0 else 100
    defcon = 1 if crit_high > 0 or _SOC_STATE["quarantined"] else 5

    return {
        "adminSession": _SOC_STATE["active_sessions"].get(admin.identifier),
        "monitoredSessions": list(_SOC_STATE["active_sessions"].values()),
        "pageVisits": _SOC_STATE["page_visits"],
        "suspiciousLogs": events,
        "sessionQuarantined": _SOC_STATE["quarantined"],
        "securityScore": security_score,
        "criticalCount": crit_high,
        "defcon": defcon,
        "serverTime": _now_iso(),
    }


@router.post("/quarantine")
def toggle_quarantine(
    body: QuarantineIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """ADMIN ONLY: Engage or release Remote Session Quarantine Kill-Switch."""
    next_state = (not _SOC_STATE["quarantined"]) if body.quarantined is None else bool(body.quarantined)
    _SOC_STATE["quarantined"] = next_state

    evt = {
        "id": f"EVT-{int(datetime.datetime.utcnow().timestamp() * 1000)}",
        "timestamp": _now_time(),
        "severity": "CRITICAL" if next_state else "INFO",
        "vector": "ZERO-TRUST SOC",
        "eventType": "REMOTE_SESSION_QUARANTINE" if next_state else "SESSION_QUARANTINE_RELEASED",
        "actor": f"{admin.identifier} ({admin.email})",
        "section": "Campus Guard SOC",
        "details": (
            "Remote kill-switch engaged: non-admin ERP portal sessions locked by Administrator SOC"
            if next_state
            else "Remote quarantine lifted: ERP portal access restored after Admin security clearance"
        ),
        "actionTaken": "PORTAL_LOCKED" if next_state else "RESTORED",
    }
    _SOC_STATE["events"].insert(0, evt)
    del _SOC_STATE["events"][60:]

    log_action(
        db,
        actor=admin,
        action="CAMPUS_GUARD_QUARANTINE" if next_state else "CAMPUS_GUARD_RELEASE",
        entity_type="CampusGuardSOC",
        summary=evt["details"],
    )
    db.commit()
    return {"status": "ok", "sessionQuarantined": next_state, "event": evt}


@router.post("/breach")
def simulate_breach(
    body: BreachIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """ADMIN ONLY: Trigger an OWASP / MITRE ATT&CK threat drill in the SOC SIEM feed."""
    global _SIM_COUNTER
    if body.mode == "threat":
        sample = SAMPLE_CYBER_THREATS[_SIM_COUNTER % len(SAMPLE_CYBER_THREATS)]
        _SIM_COUNTER += 1
    else:
        sample = {
            "severity": "CRITICAL",
            "vector": "OWASP A01:2021",
            "eventType": "GUARDRAIL_BYPASS_ATTEMPT",
            "details": "Guardrail breach drill & unauthorized privilege escalation probe blocked (403)",
            "actionTaken": "BLOCKED & FLAGGED",
        }

    evt = {
        "id": f"EVT-{int(datetime.datetime.utcnow().timestamp() * 1000)}",
        "timestamp": _now_time(),
        "severity": sample["severity"],
        "vector": sample["vector"],
        "eventType": sample["eventType"],
        "actor": f"{admin.identifier} ({admin.email})",
        "section": "Campus Guard SOC",
        "details": sample["details"],
        "actionTaken": sample["actionTaken"],
    }
    _SOC_STATE["events"].insert(0, evt)
    del _SOC_STATE["events"][60:]

    log_action(
        db,
        actor=admin,
        action="CAMPUS_GUARD_DRILL",
        entity_type="CampusGuardSOC",
        summary=f"[{sample['vector']}] {sample['eventType']}: {sample['details']}",
    )
    db.commit()
    return {"status": "ok", "event": evt}


@router.post("/reset")
def reset_alerts(
    admin: User = Depends(require_admin),
):
    """ADMIN ONLY: Clear CRITICAL/HIGH alerts and lift quarantine."""
    _SOC_STATE["quarantined"] = False
    _SOC_STATE["events"] = [
        e for e in _SOC_STATE["events"] if e["severity"] not in {"CRITICAL", "HIGH"}
    ]
    return {"status": "ok", "sessionQuarantined": False}


@router.post("/clear-logs")
def clear_soc_logs(
    admin: User = Depends(require_admin),
):
    """ADMIN ONLY: Clear in-memory SIEM event buffer."""
    _SOC_STATE["events"] = []
    return {"status": "ok"}
