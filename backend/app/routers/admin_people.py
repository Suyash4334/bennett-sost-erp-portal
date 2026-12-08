"""Admin: faculty and student management (all endpoints are admin-only)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..admin_common import (
    DEFAULT_ATTENDANCE_THRESHOLD, DEFAULT_MAX_WEEKLY_HOURS, get_or_404, require_department,
    section_label, sync_section_strength,
)
from ..audit import log_action
from ..auth import get_password_hash
from ..database import get_db
from ..models import (
    Assessment, Assignment, AttendanceRecord, Course, CourseEnrollment, CourseOffering,
    FacultyPreference, FacultyUnavailability, GradeRecord, Section, Submission, User,
)
from ..permissions import require_admin
from ..schemas_admin import (
    CourseAttendanceSummary, CoursePerformanceSummary, FacultyIn, FacultyOut, FacultyUpdate,
    FacultyWorkloadDetail, StudentOut, StudentSummary, StudentUpdate, WorkloadOffering,
)

router = APIRouter(
    prefix="/api/admin", tags=["Admin: People"], dependencies=[Depends(require_admin)]
)

DEFAULT_AVATAR = "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150"


def _email_or_id_taken(db: Session, identifier: str, email: str, exclude_id: Optional[int] = None) -> bool:
    q = db.query(User).filter(or_(User.identifier == identifier, func.lower(User.email) == email.lower()))
    if exclude_id is not None:
        q = q.filter(User.id != exclude_id)
    return q.first() is not None


# ============================================================ FACULTY
def _faculty_out(db: Session, f: User) -> FacultyOut:
    hours = db.query(func.coalesce(func.sum(CourseOffering.weekly_hours), 0)).filter(
        CourseOffering.faculty_id == f.id).scalar()
    courses = db.query(func.count(Course.id)).filter(Course.faculty_id == f.id).scalar()
    return FacultyOut(
        id=f.id, identifier=f.identifier, name=f.name, email=f.email,
        department_id=f.department_id, department=f.department, designation=f.designation,
        phone=f.phone, specialization=f.specialization, cabin_room=f.cabin_room,
        status=f.status or "ACTIVE", weekly_hours=int(hours or 0), active_courses=int(courses or 0),
    )


@router.get("/faculty", response_model=List[FacultyOut])
def list_faculty(
    search: Optional[str] = None,
    department_id: Optional[int] = None,
    status: Optional[str] = Query(default=None, pattern="^(ACTIVE|ON_LEAVE|INACTIVE)$"),
    db: Session = Depends(get_db),
) -> List[FacultyOut]:
    q = db.query(User).filter(User.role == "faculty")
    if department_id:
        q = q.filter(User.department_id == department_id)
    if status:
        q = q.filter(User.status == status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(User.name.ilike(like), User.identifier.ilike(like), User.email.ilike(like)))
    return [_faculty_out(db, f) for f in q.order_by(User.name.asc()).all()]


@router.post("/faculty", response_model=FacultyOut, status_code=201)
def create_faculty(req: FacultyIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> FacultyOut:
    if _email_or_id_taken(db, req.identifier, req.email):
        raise HTTPException(status_code=409, detail="Faculty ID or email already exists.")
    dept = require_department(db, req.department_id)
    fac = User(
        identifier=req.identifier, email=req.email, hashed_password=get_password_hash(req.password),
        name=req.name, role="faculty", department=dept.name, department_id=dept.id,
        designation=req.designation or "Assistant Professor", cabin_room=req.cabin_room,
        phone=req.phone, specialization=req.specialization, avatar_url=DEFAULT_AVATAR, status="ACTIVE",
    )
    db.add(fac)
    db.flush()
    log_action(db, admin, "FACULTY_CREATED", "user", f"Created faculty {fac.identifier} ({fac.name})", fac.id)
    db.commit()
    db.refresh(fac)
    return _faculty_out(db, fac)


@router.patch("/faculty/{faculty_id}", response_model=FacultyOut)
def update_faculty(
    faculty_id: int, req: FacultyUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> FacultyOut:
    fac = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty not found")
    changes = req.model_dump(exclude_unset=True)

    if "email" in changes and changes["email"] and _email_or_id_taken(db, fac.identifier, changes["email"], fac.id):
        raise HTTPException(status_code=409, detail="Email already in use.")
    if changes.get("department_id"):
        dept = require_department(db, changes.pop("department_id"))
        fac.department_id, fac.department = dept.id, dept.name
    else:
        changes.pop("department_id", None)
    if changes.get("status") == "INACTIVE" and fac.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")

    for field, value in changes.items():
        if value is not None:
            setattr(fac, field, value)
    log_action(db, admin, "FACULTY_UPDATED", "user", f"Updated faculty {fac.identifier}", fac.id,
               {"fields": sorted(req.model_dump(exclude_unset=True))})
    db.commit()
    db.refresh(fac)
    return _faculty_out(db, fac)


@router.get("/faculty/{faculty_id}/workload", response_model=FacultyWorkloadDetail)
def faculty_workload(faculty_id: int, db: Session = Depends(get_db)) -> FacultyWorkloadDetail:
    fac = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty not found")

    offerings: List[WorkloadOffering] = []
    students_total = 0
    for o in db.query(CourseOffering).filter(CourseOffering.faculty_id == fac.id).all():
        students = db.query(func.count(User.id)).filter(User.section_id == o.section_id).scalar() or 0
        students_total += students
        offerings.append(WorkloadOffering(
            offering_id=o.id, course_code=o.course.code, course_name=o.course.name,
            section_label=section_label(o.section) or "", session_type=o.session_type,
            weekly_hours=o.weekly_hours, students=students,
        ))
    total_hours = sum(o.weekly_hours for o in offerings)
    pref = db.query(FacultyPreference).filter(FacultyPreference.faculty_id == fac.id).first()
    max_week = (pref.max_hours_per_week if pref and pref.max_hours_per_week else DEFAULT_MAX_WEEKLY_HOURS)
    pending = db.query(func.count(Submission.id)).join(Assignment, Assignment.id == Submission.assignment_id).filter(
        Assignment.faculty_id == fac.id, Submission.status.in_(["SUBMITTED", "LATE"])).scalar() or 0
    unavailable = db.query(func.count(FacultyUnavailability.id)).filter(
        FacultyUnavailability.faculty_id == fac.id).scalar() or 0
    return FacultyWorkloadDetail(
        faculty_id=fac.id, name=fac.name, offerings=offerings, total_weekly_hours=total_hours,
        max_hours_per_week=max_week, max_hours_per_day=pref.max_hours_per_day if pref else None,
        total_students=students_total, pending_grading=pending, unavailable_periods=unavailable,
        overloaded=total_hours > max_week,
    )


# ============================================================ STUDENTS
def _student_out(s: User) -> StudentOut:
    return StudentOut(
        id=s.id, identifier=s.identifier, name=s.name, email=s.email, department_id=s.department_id,
        department=s.department, semester=s.semester, section_id=s.section_id,
        section_label=section_label(s.section), phone=s.phone, status=s.status or "ACTIVE",
    )


@router.get("/students", response_model=List[StudentOut])
def list_students(
    search: Optional[str] = None,
    department_id: Optional[int] = None,
    section_id: Optional[int] = None,
    semester: Optional[int] = None,
    unassigned: bool = False,
    status: Optional[str] = Query(default=None, pattern="^(ACTIVE|ON_LEAVE|INACTIVE)$"),
    limit: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> List[StudentOut]:
    q = db.query(User).filter(User.role == "student")
    if department_id:
        q = q.filter(User.department_id == department_id)
    if section_id:
        q = q.filter(User.section_id == section_id)
    if semester:
        q = q.filter(User.semester == semester)
    if unassigned:
        q = q.filter(User.section_id.is_(None))
    if status:
        q = q.filter(User.status == status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(User.name.ilike(like), User.identifier.ilike(like), User.email.ilike(like)))
    return [_student_out(s) for s in q.order_by(User.identifier.asc()).limit(limit).all()]


@router.patch("/students/{student_id}", response_model=StudentOut)
def update_student(
    student_id: int, req: StudentUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> StudentOut:
    student = db.query(User).filter(User.id == student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    changes = req.model_dump(exclude_unset=True)

    if changes.get("email") and _email_or_id_taken(db, student.identifier, changes["email"], student.id):
        raise HTTPException(status_code=409, detail="Email already in use.")
    if changes.get("status") == "INACTIVE" and student.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")

    if changes.get("department_id"):
        dept = require_department(db, changes["department_id"])
        student.department_id, student.department = dept.id, dept.name
        if student.section and student.section.department_id != dept.id:
            student.section_id = None  # old section belongs to another department

    if "section_id" in changes:
        if changes["section_id"] is None:
            student.section_id = None
        else:
            # Joining a section also moves the student into that section's department and semester.
            section = get_or_404(db, Section, changes["section_id"], "Section")
            student.section_id = section.id
            student.department_id = section.department_id
            student.department = section.department.name
            student.semester = section.semester
            sync_section_strength(db, section)

    joined_section = changes.get("section_id") is not None  # the section already decided the semester
    for field in ("name", "email", "phone", "semester", "status"):
        if changes.get(field) is None or (field == "semester" and joined_section):
            continue
        setattr(student, field, changes[field])

    log_action(db, admin, "STUDENT_UPDATED", "user", f"Updated student {student.identifier}", student.id,
               {"fields": sorted(changes)})
    db.commit()
    db.refresh(student)
    return _student_out(student)


@router.get("/students/{student_id}/summary", response_model=StudentSummary)
def student_summary(student_id: int, db: Session = Depends(get_db)) -> StudentSummary:
    student = db.query(User).filter(User.id == student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    threshold = DEFAULT_ATTENDANCE_THRESHOLD

    course_ids = [e.course_id for e in db.query(CourseEnrollment).filter(CourseEnrollment.student_id == student.id)]
    courses = db.query(Course).filter(Course.id.in_(course_ids)).order_by(Course.code).all() if course_ids else []

    attendance: List[CourseAttendanceSummary] = []
    performance: List[CoursePerformanceSummary] = []
    total_held = total_attended = 0
    pct_values: List[float] = []
    for c in courses:
        held = db.query(func.count(AttendanceRecord.id)).filter(
            AttendanceRecord.course_id == c.id, AttendanceRecord.student_id == student.id).scalar() or 0
        attended = db.query(func.count(AttendanceRecord.id)).filter(
            AttendanceRecord.course_id == c.id, AttendanceRecord.student_id == student.id,
            AttendanceRecord.status.in_(["PRESENT", "LATE"])).scalar() or 0
        pct = round(attended / held * 100, 1) if held else 0.0
        total_held += held
        total_attended += attended
        attendance.append(CourseAttendanceSummary(
            course_code=c.code, course_name=c.name, held=held, attended=attended, percentage=pct,
            below_threshold=bool(held) and pct < threshold))

        grades = db.query(GradeRecord.percentage).join(Assessment, Assessment.id == GradeRecord.assessment_id).filter(
            Assessment.course_id == c.id, GradeRecord.student_id == student.id,
            GradeRecord.percentage.isnot(None)).all()
        values = [g[0] for g in grades]
        avg = round(sum(values) / len(values), 1) if values else None
        if avg is not None:
            pct_values.append(avg)
        performance.append(CoursePerformanceSummary(course_code=c.code, graded_items=len(values), average_percentage=avg))

    return StudentSummary(
        student_id=student.id, attendance_threshold=threshold,
        overall_attendance=round(total_attended / total_held * 100, 1) if total_held else None,
        attendance=attendance, performance=performance,
        overall_average=round(sum(pct_values) / len(pct_values), 1) if pct_values else None,
    )
