"""What each import file looks like. Add a new kind here, then add a validator + committer."""
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class Col:
    name: str
    required: bool
    help: str


@dataclass(frozen=True)
class ImportSpec:
    kind: str
    label: str
    columns: Tuple[Col, ...]

    @property
    def names(self) -> List[str]:
        return [c.name for c in self.columns]

    @property
    def required_names(self) -> List[str]:
        return [c.name for c in self.columns if c.required]


SPECS: Dict[str, ImportSpec] = {
    "faculty": ImportSpec("faculty", "Faculty", (
        Col("identifier", True, "Unique faculty ID, e.g. FAC-CS-101"),
        Col("name", True, "Full name"),
        Col("email", True, "Unique email address"),
        Col("department_code", True, "Department code (or exact name) that already exists, e.g. CSE"),
        Col("password", True, "Initial password, at least 8 characters"),
        Col("designation", False, "e.g. Assistant Professor"),
        Col("phone", False, "Contact number"),
        Col("specialization", False, "Areas of expertise"),
        Col("cabin_room", False, "Office / cabin"),
    )),
    "students": ImportSpec("students", "Students", (
        Col("identifier", True, "Unique roll number, e.g. 24CS101"),
        Col("name", True, "Full name"),
        Col("email", True, "Unique email address"),
        Col("department_code", True, "Department code (or exact name) that already exists"),
        Col("semester", True, "Current semester, 1-16"),
        Col("password", True, "Initial password, at least 8 characters"),
        Col("section_name", False, "Existing section name for that department and semester, e.g. Sec-A"),
        Col("phone", False, "Contact number"),
    )),
    "courses": ImportSpec("courses", "Courses", (
        Col("code", True, "Unique course code, e.g. CS601"),
        Col("name", True, "Course title"),
        Col("department_code", True, "Department code (or exact name) that already exists"),
        Col("semester", True, "Semester, 1-16"),
        Col("faculty_identifier", True, "Identifier of an active faculty member"),
        Col("credits", False, "1-12, default 4"),
        Col("section_name", False, "Existing section name for that department and semester"),
        Col("description", False, "Short description"),
    )),
    "rooms": ImportSpec("rooms", "Rooms", (
        Col("name", True, "Unique room name, e.g. LH-301"),
        Col("capacity", True, "Number of seats, a positive whole number"),
        Col("room_type", True, "LECTURE or LAB"),
        Col("building", False, "Building / block"),
    )),
}

MAX_ROWS = 1000
MAX_FILE_BYTES = 2 * 1024 * 1024
