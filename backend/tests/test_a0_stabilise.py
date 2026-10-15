"""Tests for Step A0 (stabilisation fixes)."""
import os
import subprocess
import sys
from typing import Callable, Dict

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.models import Appointment, Course, CourseEnrollment, User
from app.permissions import (
    assert_course_member,
    assert_faculty_teaches_course,
    assert_student_enrolled,
)

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Headers = Dict[str, str]


# ---------------------------------------------------------------- 1. requirements
def test_requirements_include_email_validator() -> None:
    with open(os.path.join(BACKEND_DIR, "requirements.txt")) as f:
        names = {line.split(">")[0].split("=")[0].split("[")[0].strip().lower() for line in f if line.strip()}
    assert "email-validator" in names
    assert "python-dotenv" in names


# ---------------------------------------------------------------- 2. attendance history 500
def test_attendance_history_returns_counts(client: TestClient, teacher_h: Headers, course: Course) -> None:
    roster = client.get(f"/api/attendance/course/{course.id}/roster", headers=teacher_h).json()
    assert roster, "seeded course should have students"
    records = [
        {"student_id": r["student_id"], "status": "ABSENT" if i == 0 else "PRESENT"}
        for i, r in enumerate(roster)
    ]
    take = client.post(
        "/api/attendance/take",
        headers=teacher_h,
        json={"course_id": course.id, "date": "2030-02-02", "session_title": "A0 test", "time_slot": "09:00-10:00", "records": records},
    )
    assert take.status_code == 200, take.text

    res = client.get(f"/api/attendance/course/{course.id}/history", headers=teacher_h)
    assert res.status_code == 200, res.text
    row = next(r for r in res.json() if r["session_title"] == "A0 test")
    assert row["absent_count"] == 1
    assert row["present_count"] == len(roster) - 1


# ---------------------------------------------------------------- 3. secrets / CORS
def test_secret_key_comes_from_environment() -> None:
    from app import auth

    assert auth.SECRET_KEY == os.environ["ERP_SECRET_KEY"]


def test_production_without_secret_fails_fast() -> None:
    env = {k: v for k, v in os.environ.items() if k != "ERP_SECRET_KEY"}
    env["ERP_ENV"] = "production"
    env["ERP_DATABASE_URL"] = "sqlite:///:memory:"
    proc = subprocess.run(
        [sys.executable, "-c", "import app.auth"], cwd=BACKEND_DIR, env=env, capture_output=True, text=True
    )
    assert proc.returncode != 0
    assert "ERP_SECRET_KEY" in proc.stderr


def test_cors_is_not_wildcard(client: TestClient) -> None:
    allowed = client.options(
        "/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    evil = client.options(
        "/api/health", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert evil.headers.get("access-control-allow-origin") not in ("*", "http://evil.example")


def test_env_example_documents_variables() -> None:
    with open(os.path.join(BACKEND_DIR, ".env.example")) as f:
        text = f.read()
    for var in ("ERP_SECRET_KEY", "ERP_ALLOWED_ORIGINS", "ERP_DEMO_MODE", "ERP_ENV"):
        assert var in text


# ---------------------------------------------------------------- 4a. directory / stats / slots
def test_students_directory_requires_staff(
    client: TestClient, student_h: Headers, teacher_h: Headers, admin_h: Headers
) -> None:
    assert client.get("/api/users/students").status_code == 401
    assert client.get("/api/users/students", headers=student_h).status_code == 403
    assert client.get("/api/users/students", headers=teacher_h).status_code == 200
    assert client.get("/api/users/students", headers=admin_h).status_code == 200


def test_stats_admin_only(client: TestClient, student_h: Headers, teacher_h: Headers, admin_h: Headers) -> None:
    assert client.get("/api/users/stats").status_code == 401
    assert client.get("/api/users/stats", headers=student_h).status_code == 403
    assert client.get("/api/users/stats", headers=teacher_h).status_code == 403
    assert client.get("/api/users/stats", headers=admin_h).status_code == 200


def test_faculty_slots_need_login(client: TestClient, student_h: Headers, teacher_h: Headers, course: Course) -> None:
    url = f"/api/slots/faculty/{course.faculty_id}"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=student_h).status_code == 200
    # an id that is not a faculty member
    assert client.get("/api/slots/faculty/999999", headers=student_h).status_code == 404


# ---------------------------------------------------------------- 4b. demo endpoints
def test_demo_endpoints_hidden_by_default(client: TestClient, admin_h: Headers) -> None:
    assert client.get("/api/auth/demo-users", headers=admin_h).status_code == 404
    res = client.post("/api/auth/quick-switch", headers=admin_h, json={"target_user_id": 1})
    assert res.status_code == 404


def test_demo_endpoints_when_enabled(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, student_h: Headers
) -> None:
    monkeypatch.setenv("ERP_DEMO_MODE", "true")
    assert client.get("/api/auth/demo-users").status_code == 401  # still needs a login
    res = client.get("/api/auth/demo-users", headers=student_h)
    assert res.status_code == 200
    assert "password" not in res.text.lower()


# ---------------------------------------------------------------- 4c. attendance roster
def test_roster_only_teacher_or_admin(
    client: TestClient, teacher_h: Headers, other_faculty_h: Headers, admin_h: Headers, student_h: Headers, course: Course
) -> None:
    url = f"/api/attendance/course/{course.id}/roster"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=student_h).status_code == 403
    assert client.get(url, headers=other_faculty_h).status_code == 403
    assert client.get(url, headers=teacher_h).status_code == 200
    assert client.get(url, headers=admin_h).status_code == 200
    assert client.get("/api/attendance/course/999999/roster", headers=admin_h).status_code == 404


def test_take_attendance_only_for_own_course(client: TestClient, other_faculty_h: Headers, course: Course) -> None:
    res = client.post(
        "/api/attendance/take",
        headers=other_faculty_h,
        json={"course_id": course.id, "date": "2030-03-03", "session_title": "x", "time_slot": "1", "records": []},
    )
    assert res.status_code == 403


def test_history_not_visible_to_outsiders(client: TestClient, other_faculty_h: Headers, course: Course) -> None:
    res = client.get(f"/api/attendance/course/{course.id}/history", headers=other_faculty_h)
    assert res.status_code == 403


# ---------------------------------------------------------------- 4d. gradebook
def test_gradebook_only_teacher_or_admin(
    client: TestClient, teacher_h: Headers, other_faculty_h: Headers, admin_h: Headers, student_h: Headers, course: Course
) -> None:
    url = f"/api/gradebook/course/{course.id}"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=student_h).status_code == 403
    assert client.get(url, headers=other_faculty_h).status_code == 403
    assert client.get(url, headers=teacher_h).status_code == 200
    assert client.get(url, headers=admin_h).status_code == 200


# ---------------------------------------------------------------- 4e. schedule
SCHEDULE_BODY = {
    "day_of_week": "Monday",
    "start_time": "09:00 AM",
    "end_time": "10:00 AM",
    "course_code": "TST101",
    "subject_name": "Test Subject",
    "venue": "LH-1",
}


def test_students_cannot_write_schedule(client: TestClient, student_h: Headers, teacher_h: Headers) -> None:
    assert client.post("/api/schedule/", headers=student_h, json=SCHEDULE_BODY).status_code == 403

    created = client.post("/api/schedule/", headers=teacher_h, json=SCHEDULE_BODY)
    assert created.status_code == 200, created.text
    item_id = created.json()["id"]
    assert client.delete(f"/api/schedule/{item_id}", headers=student_h).status_code == 403
    assert client.delete(f"/api/schedule/{item_id}", headers=teacher_h).status_code == 200


# ---------------------------------------------------------------- 4f. appointment transitions
def _faculty_headers(login: Callable[[str], Headers], db, appt: Appointment) -> Headers:
    faculty = db.query(User).filter(User.id == appt.faculty_id).one()
    return login(faculty.identifier)


def _student_headers(login: Callable[[str], Headers], db, appt: Appointment) -> Headers:
    student = db.query(User).filter(User.id == appt.student_id).one()
    return login(student.identifier)


def test_appointment_valid_flow(client: TestClient, login, db, pending_appointment: Appointment) -> None:
    fac = _faculty_headers(login, db, pending_appointment)
    url = f"/api/appointments/{pending_appointment.id}/status"
    assert client.patch(url, headers=fac, json={"status": "approved"}).status_code == 200
    assert client.patch(url, headers=fac, json={"status": "COMPLETED"}).status_code == 200


def test_appointment_invalid_transitions(client: TestClient, login, db, pending_appointment: Appointment) -> None:
    fac = _faculty_headers(login, db, pending_appointment)
    url = f"/api/appointments/{pending_appointment.id}/status"
    # PENDING cannot jump straight to COMPLETED
    assert client.patch(url, headers=fac, json={"status": "COMPLETED"}).status_code == 409
    # unknown status
    assert client.patch(url, headers=fac, json={"status": "BANANA"}).status_code == 400
    # rejected is final
    assert client.patch(url, headers=fac, json={"status": "REJECTED"}).status_code == 200
    assert client.patch(url, headers=fac, json={"status": "APPROVED"}).status_code == 409
    assert client.delete(f"/api/appointments/{pending_appointment.id}/cancel", headers=fac).status_code == 409


def test_appointment_cancel_twice_and_student_limits(
    client: TestClient, login, db, pending_appointment: Appointment
) -> None:
    stu = _student_headers(login, db, pending_appointment)
    url = f"/api/appointments/{pending_appointment.id}/status"
    # students cannot approve their own booking
    assert client.patch(url, headers=stu, json={"status": "APPROVED"}).status_code == 403
    assert client.delete(f"/api/appointments/{pending_appointment.id}/cancel", headers=stu).status_code == 200
    assert client.delete(f"/api/appointments/{pending_appointment.id}/cancel", headers=stu).status_code == 409
    assert client.patch(url, headers=stu, json={"status": "CANCELLED"}).status_code == 409


# ---------------------------------------------------------------- 5. permission helpers
def test_permission_helpers(db, course: Course) -> None:
    teacher = db.query(User).filter(User.id == course.faculty_id).one()
    other = db.query(User).filter(User.role == "faculty", User.id != teacher.id).first()
    admin = db.query(User).filter(User.role == "admin").first()
    enrolled = (
        db.query(User)
        .join(CourseEnrollment, CourseEnrollment.student_id == User.id)
        .filter(CourseEnrollment.course_id == course.id)
        .first()
    )
    outsider = (
        db.query(User)
        .filter(User.role == "student", ~User.id.in_(
            db.query(CourseEnrollment.student_id).filter(CourseEnrollment.course_id == course.id)
        ))
        .first()
    )

    assert_faculty_teaches_course(teacher, course)
    assert_faculty_teaches_course(admin, course)
    with pytest.raises(HTTPException) as exc:
        assert_faculty_teaches_course(other, course)
    assert exc.value.status_code == 403

    assert enrolled is not None
    assert_student_enrolled(db, enrolled, course)
    assert_course_member(db, enrolled, course)
    if outsider is not None:
        with pytest.raises(HTTPException):
            assert_student_enrolled(db, outsider, course)
    with pytest.raises(HTTPException):
        assert_student_enrolled(db, teacher, course)
