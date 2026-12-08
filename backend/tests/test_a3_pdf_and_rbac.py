"""Tests for Step A3: PDF assignment upload & submission system and strict RBAC hierarchy."""
import os
from typing import Callable, Dict

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Assignment, AuditLog, CommunicationMessage, Course, CourseEnrollment, Submission, User
from app.storage import build_valid_pdf_bytes, resolve_storage_path

Headers = Dict[str, str]


def _make_pdf(title: str = "Test Submission", body: str = "Algorithm & Proof") -> bytes:
    return build_valid_pdf_bytes(title, [body, "Roll No: 22CS104", "Verified Output"])


# ============================================================ 1. ROLE & HIERARCHY TESTS

def test_rbac_hierarchy_admin_faculty_student(
    client: TestClient,
    admin_h: Headers,
    teacher_h: Headers,
    other_faculty_h: Headers,
    student_h: Headers,
) -> None:
    # 1. Admin can access Admin analytics & audit logs
    assert client.get("/api/admin-management/institutional-analytics", headers=admin_h).status_code == 200
    assert client.get("/api/admin/audit-logs", headers=admin_h).status_code == 200

    # 2. Students and Faculty cannot access Admin endpoints
    assert client.get("/api/admin-management/institutional-analytics", headers=student_h).status_code == 403
    assert client.get("/api/admin-management/institutional-analytics", headers=teacher_h).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=student_h).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=teacher_h).status_code == 403

    # 3. Students cannot access Faculty Action Center or Faculty HR endpoints
    assert client.get("/api/insights/faculty-action-center", headers=student_h).status_code == 403
    assert client.get("/api/faculty-hr/my-summary", headers=student_h).status_code == 403

    # 4. Faculty can access Faculty Action Center & HR
    assert client.get("/api/insights/faculty-action-center", headers=teacher_h).status_code == 200
    assert client.get("/api/faculty-hr/my-summary", headers=teacher_h).status_code == 200


def test_faculty_can_only_create_assignment_for_own_course(
    client: TestClient,
    teacher_h: Headers,
    other_faculty_h: Headers,
    student_h: Headers,
    course: Course,
) -> None:
    payload = {
        "course_id": course.id,
        "title": "RBAC Test Assignment",
        "description": "Solve distributed consensus.",
        "instructions": "Upload a single PDF report.",
        "due_date": "2030-12-31 23:59",
        "total_marks": 50,
    }
    # Student cannot create assignment
    assert client.post("/api/submissions/assignments", headers=student_h, json=payload).status_code == 403

    # Another faculty member who does NOT teach this course cannot create assignment
    assert client.post("/api/submissions/assignments", headers=other_faculty_h, json=payload).status_code == 403

    # Assigned teacher CAN create assignment
    res = client.post("/api/submissions/assignments", headers=teacher_h, json=payload)
    assert res.status_code == 201, res.text
    assign_id = res.json()["id"]

    # Another faculty cannot update or delete this assignment
    assert client.put(
        f"/api/submissions/assignments/{assign_id}",
        headers=other_faculty_h,
        json={"title": "Hijacked"},
    ).status_code == 403
    assert client.delete(
        f"/api/submissions/assignments/{assign_id}",
        headers=other_faculty_h,
    ).status_code == 403

    # Owner faculty can update and delete
    upd = client.put(
        f"/api/submissions/assignments/{assign_id}",
        headers=teacher_h,
        json={"title": "Updated RBAC Assignment", "total_marks": 60},
    )
    assert upd.status_code == 200 and upd.json()["total_marks"] == 60
    assert client.delete(f"/api/submissions/assignments/{assign_id}", headers=teacher_h).status_code == 200


# ============================================================ 2. PDF UPLOAD & VALIDATION TESTS

def test_pdf_upload_validation_rejects_invalid_files(
    client: TestClient,
    teacher_h: Headers,
    student_h: Headers,
    course: Course,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Create an active assignment for the course
    assign_res = client.post(
        "/api/assignments",
        headers=teacher_h,
        json={
            "course_id": course.id,
            "title": "PDF Validation Assignment",
            "description": "Upload valid PDF only.",
            "due_date": "2030-12-31 23:59",
            "total_marks": 40,
            "max_file_size_mb": 1,
        },
    )
    assert assign_res.status_code == 201
    aid = assign_res.json()["id"]
    url = f"/api/submissions/assignments/{aid}/upload"

    # 1. Reject executable file (.exe)
    res_exe = client.post(
        url,
        headers=student_h,
        files={"file": ("malware.exe", b"MZ\x90\x00\x03\x00\x00\x00", "application/octet-stream")},
    )
    assert res_exe.status_code == 400
    assert "PDF" in res_exe.json()["detail"]

    # 2. Reject double extension (.exe.pdf or .sh.pdf)
    res_double = client.post(
        url,
        headers=student_h,
        files={"file": ("exploit.exe.pdf", _make_pdf(), "application/pdf")},
    )
    assert res_double.status_code == 400
    assert "unsafe filename" in res_double.json()["detail"].lower()

    # 3. Reject renamed non-PDF file (e.g. text/executable renamed to .pdf)
    res_renamed = client.post(
        url,
        headers=student_h,
        files={"file": ("renamed.pdf", b"MZ-this-is-actually-an-exe-or-text-file", "application/pdf")},
    )
    assert res_renamed.status_code == 400
    assert "signature" in res_renamed.json()["detail"].lower()

    # 4. Reject empty file (0 bytes)
    res_empty = client.post(
        url,
        headers=student_h,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert res_empty.status_code == 400
    assert "empty" in res_empty.json()["detail"].lower()

    # 5. Reject corrupt/truncated PDF (starts with %PDF-1.4 but missing %%EOF)
    res_corrupt = client.post(
        url,
        headers=student_h,
        files={"file": ("corrupt.pdf", b"%PDF-1.4\n1 0 obj\n<< >>\nendobj\ntruncated...", "application/pdf")},
    )
    assert res_corrupt.status_code == 400
    assert "eof" in res_corrupt.json()["detail"].lower()

    # 6. Reject file exceeding max upload size (1 MB configured on assignment)
    oversized = _make_pdf() + (b"%" * (1024 * 1024 + 500)) + b"\n%%EOF\n"
    res_large = client.post(
        url,
        headers=student_h,
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert res_large.status_code == 413


def test_end_to_end_pdf_submission_storage_review_and_isolation(
    client: TestClient,
    db: Session,
    login: Callable[[str], Headers],
    teacher_h: Headers,
    other_faculty_h: Headers,
    admin_h: Headers,
    student_h: Headers,
    course: Course,
) -> None:
    # 1. Faculty creates assignment and attaches a reference PDF
    assign_res = client.post(
        "/api/submissions/assignments",
        headers=teacher_h,
        json={
            "course_id": course.id,
            "title": "Kernel Page Table Lab Report",
            "description": "Implement 4-level page table walk.",
            "instructions": "Include benchmark plots.",
            "due_date": "2030-11-30 23:59",
            "total_marks": 50,
            "allow_resubmission": True,
        },
    )
    assert assign_res.status_code == 201
    aid = assign_res.json()["id"]

    ref_pdf = _make_pdf("Reference Spec", "Page Table Walk Specification")
    ref_upload = client.post(
        f"/api/submissions/assignments/{aid}/reference",
        headers=teacher_h,
        files={"file": ("kernel_spec.pdf", ref_pdf, "application/pdf")},
    )
    assert ref_upload.status_code == 200
    assert ref_upload.json()["has_reference_pdf"] is True

    # Enrolled student can download reference PDF
    ref_dl = client.get(f"/api/submissions/assignments/{aid}/reference", headers=student_h)
    assert ref_dl.status_code == 200
    assert ref_dl.content.startswith(b"%PDF-1.4")

    # 2. Student uploads valid PDF submission
    pdf_v1 = _make_pdf("Student Solution v1", "Initial page table implementation")
    sub_res = client.post(
        f"/api/submissions/assignments/{aid}/upload",
        headers=student_h,
        data={"submission_text": "Initial version v1 uploaded."},
        files={"file": ("22CS104_Kernel_v1.pdf", pdf_v1, "application/pdf")},
    )
    assert sub_res.status_code == 201, sub_res.text
    sub_data = sub_res.json()
    sub_id = sub_data["id"]
    assert sub_data["status"] == "SUBMITTED"
    assert sub_data["is_late"] is False
    assert sub_data["version"] == 1
    assert sub_data["has_pdf"] is True
    assert sub_data["original_filename"] == "22CS104_Kernel_v1.pdf"
    assert sub_data["file_size"] == len(pdf_v1)

    # Verify persistent file on disk
    db.expire_all()
    sub_row = db.get(Submission, sub_id)
    assert sub_row is not None and sub_row.file_storage_key
    disk_path = resolve_storage_path(sub_row.file_storage_key)
    assert os.path.isfile(disk_path)

    # 3. Student resubmits v2 -> version increments and v1 is retained in submission_history
    pdf_v2 = _make_pdf("Student Solution v2", "Optimized TLB simulation")
    sub_v2 = client.post(
        f"/api/assignments/{aid}/submissions",
        headers=student_h,
        data={"submission_text": "Updated v2 with TLB plots."},
        files={"file": ("22CS104_Kernel_v2.pdf", pdf_v2, "application/pdf")},
    )
    assert sub_v2.status_code == 201, sub_v2.text
    v2_data = sub_v2.json()
    assert v2_data["id"] == sub_id
    assert v2_data["version"] == 2
    assert len(v2_data["submission_history"]) == 1
    assert v2_data["submission_history"][0]["original_filename"] == "22CS104_Kernel_v1.pdf"

    # 4. Authorized faculty can view submissions list, roster status, and download the PDF
    subs_list = client.get(f"/api/submissions/assignments/{aid}/submissions", headers=teacher_h)
    assert subs_list.status_code == 200
    assert len(subs_list.json()) == 1

    roster_status = client.get(f"/api/submissions/assignments/{aid}/roster-status", headers=teacher_h)
    assert roster_status.status_code == 200
    r_data = roster_status.json()
    assert r_data["submitted_count"] == 1
    assert r_data["total_enrolled"] >= 1

    fac_dl = client.get(f"/api/submissions/{sub_id}/file", headers=teacher_h)
    assert fac_dl.status_code == 200
    assert fac_dl.content == pdf_v2

    # 5. Unauthorized faculty (does not teach this course) CANNOT list submissions or download PDF
    assert client.get(f"/api/submissions/assignments/{aid}/submissions", headers=other_faculty_h).status_code == 403
    assert client.get(f"/api/submissions/{sub_id}/file", headers=other_faculty_h).status_code == 403
    assert client.post(
        f"/api/submissions/{sub_id}/grade",
        headers=other_faculty_h,
        json={"marks_awarded": 40, "faculty_feedback": "Unauthorized"},
    ).status_code == 403

    # 6. Another student CANNOT download this student's PDF
    other_student = db.query(User).filter(User.role == "student", User.identifier != "22CS104").first()
    assert other_student is not None
    other_student_h = login(other_student.identifier)
    assert client.get(f"/api/submissions/{sub_id}/file", headers=other_student_h).status_code == 403

    # Submitting student CAN download their own PDF
    own_dl = client.get(f"/api/submissions/{sub_id}/file", headers=student_h)
    assert own_dl.status_code == 200
    assert own_dl.content == pdf_v2

    # 7. Faculty evaluates submission -> student sees marks and feedback
    grade_res = client.post(
        f"/api/submissions/{sub_id}/evaluate",
        headers=teacher_h,
        json={
            "marks_awarded": 48,
            "faculty_feedback": "Outstanding TLB miss analysis and clean page walk.",
            "status": "EVALUATED",
        },
    )
    assert grade_res.status_code == 200
    assert grade_res.json()["status"] == "GRADED"
    assert grade_res.json()["marks_awarded"] == 48

    # Student views assignment and sees evaluated submission & feedback
    stu_assigns = client.get(f"/api/submissions/assignments/{aid}", headers=student_h)
    assert stu_assigns.status_code == 200
    my_sub = stu_assigns.json()["my_submission"]
    assert my_sub["marks_awarded"] == 48
    assert "Outstanding TLB" in my_sub["faculty_feedback"]

    # Once evaluated/graded, student cannot overwrite it unless faculty marks RESUBMISSION_REQUIRED
    locked_res = client.post(
        f"/api/submissions/assignments/{aid}/upload",
        headers=student_h,
        files={"file": ("22CS104_Kernel_v3.pdf", pdf_v2, "application/pdf")},
    )
    assert locked_res.status_code == 409


def test_late_submission_detection(
    client: TestClient,
    teacher_h: Headers,
    student_h: Headers,
    course: Course,
) -> None:
    # Create assignment with past deadline
    assign_res = client.post(
        "/api/submissions/assignments",
        headers=teacher_h,
        json={
            "course_id": course.id,
            "title": "Past Deadline Assignment",
            "description": "Testing late detection.",
            "due_date": "2020-01-01 23:59",
            "total_marks": 25,
        },
    )
    assert assign_res.status_code == 201
    aid = assign_res.json()["id"]

    sub_res = client.post(
        f"/api/submissions/assignments/{aid}/upload",
        headers=student_h,
        files={"file": ("late_report.pdf", _make_pdf("Late Submission"), "application/pdf")},
    )
    assert sub_res.status_code == 201
    assert sub_res.json()["status"] == "LATE"
    assert sub_res.json()["is_late"] is True


def test_communication_privacy_and_profile_update(
    client: TestClient,
    db: Session,
    login: Callable[[str], Headers],
    student_h: Headers,
    teacher_h: Headers,
) -> None:
    # Student updates own contact profile
    prof = client.patch(
        "/api/users/me/profile",
        headers=student_h,
        json={"phone": "+91 99999 88888", "specialization": "Distributed Systems & Kernel"},
    )
    assert prof.status_code == 200
    assert prof.json()["phone"] == "+91 99999 88888"

    # Private thread between Priyansh (22CS104) and Dr. Sharma cannot be read by Rohan (23EC052)
    rohan = db.query(User).filter(User.identifier == "23EC052").one()
    rohan_h = login(rohan.identifier)
    private_thread = (
        db.query(CommunicationMessage)
        .filter(CommunicationMessage.parent_id.is_(None), CommunicationMessage.receiver_id.isnot(None))
        .first()
    )
    assert private_thread is not None
    assert client.get(f"/api/communication/threads/{private_thread.id}", headers=rohan_h).status_code == 403
