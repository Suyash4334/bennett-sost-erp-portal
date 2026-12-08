import datetime
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..audit import log_action
from ..auth import get_current_active_faculty, get_current_user
from ..database import get_db
from ..models import Assignment, Course, CourseEnrollment, Notification, Submission, User
from ..permissions import (
    assert_course_member,
    assert_faculty_teaches_course,
    assert_student_enrolled,
    get_course_or_404,
    is_department_chair,
)
from ..schemas import (
    AssignmentCreate,
    AssignmentResponse,
    AssignmentRosterOverviewResponse,
    AssignmentStudentStatusItem,
    AssignmentUpdate,
    SubmissionCreate,
    SubmissionGradeRequest,
    SubmissionResponse,
    SubmittedFileItem,
)
from ..storage import (
    StoredPDFMetadata,
    build_valid_pdf_bytes,
    resolve_storage_path,
    store_pdf_bytes,
    validate_and_store_flexible_upload,
    validate_and_store_upload,
)

router = APIRouter(prefix="/api/submissions", tags=["Assignment & Submission Management"])
assignments_router = APIRouter(prefix="/api/assignments", tags=["Assignments REST API"])

ALLOWED_EVALUATION_STATUSES = {
    "GRADED",
    "EVALUATED",
    "UNDER_REVIEW",
    "RESUBMISSION_REQUIRED",
}


def _parse_deadline(due_date_str: str) -> Optional[datetime.datetime]:
    cleaned = (due_date_str or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.datetime.strptime(cleaned, fmt)
            if fmt == "%Y-%m-%d":
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt
        except ValueError:
            continue
    return None


def _is_deadline_passed(due_date_str: str, now: datetime.datetime) -> bool:
    due_dt = _parse_deadline(due_date_str)
    if due_dt is None:
        return False
    return now > due_dt


def _ensure_submission_pdf_exists(sub: Submission) -> bool:
    """Return True if the submission has an accessible PDF file on disk."""
    if not sub.file_storage_key:
        return False
    try:
        path = resolve_storage_path(sub.file_storage_key)
        return os.path.isfile(path)
    except HTTPException:
        return False


def _ensure_reference_pdf_exists(assign: Assignment) -> bool:
    if not assign.reference_storage_key:
        return False
    try:
        path = resolve_storage_path(assign.reference_storage_key)
        return os.path.isfile(path)
    except HTTPException:
        return False


def _sanitize_history(history: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    if not history:
        return []
    cleaned = []
    for item in history:
        if isinstance(item, dict):
            cleaned.append({k: v for k, v in item.items() if k != "file_storage_key"})
    return cleaned


def _semester_to_academic_year(sem: Optional[int]) -> str:
    if not sem:
        return "3rd Year"
    if sem <= 2:
        return "1st Year"
    if sem <= 4:
        return "2nd Year"
    if sem <= 6:
        return "3rd Year"
    return "4th Year"


def _build_submitted_file_items(sub: Submission, has_primary_file: bool) -> List[SubmittedFileItem]:
    raw_list = sub.submitted_files
    items: List[SubmittedFileItem] = []
    if isinstance(raw_list, list) and len(raw_list) > 0:
        for idx, entry in enumerate(raw_list):
            if isinstance(entry, dict):
                items.append(
                    SubmittedFileItem(
                        index=idx,
                        original_filename=entry.get("original_filename") or f"file_{idx + 1}",
                        file_size=int(entry.get("file_size") or 0),
                        mime_type=entry.get("mime_type"),
                        sha256=entry.get("sha256"),
                        download_url=f"/api/submissions/{sub.id}/file?file_index={idx}",
                    )
                )
    if not items and has_primary_file:
        orig_name = sub.original_filename or sub.attachment_name or f"submission_{sub.id}.pdf"
        items.append(
            SubmittedFileItem(
                index=0,
                original_filename=orig_name,
                file_size=int(sub.file_size or 0),
                mime_type=sub.mime_type or "application/pdf",
                sha256=sub.file_sha256,
                download_url=f"/api/submissions/{sub.id}/file?file_index=0",
            )
        )
    return items


def _to_submission_response(sub: Submission) -> SubmissionResponse:
    has_pdf = _ensure_submission_pdf_exists(sub)
    orig_name = sub.original_filename or sub.attachment_name
    download_url = f"/api/submissions/{sub.id}/file" if has_pdf else None
    file_items = _build_submitted_file_items(sub, has_pdf)
    return SubmissionResponse(
        id=sub.id,
        assignment_id=sub.assignment_id,
        student_id=sub.student_id,
        submission_text=sub.submission_text,
        attachment_name=orig_name,
        attachment_url=download_url,
        original_filename=orig_name,
        file_size=sub.file_size,
        mime_type=sub.mime_type or ("application/pdf" if has_pdf else None),
        file_sha256=sub.file_sha256,
        version=sub.version or 1,
        is_late=bool(sub.is_late or sub.status == "LATE"),
        has_pdf=has_pdf,
        file_download_url=download_url,
        submitted_files=file_items,
        submission_history=_sanitize_history(sub.submission_history),
        status=sub.status,
        marks_awarded=sub.marks_awarded,
        faculty_feedback=sub.faculty_feedback,
        evaluated_by=sub.evaluated_by,
        submitted_at=sub.submitted_at,
        graded_at=sub.graded_at,
        student=sub.student,
    )


def _to_assignment_response(
    db: Session,
    assign: Assignment,
    current_user: User,
) -> AssignmentResponse:
    sub_count = db.query(Submission).filter(Submission.assignment_id == assign.id).count()
    eval_count = (
        db.query(Submission)
        .filter(
            Submission.assignment_id == assign.id,
            Submission.status.in_(["GRADED", "EVALUATED"]),
        )
        .count()
    )
    enrolled_count = (
        db.query(CourseEnrollment)
        .filter(CourseEnrollment.course_id == assign.course_id)
        .count()
    )

    my_sub_resp = None
    if current_user.role == "student":
        my_sub = (
            db.query(Submission)
            .filter(
                Submission.assignment_id == assign.id,
                Submission.student_id == current_user.id,
            )
            .first()
        )
        if my_sub:
            my_sub_resp = _to_submission_response(my_sub)

    has_ref = _ensure_reference_pdf_exists(assign)
    ref_url = f"/api/submissions/assignments/{assign.id}/reference" if has_ref else None
    inferred_year = assign.academic_year or _semester_to_academic_year(
        assign.course.semester if assign.course else None
    )
    inferred_sec = assign.target_section or (assign.course.section if assign.course else "Sec-A") or "Sec-A"

    return AssignmentResponse(
        id=assign.id,
        course_id=assign.course_id,
        faculty_id=assign.faculty_id,
        title=assign.title,
        description=assign.description,
        instructions=assign.instructions,
        due_date=assign.due_date,
        total_marks=assign.total_marks,
        submission_format=assign.submission_format or "PDF Document (.pdf)",
        attachment_hint=assign.attachment_hint,
        reference_file_name=assign.reference_file_name,
        reference_file_size=assign.reference_file_size,
        has_reference_pdf=has_ref,
        reference_download_url=ref_url,
        allow_resubmission=bool(
            assign.allow_resubmission if assign.allow_resubmission is not None else True
        ),
        max_file_size_mb=assign.max_file_size_mb or 10,
        academic_year=inferred_year,
        target_section=inferred_sec,
        target_batch=assign.target_batch or "All Batches",
        student_group=assign.student_group or "All Students",
        allowed_formats=assign.allowed_formats or "PDF",
        allow_multiple_files=bool(assign.allow_multiple_files),
        max_files=max(1, assign.max_files or (5 if assign.allow_multiple_files else 1)),
        created_at=assign.created_at,
        updated_at=assign.updated_at,
        course=assign.course,
        faculty=assign.faculty,
        submissions_count=sub_count,
        evaluated_count=eval_count,
        enrolled_students_count=enrolled_count,
        my_submission=my_sub_resp,
    )


def _get_assignment_or_404(db: Session, assignment_id: int) -> Assignment:
    assign = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assign:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return assign


def _assert_faculty_owns_assignment(user: User, assign: Assignment) -> None:
    """Only the faculty member who created/teaches the assignment, Department Chair, or admin may manage it."""
    if user.role == "admin" or is_department_chair(user):
        return
    if user.role == "faculty" and (
        assign.faculty_id == user.id
        or (assign.course and assign.course.faculty_id == user.id)
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to access or modify assignments for another faculty member's course.",
    )


# ============================================================ LIST & GET ASSIGNMENTS

@router.get("/assignments", response_model=List[AssignmentResponse])
@assignments_router.get("", response_model=List[AssignmentResponse])
@assignments_router.get("/", response_model=List[AssignmentResponse], include_in_schema=False)
def get_assignments(
    course_id: Optional[int] = None,
    year: Optional[int] = None,
    batch: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = "id",
    order: Optional[str] = "desc",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Assignment)

    if current_user.role == "faculty" and not is_department_chair(current_user):
        taught_ids = [
            c.id for c in db.query(Course).filter(Course.faculty_id == current_user.id).all()
        ]
        query = query.filter(
            (Assignment.faculty_id == current_user.id)
            | (Assignment.course_id.in_(taught_ids) if taught_ids else False)
        )
    elif current_user.role == "student":
        enrollments = (
            db.query(CourseEnrollment)
            .filter(CourseEnrollment.student_id == current_user.id)
            .all()
        )
        enrolled_course_ids = [e.course_id for e in enrollments]
        if not enrolled_course_ids:
            return []
        query = query.filter(Assignment.course_id.in_(enrolled_course_ids))

    if course_id:
        query = query.filter(Assignment.course_id == course_id)

    if year:
        yr_labels = {1: "1st Year", 2: "2nd Year", 3: "3rd Year", 4: "4th Year"}
        yr_label = yr_labels.get(year)
        if yr_label:
            query = query.filter(Assignment.academic_year == yr_label)

    if batch and batch.upper() not in ("ALL", "ALL BATCHES"):
        b_clean = batch.strip().upper()
        query = query.filter(
            (Assignment.target_batch.is_(None))
            | (Assignment.target_batch == "All Batches")
            | (Assignment.target_batch.ilike(f"%{b_clean}%"))
        )

    if search and search.strip():
        pat = f"%{search.strip()}%"
        query = query.filter(
            (Assignment.title.ilike(pat))
            | (Assignment.description.ilike(pat))
            | (Assignment.allowed_formats.ilike(pat))
        )

    sort_key = (sort_by or "id").lower()
    is_desc = (order or "desc").lower() == "desc"
    col_map = {
        "id": Assignment.id,
        "due_date": Assignment.due_date,
        "title": Assignment.title,
        "marks": Assignment.total_marks,
    }
    sort_col = col_map.get(sort_key, Assignment.id)
    assignments = query.order_by(sort_col.desc() if is_desc else sort_col.asc()).all()
    return [_to_assignment_response(db, a, current_user) for a in assignments]


@router.get("/assignments/{assignment_id}", response_model=AssignmentResponse)
@assignments_router.get("/{assignment_id}", response_model=AssignmentResponse)
def get_assignment_detail(
    assignment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assign = _get_assignment_or_404(db, assignment_id)
    course = get_course_or_404(db, assign.course_id)
    assert_course_member(db, current_user, course)
    return _to_assignment_response(db, assign, current_user)


# ============================================================ CREATE / UPDATE / DELETE ASSIGNMENT

@router.post("/assignments", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
@assignments_router.post("", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
@assignments_router.post("/", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_assignment(
    data: AssignmentCreate,
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    course = get_course_or_404(db, data.course_id)
    # Faculty can ONLY create assignments for courses they teach
    assert_faculty_teaches_course(current_user, course)

    if not data.title or not data.title.strip():
        raise HTTPException(status_code=400, detail="Assignment title is required.")
    if not data.due_date or not data.due_date.strip():
        raise HTTPException(status_code=400, detail="Submission deadline is required.")
    if data.total_marks is not None and data.total_marks <= 0:
        raise HTTPException(status_code=400, detail="Total marks must be greater than zero.")

    academic_year = (data.academic_year or _semester_to_academic_year(course.semester)).strip()
    target_section = (data.target_section or course.section or "Sec-A").strip()
    target_batch = (data.target_batch or "All Batches").strip()
    student_group = (data.student_group or "All Students").strip()
    allowed_formats = (data.allowed_formats or "PDF").strip().upper()
    allow_multiple = bool(data.allow_multiple_files)
    max_files = max(1, min(int(data.max_files or (5 if allow_multiple else 1)), 15)) if allow_multiple else 1
    format_label = data.submission_format or f"{allowed_formats} ({'Multi-File up to ' + str(max_files) if allow_multiple else 'Single File'})"

    assign = Assignment(
        course_id=course.id,
        faculty_id=course.faculty_id if current_user.role == "admin" else current_user.id,
        title=data.title.strip(),
        description=(data.description or "").strip(),
        instructions=data.instructions.strip() if data.instructions else None,
        due_date=data.due_date.strip(),
        total_marks=data.total_marks or 50,
        submission_format=format_label,
        attachment_hint=data.attachment_hint,
        allow_resubmission=True if data.allow_resubmission is None else data.allow_resubmission,
        max_file_size_mb=max(1, min(data.max_file_size_mb or 10, 100)),
        academic_year=academic_year,
        target_section=target_section,
        target_batch=target_batch,
        student_group=student_group,
        allowed_formats=allowed_formats,
        allow_multiple_files=allow_multiple,
        max_files=max_files,
    )
    db.add(assign)
    db.flush()

    # Notify enrolled students
    enrollments = (
        db.query(CourseEnrollment)
        .filter(CourseEnrollment.course_id == course.id)
        .all()
    )
    for enr in enrollments:
        db.add(
            Notification(
                user_id=enr.student_id,
                title=f"New Assignment: {assign.title}",
                message=f"{course.code} ({course.name}) — Due {assign.due_date}. Upload your PDF solution.",
                category="ASSIGNMENT",
                link_tab="submissions",
            )
        )

    log_action(
        db,
        current_user,
        "ASSIGNMENT_CREATED",
        "assignment",
        f"Created assignment '{assign.title}' for {course.code}",
        assign.id,
        {"course_id": course.id, "due_date": assign.due_date, "total_marks": assign.total_marks},
    )
    db.commit()
    db.refresh(assign)
    return _to_assignment_response(db, assign, current_user)


@router.put("/assignments/{assignment_id}", response_model=AssignmentResponse)
@router.patch("/assignments/{assignment_id}", response_model=AssignmentResponse)
@assignments_router.put("/{assignment_id}", response_model=AssignmentResponse)
@assignments_router.patch("/{assignment_id}", response_model=AssignmentResponse)
def update_assignment(
    assignment_id: int,
    data: AssignmentUpdate,
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    assign = _get_assignment_or_404(db, assignment_id)
    _assert_faculty_owns_assignment(current_user, assign)

    changes = data.model_dump(exclude_unset=True)
    if "title" in changes and changes["title"]:
        assign.title = changes["title"].strip()
    if "description" in changes and changes["description"] is not None:
        assign.description = changes["description"].strip()
    if "instructions" in changes:
        assign.instructions = changes["instructions"].strip() if changes["instructions"] else None
    if "due_date" in changes and changes["due_date"]:
        assign.due_date = changes["due_date"].strip()
    if "total_marks" in changes and changes["total_marks"] is not None:
        if changes["total_marks"] <= 0:
            raise HTTPException(status_code=400, detail="Total marks must be positive.")
        assign.total_marks = changes["total_marks"]
    if "submission_format" in changes and changes["submission_format"]:
        assign.submission_format = changes["submission_format"].strip()
    if "allow_resubmission" in changes and changes["allow_resubmission"] is not None:
        assign.allow_resubmission = bool(changes["allow_resubmission"])
    if "max_file_size_mb" in changes and changes["max_file_size_mb"] is not None:
        assign.max_file_size_mb = max(1, min(int(changes["max_file_size_mb"]), 100))
    if "academic_year" in changes and changes["academic_year"]:
        assign.academic_year = changes["academic_year"].strip()
    if "target_section" in changes and changes["target_section"]:
        assign.target_section = changes["target_section"].strip()
    if "student_group" in changes and changes["student_group"]:
        assign.student_group = changes["student_group"].strip()
    if "allowed_formats" in changes and changes["allowed_formats"]:
        assign.allowed_formats = changes["allowed_formats"].strip().upper()
    if "allow_multiple_files" in changes and changes["allow_multiple_files"] is not None:
        assign.allow_multiple_files = bool(changes["allow_multiple_files"])
    if "max_files" in changes and changes["max_files"] is not None:
        assign.max_files = max(1, min(int(changes["max_files"]), 15)) if assign.allow_multiple_files else 1

    assign.updated_at = datetime.datetime.utcnow()
    log_action(
        db,
        current_user,
        "ASSIGNMENT_UPDATED",
        "assignment",
        f"Updated assignment '{assign.title}'",
        assign.id,
        {"fields": sorted(changes.keys())},
    )
    db.commit()
    db.refresh(assign)
    return _to_assignment_response(db, assign, current_user)


@router.delete("/assignments/{assignment_id}")
@assignments_router.delete("/{assignment_id}")
def delete_assignment(
    assignment_id: int,
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    assign = _get_assignment_or_404(db, assignment_id)
    _assert_faculty_owns_assignment(current_user, assign)

    title = assign.title
    db.delete(assign)
    log_action(
        db,
        current_user,
        "ASSIGNMENT_DELETED",
        "assignment",
        f"Deleted assignment '{title}'",
        assignment_id,
    )
    db.commit()
    return {"message": "Assignment deleted successfully", "id": assignment_id}


# ============================================================ REFERENCE PDF UPLOAD & DOWNLOAD

@router.post("/assignments/{assignment_id}/reference", response_model=AssignmentResponse)
@assignments_router.post("/{assignment_id}/reference", response_model=AssignmentResponse)
async def upload_assignment_reference_pdf(
    assignment_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    assign = _get_assignment_or_404(db, assignment_id)
    _assert_faculty_owns_assignment(current_user, assign)

    stored = await validate_and_store_flexible_upload(
        upload=file,
        subdir=f"references/assign_{assign.id}",
        allowed_formats="ANY",
        max_mb=assign.max_file_size_mb or 10,
    )
    assign.reference_file_name = stored.original_filename
    assign.reference_storage_key = stored.storage_key
    assign.reference_file_size = stored.file_size
    assign.reference_mime_type = stored.mime_type
    assign.attachment_hint = stored.original_filename
    assign.updated_at = datetime.datetime.utcnow()

    log_action(
        db,
        current_user,
        "ASSIGNMENT_REFERENCE_UPLOADED",
        "assignment",
        f"Uploaded reference PDF '{stored.original_filename}' for assignment #{assign.id}",
        assign.id,
    )
    db.commit()
    db.refresh(assign)
    return _to_assignment_response(db, assign, current_user)


@router.get("/assignments/{assignment_id}/reference")
@assignments_router.get("/{assignment_id}/reference")
def download_assignment_reference_pdf(
    assignment_id: int,
    download: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assign = _get_assignment_or_404(db, assignment_id)
    course = get_course_or_404(db, assign.course_id)
    assert_course_member(db, current_user, course)

    if not assign.reference_storage_key:
        raise HTTPException(status_code=404, detail="No reference PDF attached to this assignment.")
    path = resolve_storage_path(assign.reference_storage_key)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Reference PDF file not found on storage.")

    disposition = "attachment" if download else "inline"
    filename = assign.reference_file_name or f"assignment_{assign.id}_reference.pdf"
    media_type = assign.reference_mime_type or "application/pdf"
    return FileResponse(
        path=path,
        media_type=media_type,
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
    )


# ============================================================ STUDENT PDF SUBMISSION UPLOAD

def _save_student_submission(
    db: Session,
    assign: Assignment,
    student: User,
    stored_key: str,
    original_filename: str,
    file_size: int,
    mime_type: str,
    sha256: str,
    submission_text: Optional[str],
    all_stored_files: Optional[List[StoredPDFMetadata]] = None,
) -> Submission:
    now = datetime.datetime.utcnow()
    is_late = _is_deadline_passed(assign.due_date, now)
    status_str = "LATE" if is_late else "SUBMITTED"

    submitted_files_meta = []
    if all_stored_files:
        for idx, st in enumerate(all_stored_files):
            submitted_files_meta.append(
                {
                    "index": idx,
                    "original_filename": st.original_filename,
                    "storage_key": st.storage_key,
                    "file_size": st.file_size,
                    "mime_type": st.mime_type,
                    "sha256": st.sha256,
                }
            )
    else:
        submitted_files_meta.append(
            {
                "index": 0,
                "original_filename": original_filename,
                "storage_key": stored_key,
                "file_size": file_size,
                "mime_type": mime_type,
                "sha256": sha256,
            }
        )

    existing = (
        db.query(Submission)
        .filter(
            Submission.assignment_id == assign.id,
            Submission.student_id == student.id,
        )
        .first()
    )

    if existing:
        if existing.status in ("GRADED", "EVALUATED"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This submission has already been evaluated and locked by faculty.",
            )
        if not assign.allow_resubmission and existing.status != "RESUBMISSION_REQUIRED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Resubmissions are disabled for this assignment.",
            )

        # Preserve prior version in submission_history
        history = list(existing.submission_history or [])
        history.append(
            {
                "version": existing.version or 1,
                "original_filename": existing.original_filename or existing.attachment_name,
                "file_size": existing.file_size,
                "file_sha256": existing.file_sha256,
                "file_storage_key": existing.file_storage_key,
                "submitted_at": (existing.submitted_at.isoformat() + "Z") if existing.submitted_at else None,
                "status": existing.status,
                "submission_text": existing.submission_text,
            }
        )
        existing.version = (existing.version or 1) + 1
        existing.submission_history = history
        existing.submission_text = submission_text.strip() if submission_text else existing.submission_text
        existing.file_storage_key = stored_key
        existing.original_filename = original_filename
        existing.attachment_name = original_filename
        existing.file_size = file_size
        existing.mime_type = mime_type
        existing.file_sha256 = sha256
        existing.submitted_files = submitted_files_meta
        existing.is_late = is_late
        existing.status = status_str
        existing.submitted_at = now
        existing.attachment_url = f"/api/submissions/{existing.id}/file"
        sub = existing
    else:
        sub = Submission(
            assignment_id=assign.id,
            student_id=student.id,
            submission_text=submission_text.strip() if submission_text else None,
            attachment_name=original_filename,
            original_filename=original_filename,
            file_storage_key=stored_key,
            file_size=file_size,
            mime_type=mime_type,
            file_sha256=sha256,
            version=1,
            is_late=is_late,
            submission_history=[],
            submitted_files=submitted_files_meta,
            status=status_str,
            submitted_at=now,
        )
        db.add(sub)
        db.flush()
        sub.attachment_url = f"/api/submissions/{sub.id}/file"

    # Notify assignment faculty
    db.add(
        Notification(
            user_id=assign.faculty_id,
            title=f"PDF Submission Received: {assign.title}",
            message=f"{student.name} ({student.identifier}) uploaded '{original_filename}' ({round(file_size / 1024, 1)} KB).",
            category="ASSIGNMENT",
            link_tab="submissions",
        )
    )

    log_action(
        db,
        student,
        "ASSIGNMENT_PDF_SUBMITTED",
        "submission",
        f"Student {student.identifier} uploaded PDF '{original_filename}' for assignment #{assign.id}",
        sub.id,
        {
            "assignment_id": assign.id,
            "filename": original_filename,
            "file_size": file_size,
            "version": sub.version,
            "is_late": is_late,
        },
    )
    db.commit()
    db.refresh(sub)
    return sub


@router.post(
    "/assignments/{assignment_id}/upload",
    response_model=SubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
@assignments_router.post(
    "/{assignment_id}/submissions",
    response_model=SubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_assignment_pdf_submission(
    assignment_id: int,
    file: Optional[UploadFile] = File(default=None),
    files: Optional[List[UploadFile]] = File(default=None),
    submission_text: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only enrolled students may upload assignment submissions.",
        )

    assign = _get_assignment_or_404(db, assignment_id)
    course = get_course_or_404(db, assign.course_id)
    assert_student_enrolled(db, current_user, course)

    uploads: List[UploadFile] = []
    if files:
        uploads.extend([u for u in files if u is not None and u.filename])
    if file and file.filename:
        uploads.append(file)

    if not uploads:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No submission file was provided in the request.",
        )

    max_allowed_files = max(1, assign.max_files or (5 if assign.allow_multiple_files else 1))
    if not assign.allow_multiple_files and len(uploads) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This assignment only accepts a single file upload.",
        )
    if len(uploads) > max_allowed_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can upload at most {max_allowed_files} files for this assignment.",
        )

    stored_list: List[StoredPDFMetadata] = []
    for up in uploads:
        stored_item = await validate_and_store_flexible_upload(
            upload=up,
            subdir=f"submissions/assign_{assign.id}/student_{current_user.id}",
            allowed_formats=assign.allowed_formats or "PDF",
            max_mb=assign.max_file_size_mb or 10,
        )
        stored_list.append(stored_item)

    primary = stored_list[0]
    total_size = sum(s.file_size for s in stored_list)

    sub = _save_student_submission(
        db=db,
        assign=assign,
        student=current_user,
        stored_key=primary.storage_key,
        original_filename=primary.original_filename,
        file_size=total_size if len(stored_list) > 1 else primary.file_size,
        mime_type=primary.mime_type,
        sha256=primary.sha256,
        submission_text=submission_text,
        all_stored_files=stored_list,
    )
    return _to_submission_response(sub)


@router.post("/assignments/{assignment_id}/submit", response_model=SubmissionResponse)
def submit_assignment_legacy(
    assignment_id: int,
    data: SubmissionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Legacy JSON endpoint preserved for compatibility, still enforces enrollment and generates a valid PDF receipt if no file was uploaded."""
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only enrolled students can submit assignments.",
        )
    assign = _get_assignment_or_404(db, assignment_id)
    course = get_course_or_404(db, assign.course_id)
    assert_student_enrolled(db, current_user, course)

    # Reject external URLs disguised as submissions
    if data.attachment_url and (
        "github.com" in data.attachment_url.lower()
        or "drive.google.com" in data.attachment_url.lower()
        or data.attachment_url.lower().startswith("http")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="External repository or cloud links are not accepted. Please upload a PDF document directly.",
        )

    filename = data.attachment_name or f"{current_user.identifier}_Assignment_{assign.id}.pdf"
    pdf_bytes = build_valid_pdf_bytes(
        title=f"Assignment Submission: {assign.title}",
        lines=[
            f"Student: {current_user.name} ({current_user.identifier})",
            f"Course: {course.code} - {course.name}",
            f"Submitted At: {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            "Notes:",
            (data.submission_text or "Submitted via ERP portal.")[:300],
        ],
    )
    stored = store_pdf_bytes(
        content=pdf_bytes,
        filename=filename,
        content_type="application/pdf",
        subdir=f"submissions/assign_{assign.id}/student_{current_user.id}",
        max_mb=assign.max_file_size_mb or 10,
    )
    sub = _save_student_submission(
        db=db,
        assign=assign,
        student=current_user,
        stored_key=stored.storage_key,
        original_filename=stored.original_filename,
        file_size=stored.file_size,
        mime_type=stored.mime_type,
        sha256=stored.sha256,
        submission_text=data.submission_text,
    )
    return _to_submission_response(sub)


# ============================================================ FACULTY SUBMISSIONS REVIEW & ROSTER

@router.get("/assignments/{assignment_id}/submissions", response_model=List[SubmissionResponse])
@assignments_router.get("/{assignment_id}/submissions", response_model=List[SubmissionResponse])
def get_assignment_submissions(
    assignment_id: int,
    year: Optional[int] = None,
    batch: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = "submitted_at",
    order: Optional[str] = "desc",
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    assign = _get_assignment_or_404(db, assignment_id)
    _assert_faculty_owns_assignment(current_user, assign)

    query = db.query(Submission).filter(Submission.assignment_id == assignment_id)
    if year or (batch and batch.upper() not in ("ALL", "ALL BATCHES")) or (search and search.strip()):
        query = query.join(User, Submission.student_id == User.id)
        if year:
            query = query.filter(User.academic_year == year)
        if batch and batch.upper() not in ("ALL", "ALL BATCHES"):
            b_clean = batch.strip().upper()
            if b_clean.startswith("B") and len(b_clean) <= 3:
                query = query.filter(User.batch.like(f"%-{b_clean}"))
            else:
                query = query.filter(User.batch == b_clean)
        if search and search.strip():
            pat = f"%{search.strip()}%"
            query = query.filter(
                (User.name.ilike(pat)) | (User.identifier.ilike(pat)) | (User.batch.ilike(pat))
            )

    submissions = query.order_by(Submission.submitted_at.desc()).all()
    resp = [_to_submission_response(s) for s in submissions]

    sort_key = (sort_by or "submitted_at").lower()
    is_desc = (order or "desc").lower() == "desc"
    if sort_key in ("identifier", "roll"):
        resp.sort(key=lambda s: (s.student.identifier if s.student else ""), reverse=is_desc)
    elif sort_key == "name":
        resp.sort(key=lambda s: (s.student.name.lower() if s.student else ""), reverse=is_desc)
    elif sort_key == "marks":
        resp.sort(key=lambda s: (s.marks_awarded if s.marks_awarded is not None else -1), reverse=is_desc)
    elif sort_key == "status":
        resp.sort(key=lambda s: s.status or "", reverse=is_desc)
    elif sort_key == "batch":
        resp.sort(key=lambda s: (s.student.batch or "" if s.student else ""), reverse=is_desc)
    return resp


@router.get(
    "/assignments/{assignment_id}/roster-status",
    response_model=AssignmentRosterOverviewResponse,
)
@assignments_router.get(
    "/{assignment_id}/roster-status",
    response_model=AssignmentRosterOverviewResponse,
)
def get_assignment_roster_status(
    assignment_id: int,
    year: Optional[int] = None,
    batch: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = "identifier",
    order: Optional[str] = "asc",
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    """Returns every enrolled student in the course alongside their submission status (including students who have not submitted)."""
    assign = _get_assignment_or_404(db, assignment_id)
    _assert_faculty_owns_assignment(current_user, assign)

    enrollments = (
        db.query(CourseEnrollment)
        .filter(CourseEnrollment.course_id == assign.course_id)
        .all()
    )
    student_ids = [e.student_id for e in enrollments]
    stu_query = db.query(User).filter(User.id.in_(student_ids)) if student_ids else db.query(User).filter(False)

    if year:
        stu_query = stu_query.filter(User.academic_year == year)
    if batch and batch.upper() not in ("ALL", "ALL BATCHES"):
        b_clean = batch.strip().upper()
        if b_clean.startswith("B") and len(b_clean) <= 3:
            stu_query = stu_query.filter(User.batch.like(f"%-{b_clean}"))
        else:
            stu_query = stu_query.filter(User.batch == b_clean)
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stu_query = stu_query.filter(
            (User.name.ilike(pat)) | (User.identifier.ilike(pat)) | (User.batch.ilike(pat))
        )

    enrolled_students = stu_query.order_by(User.identifier.asc()).all()
    filtered_ids = [s.id for s in enrolled_students]

    submissions_by_student = {
        s.student_id: s
        for s in (
            db.query(Submission)
            .filter(Submission.assignment_id == assign.id, Submission.student_id.in_(filtered_ids))
            .all()
            if filtered_ids
            else []
        )
    }

    items: List[AssignmentStudentStatusItem] = []
    submitted_count = 0
    late_count = 0
    evaluated_count = 0

    for stu in enrolled_students:
        sub = submissions_by_student.get(stu.id)
        if sub:
            submitted_count += 1
            if sub.is_late or sub.status == "LATE":
                late_count += 1
            if sub.status in ("GRADED", "EVALUATED"):
                evaluated_count += 1
            items.append(
                AssignmentStudentStatusItem(
                    student=stu,
                    has_submitted=True,
                    submission=_to_submission_response(sub),
                )
            )
        else:
            items.append(
                AssignmentStudentStatusItem(
                    student=stu,
                    has_submitted=False,
                    submission=None,
                )
            )

    sort_key = (sort_by or "identifier").lower()
    is_desc = (order or "asc").lower() == "desc"
    status_order = {"GRADED": 4, "EVALUATED": 4, "SUBMITTED": 3, "UNDER_REVIEW": 3, "LATE": 2, "RESUBMISSION_REQUIRED": 1, "PENDING": 0}
    if sort_key == "name":
        items.sort(key=lambda it: it.student.name.lower(), reverse=is_desc)
    elif sort_key == "batch":
        items.sort(key=lambda it: (it.student.batch or "", it.student.identifier), reverse=is_desc)
    elif sort_key == "status":
        items.sort(
            key=lambda it: (status_order.get(it.submission.status if it.submission else "PENDING", 0), it.student.identifier),
            reverse=is_desc,
        )
    elif sort_key == "marks":
        items.sort(
            key=lambda it: (it.submission.marks_awarded if (it.submission and it.submission.marks_awarded is not None) else -1),
            reverse=is_desc,
        )
    else:
        items.sort(key=lambda it: it.student.identifier, reverse=is_desc)

    return AssignmentRosterOverviewResponse(
        assignment=_to_assignment_response(db, assign, current_user),
        total_enrolled=len(enrolled_students),
        submitted_count=submitted_count,
        missing_count=max(0, len(enrolled_students) - submitted_count),
        late_count=late_count,
        evaluated_count=evaluated_count,
        students=items,
    )


# ============================================================ PROTECTED PDF VIEW / DOWNLOAD

@router.get("/{submission_id}/file")
def get_submission_pdf_file(
    submission_id: int,
    download: bool = Query(default=False),
    file_index: int = Query(default=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")

    assign = _get_assignment_or_404(db, sub.assignment_id)

    # Strict RBAC & ownership check:
    # 1. Student: only their own submission
    if current_user.role == "student":
        if sub.student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access another student's submission.",
            )
    # 2. Faculty: only submissions for assignments they teach
    elif current_user.role == "faculty":
        _assert_faculty_owns_assignment(current_user, assign)
    # 3. Admin: authorized institutional oversight (audited)
    elif current_user.role == "admin":
        log_action(
            db,
            current_user,
            "ADMIN_SUBMISSION_FILE_ACCESSED",
            "submission",
            f"Admin accessed file for submission #{sub.id}",
            sub.id,
        )
        db.commit()
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    target_storage_key = sub.file_storage_key
    target_filename = sub.original_filename or sub.attachment_name or f"submission_{sub.id}.pdf"
    target_mime = sub.mime_type or "application/pdf"

    if isinstance(sub.submitted_files, list) and 0 <= file_index < len(sub.submitted_files):
        entry = sub.submitted_files[file_index]
        if isinstance(entry, dict) and entry.get("storage_key"):
            target_storage_key = entry["storage_key"]
            target_filename = entry.get("original_filename") or target_filename
            target_mime = entry.get("mime_type") or target_mime

    if not target_storage_key:
        raise HTTPException(status_code=404, detail="No file is stored for this submission.")

    file_path = resolve_storage_path(target_storage_key)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Submitted file could not be found on disk.")

    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=file_path,
        media_type=target_mime,
        headers={
            "Content-Disposition": f'{disposition}; filename="{target_filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ============================================================ EVALUATE / GRADE SUBMISSION

@router.post("/{submission_id}/grade", response_model=SubmissionResponse)
@router.post("/{submission_id}/evaluate", response_model=SubmissionResponse)
def grade_submission(
    submission_id: int,
    data: SubmissionGradeRequest,
    current_user: User = Depends(get_current_active_faculty),
    db: Session = Depends(get_db),
):
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")

    assign = _get_assignment_or_404(db, sub.assignment_id)
    _assert_faculty_owns_assignment(current_user, assign)

    desired_status = (data.status or "GRADED").strip().upper()
    if desired_status not in ALLOWED_EVALUATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid evaluation status '{desired_status}'. Allowed: {sorted(ALLOWED_EVALUATION_STATUSES)}",
        )

    if data.marks_awarded is not None:
        if data.marks_awarded < 0 or data.marks_awarded > assign.total_marks:
            raise HTTPException(
                status_code=400,
                detail=f"Marks awarded must be between 0 and {assign.total_marks}.",
            )
        sub.marks_awarded = data.marks_awarded
    elif desired_status in ("GRADED", "EVALUATED") and sub.marks_awarded is None:
        raise HTTPException(
            status_code=400,
            detail="Marks awarded are required when marking a submission as Evaluated/Graded.",
        )

    sub.faculty_feedback = data.faculty_feedback
    # Keep canonical status "GRADED" for evaluated work so existing analytics/queries stay in sync
    sub.status = "GRADED" if desired_status == "EVALUATED" else desired_status
    sub.evaluated_by = current_user.id
    sub.graded_at = datetime.datetime.utcnow()

    # Notify student
    status_label = (
        f"Score: {sub.marks_awarded}/{assign.total_marks}"
        if sub.status == "GRADED"
        else sub.status.replace("_", " ").title()
    )
    db.add(
        Notification(
            user_id=sub.student_id,
            title=f"Assignment Evaluation Update: {assign.title}",
            message=f"Prof. {current_user.name} updated your submission ({status_label}).",
            category="GRADE",
            link_tab="submissions",
        )
    )

    log_action(
        db,
        current_user,
        "SUBMISSION_EVALUATED",
        "submission",
        f"Evaluated submission #{sub.id} for assignment '{assign.title}' ({status_label})",
        sub.id,
        {
            "assignment_id": assign.id,
            "student_id": sub.student_id,
            "marks_awarded": sub.marks_awarded,
            "status": sub.status,
        },
    )
    db.commit()
    db.refresh(sub)
    return _to_submission_response(sub)
