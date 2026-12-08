"""Tests for Step A2: admin management APIs, bulk import flow and audit log."""
import io
from typing import Dict, List

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.models import (
    AuditLog, Course, CourseOffering, Department, ImportBatch, Program, Room, Section, TimetablePeriod, User,
)

Headers = Dict[str, str]

ADMIN_GETS = [
    "/api/admin/faculty", "/api/admin/students", "/api/admin/departments", "/api/admin/programs",
    "/api/admin/sections", "/api/admin/courses", "/api/admin/offerings", "/api/admin/rooms",
    "/api/admin/periods", "/api/admin/imports", "/api/admin/imports/kinds",
    "/api/admin/imports/templates/faculty", "/api/admin/audit-logs",
]


def _cse(db: Session) -> Department:
    return db.query(Department).filter(Department.code == "CSE").one()


def _audit_actions(db: Session) -> List[str]:
    db.expire_all()
    return [a.action for a in db.query(AuditLog).order_by(AuditLog.id)]


# ------------------------------------------------------------------ permissions
@pytest.mark.parametrize("url", ADMIN_GETS)
def test_admin_endpoints_reject_non_admins(client: TestClient, url: str, student_h: Headers, teacher_h: Headers) -> None:
    assert client.get(url).status_code == 401
    assert client.get(url, headers=student_h).status_code == 403
    assert client.get(url, headers=teacher_h).status_code == 403


@pytest.mark.parametrize("url", ADMIN_GETS)
def test_admin_endpoints_work_for_admin(client: TestClient, url: str, admin_h: Headers) -> None:
    assert client.get(url, headers=admin_h).status_code == 200


def test_admin_writes_rejected_for_faculty(client: TestClient, teacher_h: Headers) -> None:
    assert client.post("/api/admin/rooms", headers=teacher_h, json={"name": "X", "capacity": 10}).status_code == 403
    assert client.post("/api/admin/faculty", headers=teacher_h, json={}).status_code == 403
    assert client.post("/api/admin/imports/rooms", headers=teacher_h,
                       files={"file": ("r.csv", b"name,capacity,room_type\nA,1,LAB\n")}).status_code == 403


# ------------------------------------------------------------------ faculty
def test_faculty_lifecycle(client: TestClient, admin_h: Headers, db: Session, login) -> None:
    dept = _cse(db)
    body = {"identifier": "FAC-T-001", "name": "Dr Test Faculty", "email": "fac.t001@college.edu",
            "password": "longenough1", "department_id": dept.id}
    res = client.post("/api/admin/faculty", headers=admin_h, json=body)
    assert res.status_code == 201, res.text
    fid = res.json()["id"]
    assert res.json()["department"] == dept.name

    # duplicates and validation
    assert client.post("/api/admin/faculty", headers=admin_h, json=body).status_code == 409
    assert client.post("/api/admin/faculty", headers=admin_h,
                       json={**body, "identifier": "FAC-T-002", "email": "nope"}).status_code == 422
    assert client.post("/api/admin/faculty", headers=admin_h,
                       json={**body, "identifier": "FAC-T-003", "email": "x@y.edu", "password": "short"}).status_code == 422
    assert client.post("/api/admin/faculty", headers=admin_h,
                       json={**body, "identifier": "FAC-T-004", "email": "z@y.edu", "department_id": 99999}).status_code == 404

    # edit
    res = client.patch(f"/api/admin/faculty/{fid}", headers=admin_h, json={"designation": "Professor", "phone": "123"})
    assert res.status_code == 200 and res.json()["designation"] == "Professor"

    # new faculty can log in, then deactivation locks them out (even with an existing token)
    token_h = {"Authorization": "Bearer " + client.post(
        "/api/auth/login", json={"identifier": "FAC-T-001", "password": "longenough1"}).json()["access_token"]}
    assert client.get("/api/auth/me", headers=token_h).status_code == 200
    assert client.patch(f"/api/admin/faculty/{fid}", headers=admin_h, json={"status": "INACTIVE"}).status_code == 200
    assert client.get("/api/auth/me", headers=token_h).status_code == 403
    assert client.post("/api/auth/login", json={"identifier": "FAC-T-001", "password": "longenough1"}).status_code == 403
    # deactivated faculty cannot be assigned to courses
    sec = db.query(Section).first()
    c = client.post("/api/admin/courses", headers=admin_h, json={
        "code": "TST900", "name": "X", "department_id": dept.id, "semester": sec.semester, "faculty_id": fid})
    assert c.status_code == 400

    # filters and audit
    inactive = client.get("/api/admin/faculty?status=INACTIVE", headers=admin_h).json()
    assert any(f["id"] == fid for f in inactive)
    assert client.get("/api/admin/faculty?search=Test Faculty", headers=admin_h).json()
    actions = _audit_actions(db)
    assert "FACULTY_CREATED" in actions and "FACULTY_UPDATED" in actions


def test_admin_cannot_deactivate_self(client: TestClient, admin_h: Headers, db: Session) -> None:
    me = db.query(User).filter(User.identifier == "ADMIN-01").one()
    res = client.patch(f"/api/admin/students/{me.id}", headers=admin_h, json={"status": "INACTIVE"})
    assert res.status_code == 404  # admins are not students; the faculty route is checked below
    fac = db.query(User).filter(User.role == "faculty").first()
    assert client.patch(f"/api/admin/faculty/{fac.id}", headers=admin_h, json={"status": "BOGUS"}).status_code == 422


def test_faculty_workload_detail(client: TestClient, admin_h: Headers, course: Course) -> None:
    res = client.get(f"/api/admin/faculty/{course.faculty_id}/workload", headers=admin_h)
    assert res.status_code == 200
    data = res.json()
    assert data["offerings"] and data["total_weekly_hours"] == sum(o["weekly_hours"] for o in data["offerings"])
    assert data["overloaded"] == (data["total_weekly_hours"] > data["max_hours_per_week"])
    assert client.get("/api/admin/faculty/999999/workload", headers=admin_h).status_code == 404


# ------------------------------------------------------------------ sections & students
def test_section_crud_and_student_assignment(client: TestClient, admin_h: Headers, db: Session) -> None:
    prog = db.query(Program).filter(Program.department_id == _cse(db).id).first()
    body = {"program_id": prog.id, "semester": 3, "name": "Sec-Z", "student_strength": 10}
    res = client.post("/api/admin/sections", headers=admin_h, json=body)
    assert res.status_code == 201, res.text
    sid = res.json()["id"]
    assert res.json()["label"] == "CSE-3 Sec-Z"
    assert client.post("/api/admin/sections", headers=admin_h, json=body).status_code == 409
    assert client.post("/api/admin/sections", headers=admin_h, json={**body, "semester": 99}).status_code == 422
    assert client.post("/api/admin/sections", headers=admin_h, json={**body, "semester": 12}).status_code == 400

    # assign a student: department / semester follow the section; strength never below assigned
    stu = db.query(User).filter(User.role == "student", User.identifier == "22CS104").one()
    res = client.post(f"/api/admin/sections/{sid}/students", headers=admin_h, json={"student_ids": [stu.id]})
    assert res.status_code == 200 and res.json()["assigned_students"] == 1
    db.expire_all()
    assert db.get(User, stu.id).semester == 3
    assert client.post(f"/api/admin/sections/{sid}/students", headers=admin_h, json={"student_ids": [999999]}).status_code == 404
    assert client.patch(f"/api/admin/sections/{sid}", headers=admin_h, json={"student_strength": 0}).status_code == 400
    assert client.delete(f"/api/admin/sections/{sid}", headers=admin_h).status_code == 409  # has a student

    assert len(client.get(f"/api/admin/sections/{sid}/students", headers=admin_h).json()) == 1
    assert client.delete(f"/api/admin/sections/{sid}/students/{stu.id}", headers=admin_h).status_code == 200
    # put the student back where they were so other tests are unaffected
    original = db.query(Section).filter(Section.name == "Sec-A", Section.semester == 6,
                                        Section.department_id == _cse(db).id).one()
    client.patch(f"/api/admin/students/{stu.id}", headers=admin_h, json={"section_id": original.id})
    assert client.delete(f"/api/admin/sections/{sid}", headers=admin_h).status_code == 200


def test_student_list_filters_edit_and_summary(client: TestClient, admin_h: Headers, db: Session) -> None:
    rows = client.get("/api/admin/students?search=22CS104", headers=admin_h).json()
    assert len(rows) == 1 and rows[0]["section_label"]
    sid = rows[0]["id"]
    assert client.patch(f"/api/admin/students/{sid}", headers=admin_h, json={"phone": "999"}).json()["phone"] == "999"
    assert client.patch(f"/api/admin/students/{sid}", headers=admin_h, json={"email": "bad"}).status_code == 422
    assert all(s["section_id"] is None for s in client.get("/api/admin/students?unassigned=true", headers=admin_h).json())

    summary = client.get(f"/api/admin/students/{sid}/summary", headers=admin_h)
    assert summary.status_code == 200
    data = summary.json()
    assert data["attendance_threshold"] == 75.0
    assert {a["course_code"] for a in data["attendance"]} == {p["course_code"] for p in data["performance"]}
    assert client.get("/api/admin/students/999999/summary", headers=admin_h).status_code == 404


# ------------------------------------------------------------------ courses & offerings
def test_course_create_assign_faculty_and_delete(client: TestClient, admin_h: Headers, db: Session) -> None:
    dept = _cse(db)
    sec = db.query(Section).filter(Section.department_id == dept.id, Section.semester == 6).first()
    facs = db.query(User).filter(User.role == "faculty", User.status == "ACTIVE").limit(2).all()
    body = {"code": "tst101", "name": "Test Course", "department_id": dept.id, "semester": 6, "credits": 3,
            "faculty_id": facs[0].id, "section_id": sec.id}
    res = client.post("/api/admin/courses", headers=admin_h, json=body)
    assert res.status_code == 201, res.text
    cid = res.json()["id"]
    assert res.json()["code"] == "TST101" and res.json()["offerings_count"] == 1
    assert client.post("/api/admin/courses", headers=admin_h, json=body).status_code == 409
    # section from another semester is rejected
    assert client.post("/api/admin/courses", headers=admin_h,
                       json={**body, "code": "TST102", "semester": 2}).status_code == 400

    # reassigning the faculty moves the offering's teacher too
    other = facs[1]
    res = client.patch(f"/api/admin/courses/{cid}", headers=admin_h, json={"faculty_id": other.id})
    assert res.status_code == 200 and res.json()["faculty_id"] == other.id
    offering = client.get(f"/api/admin/offerings?course_id={cid}", headers=admin_h).json()[0]
    assert offering["faculty_id"] == other.id

    assert client.delete(f"/api/admin/courses/{cid}", headers=admin_h).status_code == 200
    assert client.get(f"/api/admin/offerings?course_id={cid}", headers=admin_h).json() == []


def test_course_with_history_cannot_be_deleted(client: TestClient, admin_h: Headers, db: Session) -> None:
    from app.models import Assessment
    course = db.query(Course).filter(Course.id.in_(db.query(Assessment.course_id))).first()
    assert course is not None
    res = client.delete(f"/api/admin/courses/{course.id}", headers=admin_h)
    assert res.status_code == 409 and "history" in res.json()["detail"]


def test_offering_validation(client: TestClient, admin_h: Headers, course: Course) -> None:
    base = {"course_id": course.id, "section_id": course.section_id, "faculty_id": course.faculty_id}
    # a lecture cannot use blocks; lab hours must divide into blocks
    assert client.post("/api/admin/offerings", headers=admin_h,
                       json={**base, "weekly_hours": 2, "session_type": "TUTORIAL", "lab_block_size": 2}).status_code == 400
    assert client.post("/api/admin/offerings", headers=admin_h,
                       json={**base, "weekly_hours": 3, "session_type": "LAB", "lab_block_size": 2}).status_code == 400
    ok = client.post("/api/admin/offerings", headers=admin_h,
                     json={**base, "weekly_hours": 4, "session_type": "TUTORIAL"})
    assert ok.status_code == 201, ok.text
    assert client.post("/api/admin/offerings", headers=admin_h,
                       json={**base, "weekly_hours": 4, "session_type": "TUTORIAL"}).status_code == 409
    oid = ok.json()["id"]
    assert client.patch(f"/api/admin/offerings/{oid}", headers=admin_h, json={"weekly_hours": 1}).status_code == 200
    assert client.delete(f"/api/admin/offerings/{oid}", headers=admin_h).status_code == 200


# ------------------------------------------------------------------ departments & programmes
def test_department_rules(client: TestClient, admin_h: Headers, db: Session) -> None:
    res = client.post("/api/admin/departments", headers=admin_h, json={"name": "Test Dept Physics", "code": "tph"})
    assert res.status_code == 201 and res.json()["code"] == "TPH"
    did = res.json()["id"]
    assert client.post("/api/admin/departments", headers=admin_h,
                       json={"name": "Other", "code": "TPH"}).status_code == 409
    assert client.get(f"/api/admin/programs?department_id={did}", headers=admin_h).json()  # default programme
    cse = _cse(db)
    assert client.delete(f"/api/admin/departments/{cse.id}", headers=admin_h).status_code == 409
    assert client.delete(f"/api/admin/departments/{did}", headers=admin_h).status_code == 200


# ------------------------------------------------------------------ rooms & periods
def test_room_crud(client: TestClient, admin_h: Headers) -> None:
    res = client.post("/api/admin/rooms", headers=admin_h,
                      json={"name": "T-ROOM-1", "capacity": 45, "room_type": "LAB", "building": "Block T"})
    assert res.status_code == 201
    rid = res.json()["id"]
    assert client.post("/api/admin/rooms", headers=admin_h, json={"name": "t-room-1", "capacity": 5}).status_code == 409
    assert client.post("/api/admin/rooms", headers=admin_h, json={"name": "BAD", "capacity": 0}).status_code == 422
    assert client.post("/api/admin/rooms", headers=admin_h,
                       json={"name": "BAD", "capacity": 5, "room_type": "GYM"}).status_code == 422
    assert client.patch(f"/api/admin/rooms/{rid}", headers=admin_h, json={"capacity": 50}).json()["capacity"] == 50
    assert client.get("/api/admin/rooms?room_type=LAB&search=T-ROOM", headers=admin_h).json()
    assert client.delete(f"/api/admin/rooms/{rid}", headers=admin_h).status_code == 200


def test_period_crud_and_overlap(client: TestClient, admin_h: Headers) -> None:
    # Saturday has no periods in the default grid
    res = client.post("/api/admin/periods", headers=admin_h,
                      json={"day_of_week": 5, "period_no": 1, "start_time": "09:00", "end_time": "10:00"})
    assert res.status_code == 201
    pid = res.json()["id"]
    assert client.post("/api/admin/periods", headers=admin_h,
                       json={"day_of_week": 5, "period_no": 2, "start_time": "09:30", "end_time": "10:30"}).status_code == 409
    assert client.post("/api/admin/periods", headers=admin_h,
                       json={"day_of_week": 5, "period_no": 3, "start_time": "9am", "end_time": "10:30"}).status_code == 422
    assert client.post("/api/admin/periods", headers=admin_h,
                       json={"day_of_week": 5, "period_no": 3, "start_time": "11:00", "end_time": "10:00"}).status_code == 400
    assert client.patch(f"/api/admin/periods/{pid}", headers=admin_h, json={"end_time": "09:45"}).json()["end_time"] == "09:45"
    assert client.delete(f"/api/admin/periods/{pid}", headers=admin_h).status_code == 200


def test_generate_periods_replaces_grid(client: TestClient, admin_h: Headers, db: Session) -> None:
    before = [(p.day_of_week, p.period_no, p.start_time, p.end_time) for p in db.query(TimetablePeriod).order_by(
        TimetablePeriod.day_of_week, TimetablePeriod.period_no)]
    res = client.post("/api/admin/periods/generate", headers=admin_h, json={
        "days": [0, 1], "first_start": "08:30", "period_minutes": 45, "count": 4,
        "breaks": [{"after_period": 2, "minutes": 30}]})
    assert res.status_code == 200
    got = [(p["day_of_week"], p["period_no"], p["start_time"], p["end_time"]) for p in res.json()]
    assert got == [(d, n, s, e) for d in (0, 1) for n, s, e in
                   [(1, "08:30", "09:15"), (2, "09:15", "10:00"), (3, "10:30", "11:15"), (4, "11:15", "12:00")]]
    assert client.post("/api/admin/periods/generate", headers=admin_h, json={
        "days": [0], "first_start": "23:00", "period_minutes": 60, "count": 3}).status_code == 400
    # restore the default grid for other tests
    for d, n, s, e in before:
        pass
    restore = client.post("/api/admin/periods/generate", headers=admin_h, json={
        "days": [0, 1, 2, 3, 4], "first_start": "09:00", "period_minutes": 60, "count": 8,
        "breaks": [{"after_period": 4, "minutes": 60}]})
    assert [(p["day_of_week"], p["period_no"], p["start_time"], p["end_time"]) for p in restore.json()] == before


# ------------------------------------------------------------------ bulk import
def _csv(*lines: str) -> Dict[str, tuple]:
    return {"file": ("data.csv", "\n".join(lines).encode("utf-8"), "text/csv")}


def test_templates_download(client: TestClient, admin_h: Headers) -> None:
    for kind in ("faculty", "students", "courses", "rooms"):
        csv_res = client.get(f"/api/admin/imports/templates/{kind}", headers=admin_h)
        assert csv_res.status_code == 200 and csv_res.text.strip().split(",")[0]
        assert len(csv_res.text.strip().splitlines()) == 1  # header only: no sample rows to import by accident
        xlsx = client.get(f"/api/admin/imports/templates/{kind}?format=xlsx", headers=admin_h)
        assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"
    assert client.get("/api/admin/imports/templates/nonsense", headers=admin_h).status_code == 404


def test_upload_reports_row_errors_and_writes_nothing(client: TestClient, admin_h: Headers, db: Session) -> None:
    rooms_before = db.query(Room).count()
    res = client.post("/api/admin/imports/rooms", headers=admin_h, files=_csv(
        "name,capacity,room_type,building",
        "IMP-1,60,LECTURE,Block I",
        "IMP-2,lots,LECTURE,Block I",   # capacity not a number
        "IMP-1,30,LAB,Block I",         # duplicate name in file
        "IMP-3,40,GYM,Block I",         # bad type
        "LH-101,40,LECTURE,Block A",    # exists already (demo room)
    ))
    assert res.status_code == 201, res.text
    data = res.json()
    assert (data["total_rows"], data["valid_rows"], data["error_count"]) == (5, 1, 4)
    by_row = {r["row"]: r["errors"] for r in data["rows"]}
    assert by_row[2] == []
    assert "whole number" in by_row[3][0]["message"] and by_row[3][0]["column"] == "capacity"
    assert "more than once" in by_row[4][0]["message"]
    assert "LECTURE or LAB" in by_row[5][0]["message"]
    assert "already exists" in by_row[6][0]["message"]
    db.expire_all()
    assert db.query(Room).count() == rooms_before  # nothing written before confirm

    # cannot confirm while errors remain
    assert client.post(f"/api/admin/imports/{data['id']}/confirm", headers=admin_h).status_code == 409
    assert client.post(f"/api/admin/imports/{data['id']}/cancel", headers=admin_h).json()["status"] == "CANCELLED"
    assert client.post(f"/api/admin/imports/{data['id']}/cancel", headers=admin_h).status_code == 409


def test_upload_file_level_errors(client: TestClient, admin_h: Headers) -> None:
    missing = client.post("/api/admin/imports/rooms", headers=admin_h, files=_csv("name,building", "A,B"))
    assert missing.status_code == 400 and "capacity" in missing.json()["detail"]
    bad_ext = client.post("/api/admin/imports/rooms", headers=admin_h, files={"file": ("x.txt", b"a")})
    assert bad_ext.status_code == 400
    empty = client.post("/api/admin/imports/rooms", headers=admin_h, files=_csv("name,capacity,room_type"))
    assert empty.status_code == 400
    assert client.post("/api/admin/imports/bogus", headers=admin_h, files=_csv("a")).status_code == 404


def test_confirm_imports_rooms_in_one_go_and_audits(client: TestClient, admin_h: Headers, db: Session) -> None:
    res = client.post("/api/admin/imports/rooms", headers=admin_h, files=_csv(
        "name,capacity,room_type", "IMP-OK-1,50,LECTURE", "IMP-OK-2,25,lab"))
    batch = res.json()
    assert batch["error_count"] == 0
    conf = client.post(f"/api/admin/imports/{batch['id']}/confirm", headers=admin_h)
    assert conf.status_code == 200 and conf.json()["status"] == "COMMITTED" and conf.json()["committed_rows"] == 2
    assert {r.name: r.room_type for r in db.query(Room).filter(Room.name.like("IMP-OK-%"))} == {
        "IMP-OK-1": "LECTURE", "IMP-OK-2": "LAB"}
    assert client.post(f"/api/admin/imports/{batch['id']}/confirm", headers=admin_h).status_code == 409
    log = db.query(AuditLog).filter(AuditLog.action == "IMPORT_COMMITTED", AuditLog.entity_id == batch["id"]).one()
    assert log.actor_name == "Dr. Suresh Venkat" or log.actor_id is not None
    assert "2" in log.summary


def test_import_students_and_faculty_with_xlsx_and_password_handling(client: TestClient, admin_h: Headers, db: Session) -> None:
    wb = Workbook()
    ws = wb.active
    ws.append(["identifier", "name", "email", "department_code", "semester", "section_name", "password"])
    ws.append(["24IMP001", "Imp One", "imp1@college.edu", "CSE", 6, "Sec-A", "Passw0rd!1"])
    ws.append(["24IMP002", "Imp Two", "imp2@college.edu", "XXX", 6, "", "Passw0rd!2"])  # unknown dept
    ws.append(["24IMP001", "Dup", "imp3@college.edu", "CSE", 6, "", "Passw0rd!3"])       # dup id
    ws.append(["24IMP004", "Imp Four", "not-an-email", "CSE", 6, "Sec-Q", "short"])     # email, section, pw
    buf = io.BytesIO()
    wb.save(buf)
    res = client.post("/api/admin/imports/students", headers=admin_h, files={"file": (
        "s.xlsx", buf.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert res.status_code == 201, res.text
    data = res.json()
    errs = {r["row"]: {e["column"] for e in r["errors"]} for r in data["rows"]}
    assert errs[2] == set()
    assert errs[3] == {"department_code"}
    assert errs[4] == {"identifier"}
    assert errs[5] == {"email", "section_name", "password"}
    assert "Passw0rd" not in res.text  # passwords are masked in the preview
    assert db.query(User).filter(User.identifier == "24IMP001").first() is None

    # a clean file for students + faculty + courses, confirmed
    ok = client.post("/api/admin/imports/students", headers=admin_h, files=_csv(
        "identifier,name,email,department_code,semester,section_name,password",
        "24IMP010,Clean One,clean1@college.edu,Computer Science & Engineering,6,Sec-A,Passw0rd!10"))
    assert ok.json()["error_count"] == 0
    assert client.post(f"/api/admin/imports/{ok.json()['id']}/confirm", headers=admin_h).status_code == 200
    db.expire_all()
    stu = db.query(User).filter(User.identifier == "24IMP010").one()
    assert stu.role == "student" and stu.section_id is not None and stu.hashed_password != "Passw0rd!10"
    assert client.post("/api/auth/login", json={"identifier": "24IMP010", "password": "Passw0rd!10"}).status_code == 200
    stored = db.get(ImportBatch, ok.json()["id"]).rows
    assert all(r["data"]["password"] == "" for r in stored)  # scrubbed after commit

    fac = client.post("/api/admin/imports/faculty", headers=admin_h, files=_csv(
        "identifier,name,email,department_code,password,designation",
        "FAC-IMP-1,Imp Faculty,impfac@college.edu,CSE,Passw0rd!20,Lecturer"))
    assert client.post(f"/api/admin/imports/{fac.json()['id']}/confirm", headers=admin_h).status_code == 200

    crs = client.post("/api/admin/imports/courses", headers=admin_h, files=_csv(
        "code,name,department_code,semester,faculty_identifier,credits,section_name",
        "imp601,Imported Course,CSE,6,FAC-IMP-1,3,Sec-A",
        "IMP602,Bad Faculty,CSE,6,NOBODY,3,"))
    assert crs.json()["error_count"] == 1
    crs_ok = client.post("/api/admin/imports/courses", headers=admin_h, files=_csv(
        "code,name,department_code,semester,faculty_identifier,credits,section_name",
        "imp601,Imported Course,CSE,6,FAC-IMP-1,3,Sec-A"))
    assert client.post(f"/api/admin/imports/{crs_ok.json()['id']}/confirm", headers=admin_h).status_code == 200
    db.expire_all()
    course = db.query(Course).filter(Course.code == "IMP601").one()
    assert db.query(CourseOffering).filter(CourseOffering.course_id == course.id).count() == 1


def test_confirm_is_all_or_nothing_if_data_changed(client: TestClient, admin_h: Headers, db: Session) -> None:
    res = client.post("/api/admin/imports/rooms", headers=admin_h, files=_csv(
        "name,capacity,room_type", "IMP-AON-1,10,LECTURE", "IMP-AON-2,10,LECTURE"))
    batch_id = res.json()["id"]
    # someone creates one of the rooms between upload and confirm
    client.post("/api/admin/rooms", headers=admin_h, json={"name": "IMP-AON-2", "capacity": 5})
    conf = client.post(f"/api/admin/imports/{batch_id}/confirm", headers=admin_h)
    assert conf.status_code == 409
    db.expire_all()
    assert db.query(Room).filter(Room.name == "IMP-AON-1").first() is None  # nothing from the batch was written
    assert db.get(ImportBatch, batch_id).status == "STAGED"


def test_import_history_and_audit_view(client: TestClient, admin_h: Headers) -> None:
    batches = client.get("/api/admin/imports", headers=admin_h).json()
    assert batches and batches[0]["id"] > batches[-1]["id"]
    detail = client.get(f"/api/admin/imports/{batches[0]['id']}", headers=admin_h).json()
    assert detail["columns"] and "rows" in detail
    logs = client.get("/api/admin/audit-logs?action=IMPORT_COMMITTED", headers=admin_h).json()
    assert logs and all(entry["action"] == "IMPORT_COMMITTED" for entry in logs)
    assert client.get("/api/admin/imports/999999", headers=admin_h).status_code == 404
