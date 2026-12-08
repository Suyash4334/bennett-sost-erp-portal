"""Test setup: every test session runs against a temporary SQLite database.

Environment variables must be set BEFORE `app` is imported, because the engine
and the seed run at import time.
"""
import os
import sys
import tempfile
from typing import Callable, Dict, Iterator

import pytest

_tmp_dir = tempfile.mkdtemp(prefix="erp_tests_")
os.environ["ERP_DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp_dir, 'test.db')}"
os.environ["ERP_UPLOAD_DIR"] = os.path.join(_tmp_dir, "uploads")
os.environ["ERP_SECRET_KEY"] = "test-secret-key-0123456789-abcdefghijklmnop"
# Pin flags explicitly so a developer's local backend/.env cannot leak into tests.
os.environ["ERP_DEMO_MODE"] = "false"
os.environ["ERP_ENV"] = "development"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Appointment, Course, User  # noqa: E402

PASSWORD = "password123"  # shared seed password


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db() -> Iterator:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="session")
def login(client: TestClient) -> Callable[[str], Dict[str, str]]:
    """Returns auth headers for a user identifier (cached per session)."""
    cache: Dict[str, Dict[str, str]] = {}

    def _login(identifier: str) -> Dict[str, str]:
        if identifier not in cache:
            res = client.post("/api/auth/login", json={"identifier": identifier, "password": PASSWORD})
            assert res.status_code == 200, res.text
            cache[identifier] = {"Authorization": f"Bearer {res.json()['access_token']}"}
        return cache[identifier]

    return _login


@pytest.fixture()
def admin_h(login: Callable[[str], Dict[str, str]]) -> Dict[str, str]:
    return login("ADMIN-01")


@pytest.fixture()
def course(db) -> Course:
    """A course that has a teacher; pick the first one."""
    c = db.query(Course).order_by(Course.id).first()
    assert c is not None
    return c


@pytest.fixture()
def teacher_h(login: Callable[[str], Dict[str, str]], db, course: Course) -> Dict[str, str]:
    teacher = db.query(User).filter(User.id == course.faculty_id).one()
    return login(teacher.identifier)


@pytest.fixture()
def other_faculty_h(login: Callable[[str], Dict[str, str]], db, course: Course) -> Dict[str, str]:
    other = db.query(User).filter(User.role == "faculty", User.id != course.faculty_id).first()
    assert other is not None, "seed needs at least two faculty"
    return login(other.identifier)


@pytest.fixture()
def student_h(login: Callable[[str], Dict[str, str]], db) -> Dict[str, str]:
    student = db.query(User).filter(User.role == "student").order_by(User.id).first()
    assert student is not None
    return login(student.identifier)


@pytest.fixture()
def pending_appointment(db) -> Appointment:
    """A fresh PENDING appointment between the first student and the first faculty."""
    student = db.query(User).filter(User.role == "student").order_by(User.id).first()
    faculty = db.query(User).filter(User.role == "faculty").order_by(User.id).first()
    appt = Appointment(
        appointment_code=f"APP-TEST-{os.urandom(3).hex()}",
        student_id=student.id,
        faculty_id=faculty.id,
        date="2030-01-01",
        time_slot="10:00 AM - 10:30 AM",
        purpose_category="Doubt Clarification",
        purpose_details="test",
        status="PENDING",
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)
    return appt
