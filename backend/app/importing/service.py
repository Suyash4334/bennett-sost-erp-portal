"""Parse -> validate -> stage -> commit for bulk imports."""
import csv
import io
import re
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..admin_common import sync_section_strength
from ..auth import get_password_hash
from ..models import Course, CourseOffering, Department, Room, Section, User
from .specs import MAX_FILE_BYTES, MAX_ROWS, SPECS, ImportSpec

RowErrors = List[Dict[str, Optional[str]]]
Resolved = Dict[str, Any]
SECRET_COLUMNS = {"password"}


# ------------------------------------------------------------------ templates
def build_template(kind: str, fmt: str) -> Tuple[bytes, str, str]:
    """Returns (content, media_type, filename). CSV is header-only so nothing sample gets imported."""
    spec = SPECS[kind]
    if fmt == "csv":
        return (",".join(spec.names) + "\n").encode("utf-8"), "text/csv", f"{kind}_template.csv"
    wb = Workbook()
    ws = wb.active
    ws.title = "Template"
    ws.append(spec.names)
    guide = wb.create_sheet("Instructions")
    guide.append(["column", "required", "description"])
    for c in spec.columns:
        guide.append([c.name, "yes" if c.required else "no", c.help])
    buf = io.BytesIO()
    wb.save(buf)
    media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return buf.getvalue(), media, f"{kind}_template.xlsx"


# ------------------------------------------------------------------ parsing
def parse_file(spec: ImportSpec, filename: str, content: bytes) -> List[Tuple[int, Dict[str, str]]]:
    """Returns [(excel_row_number, {column: text})]. Raises 400 for file-level problems."""
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 2 MB.")
    name = filename.lower()
    try:
        if name.endswith(".csv"):
            text = content.decode("utf-8-sig")
            reader = csv.reader(io.StringIO(text))
            raw_rows = list(reader)
            if not raw_rows:
                raise HTTPException(status_code=400, detail="The file has no data rows.")
            headers = [str(c or "").strip().lower() for c in raw_rows[0]]
            data_rows = raw_rows[1:]
        elif name.endswith(".xlsx"):
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            raw_rows = [list(r) for r in ws.iter_rows(values_only=True)]
            wb.close()
            if not raw_rows:
                raise HTTPException(status_code=400, detail="The file has no data rows.")
            headers = [str(c if c is not None else "").strip().lower() for c in raw_rows[0]]
            data_rows = raw_rows[1:]
        else:
            raise HTTPException(status_code=400, detail="Only .csv and .xlsx files are supported.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="The file could not be read. Is it a valid CSV/XLSX?")

    missing = [c for c in spec.required_names if c not in headers]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing required columns: {', '.join(missing)}. "
                                                    f"Download the template to see the expected layout.")
    rows: List[Tuple[int, Dict[str, str]]] = []
    for i, raw in enumerate(data_rows):
        rec = {
            headers[idx]: ("" if idx >= len(raw) or raw[idx] is None else str(raw[idx]))
            for idx in range(len(headers))
            if headers[idx]
        }
        cleaned = {c: str(rec.get(c, "")).strip() for c in spec.names}
        if any(cleaned.values()):  # skip fully blank lines
            rows.append((i + 2, cleaned))  # +2: header is row 1
    if not rows:
        raise HTTPException(status_code=400, detail="The file has no data rows.")
    if len(rows) > MAX_ROWS:
        raise HTTPException(status_code=400, detail=f"At most {MAX_ROWS} rows per upload (found {len(rows)}).")
    return rows


# ------------------------------------------------------------------ validation helpers
class Context:
    """Lookups loaded once per validation run, plus uniqueness tracking inside the file."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.departments: Dict[str, Department] = {}
        for d in db.query(Department):
            self.departments[d.code.lower()] = d
            self.departments[d.name.lower()] = d
        self.identifiers: Set[str] = {i.lower() for (i,) in db.query(User.identifier)}
        self.emails: Set[str] = {e.lower() for (e,) in db.query(User.email) if e}
        self.course_codes: Set[str] = {c.upper() for (c,) in db.query(Course.code)}
        self.room_names: Set[str] = {n.lower() for (n,) in db.query(Room.name)}
        self.seen: Dict[str, Set[str]] = {}

    def duplicate_in_file(self, bucket: str, value: str) -> bool:
        seen = self.seen.setdefault(bucket, set())
        if value in seen:
            return True
        seen.add(value)
        return False


def _err(errors: RowErrors, column: Optional[str], message: str) -> None:
    errors.append({"column": column, "message": message})


def _required(row: Dict[str, str], col: str, errors: RowErrors) -> str:
    value = row.get(col, "").strip()
    if not value:
        _err(errors, col, f"{col} is required")
    return value


def _int(row: Dict[str, str], col: str, lo: int, hi: int, errors: RowErrors, required: bool = True) -> Optional[int]:
    raw = row.get(col, "").strip()
    if not raw:
        if required:
            _err(errors, col, f"{col} is required")
        return None
    try:
        number = float(raw)
        if number != int(number):
            raise ValueError
        value = int(number)
    except ValueError:
        _err(errors, col, f"{col} must be a whole number (got '{raw}')")
        return None
    if not lo <= value <= hi:
        _err(errors, col, f"{col} must be between {lo} and {hi}")
        return None
    return value


def _email(row: Dict[str, str], errors: RowErrors) -> str:
    raw = _required(row, "email", errors)
    if not raw:
        return ""
    try:
        return validate_email(raw, check_deliverability=False).normalized
    except EmailNotValidError:
        _err(errors, "email", f"'{raw}' is not a valid email address")
        return ""


def _department(ctx: Context, row: Dict[str, str], errors: RowErrors) -> Optional[Department]:
    raw = _required(row, "department_code", errors)
    if not raw:
        return None
    dept = ctx.departments.get(raw.lower())
    if dept is None:
        _err(errors, "department_code", f"Unknown department '{raw}'")
    return dept


def _section(ctx: Context, row: Dict[str, str], dept: Optional[Department], semester: Optional[int],
             errors: RowErrors) -> Optional[Section]:
    name = row.get("section_name", "").strip()
    if not name or dept is None or semester is None:
        return None
    section = ctx.db.query(Section).filter(
        Section.department_id == dept.id, Section.semester == semester, func.lower(Section.name) == name.lower()
    ).first()
    if section is None:
        _err(errors, "section_name", f"Section '{name}' does not exist for {dept.code} semester {semester}")
    return section


def _unique_user_fields(ctx: Context, identifier: str, email: str, errors: RowErrors) -> None:
    if identifier:
        if identifier.lower() in ctx.identifiers:
            _err(errors, "identifier", f"'{identifier}' already exists in the system")
        elif ctx.duplicate_in_file("identifier", identifier.lower()):
            _err(errors, "identifier", f"'{identifier}' appears more than once in this file")
    if email:
        if email.lower() in ctx.emails:
            _err(errors, "email", f"'{email}' is already registered")
        elif ctx.duplicate_in_file("email", email.lower()):
            _err(errors, "email", f"'{email}' appears more than once in this file")


def _password(row: Dict[str, str], errors: RowErrors) -> str:
    pw = row.get("password", "")
    if not pw:
        _err(errors, "password", "password is required")
    elif len(pw) < 8:
        _err(errors, "password", "password must be at least 8 characters")
    return pw


# ------------------------------------------------------------------ per-kind validators
def _validate_faculty(ctx: Context, row: Dict[str, str]) -> Tuple[RowErrors, Resolved]:
    errors: RowErrors = []
    identifier = _required(row, "identifier", errors)
    name = _required(row, "name", errors)
    email = _email(row, errors)
    dept = _department(ctx, row, errors)
    password = _password(row, errors)
    _unique_user_fields(ctx, identifier, email, errors)
    return errors, {"identifier": identifier, "name": name, "email": email, "dept": dept, "password": password,
                    "designation": row["designation"] or "Assistant Professor", "phone": row["phone"] or None,
                    "specialization": row["specialization"] or None, "cabin_room": row["cabin_room"] or None}


def _validate_students(ctx: Context, row: Dict[str, str]) -> Tuple[RowErrors, Resolved]:
    errors: RowErrors = []
    identifier = _required(row, "identifier", errors)
    name = _required(row, "name", errors)
    email = _email(row, errors)
    dept = _department(ctx, row, errors)
    semester = _int(row, "semester", 1, 16, errors)
    password = _password(row, errors)
    section = _section(ctx, row, dept, semester, errors)
    _unique_user_fields(ctx, identifier, email, errors)
    return errors, {"identifier": identifier, "name": name, "email": email, "dept": dept, "semester": semester,
                    "password": password, "section": section, "phone": row["phone"] or None}


def _validate_courses(ctx: Context, row: Dict[str, str]) -> Tuple[RowErrors, Resolved]:
    errors: RowErrors = []
    code = _required(row, "code", errors).upper()
    name = _required(row, "name", errors)
    dept = _department(ctx, row, errors)
    semester = _int(row, "semester", 1, 16, errors)
    credits = _int(row, "credits", 1, 12, errors, required=False) or 4
    fac_id = _required(row, "faculty_identifier", errors)
    faculty = None
    if fac_id:
        faculty = ctx.db.query(User).filter(func.lower(User.identifier) == fac_id.lower(), User.role == "faculty").first()
        if faculty is None:
            _err(errors, "faculty_identifier", f"No faculty member with identifier '{fac_id}'")
        elif faculty.status == "INACTIVE":
            _err(errors, "faculty_identifier", f"{faculty.name} is deactivated")
    section = _section(ctx, row, dept, semester, errors)
    if code:
        if code in ctx.course_codes:
            _err(errors, "code", f"Course code '{code}' already exists")
        elif ctx.duplicate_in_file("course", code):
            _err(errors, "code", f"Course code '{code}' appears more than once in this file")
    return errors, {"code": code, "name": name, "dept": dept, "semester": semester, "credits": credits,
                    "faculty": faculty, "section": section, "description": row["description"] or None}


def _validate_rooms(ctx: Context, row: Dict[str, str]) -> Tuple[RowErrors, Resolved]:
    errors: RowErrors = []
    name = _required(row, "name", errors)
    capacity = _int(row, "capacity", 1, 2000, errors)
    room_type = _required(row, "room_type", errors).upper()
    if room_type and room_type not in ("LECTURE", "LAB"):
        _err(errors, "room_type", f"room_type must be LECTURE or LAB (got '{row['room_type']}')")
    if name:
        if name.lower() in ctx.room_names:
            _err(errors, "name", f"Room '{name}' already exists")
        elif ctx.duplicate_in_file("room", name.lower()):
            _err(errors, "name", f"Room '{name}' appears more than once in this file")
    return errors, {"name": name, "capacity": capacity, "room_type": room_type, "building": row["building"] or None}


VALIDATORS: Dict[str, Callable[[Context, Dict[str, str]], Tuple[RowErrors, Resolved]]] = {
    "faculty": _validate_faculty, "students": _validate_students,
    "courses": _validate_courses, "rooms": _validate_rooms,
}


def validate_rows(db: Session, kind: str, rows: List[Tuple[int, Dict[str, str]]]) -> List[Tuple[RowErrors, Resolved]]:
    ctx = Context(db)
    return [VALIDATORS[kind](ctx, data) for _, data in rows]


def stage_rows(db: Session, kind: str, parsed: List[Tuple[int, Dict[str, str]]]) -> List[Dict[str, Any]]:
    results = validate_rows(db, kind, parsed)
    return [{"row": rn, "data": data, "errors": errs} for (rn, data), (errs, _) in zip(parsed, results)]


def mask_secrets(data: Dict[str, str]) -> Dict[str, str]:
    return {k: ("••••••" if k in SECRET_COLUMNS and v else v) for k, v in data.items()}


# ------------------------------------------------------------------ commit
def commit_rows(db: Session, kind: str, staged: List[Dict[str, Any]]) -> int:
    """Create all rows. The caller commits (or rolls back) the surrounding transaction."""
    parsed = [(r["row"], r["data"]) for r in staged]
    results = validate_rows(db, kind, parsed)  # re-check against the current database
    problems = sum(1 for errs, _ in results if errs)
    if problems:
        raise HTTPException(status_code=409, detail=f"{problems} rows are no longer valid (data changed since upload). "
                                                    f"Re-upload the file.")
    resolved = [res for _, res in results]
    touched_sections: Dict[int, Section] = {}

    if kind == "faculty":
        for r in resolved:
            db.add(User(identifier=r["identifier"], email=r["email"], name=r["name"], role="faculty",
                        hashed_password=get_password_hash(r["password"], rounds=10),
                        department=r["dept"].name, department_id=r["dept"].id, designation=r["designation"],
                        phone=r["phone"], specialization=r["specialization"], cabin_room=r["cabin_room"],
                        status="ACTIVE"))
    elif kind == "students":
        for r in resolved:
            sec: Optional[Section] = r["section"]
            db.add(User(identifier=r["identifier"], email=r["email"], name=r["name"], role="student",
                        hashed_password=get_password_hash(r["password"], rounds=10),
                        department=r["dept"].name, department_id=r["dept"].id, semester=r["semester"],
                        section_id=sec.id if sec else None, phone=r["phone"], status="ACTIVE"))
            if sec:
                touched_sections[sec.id] = sec
    elif kind == "courses":
        for r in resolved:
            sec = r["section"]
            course = Course(code=r["code"], name=r["name"], department=r["dept"].name, department_id=r["dept"].id,
                            semester=r["semester"], credits=r["credits"], faculty_id=r["faculty"].id,
                            section=sec.name if sec else "Sec-A", section_id=sec.id if sec else None,
                            description=r["description"])
            db.add(course)
            if sec:
                db.flush()
                db.add(CourseOffering(course_id=course.id, section_id=sec.id, faculty_id=r["faculty"].id,
                                      weekly_hours=r["credits"], session_type="LECTURE", lab_block_size=1))
    elif kind == "rooms":
        for r in resolved:
            db.add(Room(name=r["name"], capacity=r["capacity"], room_type=r["room_type"], building=r["building"]))

    db.flush()
    for sec in touched_sections.values():
        sync_section_strength(db, sec)
    return len(resolved)
