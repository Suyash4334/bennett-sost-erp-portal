"""Seed for the A1 academic-structure tables.

* `ensure_default_periods` is real configuration (admin can edit it afterwards).
* `seed_demo_academics` creates clearly-flagged demo rows (`is_demo = True`) and only
  runs when ERP_SEED_DEMO is enabled.
"""
from typing import List, Tuple

from sqlalchemy.orm import Session

from .config import seed_demo_enabled
from .database import SessionLocal
from .legacy_backfill import backfill_academic_structure
from .models import (
    Course, CourseOffering, FacultyPreference, FacultyUnavailability, Room, TimetablePeriod, User,
)

# (period_no, start, end): 4 morning periods, lunch 13:00-14:00, 4 afternoon periods
DEFAULT_PERIOD_TIMES: List[Tuple[int, str, str]] = [
    (1, "09:00", "10:00"), (2, "10:00", "11:00"), (3, "11:00", "12:00"), (4, "12:00", "13:00"),
    (5, "14:00", "15:00"), (6, "15:00", "16:00"), (7, "16:00", "17:00"), (8, "17:00", "18:00"),
]
DEFAULT_TEACHING_DAYS = range(0, 5)  # Monday - Friday

DEMO_ROOMS = [
    ("LH-101", "Block A", 60, "LECTURE"),
    ("LH-102", "Block A", 60, "LECTURE"),
    ("LH-204", "Block B", 70, "LECTURE"),
    ("LH-205", "Block B", 40, "LECTURE"),
    ("LAB-1", "Block C", 30, "LAB"),
    ("LAB-2", "Block C", 30, "LAB"),
]


def ensure_default_periods(db: Session) -> None:
    if db.query(TimetablePeriod).count() > 0:
        return
    for day in DEFAULT_TEACHING_DAYS:
        for period_no, start, end in DEFAULT_PERIOD_TIMES:
            db.add(TimetablePeriod(day_of_week=day, period_no=period_no, start_time=start, end_time=end))
    db.commit()


def seed_demo_academics(db: Session) -> None:
    # Departments, programmes, sections and offerings derived from the demo users/courses
    backfill_academic_structure(db.connection(), mark_demo=True)
    db.commit()

    if db.query(Room).count() == 0:
        for name, building, capacity, room_type in DEMO_ROOMS:
            db.add(Room(name=name, building=building, capacity=capacity, room_type=room_type, is_demo=True))

    # The seeded "CS505L" course is a lab: 2 weekly hours as one 2-period block
    lab_course = db.query(Course).filter(Course.code == "CS505L").first()
    if lab_course:
        lab = (
            db.query(CourseOffering)
            .filter(CourseOffering.course_id == lab_course.id, CourseOffering.session_type == "LECTURE")
            .first()
        )
        if lab and db.query(CourseOffering).filter(
            CourseOffering.course_id == lab_course.id, CourseOffering.session_type == "LAB"
        ).count() == 0:
            lab.session_type = "LAB"
            lab.weekly_hours = 2
            lab.lab_block_size = 2

    faculty_ids = {o.faculty_id for o in db.query(CourseOffering)}
    for fid in faculty_ids:
        if not db.query(FacultyPreference).filter(FacultyPreference.faculty_id == fid).first():
            db.add(FacultyPreference(faculty_id=fid, max_hours_per_day=4, max_hours_per_week=18))

    ec_faculty = db.query(User).filter(User.identifier == "FAC-EC-028").first()
    if ec_faculty and db.query(FacultyUnavailability).count() == 0:
        for period_no in (7, 8):
            db.add(FacultyUnavailability(
                faculty_id=ec_faculty.id, day_of_week=4, period_no=period_no,
                reason="Demo data: weekly department meeting",
            ))
    db.commit()


def seed_academic_structure() -> None:
    db = SessionLocal()
    try:
        ensure_default_periods(db)
        if seed_demo_enabled():
            seed_demo_academics(db)
    finally:
        db.close()
