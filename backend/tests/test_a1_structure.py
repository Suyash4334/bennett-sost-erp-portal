"""Tests for Step A1: academic structure tables, migration and demo seed."""
from typing import Dict

import sqlalchemy as sa
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base
from app.legacy_backfill import backfill_academic_structure
from app.migrate import _alembic_config, migrate_connection
from app.models import (
    Course, CourseOffering, Department, FacultyUnavailability, Room, Section, TimetablePeriod, User,
)

NEW_TABLES = [
    "faculty_preferences", "faculty_unavailability", "course_offerings",
    "timetable_periods", "rooms", "sections", "programs", "departments",
    "import_batches", "audit_logs",
]


# ------------------------------------------------------------------ fresh database (demo seed)
def test_fresh_db_has_structure_and_is_stamped(db: Session) -> None:
    assert db.query(Department).count() >= 2
    assert db.query(Section).count() >= 2
    assert db.query(TimetablePeriod).count() == 40  # 5 days x 8 periods
    assert db.execute(text("select version_num from alembic_version")).scalar() in (
        "0003_imports_and_audit",
        "0004_pdf_submissions_and_notices",
    )


def test_demo_rows_are_flagged(db: Session) -> None:
    rooms = db.query(Room).all()
    assert rooms and all(r.is_demo for r in rooms)
    assert {r.room_type for r in rooms} == {"LECTURE", "LAB"}
    assert db.query(FacultyUnavailability).count() >= 1


def test_every_course_is_linked_and_has_offering(db: Session) -> None:
    for course in db.query(Course).all():
        assert course.department_id is not None, course.code
        assert course.section_id is not None, course.code
        offering = db.query(CourseOffering).filter(CourseOffering.course_id == course.id).first()
        assert offering is not None and offering.faculty_id == course.faculty_id


def test_lab_offering_is_a_two_period_block(db: Session) -> None:
    lab = db.query(CourseOffering).filter(CourseOffering.session_type == "LAB").one()
    assert lab.lab_block_size == 2 and lab.weekly_hours == 2


def test_students_linked_to_section_and_strength_counted(db: Session) -> None:
    student = db.query(User).filter(User.identifier == "22CS104").one()
    assert student.section_id is not None
    assert student.section.student_strength >= 1
    assert student.department_ref.code == "CSE"


def test_legacy_string_columns_are_kept(db: Session) -> None:
    course = db.query(Course).first()
    assert course.department and course.section


# ------------------------------------------------------------------ constraints
def test_db_constraints_reject_bad_rows(db: Session) -> None:
    for bad in (Room(name="BAD-1", capacity=0, room_type="LECTURE"),
                Room(name="BAD-2", capacity=10, room_type="GYM")):
        db.add(bad)
        try:
            db.commit()
            raise AssertionError("constraint should have failed")
        except IntegrityError:
            db.rollback()
    db.add(TimetablePeriod(day_of_week=0, period_no=1, start_time="09:00", end_time="10:00"))  # duplicate
    try:
        db.commit()
        raise AssertionError("duplicate period should fail")
    except IntegrityError:
        db.rollback()


# ------------------------------------------------------------------ migration of a legacy database
def _make_legacy_engine(tmp_path) -> sa.engine.Engine:
    """Build a pre-A1 database: all old tables, without the new tables/columns."""
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    other_tables = [
        t for n, t in Base.metadata.tables.items() if n not in NEW_TABLES and n not in ("users", "courses")
    ]
    Base.metadata.create_all(engine, tables=other_tables)
    with engine.begin() as conn:
        # users / courses exactly as they were before A1 (no department_id / section_id)
        conn.execute(text(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, identifier VARCHAR(50) UNIQUE, email VARCHAR(100) UNIQUE, "
            "hashed_password VARCHAR(255), name VARCHAR(100) NOT NULL, role VARCHAR(20) NOT NULL, "
            "department VARCHAR(100) NOT NULL, designation VARCHAR(100), cabin_room VARCHAR(100), "
            "phone VARCHAR(20), specialization VARCHAR(255), avatar_url VARCHAR(255), "
            "cgpa_or_experience VARCHAR(50), semester INTEGER, status VARCHAR(20), created_at DATETIME)"))
        conn.execute(text(
            "CREATE TABLE courses (id INTEGER PRIMARY KEY, code VARCHAR(20) UNIQUE, name VARCHAR(150) NOT NULL, "
            "department VARCHAR(100) NOT NULL, semester INTEGER NOT NULL, credits INTEGER, "
            "faculty_id INTEGER NOT NULL REFERENCES users(id), section VARCHAR(20), description TEXT)"))
        conn.execute(text(
            "INSERT INTO users (id, identifier, email, hashed_password, name, role, department, semester, status) VALUES "
            "(1,'ADM','a@x.edu','x','Admin','admin','Dean Office',NULL,'ACTIVE'),"
            "(2,'F1','f1@x.edu','x','Prof One','faculty','Computer Science & Engineering',NULL,'ACTIVE'),"
            "(3,'S1','s1@x.edu','x','Stu One','student','Computer Science & Engineering',5,'ACTIVE'),"
            "(4,'S2','s2@x.edu','x','Stu Two','student','Computer Science & Engineering',5,'ACTIVE'),"
            "(5,'S3','s3@x.edu','x','Stu Three','student','Applied Physics',3,'ACTIVE')"))
        conn.execute(text(
            "INSERT INTO courses (id, code, name, department, semester, credits, faculty_id, section) VALUES "
            "(1,'C1','Algo','Computer Science & Engineering',5,4,2,'Sec-A'),"
            "(2,'C2','DB','Computer Science & Engineering',5,3,2,'Sec-B'),"
            "(3,'P1','Optics','Applied Physics',3,3,2,'Sec-A')"))
    return engine


def test_legacy_database_is_migrated(tmp_path) -> None:
    engine = _make_legacy_engine(tmp_path)
    with engine.begin() as conn:
        migrate_connection(conn)

    with engine.connect() as conn:
        depts: Dict[str, str] = {r.name: r.code for r in conn.execute(text("select name, code from departments"))}
        assert depts == {
            "Computer Science & Engineering": "CSE",
            "Applied Physics": "AP",
        }  # admin's "Dean Office" is not a department
        assert conn.execute(text("select count(*) from sections")).scalar() == 3  # CSE-5 A, CSE-5 B, AP-3 A
        assert conn.execute(text("select count(*) from course_offerings")).scalar() == 3
        assert conn.execute(text("select count(*) from courses where section_id is null")).scalar() == 0
        # Two CSE sem-5 sections -> students are ambiguous, so they must NOT be guessed
        assert conn.execute(text("select section_id from users where identifier='S1'")).scalar() is None
        # Single AP sem-3 section -> unambiguous
        assert conn.execute(text("select section_id from users where identifier='S3'")).scalar() is not None
        assert conn.execute(text("select department_id from users where identifier='ADM'")).scalar() is None
        # Legacy columns untouched
        assert conn.execute(text("select department from users where identifier='S1'")).scalar() \
            == "Computer Science & Engineering"
        assert not conn.execute(text("select is_demo from departments")).scalars().first()


def test_backfill_is_idempotent(tmp_path) -> None:
    engine = _make_legacy_engine(tmp_path)
    with engine.begin() as conn:
        migrate_connection(conn)
    with engine.begin() as conn:
        again = backfill_academic_structure(conn)
    assert again == {"departments": 0, "programs": 0, "sections": 0, "offerings": 0}


def test_migration_can_be_downgraded(tmp_path) -> None:
    engine = _make_legacy_engine(tmp_path)
    with engine.begin() as conn:
        migrate_connection(conn)
    with engine.begin() as conn:
        command.downgrade(_alembic_config(conn), "0001_baseline")
    insp = inspect(engine)
    assert not set(NEW_TABLES) & set(insp.get_table_names())
    assert "section_id" not in {c["name"] for c in insp.get_columns("users")}
