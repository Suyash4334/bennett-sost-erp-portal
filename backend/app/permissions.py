"""Shared permission helpers.

Routers should use these instead of repeating `if user.role != ...` checks.
Two flavours:
  * `require_roles(...)`  - a FastAPI dependency that checks the caller's role.
  * `assert_*(...)`       - plain functions that check access to a specific object.
"""
from typing import Callable

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from .auth import get_current_user
from .config import demo_mode_enabled
from .database import get_db
from .models import Course, CourseEnrollment, User


def require_roles(*roles: str) -> Callable[..., User]:
    """Dependency factory: `Depends(require_roles("faculty", "admin"))`."""
    allowed = set(roles)

    def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires one of these roles: {', '.join(sorted(allowed))}.",
            )
        return current_user

    return checker


require_admin = require_roles("admin")
require_faculty_or_admin = require_roles("faculty", "admin")


def require_demo_mode() -> None:
    """Dependency: hides demo-only endpoints (404) unless ERP_DEMO_MODE is on."""
    if not demo_mode_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


def get_course_or_404(db: Session, course_id: int) -> Course:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


def is_department_chair(user: User) -> bool:
    """Return True if faculty user holds Department Chair / Head oversight across SOST."""
    if user.role != "faculty":
        return False
    desig = (user.designation or "").lower()
    return ("chair" in desig) or ("head" in desig) or ("hod" in desig)


def assert_faculty_teaches_course(user: User, course: Course) -> None:
    """Admins and Department Chairs pass across SOST; regular faculty must be the assigned teacher."""
    if user.role == "admin":
        return
    if user.role == "faculty" and (course.faculty_id == user.id or is_department_chair(user)):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You can only access courses that you teach.",
    )


def assert_student_enrolled(db: Session, user: User, course: Course) -> None:
    """Admins always pass; students must have an enrollment row for the course."""
    if user.role == "admin":
        return
    enrolled = (
        db.query(CourseEnrollment)
        .filter(CourseEnrollment.course_id == course.id, CourseEnrollment.student_id == user.id)
        .first()
    )
    if user.role == "student" and enrolled:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not enrolled in this course.",
    )


def assert_course_member(db: Session, user: User, course: Course) -> None:
    """Teacher, enrolled student, or admin may view course-level information."""
    if user.role == "student":
        assert_student_enrolled(db, user, course)
    else:
        assert_faculty_teaches_course(user, course)
