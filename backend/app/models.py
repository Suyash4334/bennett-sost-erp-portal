import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Float, JSON,
    UniqueConstraint, CheckConstraint,
)
from sqlalchemy.orm import relationship
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    identifier = Column(String(50), unique=True, index=True) # Roll No (e.g. 22CS104) or Faculty ID (FAC-CS-042) or Admin (ADMIN-01)
    email = Column(String(100), unique=True, index=True)
    hashed_password = Column(String(255))
    name = Column(String(100), nullable=False)
    role = Column(String(20), nullable=False) # "student", "faculty", "admin"
    department = Column(String(100), nullable=False)
    designation = Column(String(100), nullable=True) # e.g. "Professor & Head of Dept" or "B.Tech CSE - 5th Sem"
    cabin_room = Column(String(100), nullable=True) # e.g. "Cabin 304, Block-B"
    phone = Column(String(20), nullable=True)
    specialization = Column(String(255), nullable=True) # e.g. "Machine Learning, Distributed Systems"
    avatar_url = Column(String(255), nullable=True)
    cgpa_or_experience = Column(String(50), nullable=True) # "8.92 CGPA" or "15+ Years Exp"
    semester = Column(Integer, nullable=True) # For students (1-8)
    academic_year = Column(Integer, nullable=True, index=True) # For students (1-4)
    batch = Column(String(20), nullable=True, index=True) # e.g. "Y1-B01" .. "Y4-B10"
    status = Column(String(20), default="ACTIVE") # "ACTIVE", "ON_LEAVE", "INACTIVE"
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    # A1: relational links. The string `department` above stays for now (legacy readers).
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=True, index=True)  # students only

    department_ref = relationship("Department", foreign_keys=[department_id])
    section = relationship("Section", foreign_keys=[section_id], back_populates="students")

    # Relationships
    slots = relationship("Slot", back_populates="faculty", cascade="all, delete-orphan", foreign_keys="Slot.faculty_id")
    student_appointments = relationship("Appointment", back_populates="student", foreign_keys="Appointment.student_id")
    faculty_appointments = relationship("Appointment", back_populates="faculty", foreign_keys="Appointment.faculty_id")


class Slot(Base):
    __tablename__ = "slots"

    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    day_of_week = Column(String(20), nullable=False) # Monday, Tuesday, etc.
    start_time = Column(String(20), nullable=False) # "10:00 AM"
    end_time = Column(String(20), nullable=False) # "11:00 AM"
    venue = Column(String(100), default="Faculty Cabin")
    max_students = Column(Integer, default=3)
    is_active = Column(Boolean, default=True)

    faculty = relationship("User", back_populates="slots", foreign_keys=[faculty_id])
    appointments = relationship("Appointment", back_populates="slot")


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    appointment_code = Column(String(30), unique=True, index=True) # e.g. "APP-2026-8921"
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    slot_id = Column(Integer, ForeignKey("slots.id"), nullable=True)
    
    date = Column(String(20), nullable=False) # YYYY-MM-DD
    time_slot = Column(String(50), nullable=False) # "10:00 AM - 10:30 AM"
    purpose_category = Column(String(100), nullable=False) # "Project Guidance", "Doubt Clarification", etc.
    purpose_details = Column(Text, nullable=False)
    urgency = Column(String(20), default="NORMAL") # "NORMAL", "URGENT", "HIGH"
    meeting_mode = Column(String(20), default="CABIN") # "CABIN", "ONLINE", "LAB"
    status = Column(String(20), default="PENDING") # "PENDING", "APPROVED", "REJECTED", "COMPLETED", "CANCELLED"
    faculty_remarks = Column(Text, nullable=True)
    cabin_or_link = Column(String(255), nullable=True)
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    student = relationship("User", back_populates="student_appointments", foreign_keys=[student_id])
    faculty = relationship("User", back_populates="faculty_appointments", foreign_keys=[faculty_id])
    slot = relationship("Slot", back_populates="appointments")


class Notice(Base):
    __tablename__ = "notices"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(50), default="ACADEMIC") # "ACADEMIC", "EXAM", "FACULTY", "URGENT"
    date = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    posted_by = Column(String(100), default="Dean Office / ERP Admin")
    is_pinned = Column(Boolean, default=False)
    target_role = Column(String(20), default="ALL") # "ALL", "FACULTY", "STUDENT"
    department = Column(String(100), default="All Departments")
    target_year = Column(Integer, nullable=True) # Optional: 1, 2, 3, 4
    target_batch = Column(String(50), nullable=True) # Optional: e.g. "Y1-B01" or "All Batches"
    author_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    author = relationship("User", foreign_keys=[author_id])


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, index=True) # e.g. "CS501"
    name = Column(String(150), nullable=False) # e.g. "Advanced Operating Systems"
    department = Column(String(100), nullable=False)
    semester = Column(Integer, nullable=False) # 6
    academic_year = Column(Integer, nullable=True, index=True) # 1..4
    credits = Column(Integer, default=4)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    section = Column(String(20), default="Sec-A")
    description = Column(Text, nullable=True)
    # A1: relational links (legacy `department` / `section` strings are kept for now).
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=True, index=True)

    department_ref = relationship("Department", foreign_keys=[department_id])
    section_ref = relationship("Section", foreign_keys=[section_id])
    faculty = relationship("User", foreign_keys=[faculty_id])
    enrollments = relationship("CourseEnrollment", back_populates="course", cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="course", cascade="all, delete-orphan")
    assignments = relationship("Assignment", back_populates="course", cascade="all, delete-orphan")
    assessments = relationship("Assessment", back_populates="course", cascade="all, delete-orphan")


class CourseEnrollment(Base):
    __tablename__ = "course_enrollments"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    enrolled_at = Column(DateTime, default=datetime.datetime.utcnow)

    course = relationship("Course", back_populates="enrollments")
    student = relationship("User", foreign_keys=[student_id])


class ScheduleItem(Base):
    __tablename__ = "schedule_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False) # faculty or student
    day_of_week = Column(String(20), nullable=False) # "Monday", "Tuesday", etc.
    start_time = Column(String(20), nullable=False) # "09:00 AM"
    end_time = Column(String(20), nullable=False) # "10:00 AM"
    course_code = Column(String(20), nullable=False) # "CS501"
    subject_name = Column(String(150), nullable=False) # "Operating Systems"
    venue = Column(String(100), nullable=False) # "LH-204"
    session_type = Column(String(30), default="LECTURE") # "LECTURE", "LAB", "OFFICE_HOURS", "TUTORIAL"
    batch = Column(String(50), nullable=True) # "B.Tech CSE - Sec A"

    user = relationship("User", foreign_keys=[user_id])


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(String(20), nullable=False) # YYYY-MM-DD
    session_title = Column(String(150), default="Regular Lecture")
    time_slot = Column(String(50), nullable=True) # "09:00 AM - 10:00 AM"
    status = Column(String(20), nullable=False) # "PRESENT", "ABSENT", "LATE"
    remarks = Column(String(255), nullable=True)
    marked_at = Column(DateTime, default=datetime.datetime.utcnow)

    course = relationship("Course", back_populates="attendance_records")
    faculty = relationship("User", foreign_keys=[faculty_id])
    student = relationship("User", foreign_keys=[student_id])


class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    instructions = Column(Text, nullable=True)
    due_date = Column(String(30), nullable=False) # YYYY-MM-DD HH:MM
    total_marks = Column(Integer, default=50)
    submission_format = Column(String(100), default="PDF Document (.pdf)")
    attachment_hint = Column(String(255), nullable=True)
    reference_file_name = Column(String(255), nullable=True)
    reference_storage_key = Column(String(255), nullable=True)
    reference_file_size = Column(Integer, nullable=True)
    reference_mime_type = Column(String(100), nullable=True)
    allow_resubmission = Column(Boolean, default=True, nullable=False)
    max_file_size_mb = Column(Integer, default=10, nullable=False)
    academic_year = Column(String(30), default="3rd Year", nullable=True) # "1st Year", "2nd Year", "3rd Year", "4th Year"
    target_section = Column(String(50), default="Sec-A", nullable=True) # "Sec-A", "Sec-B", "Sec-C", "All Sections"
    target_batch = Column(String(50), default="All Batches", nullable=True) # "All Batches" or "Y1-B01".."Y4-B10"
    student_group = Column(String(80), default="All Students", nullable=True) # "All Students", "Lab Batch G1", "Lab Batch G2", "Honors / Project Group"
    allowed_formats = Column(String(255), default="PDF", nullable=True) # Comma-separated formats e.g. "PDF,DOC,DOCX,ZIP,PPT,PPTX,IMAGES,CODE" or "ANY"
    allow_multiple_files = Column(Boolean, default=False, nullable=False)
    max_files = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    course = relationship("Course", back_populates="assignments")
    faculty = relationship("User", foreign_keys=[faculty_id])
    submissions = relationship("Submission", back_populates="assignment", cascade="all, delete-orphan")


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    submission_text = Column(Text, nullable=True)
    attachment_name = Column(String(255), nullable=True)
    attachment_url = Column(String(255), nullable=True)
    file_storage_key = Column(String(255), nullable=True)
    original_filename = Column(String(255), nullable=True)
    file_size = Column(Integer, nullable=True)
    mime_type = Column(String(100), nullable=True)
    file_sha256 = Column(String(64), nullable=True)
    version = Column(Integer, default=1, nullable=False)
    is_late = Column(Boolean, default=False, nullable=False)
    submission_history = Column(JSON, nullable=True)
    submitted_files = Column(JSON, nullable=True) # List of [{"index": 0, "original_filename": ..., "storage_key": ..., "file_size": ..., "mime_type": ..., "sha256": ...}]
    status = Column(String(30), default="SUBMITTED") # "PENDING", "SUBMITTED", "LATE", "UNDER_REVIEW", "GRADED", "EVALUATED", "RESUBMISSION_REQUIRED"
    marks_awarded = Column(Integer, nullable=True)
    faculty_feedback = Column(Text, nullable=True)
    evaluated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    submitted_at = Column(DateTime, default=datetime.datetime.utcnow)
    graded_at = Column(DateTime, nullable=True)

    assignment = relationship("Assignment", back_populates="submissions")
    student = relationship("User", foreign_keys=[student_id])
    evaluator = relationship("User", foreign_keys=[evaluated_by])

    __table_args__ = (
        UniqueConstraint("assignment_id", "student_id", name="uq_submission_assignment_student"),
    )


class CommunicationMessage(Base):
    __tablename__ = "communication_messages"

    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=True) # Null if broadcast
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=True)
    subject = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    message_type = Column(String(30), default="DIRECT_QUERY") # "DIRECT_QUERY", "ANNOUNCEMENT", "DOUBT_CLEARANCE"
    parent_id = Column(Integer, ForeignKey("communication_messages.id"), nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    sender = relationship("User", foreign_keys=[sender_id])
    receiver = relationship("User", foreign_keys=[receiver_id])
    course = relationship("Course", foreign_keys=[course_id])


class FacultyAttendance(Base):
    __tablename__ = "faculty_attendance"

    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(String(20), nullable=False, index=True) # YYYY-MM-DD
    check_in_time = Column(String(30), nullable=True) # "08:55 AM"
    check_out_time = Column(String(30), nullable=True) # "05:15 PM"
    status = Column(String(30), default="PRESENT") # "PRESENT", "HALF_DAY", "ON_LEAVE", "ON_DUTY", "ABSENT"
    work_mode = Column(String(30), default="IN_CAMPUS") # "IN_CAMPUS", "WORK_FROM_HOME", "FIELD_DUTY", "CONFERENCE"
    location_or_cabin = Column(String(100), nullable=True)
    work_summary = Column(Text, nullable=True)
    working_hours = Column(Float, default=0.0)
    is_regularized = Column(Boolean, default=False)
    marked_by_admin = Column(Boolean, default=False)
    remarks = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    faculty = relationship("User", foreign_keys=[faculty_id])


class FacultyLeave(Base):
    __tablename__ = "faculty_leaves"

    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    leave_type = Column(String(50), nullable=False) # "CASUAL_LEAVE", "MEDICAL_LEAVE", "EARNED_LEAVE", "DUTY_LEAVE_OD", "ACADEMIC_LEAVE"
    start_date = Column(String(20), nullable=False) # YYYY-MM-DD
    end_date = Column(String(20), nullable=False) # YYYY-MM-DD
    total_days = Column(Float, default=1.0)
    reason = Column(Text, nullable=False)
    status = Column(String(20), default="PENDING") # "PENDING", "APPROVED", "REJECTED", "CANCELLED"
    applied_at = Column(DateTime, default=datetime.datetime.utcnow)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    admin_remarks = Column(String(255), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    faculty = relationship("User", foreign_keys=[faculty_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    assessment_type = Column(String(50), default="ASSIGNMENT") # "ASSIGNMENT", "QUIZ", "MID_TERM", "FINAL_EXAM", "LAB_VIVA", "PROJECT"
    max_marks = Column(Float, default=100.0)
    weightage_percent = Column(Float, default=20.0)
    date = Column(String(30), nullable=False) # YYYY-MM-DD
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    course = relationship("Course", back_populates="assessments")
    faculty = relationship("User", foreign_keys=[faculty_id])
    grades = relationship("GradeRecord", back_populates="assessment", cascade="all, delete-orphan")


class GradeRecord(Base):
    __tablename__ = "grade_records"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    marks_obtained = Column(Float, nullable=True)
    letter_grade = Column(String(10), nullable=True) # "A+", "A", "B+", "B", "C", "F"
    percentage = Column(Float, nullable=True)
    feedback = Column(Text, nullable=True)
    status = Column(String(20), default="GRADED") # "GRADED", "PENDING", "EXEMPT", "ABSENT"
    graded_at = Column(DateTime, default=datetime.datetime.utcnow)

    assessment = relationship("Assessment", back_populates="grades")
    student = relationship("User", foreign_keys=[student_id])


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(50), default="SYSTEM") # "APPOINTMENT", "ATTENDANCE_WARNING", "ASSIGNMENT", "GRADE", "COMMUNICATION", "SYSTEM"
    link_tab = Column(String(50), nullable=True)
    is_read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id])


class AcademicEvent(Base):
    __tablename__ = "academic_events"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    event_type = Column(String(50), default="INSTITUTIONAL") # "EXAM", "HOLIDAY", "SEMINAR", "DEADLINE", "MEETING", "INSTITUTIONAL"
    start_date = Column(String(30), nullable=False) # YYYY-MM-DD
    end_date = Column(String(30), nullable=False)
    venue = Column(String(150), nullable=True)
    description = Column(Text, nullable=True)
    department = Column(String(100), default="All Departments")
    target_role = Column(String(20), default="ALL") # "ALL", "FACULTY", "STUDENT"
    created_at = Column(DateTime, default=datetime.datetime.utcnow)





# ======================= A1: ACADEMIC STRUCTURE =======================
# `is_demo` marks rows created by the demo seed so they can be told apart from real data.

ROOM_TYPES = ("LECTURE", "LAB")
SESSION_TYPES = ("LECTURE", "LAB", "TUTORIAL")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)  # e.g. "CSE"
    is_demo = Column(Boolean, default=False, nullable=False)

    programs = relationship("Program", back_populates="department", cascade="all, delete-orphan")


class Program(Base):
    """A degree programme / batch, e.g. "B.Tech CSE"."""
    __tablename__ = "programs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    duration_semesters = Column(Integer, nullable=False, default=8)
    is_demo = Column(Boolean, default=False, nullable=False)

    department = relationship("Department", back_populates="programs")
    sections = relationship("Section", back_populates="program", cascade="all, delete-orphan")

    __table_args__ = (UniqueConstraint("department_id", "name", name="uq_program_dept_name"),)


class Section(Base):
    __tablename__ = "sections"

    id = Column(Integer, primary_key=True, index=True)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False, index=True)
    semester = Column(Integer, nullable=False)
    name = Column(String(50), nullable=False)  # e.g. "Sec-A"
    student_strength = Column(Integer, nullable=False, default=0)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    is_demo = Column(Boolean, default=False, nullable=False)

    program = relationship("Program", back_populates="sections")
    department = relationship("Department")
    students = relationship("User", foreign_keys="User.section_id", back_populates="section")

    __table_args__ = (UniqueConstraint("program_id", "semester", "name", name="uq_section_program_sem_name"),)


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)  # e.g. "LH-204"
    building = Column(String(100), nullable=True)
    capacity = Column(Integer, nullable=False)
    room_type = Column(String(20), nullable=False, default="LECTURE")  # LECTURE | LAB
    is_demo = Column(Boolean, default=False, nullable=False)

    __table_args__ = (
        CheckConstraint("room_type IN ('LECTURE', 'LAB')", name="ck_room_type"),
        CheckConstraint("capacity > 0", name="ck_room_capacity_positive"),
    )


class TimetablePeriod(Base):
    """One teaching period in the weekly grid (admin-configurable).

    day_of_week: 0 = Monday ... 6 = Sunday. Times are 24h "HH:MM" strings.
    """
    __tablename__ = "timetable_periods"

    id = Column(Integer, primary_key=True, index=True)
    day_of_week = Column(Integer, nullable=False)
    period_no = Column(Integer, nullable=False)
    start_time = Column(String(5), nullable=False)
    end_time = Column(String(5), nullable=False)

    __table_args__ = (
        UniqueConstraint("day_of_week", "period_no", name="uq_period_day_no"),
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_period_day_range"),
    )


class CourseOffering(Base):
    """A course taught to one section by one faculty member (the scheduler's unit of work)."""
    __tablename__ = "course_offerings"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=False, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    weekly_hours = Column(Integer, nullable=False, default=3)
    session_type = Column(String(20), nullable=False, default="LECTURE")  # LECTURE | LAB | TUTORIAL
    lab_block_size = Column(Integer, nullable=False, default=1)  # consecutive periods per LAB session
    is_demo = Column(Boolean, default=False, nullable=False)

    course = relationship("Course")
    section = relationship("Section")
    faculty = relationship("User", foreign_keys=[faculty_id])

    __table_args__ = (
        UniqueConstraint("course_id", "section_id", "session_type", name="uq_offering_course_section_type"),
        CheckConstraint("session_type IN ('LECTURE', 'LAB', 'TUTORIAL')", name="ck_offering_session_type"),
        CheckConstraint("weekly_hours > 0", name="ck_offering_hours_positive"),
        CheckConstraint("lab_block_size >= 1", name="ck_offering_block_positive"),
    )


class FacultyUnavailability(Base):
    __tablename__ = "faculty_unavailability"

    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    day_of_week = Column(Integer, nullable=False)
    period_no = Column(Integer, nullable=False)
    reason = Column(String(255), nullable=True)

    faculty = relationship("User", foreign_keys=[faculty_id])

    __table_args__ = (
        UniqueConstraint("faculty_id", "day_of_week", "period_no", name="uq_unavail_faculty_slot"),
    )


class FacultyPreference(Base):
    __tablename__ = "faculty_preferences"

    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    max_hours_per_day = Column(Integer, nullable=True)
    max_hours_per_week = Column(Integer, nullable=True)
    # List of {"day_of_week": int, "period_no": int} the faculty would like to teach in.
    preferred_slots = Column(JSON, nullable=True)

    faculty = relationship("User", foreign_keys=[faculty_id])


# ======================= A2: IMPORT STAGING + AUDIT LOG =======================

class ImportBatch(Base):
    """A staged bulk upload. Nothing reaches the real tables until the admin confirms."""
    __tablename__ = "import_batches"

    id = Column(Integer, primary_key=True, index=True)
    kind = Column(String(30), nullable=False)  # faculty | students | courses | rooms
    filename = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="STAGED")  # STAGED | COMMITTED | CANCELLED
    total_rows = Column(Integer, nullable=False, default=0)
    valid_rows = Column(Integer, nullable=False, default=0)
    error_count = Column(Integer, nullable=False, default=0)
    # [{"row": 2, "data": {...}, "errors": [{"column": "email", "message": "..."}]}]
    rows = Column(JSON, nullable=False, default=list)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    committed_at = Column(DateTime, nullable=True)
    committed_rows = Column(Integer, nullable=True)

    creator = relationship("User", foreign_keys=[created_by])


class AuditLog(Base):
    """Who did what, when. Written in the same transaction as the change itself."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    actor_name = Column(String(100), nullable=False)
    action = Column(String(50), nullable=False, index=True)  # e.g. FACULTY_CREATED
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(Integer, nullable=True)
    summary = Column(String(500), nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False, index=True)

    actor = relationship("User", foreign_keys=[actor_id])
