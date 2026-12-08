from typing import List, Optional
import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from ..audit import log_action
from ..database import get_db
from ..models import User, Appointment, Notice, Slot, CourseEnrollment
from ..schemas import UserResponse, NoticeCreate, NoticeResponse, ERPStats, UserProfileSelfUpdate
from ..auth import get_current_user
from ..permissions import require_admin, require_faculty_or_admin

router = APIRouter(prefix="/api/users", tags=["Users & ERP Info"])

@router.get("/faculty", response_model=List[UserResponse])
def get_faculty_directory(
    department: Optional[str] = None,
    search: Optional[str] = None,
    # B-19 FIX: Require authentication so anonymous users cannot enumerate all faculty.
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(User).filter(User.role == "faculty")

    if department and department != "All Departments":
        query = query.filter(User.department == department)

    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            (User.name.ilike(search_pattern)) |
            (User.specialization.ilike(search_pattern)) |
            (User.department.ilike(search_pattern)) |
            (User.cabin_room.ilike(search_pattern))
        )

    return query.order_by(User.name.asc()).all()

import re
from sqlalchemy import func


def _extract_cgpa(val: Optional[str]) -> float:
    if not val:
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)", val)
    return float(m.group(1)) if m else 0.0


@router.get("/batches")
def get_student_batches(
    year: Optional[int] = None,
    current_user: User = Depends(require_faculty_or_admin),
    db: Session = Depends(get_db),
):
    """Returns distinct academic years and batches with student counts."""
    query = db.query(
        User.academic_year,
        User.batch,
        func.count(User.id).label("student_count"),
    ).filter(User.role == "student", User.batch.isnot(None))
    if year:
        query = query.filter(User.academic_year == year)
    rows = query.group_by(User.academic_year, User.batch).order_by(User.academic_year.asc(), User.batch.asc()).all()
    return [
        {"academic_year": r.academic_year, "batch": r.batch, "student_count": r.student_count}
        for r in rows
    ]


@router.get("/students", response_model=List[UserResponse])
def get_students_directory(
    department: Optional[str] = None,
    semester: Optional[int] = None,
    year: Optional[int] = None,
    batch: Optional[str] = None,
    course_id: Optional[int] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = "identifier",
    order: Optional[str] = "asc",
    limit: Optional[int] = None,
    offset: Optional[int] = 0,
    # Student directory: faculty and admin only (students must not enumerate classmates).
    current_user: User = Depends(require_faculty_or_admin),
    db: Session = Depends(get_db)
):
    query = db.query(User).filter(User.role == "student")

    if course_id:
        enrolled_ids = [
            r[0] for r in db.query(CourseEnrollment.student_id).filter(CourseEnrollment.course_id == course_id).all()
        ]
        if not enrolled_ids:
            return []
        query = query.filter(User.id.in_(enrolled_ids))

    if department and department != "All Departments":
        query = query.filter(User.department.ilike(f"%{department}%"))

    if semester:
        query = query.filter(User.semester == semester)

    if year:
        query = query.filter(User.academic_year == year)

    if batch and batch.upper() not in ("ALL", "ALL BATCHES"):
        b_clean = batch.strip().upper()
        if b_clean.startswith("B") and len(b_clean) <= 3:
            query = query.filter(User.batch.like(f"%-{b_clean}"))
        else:
            query = query.filter(User.batch == b_clean)

    if search and search.strip():
        search_pattern = f"%{search.strip()}%"
        query = query.filter(
            (User.name.ilike(search_pattern)) |
            (User.identifier.ilike(search_pattern)) |
            (User.email.ilike(search_pattern)) |
            (User.batch.ilike(search_pattern)) |
            (User.department.ilike(search_pattern))
        )

    sort_key = (sort_by or "identifier").lower()
    is_desc = (order or "asc").lower() == "desc"

    if sort_key == "cgpa":
        students = query.all()
        students.sort(key=lambda u: _extract_cgpa(u.cgpa_or_experience), reverse=is_desc)
        if offset:
            students = students[offset:]
        if limit:
            students = students[:limit]
        return students

    col_map = {
        "identifier": User.identifier,
        "roll": User.identifier,
        "name": User.name,
        "year": User.academic_year,
        "academic_year": User.academic_year,
        "batch": User.batch,
        "department": User.department,
        "semester": User.semester,
    }
    sort_col = col_map.get(sort_key, User.identifier)
    query = query.order_by(sort_col.desc() if is_desc else sort_col.asc(), User.identifier.asc())

    if offset:
        query = query.offset(offset)
    if limit:
        query = query.limit(limit)

    return query.all()

@router.get("/stats", response_model=ERPStats)
def get_erp_stats(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    total_faculty = db.query(User).filter(User.role == "faculty").count()
    total_students = db.query(User).filter(User.role == "student").count()
    total_appointments = db.query(Appointment).count()
    pending_appointments = db.query(Appointment).filter(Appointment.status == "PENDING").count()

    today_str = datetime.date.today().strftime("%Y-%m-%d")
    approved_today = db.query(Appointment).filter(
        Appointment.date == today_str,
        Appointment.status == "APPROVED"
    ).count()

    departments = db.query(User.department).distinct().count()

    return {
        "total_faculty": total_faculty,
        "total_students": total_students,
        "total_appointments": total_appointments,
        "pending_appointments": pending_appointments,
        "approved_today": approved_today,
        "departments_count": max(departments, 5),
    }

@router.get("/notices", response_model=List[NoticeResponse])
def get_campus_notices(db: Session = Depends(get_db)):
    notices = db.query(Notice).order_by(Notice.is_pinned.desc(), Notice.id.desc()).all()
    return notices


@router.post("/notices", response_model=NoticeResponse, status_code=status.HTTP_201_CREATED)
def create_campus_notice(
    req: NoticeCreate,
    current_user: User = Depends(require_faculty_or_admin),
    db: Session = Depends(get_db),
):
    if not req.title or not req.title.strip():
        raise HTTPException(status_code=400, detail="Notice title is required.")
    if not req.content or not req.content.strip():
        raise HTTPException(status_code=400, detail="Notice content is required.")

    role_label = (
        f"Office of Dean ({current_user.name})"
        if current_user.role == "admin"
        else f"{current_user.name} ({current_user.department})"
    )
    notice = Notice(
        title=req.title.strip(),
        category=(req.category or "ACADEMIC").strip().upper(),
        date=req.date or datetime.date.today().strftime("%Y-%m-%d"),
        content=req.content.strip(),
        posted_by=role_label,
        is_pinned=bool(req.is_pinned) if current_user.role == "admin" else False,
        target_role=(req.target_role or "ALL").strip().upper(),
        department=req.department or current_user.department or "All Departments",
        author_id=current_user.id,
    )
    db.add(notice)
    db.flush()
    log_action(
        db,
        current_user,
        "NOTICE_PUBLISHED",
        "notice",
        f"Published notice '{notice.title}' ({notice.category})",
        notice.id,
    )
    db.commit()
    db.refresh(notice)
    return notice


@router.delete("/notices/{notice_id}")
def delete_campus_notice(
    notice_id: int,
    current_user: User = Depends(require_faculty_or_admin),
    db: Session = Depends(get_db),
):
    notice = db.query(Notice).filter(Notice.id == notice_id).first()
    if not notice:
        raise HTTPException(status_code=404, detail="Notice not found")
    if current_user.role != "admin" and notice.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete notices that you published.")

    title = notice.title
    db.delete(notice)
    log_action(db, current_user, "NOTICE_DELETED", "notice", f"Deleted notice '{title}'", notice_id)
    db.commit()
    return {"message": "Notice removed", "id": notice_id}


@router.patch("/me/profile", response_model=UserResponse)
def update_my_profile(
    req: UserProfileSelfUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow authenticated users to update only their own permitted contact/profile fields."""
    if req.phone is not None:
        current_user.phone = req.phone.strip()[:20]
    if req.specialization is not None:
        current_user.specialization = req.specialization.strip()[:255]
    if req.cabin_room is not None and current_user.role in ("faculty", "admin"):
        current_user.cabin_room = req.cabin_room.strip()[:100]
    if req.avatar_url is not None and req.avatar_url.strip():
        current_user.avatar_url = req.avatar_url.strip()[:255]

    log_action(
        db,
        current_user,
        "PROFILE_SELF_UPDATED",
        "user",
        f"{current_user.identifier} updated personal contact profile",
        current_user.id,
    )
    db.commit()
    db.refresh(current_user)
    return current_user
