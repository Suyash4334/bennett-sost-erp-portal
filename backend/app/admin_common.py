"""Small helpers shared by the admin routers."""
from typing import Optional, Type, TypeVar

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from .models import Department, Section, User

T = TypeVar("T")

# Attendance percentage below which a student is flagged. A4 moves this into the settings table.
DEFAULT_ATTENDANCE_THRESHOLD = 75.0
# Weekly teaching hours above which a faculty member is flagged when no preference is set.
DEFAULT_MAX_WEEKLY_HOURS = 18


def get_or_404(db: Session, model: Type[T], obj_id: int, label: str) -> T:
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    return obj


def section_label(section: Optional[Section]) -> Optional[str]:
    """Human label such as "CSE-6 Sec-A"."""
    if section is None:
        return None
    return f"{section.department.code}-{section.semester} {section.name}"


def sync_section_strength(db: Session, section: Section) -> None:
    """Strength never drops below the number of students actually assigned."""
    assigned = db.query(func.count(User.id)).filter(User.section_id == section.id).scalar() or 0
    if assigned > (section.student_strength or 0):
        section.student_strength = assigned


def require_department(db: Session, department_id: int) -> Department:
    return get_or_404(db, Department, department_id, "Department")


def require_active_faculty(db: Session, faculty_id: int) -> User:
    fac = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if fac is None:
        raise HTTPException(status_code=404, detail="Faculty member not found")
    if fac.status == "INACTIVE":
        raise HTTPException(status_code=400, detail=f"{fac.name} is deactivated and cannot be assigned.")
    return fac
