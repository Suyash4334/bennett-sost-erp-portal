"""Create departments / programs / sections / offerings from the legacy string columns.

Used by:
  * the Alembic data migration (existing databases), and
  * the demo seed (fresh databases).

It deliberately uses lightweight `sa.table(...)` definitions instead of the ORM models,
so the migration keeps working even if the models change in later versions.
It is idempotent: running it twice creates nothing new.
"""
import re
from typing import Dict, Optional, Tuple

import sqlalchemy as sa
from sqlalchemy.engine import Connection

_md = sa.MetaData()


def _table(name: str, *columns: str) -> sa.Table:
    """Minimal table definition (id primary key + the columns this module touches)."""
    return sa.Table(name, _md, sa.Column("id", sa.Integer, primary_key=True), *[sa.Column(c) for c in columns])


users = _table("users", "role", "department", "semester", "department_id", "section_id")
courses = _table(
    "courses", "department", "semester", "credits", "faculty_id", "section", "department_id", "section_id"
)
enrollments = sa.Table("course_enrollments", _md, sa.Column("course_id"), sa.Column("student_id"))
departments = _table("departments", "name", "code", "is_demo")
programs = _table("programs", "name", "department_id", "duration_semesters", "is_demo")
sections = _table(
    "sections", "program_id", "semester", "name", "student_strength", "department_id", "is_demo"
)
offerings = _table(
    "course_offerings", "course_id", "section_id", "faculty_id", "weekly_hours", "session_type",
    "lab_block_size", "is_demo",
)

_KNOWN_CODES = {
    "computer science & engineering": "CSE",
    "electronics & communication": "ECE",
    "mechanical engineering": "ME",
    "information technology": "IT",
}


def _make_code(name: str, taken: set) -> str:
    """Short unique code: known names first, else the initials of the words."""
    base = _KNOWN_CODES.get(name.strip().lower())
    if not base:
        words = [w for w in re.findall(r"[A-Za-z]+", name) if w.lower() not in {"and", "of", "the"}]
        base = "".join(w[0].upper() for w in words)[:6] or "DEPT"
    code, n = base, 2
    while code in taken:
        code = f"{base}{n}"
        n += 1
    return code


def backfill_academic_structure(conn: Connection, mark_demo: bool = False) -> Dict[str, int]:
    """Returns counts of rows created, e.g. {"departments": 3, "sections": 2, ...}."""
    created = {"departments": 0, "programs": 0, "sections": 0, "offerings": 0}

    # ---- 1. departments from User.department (non-admin) and Course.department
    names = set()
    for (n,) in conn.execute(sa.select(users.c.department).where(users.c.role != "admin").distinct()):
        if n and n.strip():
            names.add(n.strip())
    for (n,) in conn.execute(sa.select(courses.c.department).distinct()):
        if n and n.strip():
            names.add(n.strip())

    dept_ids: Dict[str, int] = {}
    taken_codes = set()
    for row in conn.execute(sa.select(departments.c.id, departments.c.name, departments.c.code)):
        dept_ids[row.name] = row.id
        taken_codes.add(row.code)
    for name in sorted(names):
        if name in dept_ids:
            continue
        res = conn.execute(sa.insert(departments).values(
            name=name, code=(code := _make_code(name, taken_codes)), is_demo=mark_demo))
        taken_codes.add(code)
        dept_ids[name] = res.inserted_primary_key[0]
        created["departments"] += 1

    # ---- 2. one default programme per department
    program_ids: Dict[int, int] = {}
    for row in conn.execute(sa.select(programs.c.id, programs.c.department_id).order_by(programs.c.id)):
        program_ids.setdefault(row.department_id, row.id)
    code_by_dept = {r.id: r.code for r in conn.execute(sa.select(departments.c.id, departments.c.code))}
    for dept_id in dept_ids.values():
        if dept_id not in program_ids:
            res = conn.execute(sa.insert(programs).values(
                name=f"B.Tech {code_by_dept[dept_id]}", department_id=dept_id,
                duration_semesters=8, is_demo=mark_demo))
            program_ids[dept_id] = res.inserted_primary_key[0]
            created["programs"] += 1

    # ---- 3. link users and courses to departments
    for name, dept_id in dept_ids.items():
        conn.execute(sa.update(users).where(
            users.c.department == name, users.c.role != "admin", users.c.department_id.is_(None)
        ).values(department_id=dept_id))
        conn.execute(sa.update(courses).where(
            courses.c.department == name, courses.c.department_id.is_(None)
        ).values(department_id=dept_id))

    # ---- 4. sections from (department, semester, Course.section)
    section_ids: Dict[Tuple[int, int, str], int] = {}
    for row in conn.execute(sa.select(
            sections.c.id, sections.c.program_id, sections.c.semester, sections.c.name)):
        section_ids[(row.program_id, row.semester, row.name)] = row.id

    course_rows = conn.execute(sa.select(
        courses.c.id, courses.c.department_id, courses.c.semester, courses.c.section,
        courses.c.section_id, courses.c.faculty_id, courses.c.credits)).fetchall()
    for c in course_rows:
        if c.department_id is None:
            continue
        program_id = program_ids[c.department_id]
        sec_name = (c.section or "Sec-A").strip() or "Sec-A"
        key = (program_id, c.semester, sec_name)
        if key not in section_ids:
            res = conn.execute(sa.insert(sections).values(
                program_id=program_id, semester=c.semester, name=sec_name,
                student_strength=0, department_id=c.department_id, is_demo=mark_demo))
            section_ids[key] = res.inserted_primary_key[0]
            created["sections"] += 1
        if c.section_id is None:
            conn.execute(sa.update(courses).where(courses.c.id == c.id).values(section_id=section_ids[key]))

    # ---- 5. link students to a section only when it is unambiguous
    by_dept_sem: Dict[Tuple[int, int], list] = {}
    for sec in conn.execute(sa.select(sections.c.id, sections.c.department_id, sections.c.semester)):
        by_dept_sem.setdefault((sec.department_id, sec.semester), []).append(sec.id)
    for (dept_id, sem), sec_list in by_dept_sem.items():
        if len(sec_list) == 1:
            conn.execute(sa.update(users).where(
                users.c.role == "student", users.c.department_id == dept_id,
                users.c.semester == sem, users.c.section_id.is_(None)
            ).values(section_id=sec_list[0]))

    # ---- 6. student_strength = students assigned to the section, or (if none) enrolled students
    for sec in conn.execute(sa.select(sections.c.id)).fetchall():
        assigned = conn.execute(
            sa.select(sa.func.count()).select_from(users).where(users.c.section_id == sec.id)).scalar() or 0
        if assigned == 0:
            assigned = conn.execute(
                sa.select(sa.func.count(sa.distinct(enrollments.c.student_id)))
                .select_from(enrollments.join(courses, courses.c.id == enrollments.c.course_id))
                .where(courses.c.section_id == sec.id)).scalar() or 0
        conn.execute(sa.update(sections).where(sections.c.id == sec.id).values(student_strength=assigned))

    # ---- 7. one LECTURE offering per course (weekly hours = credits)
    existing = {
        (r.course_id, r.section_id, r.session_type)
        for r in conn.execute(sa.select(offerings.c.course_id, offerings.c.section_id, offerings.c.session_type))
    }
    for c in conn.execute(sa.select(
            courses.c.id, courses.c.section_id, courses.c.faculty_id, courses.c.credits)).fetchall():
        if c.section_id is None or (c.id, c.section_id, "LECTURE") in existing:
            continue
        conn.execute(sa.insert(offerings).values(
            course_id=c.id, section_id=c.section_id, faculty_id=c.faculty_id,
            weekly_hours=max(c.credits or 1, 1), session_type="LECTURE",
            lab_block_size=1, is_demo=mark_demo))
        created["offerings"] += 1

    return created
