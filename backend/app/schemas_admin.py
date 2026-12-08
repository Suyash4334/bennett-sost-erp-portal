"""Pydantic schemas for the A2 admin APIs (kept apart from the older schemas.py)."""
import re
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

RoomType = Literal["LECTURE", "LAB"]
SessionType = Literal["LECTURE", "LAB", "TUTORIAL"]
UserStatus = Literal["ACTIVE", "ON_LEAVE", "INACTIVE"]

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _clean(value: Optional[str]) -> Optional[str]:
    return value.strip() if isinstance(value, str) else value


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------ departments / programs
class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=1, max_length=20)

    @field_validator("name", "code")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.upper()


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    code: Optional[str] = Field(default=None, min_length=1, max_length=20)


class DepartmentOut(ORMModel):
    id: int
    name: str
    code: str
    is_demo: bool
    faculty_count: int = 0
    student_count: int = 0
    section_count: int = 0


class ProgramIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    department_id: int
    duration_semesters: int = Field(default=8, ge=1, le=16)


class ProgramUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    duration_semesters: Optional[int] = Field(default=None, ge=1, le=16)


class ProgramOut(ORMModel):
    id: int
    name: str
    department_id: int
    department_name: str
    duration_semesters: int


# ------------------------------------------------------------ faculty
class FacultyIn(BaseModel):
    identifier: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    department_id: int
    designation: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=20)
    specialization: Optional[str] = Field(default=None, max_length=255)
    cabin_room: Optional[str] = Field(default=None, max_length=100)

    @field_validator("identifier", "name")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class FacultyUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    email: Optional[EmailStr] = None
    department_id: Optional[int] = None
    designation: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=20)
    specialization: Optional[str] = Field(default=None, max_length=255)
    cabin_room: Optional[str] = Field(default=None, max_length=100)
    status: Optional[UserStatus] = None


class FacultyOut(BaseModel):
    id: int
    identifier: str
    name: str
    email: str
    department_id: Optional[int]
    department: str
    designation: Optional[str]
    phone: Optional[str]
    specialization: Optional[str]
    cabin_room: Optional[str]
    status: str
    weekly_hours: int
    active_courses: int


class WorkloadOffering(BaseModel):
    offering_id: int
    course_code: str
    course_name: str
    section_label: str
    session_type: str
    weekly_hours: int
    students: int


class FacultyWorkloadDetail(BaseModel):
    faculty_id: int
    name: str
    offerings: List[WorkloadOffering]
    total_weekly_hours: int
    max_hours_per_week: int
    max_hours_per_day: Optional[int]
    total_students: int
    pending_grading: int
    unavailable_periods: int
    overloaded: bool


# ------------------------------------------------------------ students
class StudentOut(BaseModel):
    id: int
    identifier: str
    name: str
    email: str
    department_id: Optional[int]
    department: str
    semester: Optional[int]
    section_id: Optional[int]
    section_label: Optional[str]
    phone: Optional[str]
    status: str


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    semester: Optional[int] = Field(default=None, ge=1, le=16)
    department_id: Optional[int] = None
    status: Optional[UserStatus] = None
    # Distinguish "not sent" from "null" (= remove from section) with model_fields_set
    section_id: Optional[int] = None


class CourseAttendanceSummary(BaseModel):
    course_code: str
    course_name: str
    held: int
    attended: int
    percentage: float
    below_threshold: bool


class CoursePerformanceSummary(BaseModel):
    course_code: str
    graded_items: int
    average_percentage: Optional[float]


class StudentSummary(BaseModel):
    student_id: int
    attendance_threshold: float
    overall_attendance: Optional[float]
    attendance: List[CourseAttendanceSummary]
    performance: List[CoursePerformanceSummary]
    overall_average: Optional[float]


# ------------------------------------------------------------ sections
class SectionIn(BaseModel):
    program_id: int
    semester: int = Field(ge=1, le=16)
    name: str = Field(min_length=1, max_length=50)
    student_strength: int = Field(default=0, ge=0, le=1000)

    @field_validator("name")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class SectionUpdate(BaseModel):
    semester: Optional[int] = Field(default=None, ge=1, le=16)
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    student_strength: Optional[int] = Field(default=None, ge=0, le=1000)


class SectionOut(BaseModel):
    id: int
    program_id: int
    program_name: str
    department_id: int
    department_name: str
    semester: int
    name: str
    label: str
    student_strength: int
    assigned_students: int
    is_demo: bool


class AssignStudentsIn(BaseModel):
    student_ids: List[int] = Field(min_length=1, max_length=1000)


# ------------------------------------------------------------ courses / offerings
class CourseAdminIn(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    name: str = Field(min_length=1, max_length=150)
    department_id: int
    semester: int = Field(ge=1, le=16)
    credits: int = Field(default=4, ge=1, le=12)
    faculty_id: int
    section_id: Optional[int] = None
    description: Optional[str] = None

    @field_validator("code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.strip().upper()


class CourseAdminUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=2, max_length=20)
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    department_id: Optional[int] = None
    semester: Optional[int] = Field(default=None, ge=1, le=16)
    credits: Optional[int] = Field(default=None, ge=1, le=12)
    faculty_id: Optional[int] = None
    section_id: Optional[int] = None
    description: Optional[str] = None


class CourseAdminOut(BaseModel):
    id: int
    code: str
    name: str
    department_id: Optional[int]
    department: str
    semester: int
    credits: int
    faculty_id: int
    faculty_name: str
    section_id: Optional[int]
    section_label: Optional[str]
    description: Optional[str]
    offerings_count: int
    enrolled_students: int


class OfferingIn(BaseModel):
    course_id: int
    section_id: int
    faculty_id: int
    weekly_hours: int = Field(ge=1, le=40)
    session_type: SessionType = "LECTURE"
    lab_block_size: int = Field(default=1, ge=1, le=6)


class OfferingUpdate(BaseModel):
    faculty_id: Optional[int] = None
    weekly_hours: Optional[int] = Field(default=None, ge=1, le=40)
    session_type: Optional[SessionType] = None
    lab_block_size: Optional[int] = Field(default=None, ge=1, le=6)


class OfferingOut(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_name: str
    section_id: int
    section_label: str
    faculty_id: int
    faculty_name: str
    weekly_hours: int
    session_type: str
    lab_block_size: int
    is_demo: bool


# ------------------------------------------------------------ rooms / periods
class RoomIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    building: Optional[str] = Field(default=None, max_length=100)
    capacity: int = Field(gt=0, le=2000)
    room_type: RoomType = "LECTURE"

    @field_validator("name")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class RoomUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    building: Optional[str] = Field(default=None, max_length=100)
    capacity: Optional[int] = Field(default=None, gt=0, le=2000)
    room_type: Optional[RoomType] = None


class RoomOut(ORMModel):
    id: int
    name: str
    building: Optional[str]
    capacity: int
    room_type: str
    is_demo: bool


class PeriodIn(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    period_no: int = Field(ge=1, le=20)
    start_time: str
    end_time: str

    @field_validator("start_time", "end_time")
    @classmethod
    def check_time(cls, v: str) -> str:
        if not _TIME_RE.match(v):
            raise ValueError("Time must be HH:MM in 24-hour format")
        return v


class PeriodUpdate(BaseModel):
    start_time: Optional[str] = None
    end_time: Optional[str] = None

    @field_validator("start_time", "end_time")
    @classmethod
    def check_time(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not _TIME_RE.match(v):
            raise ValueError("Time must be HH:MM in 24-hour format")
        return v


class PeriodOut(ORMModel):
    id: int
    day_of_week: int
    period_no: int
    start_time: str
    end_time: str


class PeriodBreak(BaseModel):
    after_period: int = Field(ge=1, le=20)
    minutes: int = Field(ge=5, le=240)


class PeriodGenerateIn(BaseModel):
    """Create a whole week grid at once, replacing the existing periods."""
    days: List[int] = Field(min_length=1, max_length=7)
    first_start: str
    period_minutes: int = Field(ge=20, le=180)
    count: int = Field(ge=1, le=12)
    breaks: List[PeriodBreak] = []

    @field_validator("first_start")
    @classmethod
    def check_time(cls, v: str) -> str:
        if not _TIME_RE.match(v):
            raise ValueError("Time must be HH:MM in 24-hour format")
        return v

    @field_validator("days")
    @classmethod
    def check_days(cls, v: List[int]) -> List[int]:
        if any(d < 0 or d > 6 for d in v):
            raise ValueError("Days must be 0 (Monday) to 6 (Sunday)")
        return sorted(set(v))


# ------------------------------------------------------------ imports / audit
class ImportRowError(BaseModel):
    column: Optional[str]
    message: str


class ImportRowOut(BaseModel):
    row: int
    data: Dict[str, str]
    errors: List[ImportRowError]


class ImportBatchOut(ORMModel):
    id: int
    kind: str
    filename: str
    status: str
    total_rows: int
    valid_rows: int
    error_count: int
    created_by: int
    created_by_name: str = ""
    created_at: str
    committed_at: Optional[str] = None
    committed_rows: Optional[int] = None


class ImportBatchDetail(ImportBatchOut):
    columns: List[str]
    rows: List[ImportRowOut]


class AuditLogOut(BaseModel):
    id: int
    actor_id: Optional[int]
    actor_name: str
    action: str
    entity_type: str
    entity_id: Optional[int]
    summary: str
    created_at: str
