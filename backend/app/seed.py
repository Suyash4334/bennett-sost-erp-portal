"""
Bennett University — School of Science & Technology (SOST) Multi-Year ERP Seed Engine.

Populates a complete, deterministic, relational academic dataset across Years 1–4:
  - 1 Super-Admin (ADMIN-01)
  - 10 SOST Faculty Members (FAC-CS-042, FAC-CS-109, FAC-EC-028, FAC-ME-015, FAC-IT-067 + 5 SOST track faculty)
  - 4 Academic Years & 40 Batches (Y1-B01..Y4-B10):
      * Year 1 (B.Tech 2026): 10 batches x 10 students = 100 students (26CS1001–26CS1100) [Intact]
      * Year 2 (B.Tech 2025): 10 batches x 14 students = 140 students (25CS2001–25CS2140)
      * Year 3 (B.Tech 2024): 10 batches x 14 students = 140 students (24CS3001–24CS3140)
      * Year 4 (B.Tech 2023): 10 batches x 14 students = 140 students (23CS4001–23CS4140)
      * Total: 520 Students with 100% distinct Indian names (zero duplicates across all years/batches)
  - 12 Year-Specific SOST Subjects (3 Distinct Subjects per Year):
      * Year 1 (3): CS101, MA101, CS102
      * Year 2 (3): CS201, CS202, CS203
      * Year 3 (3): CS301, CS302, CS303
      * Year 4 (3): CS401, CS402, CS491
  - 1,560 Enrollments, 18,720 Multi-Week Attendance Logs (Healthy >=78%, Borderline 75-78%, Shortage <75%)
  - 24 Subject-wise Assignments (2 per subject, single distinct file format each) & ~2,496 Submissions
  - 36 Gradebook Assessments & 4,680 Grade Records with synced CGPA
  - Daily Timetables, 30 Office-Hour Slots, 80 Appointments, Targeted Notices, Faculty HR & Messages
"""

import datetime
import random
from typing import Dict, List, Tuple

from sqlalchemy.orm import Session

from .auth import get_password_hash
from .database import SessionLocal
from .models import (
    AcademicEvent,
    Appointment,
    Assessment,
    Assignment,
    AttendanceRecord,
    CommunicationMessage,
    Course,
    CourseEnrollment,
    Department,
    FacultyAttendance,
    FacultyLeave,
    GradeRecord,
    Notice,
    Notification,
    Program,
    ScheduleItem,
    Section,
    Slot,
    Submission,
    User,
)
from .storage import build_valid_pdf_bytes, store_pdf_bytes


# ---------------------------------------------------------------------------
# Large Indian Names Pool (100+ First Names x 60 Last Names = 6,000+ Unique Names)
# ---------------------------------------------------------------------------
FIRST_NAMES_M = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Shaurya", "Atharv", "Pranav", "Kabir", "Rohan", "Devansh",
    "Karthik", "Siddharth", "Ritvik", "Yash", "Harsh", "Manav", "Nikhil", "Dhruv",
    "Anirudh", "Varun", "Kunal", "Tanmay", "Raghav", "Abhinav", "Samarth", "Parth",
    "Akshay", "Gaurav", "Shubham", "Tushar", "Ayush", "Priyansh", "Lakshya", "Chirag",
    "Vedant", "Omkar", "Mayank", "Piyush", "Utkarsh", "Aryan", "Rishabh", "Shreyas",
    "Tejas", "Naman", "Saurabh", "Prateek", "Deepak", "Mohit", "Ankit", "Rahul",
    "Tarun", "Himanshu", "Kartikeya", "Rudra",
]

FIRST_NAMES_F = [
    "Ananya", "Diya", "Aadhya", "Saanvi", "Pari", "Myra", "Aaradhya", "Ira",
    "Anika", "Navya", "Kavya", "Riya", "Sneha", "Ishita", "Tanvi", "Meera",
    "Shruti", "Niharika", "Aditi", "Priya", "Neha", "Aishwarya", "Simran", "Pooja",
    "Kritika", "Sakshi", "Muskan", "Khushi", "Palak", "Roshni", "Divya", "Bhavna",
    "Garima", "Manya", "Vanshika", "Nandini", "Tanya", "Swati", "Komal", "Chhavi",
    "Jhanvi", "Srishti", "Pragya", "Anjali", "Radhika", "Charvi", "Lavanya", "Trisha",
    "Suhani", "Aashi", "Akanksha", "Stuti", "Rhea", "Meghna", "Sonal", "Apoorva",
    "Kirti", "Pallavi", "Vaishnavi", "Deeksha",
]

LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Patel", "Mehta", "Agarwal",
    "Joshi", "Kulkarni", "Nair", "Iyer", "Menon", "Reddy", "Rao", "Chatterjee",
    "Banerjee", "Mukherjee", "Bose", "Saxena", "Srivastava", "Tiwari", "Mishra", "Pandey",
    "Dubey", "Chauhan", "Rajput", "Thakur", "Malhotra", "Kapoor", "Khanna", "Bhatia",
    "Arora", "Sethi", "Bansal", "Garg", "Jain", "Singhal", "Goel", "Mittal",
    "Deshmukh", "Patil", "Jadhav", "Choudhary", "Yadav", "Bhardwaj", "Tripathi", "Shukla",
    "Rastogi", "Kaushik", "Kulkarni", "Sengupta", "Dutta", "Rathore", "Grover", "Tandon",
    "Chawla", "Sood", "Bhatt", "Negi",
]
# Deduplicate LAST_NAMES while preserving order
LAST_NAMES = list(dict.fromkeys(LAST_NAMES))

AVATARS_M = [
    "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1539571696357-5a69c17a67c6?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1519085360753-af0119f7cbe7?w=150&auto=format&fit=crop&q=80",
]

AVATARS_F = [
    "https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1517841905240-472988babdf9?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1524504388940-b1c1722653e1?w=150&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=150&auto=format&fit=crop&q=80",
]

BATCH_TRACKS = {
    1: "CSE Core",
    2: "CSE Core",
    3: "AI & ML",
    4: "AI & ML",
    5: "Cyber Security",
    6: "Cyber Security",
    7: "Data Science",
    8: "Data Science",
    9: "Cloud Computing",
    10: "Cloud Computing",
}

YEAR_META = {
    1: {"label": "1st Year", "cohort": "B.Tech 2026", "prefix": "26CS", "start_num": 1001, "semester": 1, "per_batch": 10},
    2: {"label": "2nd Year", "cohort": "B.Tech 2025", "prefix": "25CS", "start_num": 2001, "semester": 3, "per_batch": 14},
    3: {"label": "3rd Year", "cohort": "B.Tech 2024", "prefix": "24CS", "start_num": 3001, "semester": 5, "per_batch": 14},
    4: {"label": "4th Year", "cohort": "B.Tech 2023", "prefix": "23CS", "start_num": 4001, "semester": 7, "per_batch": 14},
}


def _letter_grade(pct: float) -> str:
    if pct >= 90:
        return "A+"
    if pct >= 82:
        return "A"
    if pct >= 74:
        return "B+"
    if pct >= 65:
        return "B"
    if pct >= 55:
        return "C"
    return "F"


def _pct_to_gpa(pct: float) -> float:
    return round(min(9.92, max(5.40, (pct / 10.0) + 0.35)), 2)


def _ensure_sost_structure(db: Session) -> Tuple[Department, Program, Dict[str, Section]]:
    """Create SOST Department, B.Tech CSE Program, and all 40 Batch Sections (Y1-B01..Y4-B10)."""
    dept = db.query(Department).filter(Department.code == "SOST-CSE").first()
    if not dept:
        dept = Department(name="School of Science & Technology (CSE)", code="SOST-CSE", is_demo=True)
        db.add(dept)
        db.flush()

    prog = (
        db.query(Program)
        .filter(Program.department_id == dept.id, Program.name == "B.Tech Computer Science & Engineering")
        .first()
    )
    if not prog:
        prog = Program(
            name="B.Tech Computer Science & Engineering",
            department_id=dept.id,
            duration_semesters=8,
            is_demo=True,
        )
        db.add(prog)
        db.flush()

    sections_by_batch: Dict[str, Section] = {}
    for year in range(1, 5):
        ym = YEAR_META[year]
        for b_idx in range(1, 11):
            batch_code = f"Y{year}-B{b_idx:02d}"
            sec = (
                db.query(Section)
                .filter(Section.program_id == prog.id, Section.semester == ym["semester"], Section.name == batch_code)
                .first()
            )
            if not sec:
                sec = Section(
                    program_id=prog.id,
                    semester=ym["semester"],
                    name=batch_code,
                    student_strength=ym["per_batch"],
                    department_id=dept.id,
                    is_demo=True,
                )
                db.add(sec)
                db.flush()
            sections_by_batch[batch_code] = sec

    return dept, prog, sections_by_batch


def seed_database():
    db: Session = SessionLocal()
    try:
        existing_students = db.query(User).filter(User.role == "student").count()
        if existing_students >= 500:
            # Already seeded with the full 520-student multi-year SOST dataset
            return

        if db.query(User).count() > 0:
            return

        print("Seeding Bennett University SOST ERP Dataset (4 Years, 40 Batches, 520 Students, 19 Subjects)...")
        rng = random.Random(20260520)
        hashed_pwd = get_password_hash("password123")
        today = datetime.date.today()

        dept, _prog, sections_by_batch = _ensure_sost_structure(db)

        # -------------------------------------------------------------------
        # 1. ADMIN & 10 SOST FACULTY MEMBERS
        # -------------------------------------------------------------------
        admin_user = User(
            identifier="ADMIN-01",
            email="admin@bennett.edu.in",
            hashed_password=hashed_pwd,
            name="Dr. Arvind Verma",
            role="admin",
            department="School of Science & Technology (SOST)",
            designation="Dean, School of Science & Technology",
            cabin_room="Executive Block-A, Suite 101",
            phone="+91 120 7199301",
            specialization="Academic Governance, Institutional Strategy & Accreditation",
            avatar_url="https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=150&auto=format&fit=crop&q=80",
            cgpa_or_experience="22+ Years Academic Leadership",
            status="ACTIVE",
            department_id=dept.id,
        )
        db.add(admin_user)

        faculty_specs = [
            {
                "identifier": "FAC-CS-042",
                "email": "rajesh.sharma@bennett.edu.in",
                "name": "Dr. Rajesh Sharma",
                "department": "Computer Science & Engineering",
                "designation": "Professor & Chair — CSE Core",
                "cabin_room": "SOST Block-A, Cabin 304",
                "phone": "+91 98101 10420",
                "specialization": "Algorithms, Operating Systems, Distributed Systems & Capstone Architecture",
                "avatar_url": "https://images.unsplash.com/photo-1560250097-0b93528c311a?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "16+ Years Experience",
            },
            {
                "identifier": "FAC-CS-109",
                "email": "anita.deshmukh@bennett.edu.in",
                "name": "Dr. Anita Deshmukh",
                "department": "AI & Machine Learning",
                "designation": "Associate Professor — AI & ML",
                "cabin_room": "SOST Block-A, Cabin 312",
                "phone": "+91 98101 10912",
                "specialization": "Artificial Intelligence, Machine Learning & Computer Vision",
                "avatar_url": "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "12+ Years Experience",
            },
            {
                "identifier": "FAC-EC-028",
                "email": "vikram.menon@bennett.edu.in",
                "name": "Prof. Vikram Menon",
                "department": "Computer Science & Engineering",
                "designation": "Professor — Architecture & Networks",
                "cabin_room": "SOST Block-B, Cabin 208",
                "phone": "+91 98101 20828",
                "specialization": "Digital Logic, Computer Networks & RISC-V Processors",
                "avatar_url": "https://images.unsplash.com/photo-1519085360753-af0119f7cbe7?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "15+ Years Experience",
            },
            {
                "identifier": "FAC-ME-015",
                "email": "suresh.kulkarni@bennett.edu.in",
                "name": "Dr. Suresh Kulkarni",
                "department": "Cloud Computing",
                "designation": "Associate Professor — Cloud & DevOps",
                "cabin_room": "SOST Block-B, Cabin 215",
                "phone": "+91 98101 21515",
                "specialization": "Cloud Computing, Kubernetes, DevOps & Microservices",
                "avatar_url": "https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "13+ Years Experience",
            },
            {
                "identifier": "FAC-IT-067",
                "email": "neha.agarwal@bennett.edu.in",
                "name": "Prof. Neha Agarwal",
                "department": "Computer Science & Engineering",
                "designation": "Assistant Professor — Foundations & Math",
                "cabin_room": "SOST Block-C, Cabin 109",
                "phone": "+91 98101 10967",
                "specialization": "Linux Systems, Discrete Mathematics & Formal Proofs",
                "avatar_url": "https://images.unsplash.com/photo-1580489944761-15a19d654956?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "8+ Years Experience",
            },
            {
                "identifier": "FAC-AI-201",
                "email": "siddharth.nair@bennett.edu.in",
                "name": "Dr. Siddharth Nair",
                "department": "AI & Machine Learning",
                "designation": "Professor — Deep Learning & Neural Nets",
                "cabin_room": "SOST Block-A, Cabin 402",
                "phone": "+91 98101 40201",
                "specialization": "Deep Learning, Transformers & Multimodal Neural Networks",
                "avatar_url": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "14+ Years Experience",
            },
            {
                "identifier": "FAC-CY-202",
                "email": "kavita.krishnan@bennett.edu.in",
                "name": "Dr. Kavita Krishnan",
                "department": "Cyber Security",
                "designation": "Associate Professor — Cyber Security",
                "cabin_room": "SOST Block-B, Cabin 318",
                "phone": "+91 98101 31802",
                "specialization": "Applied Cryptography, Cyber Defense & Penetration Testing",
                "avatar_url": "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "11+ Years Experience",
            },
            {
                "identifier": "FAC-DS-203",
                "email": "manish.tiwari@bennett.edu.in",
                "name": "Prof. Manish Tiwari",
                "department": "Data Science",
                "designation": "Assistant Professor — Database & Data Eng",
                "cabin_room": "SOST Block-C, Cabin 205",
                "phone": "+91 98101 20503",
                "specialization": "Database Management Systems, Indexing & Big Data Analytics",
                "avatar_url": "https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "9+ Years Experience",
            },
            {
                "identifier": "FAC-CL-204",
                "email": "ritu.bhardwaj@bennett.edu.in",
                "name": "Dr. Ritu Bhardwaj",
                "department": "Cloud Computing",
                "designation": "Associate Professor — Cloud Security & Forensics",
                "cabin_room": "SOST Block-C, Cabin 301",
                "phone": "+91 98101 30104",
                "specialization": "Cloud Security, Digital Forensics & Zero-Trust Architecture",
                "avatar_url": "https://images.unsplash.com/photo-1524504388940-b1c1722653e1?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "12+ Years Experience",
            },
            {
                "identifier": "FAC-SE-205",
                "email": "abhishek.chatterjee@bennett.edu.in",
                "name": "Prof. Abhishek Chatterjee",
                "department": "Computer Science & Engineering",
                "designation": "Assistant Professor — OOP & Software Design",
                "cabin_room": "SOST Block-A, Cabin 214",
                "phone": "+91 98101 21405",
                "specialization": "Object-Oriented Programming, Discrete Logic & Design Patterns",
                "avatar_url": "https://images.unsplash.com/photo-1539571696357-5a69c17a67c6?w=150&auto=format&fit=crop&q=80",
                "cgpa_or_experience": "7+ Years Experience",
            },
        ]

        faculty_map: Dict[str, User] = {}
        for spec in faculty_specs:
            fac = User(
                hashed_password=hashed_pwd,
                role="faculty",
                status="ACTIVE",
                department_id=dept.id,
                **spec,
            )
            db.add(fac)
            faculty_map[spec["identifier"]] = fac

        db.flush()

        # -------------------------------------------------------------------
        # 2. 520 SOST STUDENTS WITH 100% DISTINCT INDIAN NAMES (ZERO DUPLICATES)
        #    Year 1: 100 (10/batch) | Year 2: 140 (14/batch)
        #    Year 3: 140 (14/batch) | Year 4: 140 (14/batch)
        # -------------------------------------------------------------------
        male_combos = [(f, l) for f in FIRST_NAMES_M for l in LAST_NAMES]
        female_combos = [(f, l) for f in FIRST_NAMES_F for l in LAST_NAMES]
        rng.shuffle(male_combos)
        rng.shuffle(female_combos)
        m_cursor = 0
        f_cursor = 0

        students_by_year: Dict[int, List[User]] = {1: [], 2: [], 3: [], 4: []}
        all_students: List[User] = []
        used_emails = {admin_user.email} | {f.email for f in faculty_map.values()}
        used_names = {admin_user.name} | {f.name for f in faculty_map.values()}

        global_idx = 0
        for year in range(1, 5):
            ym = YEAR_META[year]
            per_batch = ym["per_batch"]
            roll_counter = ym["start_num"]

            for batch_num in range(1, 11):
                batch_code = f"Y{year}-B{batch_num:02d}"
                track = BATCH_TRACKS[batch_num]
                sec_obj = sections_by_batch[batch_code]

                for _s_in_batch in range(per_batch):
                    roll_no = f"{ym['prefix']}{roll_counter}"
                    roll_counter += 1

                    is_female = (global_idx % 2 == 1)
                    while True:
                        if is_female:
                            first_name, last_name = female_combos[f_cursor]
                            f_cursor += 1
                        else:
                            first_name, last_name = male_combos[m_cursor]
                            m_cursor += 1
                        full_name = f"{first_name} {last_name}"
                        if full_name not in used_names:
                            used_names.add(full_name)
                            break

                    base_email = f"{first_name.lower()}.{last_name.lower()}@bennett.edu.in"
                    if base_email in used_emails:
                        email = f"{first_name.lower()}.{last_name.lower()}.{roll_no.lower()}@bennett.edu.in"
                    else:
                        email = base_email
                    used_emails.add(email)

                    avatar = (AVATARS_F if is_female else AVATARS_M)[global_idx % 5]
                    phone = f"+91 98{100 + (year * 17 + batch_num * 3) % 899:03d} {10000 + (global_idx * 137) % 89999:05d}"

                    stu = User(
                        identifier=roll_no,
                        email=email,
                        hashed_password=hashed_pwd,
                        name=full_name,
                        role="student",
                        department=f"SOST — {track}",
                        designation=f"B.Tech CSE ({ym['label']} • {ym['cohort']})",
                        phone=phone,
                        specialization=f"Track: {track} ({batch_code})",
                        avatar_url=avatar,
                        cgpa_or_experience="8.20 CGPA",
                        semester=ym["semester"],
                        academic_year=year,
                        batch=batch_code,
                        status="ACTIVE",
                        department_id=dept.id,
                        section_id=sec_obj.id,
                    )
                    db.add(stu)
                    students_by_year[year].append(stu)
                    all_students.append(stu)
                    global_idx += 1

        db.flush()

        # -------------------------------------------------------------------
        # 3. 12 YEAR-SPECIFIC SOST COURSES (EXACT 3 PER YEAR) & 1,560 ENROLLMENTS
        # -------------------------------------------------------------------
        course_specs = [
            # Year 1 (Sem 1) — 3 Distinct Subjects
            ("CS101", "Programming Fundamentals & Python", "Computer Science & Engineering", 1, 1, 4, "FAC-CS-042", "Y1-B01..B10", "Core procedural and Python programming with data types, functions, recursion, and modular problem solving."),
            ("MA101", "Engineering Mathematics-I", "Computer Science & Engineering", 1, 1, 4, "FAC-IT-067", "Y1-B01..B10", "Multivariable calculus, linear algebra, eigenvalues, differential equations, and numerical methods."),
            ("CS102", "Digital Logic & Computer Organization", "Computer Science & Engineering", 1, 1, 4, "FAC-EC-028", "Y1-B01..B10", "Boolean algebra, combinational/sequential circuits, ALU design, pipelining, and memory hierarchy."),

            # Year 2 (Sem 3) — 3 Distinct Subjects
            ("CS201", "Data Structures & Algorithms", "Computer Science & Engineering", 3, 2, 4, "FAC-CS-042", "Y2-B01..B10", "Trees, heaps, balanced BSTs, graph traversal, dynamic programming, and amortized complexity analysis."),
            ("CS202", "Database Management Systems", "Data Science", 3, 2, 4, "FAC-DS-203", "Y2-B01..B10", "Relational algebra, B+ tree indexing, ACID transactions, BCNF normalization, and query optimization."),
            ("CS203", "Operating Systems", "Computer Science & Engineering", 3, 2, 4, "FAC-SE-205", "Y2-B01..B10", "Process scheduling, concurrency, deadlocks, virtual memory paging, and Linux VFS internals."),

            # Year 3 (Sem 5) — 3 Distinct Subjects
            ("CS301", "Computer Networks", "Computer Science & Engineering", 5, 3, 4, "FAC-EC-028", "Y3-B01..B10", "TCP/IP protocol suite, congestion control, BGP/OSPF routing, DNS, TLS handshakes, and packet analysis."),
            ("CS302", "Artificial Intelligence & Machine Learning", "AI & Machine Learning", 5, 3, 4, "FAC-CS-109", "Y3-B01..B10", "Heuristic search, Bayesian inference, SVMs, ensembles, neural networks, and model evaluation."),
            ("CS303", "Cyber Security & Cryptography", "Cyber Security", 5, 3, 4, "FAC-CY-202", "Y3-B01..B10", "AES/RSA/ECC primitives, PKI, zero-knowledge proofs, OWASP auditing, and SOC defense."),

            # Year 4 (Sem 7) — 3 Distinct Subjects
            ("CS401", "Cloud Security & Digital Forensics", "Cloud Computing", 7, 4, 4, "FAC-CL-204", "Y4-B01..B10", "Zero-trust service meshes, IAM hardening, cloud incident forensics, and threat hunting."),
            ("CS402", "Distributed Systems & DevOps", "Cloud Computing", 7, 4, 4, "FAC-ME-015", "Y4-B01..B10", "Raft/Paxos consensus, Docker, Kubernetes, Helm, GitOps CI/CD pipelines, and fault tolerance."),
            ("CS491", "Capstone Project Phase-I", "Computer Science & Engineering", 7, 4, 6, "FAC-CS-042", "Y4-B01..B10", "Industry capstone architecture design, prototype engineering, benchmarks, and panel jury defense."),
        ]

        courses_by_year: Dict[int, List[Course]] = {1: [], 2: [], 3: [], 4: []}
        course_map: Dict[str, Course] = {}
        for code, name, c_dept, sem, yr, credits, fac_id, sec_label, desc in course_specs:
            course = Course(
                code=code,
                name=name,
                department=c_dept,
                semester=sem,
                academic_year=yr,
                credits=credits,
                faculty_id=faculty_map[fac_id].id,
                section=sec_label,
                description=desc,
                department_id=dept.id,
            )
            db.add(course)
            courses_by_year[yr].append(course)
            course_map[code] = course

        db.flush()

        enrollments: List[CourseEnrollment] = []
        for year in range(1, 5):
            yr_courses = courses_by_year[year]
            for stu in students_by_year[year]:
                for c in yr_courses:
                    enrollments.append(CourseEnrollment(course_id=c.id, student_id=stu.id))
        db.bulk_save_objects(enrollments)
        db.flush()

        # -------------------------------------------------------------------
        # 4. MULTI-WEEK ATTENDANCE RECORDS (18,720 ROWS ACROSS ALL 4 YEARS & 40 BATCHES)
        # -------------------------------------------------------------------
        lecture_dates: List[str] = []
        cur_d = today - datetime.timedelta(days=1)
        while len(lecture_dates) < 12:
            if cur_d.weekday() < 5:
                lecture_dates.append(cur_d.strftime("%Y-%m-%d"))
            cur_d -= datetime.timedelta(days=1)
        lecture_dates.reverse()

        att_records: List[AttendanceRecord] = []
        time_slots = [
            "09:00 AM - 10:00 AM",
            "10:30 AM - 11:30 AM",
            "02:00 PM - 03:30 PM",
        ]

        for year in range(1, 5):
            yr_courses = courses_by_year[year]
            per_batch = YEAR_META[year]["per_batch"]
            sessions_per_course = 12
            total_sessions = len(yr_courses) * sessions_per_course  # 36 sessions/student

            for s_idx, stu in enumerate(students_by_year[year]):
                pos_in_batch = s_idx % per_batch

                if per_batch == 10:
                    # Year 1: 0..6 Healthy (7), 7 Borderline (1), 8..9 Shortage (2)
                    tier = "HEALTHY" if pos_in_batch <= 6 else ("BORDERLINE" if pos_in_batch == 7 else "SHORTAGE")
                else:
                    # Years 2-4 (14/batch): 0..9 Healthy (10), 10..11 Borderline (2), 12..13 Shortage (2)
                    tier = "HEALTHY" if pos_in_batch <= 9 else ("BORDERLINE" if pos_in_batch <= 11 else "SHORTAGE")

                if tier == "HEALTHY":
                    attended_target = int(round(total_sessions * rng.uniform(0.81, 0.97)))
                    attended_target = max(int(total_sessions * 0.80), min(total_sessions, attended_target))
                elif tier == "BORDERLINE":
                    # Strictly in [75.0%, 77.9%]
                    low_b = int((total_sessions * 75 + 99) // 100)  # ceil(0.75 * N)
                    high_b = int((total_sessions * 77.9) // 100)
                    attended_target = rng.randint(low_b, max(low_b, high_b))
                else:
                    attended_target = int(round(total_sessions * rng.uniform(0.54, 0.71)))
                    attended_target = min(int(total_sessions * 0.73), max(int(total_sessions * 0.50), attended_target))

                flags = [True] * attended_target + [False] * (total_sessions - attended_target)
                rng.shuffle(flags)

                flag_cursor = 0
                for c_idx, course in enumerate(yr_courses):
                    slot_str = time_slots[c_idx % len(time_slots)]
                    for d_idx, d_str in enumerate(lecture_dates):
                        is_present = flags[flag_cursor]
                        flag_cursor += 1
                        if is_present:
                            st = "LATE" if (rng.random() < 0.05) else "PRESENT"
                            rem = "Joined 10 mins late" if st == "LATE" else None
                        else:
                            st = "ABSENT"
                            rem = "Unexcused Absence" if (d_idx % 2 == 0) else "Medical / Personal Leave"
                        att_records.append(
                            AttendanceRecord(
                                course_id=course.id,
                                faculty_id=course.faculty_id,
                                student_id=stu.id,
                                date=d_str,
                                session_title=f"{course.code} Lecture #{d_idx + 1}",
                                time_slot=slot_str,
                                status=st,
                                remarks=rem,
                            )
                        )

        db.bulk_save_objects(att_records)
        db.flush()

        # -------------------------------------------------------------------
        # 5. 24 YEAR- & SUBJECT-SPECIFIC ASSIGNMENTS (2 PER SUBJECT = 6 PER YEAR)
        #    WITH SINGLE DISTINCT FILE FORMATS & ~2,496 SUBMISSIONS
        # -------------------------------------------------------------------
        assignment_specs = [
            # Year 1 (6 assignments across CS101, MA101, CS102)
            ("CS101", "1st Year", "All Sections", "All Batches", "Lab Batch G1", "CODE", False, 1, 50, 10, "Lab 1: Matrix Operations & Recursive Python Toolkit", "Implement dynamic 2D matrix multiplication, sparse transpose, and recursion benchmarks in Python.", "Submit clean commented Python source code (.py)."),
            ("CS101", "1st Year", "All Sections", "Y1-B01", "All Students", "ZIP", False, 1, 40, 14, "Mini-Project: CLI Student Grade & File Parser", "Package modular Python scripts, CSV fixtures, and unit tests into a single archive.", "Upload a single .zip bundle."),
            ("MA101", "1st Year", "All Sections", "All Batches", "All Students", "PDF", False, 1, 30, 8, "Quiz & Problem Set 1: Eigenvalues & Linear Transformations", "Prove diagonalizability criteria and solve coupled linear differential equations.", "Upload a single neat PDF writeup."),
            ("MA101", "1st Year", "All Sections", "Y1-B03", "All Students", "DOCX", False, 1, 35, 13, "Mid-Term Worksheet: Multivariable Taylor & Jacobians", "Complete step-by-step partial derivative optimization problems with plots.", "Upload editable Word document (.docx)."),
            ("CS102", "1st Year", "All Sections", "All Batches", "Lab Batch G2", "IMAGES", True, 3, 25, 9, "Circuit Lab 2: 4-Bit Carry Lookahead Adder Schematics", "Design and simulate a 4-bit CLA adder in Logisim and export annotated waveform screenshots.", "Upload PNG/JPG schematic & timing diagrams."),
            ("CS102", "1st Year", "All Sections", "Y1-B05", "All Students", "PPTX", False, 1, 30, 15, "Architecture Briefing: RISC-V 5-Stage Pipeline Hazards", "Present data forwarding, branch prediction, and stall cycle analysis slides.", "Upload PowerPoint deck (.pptx)."),

            # Year 2 (6 assignments across CS201, CS202, CS203)
            ("CS201", "2nd Year", "All Sections", "All Batches", "All Students", "ZIP", False, 1, 50, 9, "DSA Lab 3: Red-Black Tree & Dijkstra Pathfinding", "Implement self-balancing Red-Black Tree rotations and benchmark Dijkstra vs A* on weighted graphs.", "Submit a zipped source repository with README."),
            ("CS201", "2nd Year", "All Sections", "Y2-B02", "All Students", "CODE", False, 1, 40, 14, "Quiz & Coding Drill: Dynamic Programming & Segment Trees", "Solve range-query and edit-distance DP problems with O(n log n) bounds.", "Upload C++ or Python source code."),
            ("CS202", "2nd Year", "All Sections", "All Batches", "Data Track", "DOCX", False, 1, 45, 11, "DBMS Design Report: BCNF Schema & Query Plan Analysis", "Normalize an e-commerce schema to BCNF and compare EXPLAIN ANALYZE plans with composite indexes.", "Upload an editable Word report (.docx)."),
            ("CS202", "2nd Year", "All Sections", "Y2-B07", "All Students", "PDF", False, 1, 35, 6, "Mid-Term Lab: ACID Isolation Levels & Deadlock Graphs", "Demonstrate dirty reads, phantom reads, and 2PL serialization schedules.", "Upload consolidated PDF report."),
            ("CS203", "2nd Year", "All Sections", "All Batches", "All Students", "PDF", False, 1, 50, 7, "OS Mid-Term Lab: Virtual Memory LRU & FIFO Simulator", "Demonstrate Belady's Anomaly in FIFO vs LRU stack-property guarantees across frame sizes 3 to 12.", "Upload consolidated PDF with benchmark plots."),
            ("CS203", "2nd Year", "All Sections", "Y2-B05", "All Students", "CODE", False, 1, 40, 13, "Kernel Lab 2: POSIX Multithreaded Producer-Consumer", "Implement semaphore-synchronized ring buffer with zero race conditions under Helgrind.", "Submit .c or .py source code."),

            # Year 3 (6 assignments across CS301, CS302, CS303)
            ("CS301", "3rd Year", "All Sections", "All Batches", "All Students", "PDF", False, 1, 45, 8, "CN Lab 3: Wireshark TCP Congestion & TLS 1.3 Trace", "Analyze TCP slow-start, fast retransmit, and TLS 1.3 handshake traces captured during lab.", "Upload PDF protocol analysis report."),
            ("CS301", "3rd Year", "All Sections", "Y3-B02", "All Students", "ZIP", False, 1, 40, 14, "Socket Lab 4: Concurrent HTTP/1.1 Reverse Proxy", "Package your non-blocking socket proxy implementation and load-test scripts.", "Upload a single .zip archive."),
            ("CS302", "3rd Year", "All Sections", "All Batches", "AI & ML Track", "CODE", False, 1, 60, 10, "AI & ML Project: Gradient Boosted Ensembles & SHAP", "Train regularized XGBoost and MLP baselines on tabular benchmarks with SHAP explainability.", "Submit Jupyter notebook (.ipynb) or Python script (.py)."),
            ("CS302", "3rd Year", "All Sections", "Y3-B03", "AI & ML Track", "PPTX", False, 1, 35, 15, "Mid-Term Review: Bias-Variance & Model Interpretability", "Present ablation charts, ROC-AUC comparisons, and calibration curves.", "Upload presentation deck (.pptx)."),
            ("CS303", "3rd Year", "All Sections", "All Batches", "Cyber Track", "DOCX", False, 1, 40, 5, "Cyber Security Audit: OWASP Top 10 & RSA Key Analysis", "Document vulnerability findings, CVSS scores, and cryptographic hardening patches.", "Submit structured Word audit report (.docx)."),
            ("CS303", "3rd Year", "All Sections", "Y3-B05", "Cyber Track", "PDF", False, 1, 45, 12, "Crypto Lab 2: AES-GCM Authenticated Encryption & PKI", "Verify padding-oracle defenses and X.509 certificate chain validation.", "Upload signed PDF lab report."),

            # Year 4 (6 assignments across CS401, CS402, CS491)
            ("CS401", "4th Year", "All Sections", "All Batches", "Cyber Track", "DOCX", False, 1, 50, 7, "Cloud Forensics Dossier: IAM Breach Timeline & Triage", "Reconstruct a simulated multi-cloud IAM privilege escalation attack from CloudTrail logs.", "Upload forensic investigation report (.docx)."),
            ("CS401", "4th Year", "All Sections", "Y4-B05", "Cloud Track", "PDF", False, 1, 45, 13, "Zero-Trust Audit: Service Mesh mTLS & Policy Hardening", "Evaluate Istio mTLS enforcement, OPA Rego rules, and threat-model mitigations.", "Upload IEEE-format PDF audit."),
            ("CS402", "4th Year", "All Sections", "All Batches", "Cloud Track", "ZIP", False, 1, 60, 12, "Distributed Systems Lab: Raft Consensus & Helm CI/CD", "Implement Raft leader election alongside containerized Kubernetes Helm charts and GitOps workflows.", "Upload zipped source & infrastructure bundle (.zip)."),
            ("CS402", "4th Year", "All Sections", "Y4-B09", "Cloud Track", "CODE", False, 1, 45, 15, "DevOps Lab: OpenTelemetry Tracing & Chaos Failover", "Submit instrumented microservice tracing scripts and latency chaos test runner.", "Submit .py or .go source file."),
            ("CS491", "4th Year", "All Sections", "All Batches", "Capstone Group", "PPTX", False, 1, 100, 16, "Capstone Project Phase-I: Architecture & Sprint Defense", "Present problem statement, high-level architecture, latency SLAs, and working prototype milestones.", "Upload executive PowerPoint deck (.pptx)."),
            ("CS491", "4th Year", "All Sections", "Y4-B01", "Capstone Group", "PDF", False, 1, 50, 9, "Capstone Synopsis & Literature Review Report", "Submit signed project synopsis, benchmark methodology, and evaluation rubric.", "Upload consolidated PDF synopsis."),
        ]

        created_assignments: List[Tuple[Assignment, Course]] = []
        for (
            c_code, yr_label, sec_str, t_batch, s_grp, fmt, multi, m_files,
            marks, due_offset_days, title, desc, instr
        ) in assignment_specs:
            course = course_map[c_code]
            due_str = (today + datetime.timedelta(days=due_offset_days)).strftime("%Y-%m-%d 23:59")
            ref_bytes = build_valid_pdf_bytes(
                title=f"Assignment Specification: {title}",
                lines=[
                    f"Course: {course.code} — {course.name}",
                    f"Target: {yr_label} | Batch: {t_batch} | Max Marks: {marks}",
                    f"Required Format: {fmt} | Deadline: {due_str}",
                    "Brief:",
                    desc[:220],
                ],
            )
            stored_ref = store_pdf_bytes(
                content=ref_bytes,
                filename=f"{course.code.lower()}_spec.pdf",
                content_type="application/pdf",
                subdir=f"references/{course.code.lower()}",
            )
            assign = Assignment(
                course_id=course.id,
                faculty_id=course.faculty_id,
                title=title,
                description=desc,
                instructions=instr,
                due_date=due_str,
                total_marks=marks,
                submission_format=f"{fmt} File",
                attachment_hint=f"{course.code.lower()}_spec.pdf",
                reference_file_name=stored_ref.original_filename,
                reference_storage_key=stored_ref.storage_key,
                reference_file_size=stored_ref.file_size,
                reference_mime_type=stored_ref.mime_type,
                allow_resubmission=True,
                max_file_size_mb=15,
                academic_year=yr_label,
                target_section=sec_str,
                target_batch=t_batch,
                student_group=s_grp,
                allowed_formats=fmt,
                allow_multiple_files=multi,
                max_files=m_files,
            )
            db.add(assign)
            created_assignments.append((assign, course))

        db.flush()

        submissions_bulk: List[Submission] = []
        feedback_pool = [
            "Well-structured implementation with clear complexity analysis and clean results.",
            "Strong conceptual clarity and solid edge-case verification.",
            "Good submission; consider adding more ablation plots in future iterations.",
            "Comprehensive work — meets all SOST rubric benchmarks.",
            "Solid deliverable; minor formatting improvements recommended.",
        ]

        for assign, course in created_assignments:
            sample_pdf = build_valid_pdf_bytes(
                title=f"SOST Student Submission Receipt — {assign.title}",
                lines=[
                    f"Course: {course.code} ({course.name})",
                    f"Academic Year: {assign.academic_year} | Max Marks: {assign.total_marks}",
                    f"Required Format: {assign.allowed_formats}",
                    "Verified Bennett University SOST ERP submission artifact.",
                ],
            )
            stored_sample = store_pdf_bytes(
                content=sample_pdf,
                filename=f"{course.code.lower()}_submission_sample.pdf",
                content_type="application/pdf",
                subdir=f"submissions/assign_{assign.id}/seed",
            )

            yr_students = students_by_year[course.academic_year]
            for s_idx, stu in enumerate(yr_students):
                # Status split: ~45% GRADED, ~25% SUBMITTED, ~10% LATE, ~20% PENDING (unsubmitted)
                roll_bucket = (s_idx + assign.id * 3) % 20
                if roll_bucket >= 16:
                    continue

                if roll_bucket < 9:
                    sub_status = "GRADED"
                    is_late = False
                    score = max(
                        int(assign.total_marks * 0.55),
                        min(assign.total_marks, int(round(assign.total_marks * rng.uniform(0.72, 0.98)))),
                    )
                    fb = feedback_pool[(s_idx + assign.id) % len(feedback_pool)]
                    graded_at = datetime.datetime.utcnow() - datetime.timedelta(days=rng.randint(1, 5))
                    evaluator_id = course.faculty_id
                elif roll_bucket < 14:
                    sub_status = "SUBMITTED"
                    is_late = False
                    score = None
                    fb = None
                    graded_at = None
                    evaluator_id = None
                else:
                    sub_status = "LATE"
                    is_late = True
                    score = None
                    fb = None
                    graded_at = None
                    evaluator_id = None

                orig_fname = f"{stu.identifier}_{course.code}_Deliverable.pdf"
                sub_time = datetime.datetime.utcnow() - datetime.timedelta(days=rng.randint(1, 8), hours=rng.randint(1, 18))

                submissions_bulk.append(
                    Submission(
                        assignment_id=assign.id,
                        student_id=stu.id,
                        submission_text=f"Completed {assign.title} for {stu.batch} ({stu.specialization}). Verified against SOST rubric.",
                        attachment_name=orig_fname,
                        attachment_url=None,
                        file_storage_key=stored_sample.storage_key,
                        original_filename=orig_fname,
                        file_size=stored_sample.file_size,
                        mime_type="application/pdf",
                        file_sha256=stored_sample.sha256,
                        version=1,
                        is_late=is_late,
                        status=sub_status,
                        marks_awarded=score,
                        faculty_feedback=fb,
                        evaluated_by=evaluator_id,
                        submitted_at=sub_time,
                        graded_at=graded_at,
                    )
                )

        db.bulk_save_objects(submissions_bulk)
        db.flush()

        # -------------------------------------------------------------------
        # 6. GRADEBOOK ASSESSMENTS (57) & GRADE RECORDS (7,500) + CGPA SYNC
        # -------------------------------------------------------------------
        d_quiz = (today - datetime.timedelta(days=20)).strftime("%Y-%m-%d")
        d_mid = (today - datetime.timedelta(days=10)).strftime("%Y-%m-%d")
        d_lab = (today - datetime.timedelta(days=3)).strftime("%Y-%m-%d")

        assessments_by_course: Dict[int, List[Assessment]] = {}
        for yr in range(1, 5):
            for course in courses_by_year[yr]:
                a1 = Assessment(
                    course_id=course.id,
                    faculty_id=course.faculty_id,
                    title=f"{course.code} Unit 1 Conceptual Quiz",
                    assessment_type="QUIZ",
                    max_marks=20.0,
                    weightage_percent=15.0,
                    date=d_quiz,
                    description=f"Foundational quiz covering Module 1 & 2 of {course.name}.",
                )
                a2 = Assessment(
                    course_id=course.id,
                    faculty_id=course.faculty_id,
                    title=f"{course.code} Mid-Semester Examination",
                    assessment_type="MID_TERM",
                    max_marks=50.0,
                    weightage_percent=35.0,
                    date=d_mid,
                    description=f"Closed-book mid-term evaluation for {course.name}.",
                )
                a3 = Assessment(
                    course_id=course.id,
                    faculty_id=course.faculty_id,
                    title=f"{course.code} Practical Lab & Viva",
                    assessment_type="LAB_VIVA",
                    max_marks=30.0,
                    weightage_percent=25.0,
                    date=d_lab,
                    description=f"Hands-on implementation and oral defense for {course.name}.",
                )
                db.add_all([a1, a2, a3])
                assessments_by_course[course.id] = [a1, a2, a3]

        db.flush()

        grades_bulk: List[GradeRecord] = []
        student_pct_accum: Dict[int, List[float]] = {s.id: [] for s in all_students}

        for yr in range(1, 5):
            yr_courses = courses_by_year[yr]
            per_batch = YEAR_META[yr]["per_batch"]
            for s_idx, stu in enumerate(students_by_year[yr]):
                base_skill = rng.uniform(62.0, 93.5)
                if s_idx % per_batch == 0:
                    base_skill = rng.uniform(88.0, 96.5)
                elif s_idx % per_batch == per_batch - 1:
                    base_skill = rng.uniform(54.0, 68.0)

                for course in yr_courses:
                    for ass in assessments_by_course[course.id]:
                        pct = min(99.0, max(42.0, base_skill + rng.uniform(-7.0, 7.0)))
                        marks_obt = round((pct / 100.0) * ass.max_marks * 2) / 2.0
                        actual_pct = round((marks_obt / ass.max_marks) * 100.0, 1)
                        lg = _letter_grade(actual_pct)
                        student_pct_accum[stu.id].append(actual_pct)
                        grades_bulk.append(
                            GradeRecord(
                                assessment_id=ass.id,
                                student_id=stu.id,
                                marks_obtained=marks_obt,
                                letter_grade=lg,
                                percentage=actual_pct,
                                feedback=(
                                    "Outstanding performance." if actual_pct >= 90
                                    else "Good conceptual grasp." if actual_pct >= 75
                                    else "Satisfactory; focus on problem-solving rigor." if actual_pct >= 60
                                    else "Requires remedial office hours."
                                ),
                                status="GRADED",
                            )
                        )

        db.bulk_save_objects(grades_bulk)

        for stu in all_students:
            pcts = student_pct_accum.get(stu.id, [])
            avg_pct = sum(pcts) / len(pcts) if pcts else 78.0
            stu.cgpa_or_experience = f"{_pct_to_gpa(avg_pct):.2f} CGPA"
        db.flush()

        # -------------------------------------------------------------------
        # 7. 30 FACULTY OFFICE-HOUR SLOTS & 80 STUDENT-FACULTY APPOINTMENTS
        # -------------------------------------------------------------------
        slot_days = ["Monday", "Wednesday", "Friday"]
        slot_times = [
            ("11:00 AM", "12:00 PM"),
            ("02:30 PM", "03:30 PM"),
            ("04:00 PM", "05:00 PM"),
        ]
        faculty_slots: Dict[int, List[Slot]] = {}
        for f_idx, fac in enumerate(faculty_map.values()):
            faculty_slots[fac.id] = []
            for j in range(3):
                sl = Slot(
                    faculty_id=fac.id,
                    day_of_week=slot_days[(f_idx + j) % len(slot_days)],
                    start_time=slot_times[j][0],
                    end_time=slot_times[j][1],
                    venue=fac.cabin_room or "SOST Faculty Block",
                    max_students=4,
                    is_active=True,
                )
                db.add(sl)
                faculty_slots[fac.id].append(sl)
        db.flush()

        purposes = [
            ("Project Guidance", "Reviewing system architecture diagram and milestone deliverables."),
            ("Doubt Clarification", "Need clarification on lecture concepts and numerical problem sets."),
            ("Attendance Advisory", "Discussing medical documentation and attendance recovery plan."),
            ("Internship / Research LOR", "Requesting academic mentorship and recommendation guidance."),
            ("Gradebook Review", "Walking through mid-term evaluation rubric and answer script."),
        ]
        app_statuses = ["PENDING", "APPROVED", "COMPLETED", "PENDING", "APPROVED", "REJECTED"]
        urgencies = ["NORMAL", "URGENT", "HIGH", "NORMAL"]
        modes = ["CABIN", "ONLINE", "LAB"]
        fac_list = list(faculty_map.values())
        f_sharma = faculty_map["FAC-CS-042"]

        appointments_bulk: List[Appointment] = []
        app_counter = 1001
        # 32 appointments for FAC-CS-042 across all 4 years (including 26CS1001, 25CS2001, 24CS3001, 23CS4001)
        for year in range(1, 5):
            yr_students = students_by_year[year]
            picked_indices = [0, 10, 24, 38, 52, 68, 82, min(96, len(yr_students) - 1)]
            for p_i, s_idx in enumerate(picked_indices):
                stu = yr_students[s_idx]
                p_cat, p_det = purposes[(year + p_i) % len(purposes)]
                st = app_statuses[(year + p_i) % len(app_statuses)]
                sl = faculty_slots[f_sharma.id][p_i % 3]
                d_off = -3 + p_i
                appointments_bulk.append(
                    Appointment(
                        appointment_code=f"APP-2026-{app_counter}",
                        student_id=stu.id,
                        faculty_id=f_sharma.id,
                        slot_id=sl.id,
                        date=(today + datetime.timedelta(days=d_off)).strftime("%Y-%m-%d"),
                        time_slot=f"{sl.start_time} - {sl.end_time}",
                        purpose_category=p_cat,
                        purpose_details=f"[{stu.batch} • {YEAR_META[year]['label']}] {p_det}",
                        urgency=urgencies[(year + p_i) % len(urgencies)],
                        meeting_mode=modes[p_i % len(modes)],
                        status=st,
                        faculty_remarks=(
                            "Confirmed. Please bring your lab notebook / architecture draft."
                            if st in ("APPROVED", "COMPLETED")
                            else ("Reschedule to next office hour slot." if st == "REJECTED" else None)
                        ),
                        cabin_or_link=f_sharma.cabin_room,
                    )
                )
                app_counter += 1

        # 48 more appointments across the other 9 SOST faculty & all 4 years/batches
        for extra_i in range(48):
            yr = (extra_i % 4) + 1
            yr_stus = students_by_year[yr]
            stu = yr_stus[(extra_i * 9 + 3) % len(yr_stus)]
            fac = fac_list[1 + (extra_i % (len(fac_list) - 1))]
            sl = faculty_slots[fac.id][extra_i % 3]
            p_cat, p_det = purposes[extra_i % len(purposes)]
            st = app_statuses[extra_i % len(app_statuses)]
            appointments_bulk.append(
                Appointment(
                    appointment_code=f"APP-2026-{app_counter}",
                    student_id=stu.id,
                    faculty_id=fac.id,
                    slot_id=sl.id,
                    date=(today + datetime.timedelta(days=(extra_i % 10) - 4)).strftime("%Y-%m-%d"),
                    time_slot=f"{sl.start_time} - {sl.end_time}",
                    purpose_category=p_cat,
                    purpose_details=f"[{stu.batch} • {YEAR_META[yr]['label']}] {p_det}",
                    urgency=urgencies[extra_i % len(urgencies)],
                    meeting_mode=modes[extra_i % len(modes)],
                    status=st,
                    faculty_remarks="Approved for office hours." if st in ("APPROVED", "COMPLETED") else None,
                    cabin_or_link=fac.cabin_room,
                )
            )
            app_counter += 1

        db.bulk_save_objects(appointments_bulk)

        # -------------------------------------------------------------------
        # 8. BATCH-WISE DAILY TIMETABLE (FACULTY & ALL 520 STUDENTS)
        # -------------------------------------------------------------------
        schedule_bulk: List[ScheduleItem] = []
        weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        lecture_halls = ["SOST LH-101", "SOST LH-102", "SOST LH-204", "SOST LH-205", "AI Lab C-301", "Cloud Lab C-304"]

        for yr in range(1, 5):
            for c_idx, course in enumerate(courses_by_year[yr]):
                day1 = weekdays[(yr + c_idx) % 5]
                day2 = weekdays[(yr + c_idx + 2) % 5]
                st1, et1 = ("09:00 AM", "10:00 AM") if c_idx % 2 == 0 else ("11:00 AM", "12:00 PM")
                st2, et2 = ("02:00 PM", "04:00 PM") if course.code.endswith("L") else ("10:00 AM", "11:00 AM")
                s_type = "LAB" if course.code.endswith("L") else "LECTURE"
                venue = lecture_halls[(yr + c_idx) % len(lecture_halls)]
                schedule_bulk.append(
                    ScheduleItem(
                        user_id=course.faculty_id,
                        day_of_week=day1,
                        start_time=st1,
                        end_time=et1,
                        course_code=course.code,
                        subject_name=course.name,
                        venue=venue,
                        session_type=s_type,
                        batch=f"Y{yr}-B01 to Y{yr}-B05",
                    )
                )
                schedule_bulk.append(
                    ScheduleItem(
                        user_id=course.faculty_id,
                        day_of_week=day2,
                        start_time=st2,
                        end_time=et2,
                        course_code=course.code,
                        subject_name=course.name,
                        venue=venue,
                        session_type=s_type,
                        batch=f"Y{yr}-B06 to Y{yr}-B10",
                    )
                )

        # Student weekly timetable (all enrolled subjects distributed Mon-Fri)
        student_time_windows = [
            ("09:00 AM", "10:00 AM"),
            ("10:30 AM", "11:30 AM"),
            ("12:00 PM", "01:00 PM"),
            ("02:00 PM", "03:00 PM"),
            ("03:30 PM", "05:00 PM"),
        ]
        for yr in range(1, 5):
            yr_courses = courses_by_year[yr]
            for stu in students_by_year[yr]:
                b_num = int(stu.batch.split("-B")[1])
                for c_idx, course in enumerate(yr_courses):
                    day = weekdays[(c_idx + (b_num % 2)) % 5]
                    st_t, en_t = student_time_windows[c_idx % len(student_time_windows)]
                    schedule_bulk.append(
                        ScheduleItem(
                            user_id=stu.id,
                            day_of_week=day,
                            start_time=st_t,
                            end_time=en_t,
                            course_code=course.code,
                            subject_name=course.name,
                            venue=lecture_halls[(b_num + c_idx) % len(lecture_halls)],
                            session_type="LAB" if course.code.endswith("L") else "LECTURE",
                            batch=stu.batch,
                        )
                    )

        db.bulk_save_objects(schedule_bulk)

        # -------------------------------------------------------------------
        # 9. YEAR/BATCH-TARGETED CAMPUS NOTICES (YEARS 1–4)
        # -------------------------------------------------------------------
        notices_bulk = [
            Notice(
                title="SOST Statutory 75% Attendance Audit — All 4 Years & 40 Batches",
                category="URGENT",
                date=today.strftime("%Y-%m-%d"),
                content="All 40 batches across B.Tech Years 1–4 (Y1-B01 to Y4-B10, 520 students) are notified that mid-semester attendance records are synced. Students below 75% must meet their mentor immediately.",
                posted_by="Dean Office, School of Science & Technology",
                is_pinned=True,
                target_role="ALL",
                department="School of Science & Technology (SOST)",
                target_year=None,
                target_batch="All Batches",
                author_id=admin_user.id,
            ),
            Notice(
                title="1st Year (B.Tech 2026) Computing Lab Orientation & GitHub Campus Packs",
                category="ACADEMIC",
                date=(today - datetime.timedelta(days=1)).strftime("%Y-%m-%d"),
                content="Batches Y1-B01 through Y1-B10 must complete CS101, MA101, and CS102 lab & tutorial registrations in Block-C.",
                posted_by="Dr. Rajesh Sharma (Chair — CSE Core)",
                is_pinned=True,
                target_role="STUDENT",
                department="Computer Science & Engineering",
                target_year=1,
                target_batch="Y1-B01..Y1-B10",
                author_id=f_sharma.id,
            ),
            Notice(
                title="2nd Year (B.Tech 2025) DSA, OOP & OS Mid-Term Practical Schedule",
                category="EXAM",
                date=(today - datetime.timedelta(days=1)).strftime("%Y-%m-%d"),
                content="All Year 2 batches (Y2-B01 to Y2-B10) have practical evaluations scheduled for CS201 (DSA), CS202 (DBMS), and CS203 (Operating Systems).",
                posted_by="Dr. Rajesh Sharma",
                is_pinned=True,
                target_role="STUDENT",
                department="Computer Science & Engineering",
                target_year=2,
                target_batch="Y2-B01..Y2-B10",
                author_id=f_sharma.id,
            ),
            Notice(
                title="3rd Year (B.Tech 2024) AI/ML GPU Quota & Cyber Security Lab Access",
                category="ACADEMIC",
                date=(today - datetime.timedelta(days=2)).strftime("%Y-%m-%d"),
                content="Compute nodes for CS301 (Computer Networks), CS302 (AI & ML), and CS303 (Cyber Security & Cryptography) are provisioned for batches Y3-B01 to Y3-B10.",
                posted_by="Dr. Anita Deshmukh",
                is_pinned=False,
                target_role="STUDENT",
                department="AI & Machine Learning",
                target_year=3,
                target_batch="Y3-B01..Y3-B10",
                author_id=faculty_map["FAC-CS-109"].id,
            ),
            Notice(
                title="4th Year (B.Tech 2023) Capstone CS491 Phase-I Jury & Distributed Systems Demo",
                category="EXAM",
                date=(today - datetime.timedelta(days=2)).strftime("%Y-%m-%d"),
                content="All Year 4 batches (Y4-B01 to Y4-B10) must upload their CS491 Capstone PPTX deck, CS401 Cloud Forensics report, and CS402 Raft/DevOps bundle before jury evaluation.",
                posted_by="Dr. Rajesh Sharma",
                is_pinned=True,
                target_role="STUDENT",
                department="Computer Science & Engineering",
                target_year=4,
                target_batch="Y4-B01..Y4-B10",
                author_id=f_sharma.id,
            ),
            Notice(
                title="Faculty Gradebook Moderation Window Across Years 1–4 (12 Subjects)",
                category="FACULTY",
                date=(today - datetime.timedelta(days=1)).strftime("%Y-%m-%d"),
                content="All SOST faculty are requested to verify Quiz, Mid-Term, and Lab marks across CS101–CS491 before Registrar lock.",
                posted_by="Dean Office, SOST",
                is_pinned=False,
                target_role="FACULTY",
                department="School of Science & Technology (SOST)",
                target_year=None,
                target_batch="All Batches",
                author_id=admin_user.id,
            ),
        ]
        db.bulk_save_objects(notices_bulk)

        # -------------------------------------------------------------------
        # 10. FACULTY HR ATTENDANCE & LEAVES (ALL 10 FACULTY)
        # -------------------------------------------------------------------
        hr_dates = []
        for i in range(18, 0, -1):
            d = today - datetime.timedelta(days=i)
            if d.weekday() != 6:
                hr_dates.append(d)

        fac_att_bulk: List[FacultyAttendance] = []
        for f_idx, fac in enumerate(fac_list):
            for idx, d in enumerate(hr_dates):
                d_str = d.strftime("%Y-%m-%d")
                if (f_idx + idx) % 15 == 0:
                    st, mode, hrs, rem = "ON_DUTY", "CONFERENCE", 8.0, "IEEE / Academic Board Deputation"
                elif (f_idx + idx) % 19 == 0:
                    st, mode, hrs, rem = "ON_LEAVE", "IN_CAMPUS", 0.0, "Approved Casual Leave"
                else:
                    st, mode, hrs, rem = "PRESENT", "IN_CAMPUS", 8.25, None
                fac_att_bulk.append(
                    FacultyAttendance(
                        faculty_id=fac.id,
                        date=d_str,
                        check_in_time="08:55 AM" if st != "ON_LEAVE" else None,
                        check_out_time="05:10 PM" if st != "ON_LEAVE" else None,
                        status=st,
                        work_mode=mode,
                        location_or_cabin=fac.cabin_room,
                        working_hours=hrs,
                        remarks=rem,
                    )
                )
            if f_idx < 8:
                fac_att_bulk.append(
                    FacultyAttendance(
                        faculty_id=fac.id,
                        date=today.strftime("%Y-%m-%d"),
                        check_in_time="08:52 AM",
                        check_out_time=None,
                        status="PRESENT" if f_idx < 7 else "ON_DUTY",
                        work_mode="IN_CAMPUS" if f_idx < 7 else "FIELD_DUTY",
                        location_or_cabin=fac.cabin_room,
                        working_hours=0.0,
                        remarks="Active on campus duty" if f_idx < 7 else "External Viva Panel",
                    )
                )
        db.bulk_save_objects(fac_att_bulk)

        leaves_bulk = [
            FacultyLeave(
                faculty_id=faculty_map["FAC-EC-028"].id,
                leave_type="DUTY_LEAVE_OD",
                start_date=(today + datetime.timedelta(days=4)).strftime("%Y-%m-%d"),
                end_date=(today + datetime.timedelta(days=5)).strftime("%Y-%m-%d"),
                total_days=2.0,
                reason="Keynote panelist at National Networks & Architecture Symposium.",
                status="PENDING",
            ),
            FacultyLeave(
                faculty_id=faculty_map["FAC-IT-067"].id,
                leave_type="CASUAL_LEAVE",
                start_date=(today + datetime.timedelta(days=7)).strftime("%Y-%m-%d"),
                end_date=(today + datetime.timedelta(days=7)).strftime("%Y-%m-%d"),
                total_days=1.0,
                reason="Personal family engagement.",
                status="PENDING",
            ),
            FacultyLeave(
                faculty_id=faculty_map["FAC-CS-109"].id,
                leave_type="ACADEMIC_LEAVE",
                start_date=(today - datetime.timedelta(days=10)).strftime("%Y-%m-%d"),
                end_date=(today - datetime.timedelta(days=9)).strftime("%Y-%m-%d"),
                total_days=2.0,
                reason="Paper presentation at NeurIPS Workshop.",
                status="APPROVED",
                reviewed_by=admin_user.id,
                admin_remarks="Approved by Dean SOST.",
                reviewed_at=datetime.datetime.utcnow() - datetime.timedelta(days=11),
            ),
        ]
        db.bulk_save_objects(leaves_bulk)

        # -------------------------------------------------------------------
        # 11. COMMUNICATION MESSAGES, ACADEMIC EVENTS & SAMPLE NOTIFICATIONS
        # -------------------------------------------------------------------
        stu_y1 = students_by_year[1][0]  # 26CS1001
        stu_y2 = students_by_year[2][0]  # 25CS2001
        stu_y3 = students_by_year[3][0]  # 24CS3001
        stu_y4 = students_by_year[4][0]  # 23CS4001

        msg1 = CommunicationMessage(
            sender_id=stu_y1.id,
            receiver_id=f_sharma.id,
            course_id=course_map["CS101"].id,
            subject="Doubt regarding Dynamic 2D Matrix Pointers in CS101",
            content="Respected Dr. Sharma, in Assignment 1 for Y1-B01, should we allocate contiguous memory blocks for the 2D matrix?",
            message_type="DOUBT_CLEARANCE",
            is_read=True,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=1, hours=4),
        )
        msg2 = CommunicationMessage(
            sender_id=stu_y2.id,
            receiver_id=f_sharma.id,
            course_id=course_map["CS203"].id,
            subject="Query on Belady's Anomaly Stack Property Proof in CS203",
            content="Dear Dr. Sharma, could you share the reference slide for the LRU stack-inclusion proof from today's Year 2 Operating Systems lecture?",
            message_type="DOUBT_CLEARANCE",
            is_read=False,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(hours=8),
        )
        msg3 = CommunicationMessage(
            sender_id=stu_y3.id,
            receiver_id=f_sharma.id,
            course_id=course_map["CS301"].id,
            subject="CS301 TCP Congestion Control Wireshark Trace Question",
            content="Hello Professor, for Year 3 Computer Networks Lab 3, should we also annotate the TLS 1.3 handshake packets?",
            message_type="DIRECT_QUERY",
            is_read=False,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(hours=5),
        )
        msg4 = CommunicationMessage(
            sender_id=stu_y4.id,
            receiver_id=f_sharma.id,
            course_id=course_map["CS491"].id,
            subject="CS491 Capstone Phase-I Architecture Review Slot Request",
            content="Respected Dr. Sharma, our Y4-B01 Capstone team has finalized our distributed inference prototype and would like a pre-jury review.",
            message_type="DIRECT_QUERY",
            is_read=False,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(hours=2),
        )
        db.add_all([msg1, msg2, msg3, msg4])
        db.flush()

        db.add(
            CommunicationMessage(
                sender_id=f_sharma.id,
                receiver_id=stu_y1.id,
                course_id=course_map["CS101"].id,
                subject="Re: Doubt regarding Dynamic 2D Matrix Pointers in CS101",
                content="Hi! Contiguous flat arrays are preferred for cache locality, and either approach is accepted as long as Valgrind shows zero leaks.",
                message_type="DOUBT_CLEARANCE",
                parent_id=msg1.id,
                is_read=False,
                created_at=datetime.datetime.utcnow() - datetime.timedelta(hours=18),
            )
        )

        events_bulk = [
            AcademicEvent(
                title="SOST Mid-Semester Attendance Audit & Detention List Release",
                event_type="DEADLINE",
                start_date=(today + datetime.timedelta(days=3)).strftime("%Y-%m-%d"),
                end_date=(today + datetime.timedelta(days=3)).strftime("%Y-%m-%d"),
                venue="Dean SOST Portal",
                description="Official review of all 40 batches (520 students) across Years 1–4 against the 75% threshold.",
                department="School of Science & Technology (SOST)",
                target_role="ALL",
            ),
            AcademicEvent(
                title="Bennett AI, Cyber Security & Cloud Colloquium",
                event_type="SEMINAR",
                start_date=(today + datetime.timedelta(days=8)).strftime("%Y-%m-%d"),
                end_date=(today + datetime.timedelta(days=9)).strftime("%Y-%m-%d"),
                venue="Main Auditorium, Academic Block-A",
                description="Industry keynotes and Year 4 CS491 Capstone showcase.",
                department="School of Science & Technology (SOST)",
                target_role="ALL",
            ),
            AcademicEvent(
                title="End-Semester Theory & Lab Examinations (Years 1–4)",
                event_type="EXAM",
                start_date=(today + datetime.timedelta(days=22)).strftime("%Y-%m-%d"),
                end_date=(today + datetime.timedelta(days=34)).strftime("%Y-%m-%d"),
                venue="All SOST Examination Halls",
                description="Final examinations across all 12 SOST subjects for B.Tech Years 1–4.",
                department="School of Science & Technology (SOST)",
                target_role="ALL",
            ),
        ]
        db.bulk_save_objects(events_bulk)

        notifs_bulk = [
            Notification(
                user_id=admin_user.id,
                title="SOST Multi-Year 520-Student Registry Synced",
                message="4 Academic Years, 40 Batches (Y1-B01..Y4-B10), 12 Subjects (3/Year), and 520 students are active.",
                category="SYSTEM",
                link_tab="dashboard",
            ),
            Notification(
                user_id=f_sharma.id,
                title="Active Consultations Across Years 1–4",
                message="You have consultation requests from batches across Years 1, 2, 3, and 4.",
                category="APPOINTMENT",
                link_tab="appointments",
            ),
            Notification(
                user_id=stu_y1.id,
                title="Welcome to SOST ERP Portal (Year 1 • Y1-B01)",
                message="Your CS101, MA101, and CS102 timetable, assignments, and gradebook are live.",
                category="SYSTEM",
                link_tab="dashboard",
            ),
            Notification(
                user_id=stu_y2.id,
                title="Year 2 Subjects Synced (Y2-B01)",
                message="CS201, CS202, and CS203 attendance, assignments, and gradebook are live.",
                category="SYSTEM",
                link_tab="dashboard",
            ),
            Notification(
                user_id=stu_y3.id,
                title="Year 3 Subjects Synced (Y3-B01)",
                message="CS301, CS302, and CS303 attendance, assignments, and gradebook are live.",
                category="SYSTEM",
                link_tab="dashboard",
            ),
            Notification(
                user_id=stu_y4.id,
                title="Year 4 Capstone & Core Subjects Synced (Y4-B01)",
                message="CS401, CS402, and CS491 attendance, assignments, and gradebook are live.",
                category="SYSTEM",
                link_tab="dashboard",
            ),
        ]
        db.bulk_save_objects(notifs_bulk)

        db.commit()
        print("SOST ERP Multi-Year Dataset seeded successfully: 4 years, 40 batches, 520 students, 12 subjects (3/year)!")
    except Exception as e:
        db.rollback()
        print(f"Error seeding SOST database: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
