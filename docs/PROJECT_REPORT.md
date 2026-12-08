# Project Report: Bennett University — School of Science & Technology (SOST) College ERP Portal

**Project Title:** Centralized College ERP Portal for Faculty–Student–Admin Academic Workflow Management  
**Institution Domain:** Bennett University — School of Science & Technology (SOST)  
**Repository Root:** `college-erp-portal/`  
**Tech Stack:** FastAPI, SQLAlchemy 2.0, Alembic, SQLite, React 18, TypeScript, Vite, Tailwind CSS

---

## 1. Problem Statement & Motivation

Academic departments in engineering universities manage high-volume, interdependent workflows across multiple academic years, parallel student batches, and specialized tracks. Common operational bottlenecks include:

1. **Fragmented Academic Data**: Attendance registers, assignment uploads, gradebooks, timetables, and consultation bookings frequently live in disconnected spreadsheets, email threads, and external cloud links (e.g., Google Drive), causing broken links and version confusion.
2. **Poor Multi-Batch Visibility**: Faculty teaching across 1st–4th year cohorts and Deans auditing statutory 75% attendance compliance lack fast, unified controls to slice institutional records by **Academic Year**, **Batch**, and **Subject** simultaneously.
3. **Weak Role Governance**: Prototype campus portals often blur boundaries between administrative controls, faculty grading privileges, and student access, creating data-leakage risks across cohorts.

**Objective:** Design and implement a full-stack, role-governed **College ERP Portal** that unifies all SOST academic operations across **4 Academic Years, 40 Batches, 520 Students, and 12 Year-Specific Subjects**, with real validated file submissions, fast server-side filtering and sorting, automated attendance compliance tracking, and an immutable audit trail.

---

## 2. System Architecture

The system follows a decoupled three-tier client–server architecture:

```
┌────────────────────────────────────────────────────────────────────────────┐
│  PRESENTATION LAYER (frontend/ — React 18 + TypeScript + Tailwind + Vite)  │
│  • 18 Role-Specific Pages & 10 Reusable Components                         │
│  • AuthContext (JWT Bearer Persistence) & Typed API Client (api.ts)        │
│  • YearBatchFilterBar (One-Click Year / Batch / Subject / Search / Sort)   │
│  • Top Navigation & Browser History (pushState / popstate) Synchronization │
└───────────────────────────────────┬────────────────────────────────────────┘
                                    │ HTTPS / REST JSON & Multipart FormData
                                    │ (Vite Proxy: /api -> 127.0.0.1:8000)
                                    ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  APPLICATION & API LAYER (backend/app/ — Python FastAPI + Pydantic v2)     │
│  • 18 Modular Routers (Auth, Users, Attendance, Submissions, Gradebook,    │
│    Schedule, Appointments, Slots, Communication, Faculty HR, Calendar,     │
│    Notifications, Insights, Admin Management/People/Academics/Imports)     │
│  • RBAC Guards (permissions.py) & JWT + Bcrypt Auth (auth.py)              │
│  • Multi-Format File Validator & UUID Storage Engine (storage.py)          │
│  • Staged CSV/XLSX Bulk Import Engine (importing/) & Audit Logger          │
└──────────────────────────┬─────────────────────────────┬───────────────────┘
                           │ SQLAlchemy 2.0 + Alembic    │ Authenticated Streams
                           ▼                             ▼
┌─────────────────────────────────────────┐ ┌────────────────────────────────┐
│  DATA LAYER (backend/erp_portal.db)     │ │  FILE STORAGE                  │
│  • 24 Relational Tables                 │ │  backend/storage/uploads/      │
│  • Alembic Revisions 0001 -> 0004       │ │  • Reference Specs & Student   │
│  • SQL GROUP BY Aggregations (No N+1)   │ │    Submissions (SHA-256)       │
└─────────────────────────────────────────┘ └────────────────────────────────┘
```

### Key Architectural Decisions
- **Elimination of N+1 Queries**: Endpoints operating over 520 students and 18,720 attendance rows (`attendance.py`, `gradebook.py`, `admin_management.py`) use single-query SQL `GROUP BY` aggregations and bulk dictionary lookups so filtering/sorting responds in milliseconds.
- **Strict Role Isolation**:
  - `ADMIN` (`ADMIN-01`): Full campus supervision, institutional analytics, HR approvals, bulk imports, and audit logs.
  - `FACULTY`: Course-scoped operations, with explicit **Department Chair** oversight (`is_department_chair()` in `backend/app/permissions.py`) granting Dr. Rajesh Sharma (`FAC-CS-042`) access across all 12 SOST courses without relaxing isolation for regular faculty or students.
  - `STUDENT`: Restricted strictly to enrolled courses, personal attendance, own submissions, personal transcript, and own appointments.
- **Protected File Storage**: Uploaded files are validated for extension, MIME type, binary PDF signatures (where applicable), executable-extension blacklists, and max file size before writing outside static web roots with randomized UUID keys and `realpath` containment checks.

---

## 3. Modules Implemented

### 3.1 Unified Authentication & Portal Shell
- **`frontend/src/pages/Login.tsx`**, **`frontend/src/context/AuthContext.tsx`**, **`backend/app/routers/auth.py`**
- Strict single-form SSO login accepting Roll Number, Faculty ID, Admin ID, or institutional email (`@bennett.edu.in`) with bcrypt verification and JWT tokens. Features full-screen video background (`frontend/public/gate.mp4`) and zero pre-filled credentials or role tabs.
- **`frontend/src/App.tsx`**: Persistent top **Back / Return to Dashboard** navigation strip synchronized with browser/laptop Back button events.

### 3.2 Reusable Year, Batch, Subject & Sort Controls
- **`frontend/src/components/YearBatchFilterBar.tsx`**
- Provides one-click Academic Year pills (`All`, `Year 1`–`Year 4`), Batch pills (`All`, `B01`–`B10` mapped to `Y{n}-B01`..`Y{n}-B10`), dynamically year-filtered **Subject / Course dropdown**, live search box, and `asc`/`desc` sorting.
- Integrated into `StudentRosterPage.tsx`, `FacultyAttendancePage.tsx`, `FacultyAttendanceMarkerWidget.tsx`, `SubmissionsPage.tsx`, `GradebookPage.tsx`, `DailySchedulePage.tsx`, `MyAppointmentsPage.tsx`, `ManageSlotsPage.tsx`, and `AdminDashboard.tsx`.

### 3.3 Dynamic Multi-Format Assignment & File Submission System
- **`frontend/src/pages/SubmissionsPage.tsx`**, **`backend/app/routers/submissions.py`**, **`backend/app/storage.py`**
- Supports dynamic per-assignment format requirements (`PDF`, `DOCX`, `PPTX`, `ZIP`, `IMAGES`, `CODE`), single vs. multi-file uploads, deadlines with automatic `LATE` detection, resubmission version history, embedded in-browser PDF preview, and faculty evaluation with a batch-filterable **Submitted vs. Not Submitted** class roster.

### 3.4 Attendance Register & 75% Detention Risk Analytics
- **`frontend/src/pages/FacultyAttendancePage.tsx`**, **`frontend/src/pages/StudentAttendancePage.tsx`**, **`backend/app/routers/attendance.py`**
- Supports batch-scoped attendance marking, bulk mark-all actions, session history logs, and automated student attendance recovery calculation (classes needed to reach 75%).

### 3.5 Weighted Course Gradebook & CGPA Transcript
- **`frontend/src/pages/GradebookPage.tsx`**, **`backend/app/routers/gradebook.py`**
- Manages weighted assessments (`QUIZ`, `MID_TERM`, `LAB_VIVA`, `PROJECT`, `FINAL_EXAM`), batch grade entry, automatic letter-grade calculation, class distribution stats, and student CGPA transcripts.

### 3.6 Timetable, Office Hours & Consultations
- **`frontend/src/pages/DailySchedulePage.tsx`**, **`MyAppointmentsPage.tsx`**, **`ManageSlotsPage.tsx`**
- Day/week timetable filterable by Year, Batch, and Subject; recurring office-hour slots; student appointment booking with requisition slips; and Year/Batch badges on every faculty appointment card.

### 3.7 Academic Communication & Outlook 365 Mail Hub
- **`frontend/src/pages/CommunicationBridgePage.tsx`**, **`frontend/src/components/OutlookMailHub.tsx`**, **`backend/app/routers/communication.py`**
- Threaded academic doubt-clearance portal plus an integrated Microsoft Outlook 365 Mail & Contact Hub embedded in the Student Dashboard and Communication Bridge.

### 3.8 Faculty HR & Administrative Governance
- **`frontend/src/pages/FacultyHRPortalPage.tsx`**, **`frontend/src/components/FacultyAttendanceMarkerWidget.tsx`**, **`frontend/src/pages/AdminDashboard.tsx`**
- Live Check-In/Check-Out faculty terminal, leave applications & approvals, campus-wide or Year/Batch/Subject-filtered Institutional Analytics with an interactive Year-by-Year Cohort Breakdown table, faculty workload metrics, CSV/XLSX staged bulk imports (`backend/app/importing/`), and immutable `AuditLog` tracking.

---

## 4. Database Design & Seeded SOST Dataset

### Relational Schema Overview (`backend/app/models.py`)
The SQLite database contains **24 normalized tables** managed via Alembic (`backend/alembic/versions/0001`–`0004`):

| Category | Tables |
| :--- | :--- |
| **Users & Hierarchy** | `users` (with indexed `academic_year`, `batch`, `department_id`, `section_id`), `departments`, `programs`, `sections` |
| **Curriculum & Timetable** | `courses` (indexed `academic_year`), `course_enrollments`, `course_offerings`, `rooms`, `timetable_periods`, `schedule_items` |
| **Attendance & Evaluation** | `attendance_records`, `assignments`, `submissions` (unique per `(assignment_id, student_id)`), `assessments`, `grade_records` |
| **Consultations & Comms** | `slots`, `appointments`, `communication_messages`, `notices`, `notifications`, `academic_events` |
| **HR, Imports & Auditing** | `faculty_attendance`, `faculty_leaves`, `faculty_unavailability`, `faculty_preferences`, `import_batches`, `audit_logs` |

### Verified Seeded Dataset (`scripts/seed_sost_db.py` & `scripts/verify_sost_db.py`)

| Year | Cohort | Batches | Students (Unique Names) | Subjects (3/Year) | Attendance Rows | Healthy / Borderline / Shortage | Submissions | Gradebook Rows | Appointments |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **Year 1** | B.Tech 2026 | 10 (`Y1-B01`–`B10`) | 100 (`26CS1001`–`1100`) | `CS101`, `MA101`, `CS102` | 3,600 | 70 / 10 / 20 | 480 | 900 | 20 |
| **Year 2** | B.Tech 2025 | 10 (`Y2-B01`–`B10`) | 140 (`25CS2001`–`2140`) | `CS201`, `CS202`, `CS203` | 5,040 | 100 / 20 / 20 | 672 | 1,260 | 20 |
| **Year 3** | B.Tech 2024 | 10 (`Y3-B01`–`B10`) | 140 (`24CS3001`–`3140`) | `CS301`, `CS302`, `CS303` | 5,040 | 100 / 20 / 20 | 672 | 1,260 | 20 |
| **Year 4** | B.Tech 2023 | 10 (`Y4-B01`–`B10`) | 140 (`23CS4001`–`4140`) | `CS401`, `CS402`, `CS491` | 5,040 | 100 / 20 / 20 | 672 | 1,260 | 20 |
| **Total** | **SOST** | **40** | **520** | **12 Courses** | **18,720** | **370 / 70 / 80** | **2,496** | **4,680** | **80** |

---

## 5. Testing & Verification Notes

The project has been verified across four layers:

1. **Database Integrity Verification (`scripts/verify_sost_db.py`)**:
   - Confirmed exactly **4 Academic Years**, **40 Batches**, **520 unique students** (zero duplicate names), **12 distinct subjects** (3 per year), **1,560 enrollments**, **18,720 attendance records**, **24 assignments**, **2,496 submissions**, **36 assessments**, **4,680 grade records**, **1,584 schedules**, and **80 appointments**.
2. **Frontend TypeScript & Production Bundle Build (`npm run build`)**:
   - Compiled cleanly with `tsc && vite build` (1,500 transformed modules, 0 TypeScript or bundling errors).
3. **Live End-to-End API & Role Verification (`127.0.0.1:8000` via Vite proxy `localhost:5173`)**:
   - `ADMIN-01`: Verified 520 students, 40 batches, 12 courses, and Year/Batch/Subject-filtered institutional analytics (`200 OK`).
   - `FAC-CS-042`: Verified access to all 3 subjects and 6 assignments per year across Years 1–4, plus batch-filtered sorted Attendance and Gradebook queries (`200 OK`, zero `403`/`500` errors).
   - `26CS1001`, `25CS2001`, `24CS3001`, `23CS4001`: Verified each student logs in cleanly and loads strictly their own year's 3 subjects, attendance summary, 6 assignments, CGPA transcript, and weekly schedule (`200 OK`).
4. **Automated Pytest Integration Suite (`backend/tests/`)**:
   - 4 test modules covering authentication, CORS, RBAC, Alembic upgrades/downgrades, admin CRUD, bulk CSV/XLSX imports, audit logging, and PDF upload security.

---

## 6. Conclusion

The **Bennett University SOST College ERP Portal** delivers a complete, realistic, and cleanly engineered full-stack academic management system. By combining strict role-based security, normalized relational data across all 4 undergraduate years, validated file submissions, and fast one-click Year/Batch/Subject controls, the platform provides a production-minded foundation ready for faculty evaluation, live demonstration, and future cloud deployment.
