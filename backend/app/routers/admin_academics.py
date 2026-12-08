"""Admin: academic structure - departments, programmes, sections, courses, offerings, rooms, periods."""
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..admin_common import (
    get_or_404, require_active_faculty, require_department, section_label, sync_section_strength,
)
from ..audit import log_action
from ..database import get_db
from ..models import (
    Assessment, Assignment, AttendanceRecord, Course, CourseEnrollment, CourseOffering, Department,
    FacultyPreference, FacultyUnavailability, Program, Room, ScheduleItem, Section, TimetablePeriod, User,
)
from ..permissions import require_admin
from ..schemas_admin import (
    AssignStudentsIn, CourseAdminIn, CourseAdminOut, CourseAdminUpdate, DepartmentIn, DepartmentOut,
    DepartmentUpdate, OfferingIn, OfferingOut, OfferingUpdate, PeriodGenerateIn, PeriodIn, PeriodOut,
    PeriodUpdate, ProgramIn, ProgramOut, ProgramUpdate, RoomIn, RoomOut, RoomUpdate, SectionIn,
    SectionOut, SectionUpdate, StudentOut,
)
from .admin_people import _student_out

router = APIRouter(
    prefix="/api/admin", tags=["Admin: Academic Structure"], dependencies=[Depends(require_admin)]
)


def _conflict(message: str) -> HTTPException:
    return HTTPException(status_code=409, detail=message)


# ============================================================ DEPARTMENTS
def _department_out(db: Session, d: Department) -> DepartmentOut:
    return DepartmentOut(
        id=d.id, name=d.name, code=d.code, is_demo=d.is_demo,
        faculty_count=db.query(func.count(User.id)).filter(User.department_id == d.id, User.role == "faculty").scalar() or 0,
        student_count=db.query(func.count(User.id)).filter(User.department_id == d.id, User.role == "student").scalar() or 0,
        section_count=db.query(func.count(Section.id)).filter(Section.department_id == d.id).scalar() or 0,
    )


@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(db: Session = Depends(get_db)) -> List[DepartmentOut]:
    return [_department_out(db, d) for d in db.query(Department).order_by(Department.name).all()]


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(req: DepartmentIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> DepartmentOut:
    if db.query(Department).filter(or_(func.lower(Department.name) == req.name.lower(), Department.code == req.code)).first():
        raise _conflict("A department with this name or code already exists.")
    dept = Department(name=req.name, code=req.code)
    db.add(dept)
    db.flush()
    db.add(Program(name=f"B.Tech {dept.code}", department_id=dept.id, duration_semesters=8))
    log_action(db, admin, "DEPARTMENT_CREATED", "department", f"Created department {dept.code}", dept.id)
    db.commit()
    return _department_out(db, dept)


@router.patch("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: int, req: DepartmentUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> DepartmentOut:
    dept = require_department(db, dept_id)
    if req.code:
        code = req.code.strip().upper()
        if db.query(Department).filter(Department.code == code, Department.id != dept.id).first():
            raise _conflict("Department code already in use.")
        dept.code = code
    if req.name:
        new_name = req.name.strip()
        if db.query(Department).filter(func.lower(Department.name) == new_name.lower(), Department.id != dept.id).first():
            raise _conflict("Department name already in use.")
        dept.name = new_name
        # Keep the legacy string columns in step until everything reads the new tables.
        db.query(User).filter(User.department_id == dept.id).update({"department": new_name})
        db.query(Course).filter(Course.department_id == dept.id).update({"department": new_name})
    log_action(db, admin, "DEPARTMENT_UPDATED", "department", f"Updated department {dept.code}", dept.id)
    db.commit()
    return _department_out(db, dept)


@router.delete("/departments/{dept_id}")
def delete_department(dept_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    dept = require_department(db, dept_id)
    d = _department_out(db, dept)
    course_count = db.query(func.count(Course.id)).filter(Course.department_id == dept.id).scalar() or 0
    if d.faculty_count or d.student_count or d.section_count or course_count:
        raise _conflict("Department still has faculty, students, sections or courses. Move or remove them first.")
    db.query(Program).filter(Program.department_id == dept.id).delete()
    db.delete(dept)
    log_action(db, admin, "DEPARTMENT_DELETED", "department", f"Deleted department {dept.code}", dept.id)
    db.commit()
    return {"message": "Department deleted", "id": dept_id}


# ============================================================ PROGRAMS
def _program_out(p: Program) -> ProgramOut:
    return ProgramOut(id=p.id, name=p.name, department_id=p.department_id,
                      department_name=p.department.name, duration_semesters=p.duration_semesters)


@router.get("/programs", response_model=List[ProgramOut])
def list_programs(department_id: Optional[int] = None, db: Session = Depends(get_db)) -> List[ProgramOut]:
    q = db.query(Program)
    if department_id:
        q = q.filter(Program.department_id == department_id)
    return [_program_out(p) for p in q.order_by(Program.name).all()]


@router.post("/programs", response_model=ProgramOut, status_code=201)
def create_program(req: ProgramIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> ProgramOut:
    require_department(db, req.department_id)
    if db.query(Program).filter(Program.department_id == req.department_id, func.lower(Program.name) == req.name.lower()).first():
        raise _conflict("This department already has a programme with that name.")
    prog = Program(name=req.name.strip(), department_id=req.department_id, duration_semesters=req.duration_semesters)
    db.add(prog)
    db.flush()
    log_action(db, admin, "PROGRAM_CREATED", "program", f"Created programme {prog.name}", prog.id)
    db.commit()
    db.refresh(prog)
    return _program_out(prog)


@router.patch("/programs/{program_id}", response_model=ProgramOut)
def update_program(
    program_id: int, req: ProgramUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> ProgramOut:
    prog = get_or_404(db, Program, program_id, "Programme")
    if req.name:
        prog.name = req.name.strip()
    if req.duration_semesters:
        prog.duration_semesters = req.duration_semesters
    log_action(db, admin, "PROGRAM_UPDATED", "program", f"Updated programme {prog.name}", prog.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("This department already has a programme with that name.")
    return _program_out(prog)


@router.delete("/programs/{program_id}")
def delete_program(program_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    prog = get_or_404(db, Program, program_id, "Programme")
    if db.query(func.count(Section.id)).filter(Section.program_id == prog.id).scalar():
        raise _conflict("Programme still has sections. Delete them first.")
    db.delete(prog)
    log_action(db, admin, "PROGRAM_DELETED", "program", f"Deleted programme {prog.name}", prog.id)
    db.commit()
    return {"message": "Programme deleted", "id": program_id}


# ============================================================ SECTIONS
def _section_out(db: Session, s: Section) -> SectionOut:
    assigned = db.query(func.count(User.id)).filter(User.section_id == s.id).scalar() or 0
    return SectionOut(
        id=s.id, program_id=s.program_id, program_name=s.program.name, department_id=s.department_id,
        department_name=s.department.name, semester=s.semester, name=s.name,
        label=section_label(s) or "", student_strength=s.student_strength, assigned_students=assigned,
        is_demo=s.is_demo,
    )


@router.get("/sections", response_model=List[SectionOut])
def list_sections(
    department_id: Optional[int] = None,
    semester: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[SectionOut]:
    q = db.query(Section)
    if department_id:
        q = q.filter(Section.department_id == department_id)
    if semester:
        q = q.filter(Section.semester == semester)
    if search:
        q = q.filter(Section.name.ilike(f"%{search.strip()}%"))
    return [_section_out(db, s) for s in q.order_by(Section.department_id, Section.semester, Section.name).all()]


@router.post("/sections", response_model=SectionOut, status_code=201)
def create_section(req: SectionIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> SectionOut:
    prog = get_or_404(db, Program, req.program_id, "Programme")
    if req.semester > prog.duration_semesters:
        raise HTTPException(status_code=400, detail=f"{prog.name} only has {prog.duration_semesters} semesters.")
    if db.query(Section).filter(Section.program_id == prog.id, Section.semester == req.semester,
                                func.lower(Section.name) == req.name.lower()).first():
        raise _conflict("This section already exists for that programme and semester.")
    sec = Section(program_id=prog.id, semester=req.semester, name=req.name,
                  student_strength=req.student_strength, department_id=prog.department_id)
    db.add(sec)
    db.flush()
    log_action(db, admin, "SECTION_CREATED", "section", f"Created section {section_label(sec)}", sec.id)
    db.commit()
    db.refresh(sec)
    return _section_out(db, sec)


@router.patch("/sections/{section_id}", response_model=SectionOut)
def update_section(
    section_id: int, req: SectionUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> SectionOut:
    sec = get_or_404(db, Section, section_id, "Section")
    changes = req.model_dump(exclude_unset=True)
    if changes.get("semester") is not None:
        if changes["semester"] > sec.program.duration_semesters:
            raise HTTPException(status_code=400, detail="Semester exceeds the programme duration.")
        sec.semester = changes["semester"]
        # Students in the section follow its semester; so do its courses.
        db.query(User).filter(User.section_id == sec.id).update({"semester": sec.semester})
        db.query(Course).filter(Course.section_id == sec.id).update({"semester": sec.semester})
    if changes.get("name"):
        sec.name = changes["name"].strip()
        db.query(Course).filter(Course.section_id == sec.id).update({"section": sec.name})
    if changes.get("student_strength") is not None:
        assigned = db.query(func.count(User.id)).filter(User.section_id == sec.id).scalar() or 0
        if changes["student_strength"] < assigned:
            raise HTTPException(status_code=400, detail=f"{assigned} students are already assigned; strength cannot be lower.")
        sec.student_strength = changes["student_strength"]
    log_action(db, admin, "SECTION_UPDATED", "section", f"Updated section {section_label(sec)}", sec.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("This section already exists for that programme and semester.")
    return _section_out(db, sec)


@router.delete("/sections/{section_id}")
def delete_section(section_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    sec = get_or_404(db, Section, section_id, "Section")
    students = db.query(func.count(User.id)).filter(User.section_id == sec.id).scalar() or 0
    courses = db.query(func.count(Course.id)).filter(Course.section_id == sec.id).scalar() or 0
    offerings = db.query(func.count(CourseOffering.id)).filter(CourseOffering.section_id == sec.id).scalar() or 0
    if students or courses or offerings:
        raise _conflict(f"Section has {students} students, {courses} courses and {offerings} offerings. Remove them first.")
    label = section_label(sec)
    db.delete(sec)
    log_action(db, admin, "SECTION_DELETED", "section", f"Deleted section {label}", section_id)
    db.commit()
    return {"message": "Section deleted", "id": section_id}


@router.get("/sections/{section_id}/students", response_model=List[StudentOut])
def section_students(section_id: int, db: Session = Depends(get_db)) -> List[StudentOut]:
    get_or_404(db, Section, section_id, "Section")
    return [_student_out(s) for s in db.query(User).filter(User.section_id == section_id).order_by(User.identifier)]


@router.post("/sections/{section_id}/students", response_model=SectionOut)
def assign_students(
    section_id: int, req: AssignStudentsIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> SectionOut:
    sec = get_or_404(db, Section, section_id, "Section")
    students = db.query(User).filter(User.id.in_(req.student_ids), User.role == "student").all()
    missing = set(req.student_ids) - {s.id for s in students}
    if missing:
        raise HTTPException(status_code=404, detail=f"Student ids not found: {sorted(missing)}")
    for s in students:
        s.section_id = sec.id
        s.department_id, s.department, s.semester = sec.department_id, sec.department.name, sec.semester
    db.flush()
    sync_section_strength(db, sec)
    log_action(db, admin, "SECTION_STUDENTS_ASSIGNED", "section", f"Assigned {len(students)} students to {section_label(sec)}",
               sec.id, {"student_ids": [s.id for s in students]})
    db.commit()
    return _section_out(db, sec)


@router.delete("/sections/{section_id}/students/{student_id}")
def remove_student_from_section(
    section_id: int, student_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> Dict[str, object]:
    student = db.query(User).filter(User.id == student_id, User.section_id == section_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student is not in this section")
    student.section_id = None
    log_action(db, admin, "SECTION_STUDENT_REMOVED", "section", f"Removed {student.identifier} from section", section_id)
    db.commit()
    return {"message": "Student removed from section", "id": student_id}


# ============================================================ COURSES
def _course_out(db: Session, c: Course) -> CourseAdminOut:
    return CourseAdminOut(
        id=c.id, code=c.code, name=c.name, department_id=c.department_id, department=c.department,
        semester=c.semester, credits=c.credits or 0, faculty_id=c.faculty_id,
        faculty_name=c.faculty.name if c.faculty else "", section_id=c.section_id,
        section_label=section_label(c.section_ref), description=c.description,
        offerings_count=db.query(func.count(CourseOffering.id)).filter(CourseOffering.course_id == c.id).scalar() or 0,
        enrolled_students=db.query(func.count(CourseEnrollment.id)).filter(CourseEnrollment.course_id == c.id).scalar() or 0,
    )


@router.get("/courses", response_model=List[CourseAdminOut])
def list_courses(
    search: Optional[str] = None,
    department_id: Optional[int] = None,
    semester: Optional[int] = None,
    faculty_id: Optional[int] = None,
    db: Session = Depends(get_db),
) -> List[CourseAdminOut]:
    q = db.query(Course)
    if department_id:
        q = q.filter(Course.department_id == department_id)
    if semester:
        q = q.filter(Course.semester == semester)
    if faculty_id:
        q = q.filter(Course.faculty_id == faculty_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Course.code.ilike(like), Course.name.ilike(like)))
    return [_course_out(db, c) for c in q.order_by(Course.code).all()]


def _check_section_fits(section: Section, department_id: int, semester: int) -> None:
    if section.department_id != department_id or section.semester != semester:
        raise HTTPException(status_code=400, detail="The section belongs to a different department or semester than the course.")


@router.post("/courses", response_model=CourseAdminOut, status_code=201)
def create_course(req: CourseAdminIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> CourseAdminOut:
    if db.query(Course).filter(Course.code == req.code).first():
        raise _conflict("Course code already exists.")
    dept = require_department(db, req.department_id)
    fac = require_active_faculty(db, req.faculty_id)
    section = get_or_404(db, Section, req.section_id, "Section") if req.section_id else None
    if section:
        _check_section_fits(section, dept.id, req.semester)

    course = Course(
        code=req.code, name=req.name.strip(), department=dept.name, department_id=dept.id,
        semester=req.semester, credits=req.credits, faculty_id=fac.id, description=req.description,
        section=section.name if section else "Sec-A", section_id=section.id if section else None,
    )
    db.add(course)
    db.flush()
    if section:  # the section's timetable needs an offering to schedule
        db.add(CourseOffering(course_id=course.id, section_id=section.id, faculty_id=fac.id,
                              weekly_hours=course.credits, session_type="LECTURE", lab_block_size=1))
    log_action(db, admin, "COURSE_CREATED", "course", f"Created course {course.code}", course.id)
    db.commit()
    db.refresh(course)
    return _course_out(db, course)


@router.patch("/courses/{course_id}", response_model=CourseAdminOut)
def update_course(
    course_id: int, req: CourseAdminUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> CourseAdminOut:
    course = get_or_404(db, Course, course_id, "Course")
    changes = req.model_dump(exclude_unset=True)

    if changes.get("code"):
        code = changes["code"].strip().upper()
        if db.query(Course).filter(Course.code == code, Course.id != course.id).first():
            raise _conflict("Course code already exists.")
        course.code = code
    for field in ("name", "credits", "description"):
        if changes.get(field) is not None:
            setattr(course, field, changes[field].strip() if field == "name" else changes[field])
    if changes.get("department_id"):
        dept = require_department(db, changes["department_id"])
        course.department_id, course.department = dept.id, dept.name
    if changes.get("semester"):
        course.semester = changes["semester"]

    if "section_id" in changes:
        if changes["section_id"] is None:
            course.section_id = None
        else:
            section = get_or_404(db, Section, changes["section_id"], "Section")
            _check_section_fits(section, course.department_id or section.department_id, course.semester)
            course.section_id, course.section = section.id, section.name

    if changes.get("faculty_id") and changes["faculty_id"] != course.faculty_id:
        new_fac = require_active_faculty(db, changes["faculty_id"])
        # Offerings that were taught by the old teacher move with the course.
        db.query(CourseOffering).filter(
            CourseOffering.course_id == course.id, CourseOffering.faculty_id == course.faculty_id
        ).update({"faculty_id": new_fac.id})
        course.faculty_id = new_fac.id

    log_action(db, admin, "COURSE_UPDATED", "course", f"Updated course {course.code}", course.id,
               {"fields": sorted(changes)})
    db.commit()
    db.refresh(course)
    return _course_out(db, course)


@router.delete("/courses/{course_id}")
def delete_course(course_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    course = get_or_404(db, Course, course_id, "Course")
    history = {
        "attendance records": db.query(func.count(AttendanceRecord.id)).filter(AttendanceRecord.course_id == course.id).scalar() or 0,
        "assessments": db.query(func.count(Assessment.id)).filter(Assessment.course_id == course.id).scalar() or 0,
        "assignments": db.query(func.count(Assignment.id)).filter(Assignment.course_id == course.id).scalar() or 0,
    }
    used = {k: v for k, v in history.items() if v}
    if used:
        raise _conflict("Course has academic history (" + ", ".join(f"{v} {k}" for k, v in used.items())
                        + "). It cannot be deleted; reassign or archive instead.")
    db.query(CourseOffering).filter(CourseOffering.course_id == course.id).delete()
    db.query(CourseEnrollment).filter(CourseEnrollment.course_id == course.id).delete()
    code = course.code
    db.delete(course)
    log_action(db, admin, "COURSE_DELETED", "course", f"Deleted course {code}", course_id)
    db.commit()
    return {"message": "Course deleted", "id": course_id}


# ============================================================ OFFERINGS
def _offering_out(o: CourseOffering) -> OfferingOut:
    return OfferingOut(
        id=o.id, course_id=o.course_id, course_code=o.course.code, course_name=o.course.name,
        section_id=o.section_id, section_label=section_label(o.section) or "", faculty_id=o.faculty_id,
        faculty_name=o.faculty.name, weekly_hours=o.weekly_hours, session_type=o.session_type,
        lab_block_size=o.lab_block_size, is_demo=o.is_demo,
    )


def _validate_block(session_type: str, weekly_hours: int, block: int) -> None:
    if session_type != "LAB" and block != 1:
        raise HTTPException(status_code=400, detail="Only LAB sessions can use a block size above 1.")
    if session_type == "LAB" and weekly_hours % block != 0:
        raise HTTPException(status_code=400, detail="Lab weekly hours must be a multiple of the block size.")


@router.get("/offerings", response_model=List[OfferingOut])
def list_offerings(
    course_id: Optional[int] = None,
    section_id: Optional[int] = None,
    faculty_id: Optional[int] = None,
    db: Session = Depends(get_db),
) -> List[OfferingOut]:
    q = db.query(CourseOffering)
    if course_id:
        q = q.filter(CourseOffering.course_id == course_id)
    if section_id:
        q = q.filter(CourseOffering.section_id == section_id)
    if faculty_id:
        q = q.filter(CourseOffering.faculty_id == faculty_id)
    return [_offering_out(o) for o in q.order_by(CourseOffering.id).all()]


@router.post("/offerings", response_model=OfferingOut, status_code=201)
def create_offering(req: OfferingIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> OfferingOut:
    course = get_or_404(db, Course, req.course_id, "Course")
    section = get_or_404(db, Section, req.section_id, "Section")
    require_active_faculty(db, req.faculty_id)
    _validate_block(req.session_type, req.weekly_hours, req.lab_block_size)
    if db.query(CourseOffering).filter(CourseOffering.course_id == course.id, CourseOffering.section_id == section.id,
                                       CourseOffering.session_type == req.session_type).first():
        raise _conflict("This course already has an offering of that type for the section.")
    o = CourseOffering(course_id=course.id, section_id=section.id, faculty_id=req.faculty_id,
                       weekly_hours=req.weekly_hours, session_type=req.session_type, lab_block_size=req.lab_block_size)
    db.add(o)
    db.flush()
    log_action(db, admin, "OFFERING_CREATED", "offering",
               f"Created {o.session_type} offering of {course.code} for {section_label(section)}", o.id)
    db.commit()
    db.refresh(o)
    return _offering_out(o)


@router.patch("/offerings/{offering_id}", response_model=OfferingOut)
def update_offering(
    offering_id: int, req: OfferingUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> OfferingOut:
    o = get_or_404(db, CourseOffering, offering_id, "Offering")
    changes = req.model_dump(exclude_unset=True)
    if changes.get("faculty_id"):
        require_active_faculty(db, changes["faculty_id"])
        o.faculty_id = changes["faculty_id"]
    new_type = changes.get("session_type") or o.session_type
    new_hours = changes.get("weekly_hours") or o.weekly_hours
    new_block = changes.get("lab_block_size") or (1 if new_type != "LAB" else o.lab_block_size)
    _validate_block(new_type, new_hours, new_block)
    o.session_type, o.weekly_hours, o.lab_block_size = new_type, new_hours, new_block
    log_action(db, admin, "OFFERING_UPDATED", "offering", f"Updated offering #{o.id}", o.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("This course already has an offering of that type for the section.")
    db.refresh(o)
    return _offering_out(o)


@router.delete("/offerings/{offering_id}")
def delete_offering(offering_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    o = get_or_404(db, CourseOffering, offering_id, "Offering")
    db.delete(o)
    log_action(db, admin, "OFFERING_DELETED", "offering", f"Deleted offering #{offering_id}", offering_id)
    db.commit()
    return {"message": "Offering deleted", "id": offering_id}


# ============================================================ ROOMS
@router.get("/rooms", response_model=List[RoomOut])
def list_rooms(
    search: Optional[str] = None,
    room_type: Optional[str] = Query(default=None, pattern="^(LECTURE|LAB)$"),
    db: Session = Depends(get_db),
) -> List[Room]:
    q = db.query(Room)
    if room_type:
        q = q.filter(Room.room_type == room_type)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Room.name.ilike(like), Room.building.ilike(like)))
    return q.order_by(Room.name).all()


@router.post("/rooms", response_model=RoomOut, status_code=201)
def create_room(req: RoomIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Room:
    if db.query(Room).filter(func.lower(Room.name) == req.name.lower()).first():
        raise _conflict("A room with this name already exists.")
    room = Room(name=req.name, building=req.building, capacity=req.capacity, room_type=req.room_type)
    db.add(room)
    db.flush()
    log_action(db, admin, "ROOM_CREATED", "room", f"Created room {room.name}", room.id)
    db.commit()
    db.refresh(room)
    return room


@router.patch("/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: int, req: RoomUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Room:
    room = get_or_404(db, Room, room_id, "Room")
    changes = req.model_dump(exclude_unset=True)
    if changes.get("name"):
        name = changes["name"].strip()
        if db.query(Room).filter(func.lower(Room.name) == name.lower(), Room.id != room.id).first():
            raise _conflict("A room with this name already exists.")
        room.name = name
    for field in ("building", "capacity", "room_type"):
        if field in changes and (changes[field] is not None or field == "building"):
            setattr(room, field, changes[field])
    log_action(db, admin, "ROOM_UPDATED", "room", f"Updated room {room.name}", room.id)
    db.commit()
    db.refresh(room)
    return room


@router.delete("/rooms/{room_id}")
def delete_room(room_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    room = get_or_404(db, Room, room_id, "Room")
    name = room.name
    db.delete(room)
    log_action(db, admin, "ROOM_DELETED", "room", f"Deleted room {name}", room_id)
    db.commit()
    return {"message": "Room deleted", "id": room_id}


# ============================================================ PERIODS
def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _hhmm(total: int) -> str:
    return f"{total // 60:02d}:{total % 60:02d}"


def _assert_no_overlap(db: Session, day: int, start: str, end: str, exclude_id: Optional[int] = None) -> None:
    if _minutes(start) >= _minutes(end):
        raise HTTPException(status_code=400, detail="End time must be after start time.")
    for p in db.query(TimetablePeriod).filter(TimetablePeriod.day_of_week == day):
        if exclude_id is not None and p.id == exclude_id:
            continue
        if _minutes(start) < _minutes(p.end_time) and _minutes(p.start_time) < _minutes(end):
            raise _conflict(f"Overlaps period {p.period_no} ({p.start_time}-{p.end_time}) on the same day.")


@router.get("/periods", response_model=List[PeriodOut])
def list_periods(db: Session = Depends(get_db)) -> List[TimetablePeriod]:
    return db.query(TimetablePeriod).order_by(TimetablePeriod.day_of_week, TimetablePeriod.period_no).all()


@router.post("/periods", response_model=PeriodOut, status_code=201)
def create_period(req: PeriodIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> TimetablePeriod:
    if db.query(TimetablePeriod).filter(TimetablePeriod.day_of_week == req.day_of_week,
                                        TimetablePeriod.period_no == req.period_no).first():
        raise _conflict("That period number already exists on this day.")
    _assert_no_overlap(db, req.day_of_week, req.start_time, req.end_time)
    p = TimetablePeriod(**req.model_dump())
    db.add(p)
    db.flush()
    log_action(db, admin, "PERIOD_CREATED", "period", f"Created period {p.period_no} on day {p.day_of_week}", p.id)
    db.commit()
    db.refresh(p)
    return p


@router.patch("/periods/{period_id}", response_model=PeriodOut)
def update_period(
    period_id: int, req: PeriodUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> TimetablePeriod:
    p = get_or_404(db, TimetablePeriod, period_id, "Period")
    start, end = req.start_time or p.start_time, req.end_time or p.end_time
    _assert_no_overlap(db, p.day_of_week, start, end, exclude_id=p.id)
    p.start_time, p.end_time = start, end
    log_action(db, admin, "PERIOD_UPDATED", "period", f"Updated period {p.period_no} on day {p.day_of_week}", p.id)
    db.commit()
    db.refresh(p)
    return p


@router.delete("/periods/{period_id}")
def delete_period(period_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> Dict[str, object]:
    p = get_or_404(db, TimetablePeriod, period_id, "Period")
    db.delete(p)
    log_action(db, admin, "PERIOD_DELETED", "period", f"Deleted period {p.period_no} on day {p.day_of_week}", period_id)
    db.commit()
    return {"message": "Period deleted", "id": period_id}


@router.post("/periods/generate", response_model=List[PeriodOut])
def generate_periods(req: PeriodGenerateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> List[TimetablePeriod]:
    """Replace the whole weekly grid: N periods per day with optional breaks (e.g. lunch)."""
    break_after = {b.after_period: b.minutes for b in req.breaks}
    cursor = _minutes(req.first_start)
    slots = []
    for no in range(1, req.count + 1):
        slots.append((no, cursor, cursor + req.period_minutes))
        cursor += req.period_minutes + break_after.get(no, 0)
    if slots[-1][2] > 24 * 60:
        raise HTTPException(status_code=400, detail="The periods run past midnight; shorten them or start earlier.")

    # FK-style protection for later phases: timetable entries will reference periods.
    db.query(TimetablePeriod).delete()
    for day in req.days:
        for no, start, end in slots:
            db.add(TimetablePeriod(day_of_week=day, period_no=no, start_time=_hhmm(start), end_time=_hhmm(end)))
    log_action(db, admin, "PERIODS_GENERATED", "period",
               f"Regenerated the weekly grid: {len(req.days)} days x {req.count} periods",
               details={"days": req.days, "count": req.count, "first_start": req.first_start})
    db.commit()
    return db.query(TimetablePeriod).order_by(TimetablePeriod.day_of_week, TimetablePeriod.period_no).all()
