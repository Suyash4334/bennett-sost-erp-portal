# Bennett University — School of Science & Technology (SOST) College ERP Portal

> **A full-stack, role-based University Academic Operating System managing 4 Academic Years, 40 Batches, 520 Students, 12 SOST Subjects, and end-to-end Faculty–Student–Admin workflows.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.2-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.2-3178C6?style=flat&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC?style=flat&logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy_2.0_%2B_Alembic-003B57?style=flat&logo=sqlite&logoColor=white)](https://www.sqlite.org)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Key Features & Modules](#2-key-features--modules)
3. [Role-Based Access Control (RBAC)](#3-role-based-access-control-rbac)
4. [Tech Stack & System Architecture](#4-tech-stack--system-architecture)
5. [Project Directory Structure](#5-project-directory-structure)
6. [Database & SOST Dataset Summary](#6-database--sost-dataset-summary)
7. [REST API Reference](#7-rest-api-reference)
8. [Setup & Installation Guide](#8-setup--installation-guide)
9. [Evaluator Walkthrough & Demo Credentials](#9-evaluator-walkthrough--demo-credentials)
10. [Automated Testing & Verification](#10-automated-testing--verification)
11. [Future Scope & Known Limitations](#11-future-scope--known-limitations)

---

## 1. Project Overview

University engineering schools manage thousands of overlapping academic workflows every semester—batch-wise attendance compliance, dynamic assignment file submissions, weighted gradebooks, faculty office-hour consultations, daily schedules, and dean-level audits. Managing these across spreadsheets and disconnected tools creates fragmented records and poor visibility.

The **Bennett University SOST College ERP Portal** unifies all academic operations for the **School of Science & Technology (SOST)** into a single web platform powered by **FastAPI + SQLAlchemy + Alembic** on the backend and **React + TypeScript + Tailwind CSS + Vite** on the frontend.

The system models a realistic, relational **4-year B.Tech Computer Science & Engineering** cohort:
- **4 Academic Years**: 1st Year (`B.Tech 2026`), 2nd Year (`B.Tech 2025`), 3rd Year (`B.Tech 2024`), and 4th Year (`B.Tech 2023`).
- **40 Batches**: `Y1-B01` through `Y4-B10` (10 batches per year) mapped across 5 specialization tracks (**CSE Core**, **AI & ML**, **Cyber Security**, **Data Science**, **Cloud Computing**).
- **520 Unique Students** and **10 SOST Faculty** (+ **1 Dean / Super-Admin**) linked across **12 Year-Specific Subjects** (3 distinct courses per year).

---

## 2. Key Features & Modules

### Authentication, Navigation & Institutional Security
- **Strict Unified SSO Login (`Login.tsx` & `routers/auth.py`)**: Single credential entry form (Roll Number, Faculty ID, Admin ID, or `@bennett.edu.in` email + password) with full-screen institutional video background (`frontend/public/gate.mp4`), bcrypt password hashing, JWT Bearer authentication, and zero hardcoded role-switching or demo bypasses (`ERP_DEMO_MODE=false`).
- **Top Back / Dashboard Bar & Hardware Back Integration (`App.tsx`)**: Synchronizes every portal module view with `window.history.pushState` / `popstate` so browser and laptop Back navigation works seamlessly alongside a persistent top navigation bar.

### One-Click Multi-Year, Batch & Subject Filtering (`YearBatchFilterBar.tsx`)
- Reusable filter & sort bar integrated across **Student Roster**, **Faculty Attendance**, **Faculty Attendance Marker Widget**, **Assignments & Submissions**, **Course Gradebook**, **Daily Schedule**, **My Appointments**, **Manage Slots**, and **Admin Dashboard**:
  - **Academic Year Pills**: `All Years`, `Year 1 (2026)`, `Year 2 (2025)`, `Year 3 (2024)`, `Year 4 (2023)`
  - **Batch Pills**: `All`, `B01`–`B10` (automatically scoped to `Y{year}-B01`..`Y{year}-B10`)
  - **Dynamic Subject / Course Dropdown**: Automatically narrows to the 3 subjects belonging to the selected year
  - **Live Search & Column Sorting**: Server-side sorting (`asc` / `desc`) by Roll Number, Student Name, Attendance %, Marks/Grade, Submission Status, Batch, or CGPA

### Dynamic Multi-Format Assignment & File Submission System (`SubmissionsPage.tsx`, `routers/submissions.py`, `storage.py`)
- Faculty create year-, batch-, and subject-specific assignments specifying exact **file format rules** (`PDF`, `DOCX`, `PPTX`, `ZIP`, `IMAGES`, `CODE`), single vs. multi-file limits, deadlines, max marks, resubmission policies, and optional reference PDF specifications.
- Students view only assignments for their enrolled subjects, upload validated files directly from their device (with live in-browser PDF preview), and track status (`PENDING`, `SUBMITTED`, `LATE`, `GRADED`, `RESUBMISSION_REQUIRED`).
- Files are stored outside static web roots in `backend/storage/uploads/` with randomized UUID keys, SHA-256 checksums, version history, and authenticated streaming endpoints (preview & download).
- Faculty review both **Submitted** and **Not Submitted (Missing)** students inside a batch-filterable, sortable roster modal and record marks + written feedback.

### Attendance Register & 75% Statutory Compliance (`FacultyAttendancePage.tsx`, `StudentAttendancePage.tsx`, `routers/attendance.py`)
- Faculty mark lecture/lab attendance (`PRESENT`, `ABSENT`, `LATE`) with remarks, batch-scoped bulk actions, and historical session logs powered by fast SQL `GROUP BY` aggregations.
- Students track subject-wise attendance, statutory 75% standing (`ELIGIBLE`, `BORDERLINE`, `SHORTAGE_DETENTION_RISK`), and the exact number of consecutive classes needed to recover above 75%.

### Weighted Course Gradebook & CGPA Transcripts (`GradebookPage.tsx`, `routers/gradebook.py`)
- Faculty create weighted assessments (`QUIZ`, `MID_TERM`, `FINAL_EXAM`, `LAB_VIVA`, `PROJECT`, `ASSIGNMENT`), batch-record marks & feedback, and inspect class averages and letter-grade distributions (`A+`, `A`, `B+`, `B`, `C`, `F`).
- Students view their consolidated academic transcript, weighted course scores, and computed **Cumulative GPA (CGPA)**.

### Timetable, Office Hours & Student–Faculty Consultations
- **Daily Schedule (`DailySchedulePage.tsx`, `routers/schedule.py`)**: Day-by-day and full-week schedules filterable by Year, Batch, and Subject, with one-click jump to taking attendance.
- **Office-Hour Slots & Appointments (`ManageSlotsPage.tsx`, `MyAppointmentsPage.tsx`, `routers/slots.py`, `routers/appointments.py`)**: Faculty publish recurring consultation slots; students book cabin/online/lab appointments with urgency tags and printable requisition slips; faculty approve, reject, or complete requests with Year & Batch badges on every card.

### Academic Communication & Microsoft Outlook 365 Hub (`CommunicationBridgePage.tsx`, `OutlookMailHub.tsx`, `routers/communication.py`)
- Threaded academic doubt-clearance discussions and course announcements directly inside the ERP.
- Integrated **Microsoft Outlook 365 Mail & Contact Hub** inside the Student Dashboard and Communication Bridge allowing students and faculty to compose institutional mail, manage contacts, and launch Outlook Web with pre-addressed faculty/student recipients.

### Faculty HR & Dean/Admin Governance (`FacultyHRPortalPage.tsx`, `AdminDashboard.tsx`)
- **Faculty HR (`routers/faculty_hr.py`)**: Live biometric-style Check-In / Check-Out terminal (`FacultyAttendanceMarkerWidget.tsx`), work mode tracking, working-hour logs, and leave applications (`CL`, `ML`, `EL`, `OD`).
- **Admin Dashboard (`routers/admin_management.py`, `admin_people.py`, `admin_academics.py`, `admin_imports.py`)**:
  - Campus-wide or Year/Batch/Subject-sliced **Institutional Analytics** (enrollment, 75% detention risk breakdown, grading velocity, interactive Year-by-Year Cohort Breakdown table).
  - Faculty workload monitoring, course & curriculum management, HR attendance overrides & leave approvals.
  - Staged **CSV/XLSX Bulk Import** pipeline (`backend/app/importing/`) with validation before commit and an immutable **Audit & Security Trail** (`AuditLog`).

---

## 3. Role-Based Access Control (RBAC)

```
ADMIN (Dean / Super-Admin)
  └── Full institutional analytics, faculty/student governance, HR overrides,
      curriculum management, staged bulk imports, and audit logs
        │
        ▼
FACULTY (Department Chair & Course Professors)
  └── Attendance marking, assignment publishing & evaluation, gradebook control,
      office-hour slots, appointments, communication threads, and Faculty HR
      (Department Chair FAC-CS-042 holds cross-SOST oversight across all 12 courses)
        │
        ▼
STUDENT (B.Tech Years 1–4)
  └── Enrolled courses only: attendance tracker, direct file submission uploads,
      gradebook & CGPA transcript, weekly timetable, appointments, Outlook Mail Hub
```

Enforced server-side in [`backend/app/permissions.py`](backend/app/permissions.py) and [`backend/app/auth.py`](backend/app/auth.py) on every API route.

---

## 4. Tech Stack & System Architecture

### Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18.2, TypeScript 5.2, Vite 5.1, Tailwind CSS 3.4, Lucide React Icons |
| **Backend** | Python 3.10+, FastAPI 0.110+, Uvicorn, Pydantic v2, Python-Multipart |
| **Database & Migrations** | SQLite (`erp_portal.db`, configurable via `ERP_DATABASE_URL`), SQLAlchemy 2.0 ORM, Alembic 1.13+ |
| **Security & Auth** | PyJWT (HS256 Bearer tokens), Bcrypt / Passlib password hashing, strict CORS & path-traversal containment |
| **Data Processing & Testing** | Pandas + OpenPyXL (CSV/XLSX staged bulk imports), Pytest + HTTPX (automated integration tests) |

### Architecture Diagram

```mermaid
flowchart LR
    Browser["Browser SPA\nReact 18 + TypeScript + Tailwind\n(Vite :5173)"]
    Proxy["Vite Dev Proxy\n/api -> 127.0.0.1:8000"]
    API["FastAPI Application\n18 Modular Routers + RBAC Guards\n(Uvicorn :8000)"]
    ORM["SQLAlchemy 2.0 ORM\n+ Alembic Migrations"]
    DB[("SQLite Database\nbackend/erp_portal.db\n24 Relational Tables")]
    FS[("Local File Storage\nbackend/storage/uploads/\nUUID + SHA-256 Verified")]

    Browser --> Proxy --> API
    API --> ORM --> DB
    API --> FS
```

---

## 5. Project Directory Structure

```text
college-erp-portal/
├── .gitignore                          # Excludes venv, node_modules, dist, DBs, logs, uploads, secrets
├── LICENSE                             # MIT License
├── README.md                           # Project documentation (this file)
├── start.bat                           # One-click Windows launcher (Backend :8000 + Frontend :5173)
├── start.sh                            # One-click Linux/macOS launcher
├── stop.sh                             # Stop running portal services (Unix)
├── host.sh                             # Optional Cloudflare Tunnel hosting script
├── run_portal.sh                       # Full-stack + Cloudflare tunnel runner
│
├── backend/
│   ├── .env.example                    # Safe environment configuration template
│   ├── alembic.ini                     # Alembic migration configuration
│   ├── pytest.ini                      # Pytest runner settings
│   ├── requirements.txt                # Production Python dependencies
│   ├── requirements-dev.txt            # Development/test dependencies (pytest, httpx)
│   ├── run.sh                          # Standalone backend startup script
│   ├── alembic/versions/               # Schema migrations (0001_baseline .. 0004_pdf_submissions_and_notices)
│   ├── app/
│   │   ├── main.py                     # FastAPI entry point, CORS, router registration, SPA serving
│   │   ├── config.py                   # Environment variable loader & defaults
│   │   ├── database.py                 # SQLAlchemy engine & SessionLocal
│   │   ├── models.py                   # 24 SQLAlchemy ORM models
│   │   ├── schemas.py                  # Core Pydantic v2 request/response schemas
│   │   ├── schemas_admin.py            # Admin governance & import schemas
│   │   ├── auth.py                     # JWT creation/validation & bcrypt password hashing
│   │   ├── permissions.py              # RBAC dependencies & Department Chair helpers
│   │   ├── migrate.py                  # Startup Alembic runner + column verification
│   │   ├── seed.py                     # Deterministic SOST 4-Year / 40-Batch / 520-Student seeder
│   │   ├── seed_academic.py            # Academic periods, rooms, offerings, faculty preferences
│   │   ├── legacy_backfill.py          # Idempotent relational department/section backfill
│   │   ├── storage.py                  # Multi-format & PDF upload validation, UUID keys, SHA-256
│   │   ├── audit.py                    # Transactional audit log writer
│   │   ├── admin_common.py             # Shared admin helpers
│   │   ├── importing/                  # Staged CSV/XLSX bulk import specs & service
│   │   └── routers/                    # 18 FastAPI API routers
│   │       ├── auth.py                 ├── users.py
│   │       ├── attendance.py           ├── gradebook.py
│   │       ├── submissions.py          ├── appointments.py
│   │       ├── slots.py                ├── schedule.py
│   │       ├── communication.py        ├── faculty_hr.py
│   │       ├── notifications.py        ├── calendar.py
│   │       ├── insights.py             ├── admin_management.py
│   │       ├── admin_people.py         ├── admin_academics.py
│   │       ├── admin_imports.py        └── agent_meta.py
│   └── tests/                          # Automated pytest integration suite
│       ├── conftest.py                 ├── test_a0_stabilise.py
│       ├── test_a1_structure.py        ├── test_a2_admin.py
│       └── test_a3_pdf_and_rbac.py
│
├── frontend/
│   ├── index.html                      # SPA HTML entry
│   ├── package.json                    # NPM dependencies & build scripts
│   ├── vite.config.ts                  # Vite config & /api proxy to 127.0.0.1:8000
│   ├── tailwind.config.js              # Tailwind CSS configuration
│   ├── tsconfig.json                   # TypeScript compiler configuration
│   ├── public/                         # gate.mp4 login background, robots.txt, sitemap.xml, llms.txt
│   └── src/
│       ├── main.tsx & App.tsx          # App shell, role routing, top Back bar & history sync
│       ├── context/AuthContext.tsx     # Authentication state & JWT persistence
│       ├── services/api.ts             # Typed REST API client
│       ├── types/index.ts              # Shared TypeScript interfaces
│       ├── components/                 # 10 reusable UI components
│       │   ├── YearBatchFilterBar.tsx  ├── OutlookMailHub.tsx
│       │   ├── Header.tsx              ├── Sidebar.tsx
│       │   ├── StatusBadge.tsx         ├── FacultyAttendanceMarkerWidget.tsx
│       │   ├── BookAppointmentModal.tsx├── AppointmentDetailModal.tsx
│       │   ├── AppointmentActionModal.tsx
│       │   └── NotificationCenterModal.tsx
│       └── pages/                      # 18 portal module views
│           ├── Login.tsx               ├── AdminDashboard.tsx
│           ├── FacultyDashboard.tsx    ├── StudentDashboard.tsx
│           ├── StudentRosterPage.tsx   ├── FacultyDirectoryPage.tsx
│           ├── FacultyAttendancePage.tsx
│           ├── StudentAttendancePage.tsx
│           ├── SubmissionsPage.tsx     ├── GradebookPage.tsx
│           ├── DailySchedulePage.tsx   ├── MyAppointmentsPage.tsx
│           ├── ManageSlotsPage.tsx     ├── CommunicationBridgePage.tsx
│           ├── CampusNoticesPage.tsx   ├── AcademicCalendarPage.tsx
│           ├── FacultyHRPortalPage.tsx └── StudentProfilePage.tsx
│
├── scripts/
│   ├── seed_sost_db.py                 # Standalone DB migration & SOST seed runner (--reset option)
│   └── verify_sost_db.py               # Prints per-year database integrity & row count report
│
└── docs/
    └── PROJECT_REPORT.md               # Formal academic project report ready for submission
```

---

## 6. Database & SOST Dataset Summary

The database schema (`backend/app/models.py`) defines **24 relational tables** managed through Alembic migrations (`0001_baseline` through `0004_pdf_submissions_and_notices`) plus startup column verification in `backend/app/migrate.py`:
- **Core & Academic Hierarchy**: `users`, `departments`, `programs`, `sections`, `courses`, `course_enrollments`, `course_offerings`, `rooms`, `timetable_periods`
- **Operations & Workflows**: `attendance_records`, `assignments`, `submissions`, `assessments`, `grade_records`, `schedule_items`, `slots`, `appointments`, `communication_messages`, `notices`, `notifications`, `academic_events`
- **HR & Governance**: `faculty_attendance`, `faculty_leaves`, `faculty_unavailability`, `faculty_preferences`, `import_batches`, `audit_logs`

### Verified Seeded Dataset Breakdown (`backend/app/seed.py`)

Running `scripts/seed_sost_db.py --reset` deterministically seeds the complete **School of Science & Technology (SOST)** dataset:

| Academic Year | Cohort | Batches (10/Year) | Students | Subjects (3/Year) | Attendance Rows | Attendance Tiers (≥78% / 75–78% / <75%) | Submissions | Gradebook Rows | Appointments |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **Year 1** | B.Tech 2026 | `Y1-B01` – `Y1-B10` | 100 (`26CS1001`–`26CS1100`) | `CS101`, `MA101`, `CS102` | 3,600 | 70 / 10 / 20 | 480 | 900 | 20 |
| **Year 2** | B.Tech 2025 | `Y2-B01` – `Y2-B10` | 140 (`25CS2001`–`25CS2140`) | `CS201`, `CS202`, `CS203` | 5,040 | 100 / 20 / 20 | 672 | 1,260 | 20 |
| **Year 3** | B.Tech 2024 | `Y3-B01` – `Y3-B10` | 140 (`24CS3001`–`24CS3140`) | `CS301`, `CS302`, `CS303` | 5,040 | 100 / 20 / 20 | 672 | 1,260 | 20 |
| **Year 4** | B.Tech 2023 | `Y4-B01` – `Y4-B10` | 140 (`23CS4001`–`23CS4140`) | `CS401`, `CS402`, `CS491` | 5,040 | 100 / 20 / 20 | 672 | 1,260 | 20 |
| **Total** | **SOST (Years 1–4)** | **40 Batches** | **520 Unique Students** | **12 Courses** | **18,720** | **370 / 70 / 80** | **2,496** | **4,680** | **80** |

**Additional Seeded Records**: 1 Super-Admin (`ADMIN-01`), 10 SOST Faculty (`FAC-CS-042` through `FAC-SE-205`), 1,560 Course Enrollments, 24 Subject-wise Assignments (6 per year, single distinct file formats), 36 Gradebook Assessments, 30 Faculty Office-Hour Slots, 1,584 Timetable Schedules, 6 Targeted Campus Notices, 158 Faculty HR Attendance Punches, and 3 Faculty Leave Records.

---

## 7. REST API Reference

Interactive OpenAPI / Swagger documentation is automatically served at `http://127.0.0.1:8000/docs`.

| Domain | Router File | Key Endpoints |
| :--- | :--- | :--- |
| **Authentication** | `routers/auth.py` | `POST /api/auth/login`, `GET /api/auth/me` |
| **Users & Notices** | `routers/users.py` | `GET /api/users/students` (`year`, `batch`, `course_id`, `search`, `sort_by`, `order`), `GET /api/users/batches`, `GET /api/users/faculty`, `GET /api/users/stats`, `GET/POST/DELETE /api/users/notices`, `PATCH /api/users/me/profile` |
| **Attendance** | `routers/attendance.py` | `GET /api/attendance/courses` (`year`), `GET /api/attendance/course/{id}/roster` (`date`, `year`, `batch`, `search`, `sort_by`, `order`), `POST /api/attendance/take`, `GET /api/attendance/course/{id}/history`, `GET /api/attendance/my-summary` |
| **Assignments & Submissions** | `routers/submissions.py` | `GET/POST /api/submissions/assignments`, `PUT/DELETE /api/submissions/assignments/{id}`, `POST/GET /api/submissions/assignments/{id}/reference`, `POST /api/submissions/assignments/{id}/upload`, `GET /api/submissions/assignments/{id}/submissions`, `GET /api/submissions/assignments/{id}/roster-status`, `GET /api/submissions/{id}/file`, `POST /api/submissions/{id}/grade` |
| **Gradebook** | `routers/gradebook.py` | `GET /api/gradebook/courses` (`year`), `GET /api/gradebook/course/{id}` (`year`, `batch`, `search`, `sort_by`, `order`), `POST/DELETE /api/gradebook/assessment`, `POST /api/gradebook/grades`, `GET /api/gradebook/my-grades` |
| **Timetable** | `routers/schedule.py` | `GET /api/schedule/my` (`day_of_week`, `year`, `batch`, `course_code`), `GET /api/schedule/today`, `POST/DELETE /api/schedule/` |
| **Appointments & Slots** | `routers/appointments.py`, `routers/slots.py` | `GET /api/appointments/my` (`status_filter`, `year`, `batch`, `course_id`, `search`, `sort_by`, `order`), `POST /api/appointments/book`, `PATCH /api/appointments/{id}/status`, `DELETE /api/appointments/{id}/cancel`, `GET/POST/DELETE /api/slots/` |
| **Communication & Alerts** | `routers/communication.py`, `routers/notifications.py`, `routers/calendar.py` | `/api/communication/threads`, `/api/communication/send`, `/api/communication/announcement`, `/api/notifications/`, `/api/calendar/events` |
| **Faculty HR & Insights** | `routers/faculty_hr.py`, `routers/insights.py` | `/api/faculty-hr/punch`, `/api/faculty-hr/my-summary`, `/api/faculty-hr/leave/apply`, `/api/faculty-hr/admin/overview`, `/api/insights/attendance-risk`, `/api/insights/faculty-action-center` |
| **Admin Governance** | `routers/admin_management.py`, `admin_people.py`, `admin_academics.py`, `admin_imports.py` | `GET /api/admin-management/institutional-analytics` (`year`, `batch`, `course_id`), `/api/admin-management/faculty-workloads`, `/api/admin/departments`, `/api/admin/programs`, `/api/admin/sections`, `/api/admin/imports/{kind}`, `/api/admin/audit-logs` |

---

## 8. Setup & Installation Guide

### Prerequisites
- **Python 3.10+**
- **Node.js 18+** & **npm**

### Option A — Quick Start (Windows)
Double-click [`start.bat`](start.bat) (or run `start.bat` from Command Prompt). It automatically creates the Python virtual environment, installs dependencies, launches the FastAPI backend on `http://127.0.0.1:8000`, and starts the Vite frontend on `http://localhost:5173`.

### Option B — Manual Step-by-Step Setup

1. **Configure Environment Variables (Optional)**
   ```bash
   cp backend/.env.example backend/.env
   ```
   Key variables in `backend/.env`:
   - `ERP_ENV=development`
   - `ERP_SECRET_KEY=<your-random-secret>`
   - `ERP_DEMO_MODE=false` (enforces strict unified login)
   - `ERP_DATABASE_URL=sqlite:///./erp_portal.db`

2. **Install Backend Dependencies & Initialize/Seed Database**
   ```bash
   cd backend
   python -m venv venv

   # Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # Linux / macOS:
   # source venv/bin/activate

   pip install -r requirements.txt
   cd ..

   # Migrate schema and populate the full 4-Year / 40-Batch / 520-Student SOST dataset:
   python scripts/seed_sost_db.py --reset

   # Verify exact per-year database counts:
   python scripts/verify_sost_db.py
   ```

3. **Run Backend Server (Port 8000)**
   ```bash
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

4. **Install Frontend Dependencies & Run Dev Server (Port 5173)**
   ```bash
   cd frontend
   npm install
   npm run dev -- --host 0.0.0.0 --port 5173
   ```

5. **Open the Portal**
   - Frontend Web App: `http://localhost:5173`
   - FastAPI Swagger Docs: `http://127.0.0.1:8000/docs`

---

## 9. Evaluator Walkthrough & Demo Credentials

All seeded accounts use the default password **`password123`**:

| Role | Identifier | Email | Name / Scope |
| :--- | :--- | :--- | :--- |
| **Admin / Dean** | `ADMIN-01` | `admin@bennett.edu.in` | Dr. Arvind Verma — Dean, SOST (Campus-wide governance) |
| **Faculty (Chair)** | `FAC-CS-042` | `rajesh.sharma@bennett.edu.in` | Dr. Rajesh Sharma — Professor & Chair (All 4 years & 12 subjects) |
| **Faculty (AI/ML)** | `FAC-CS-109` | `anita.deshmukh@bennett.edu.in` | Dr. Anita Deshmukh — Course Professor (`CS302`) |
| **Year 1 Student** | `26CS1001` | *(auto-generated `@bennett.edu.in`)* | Batch `Y1-B01` (`CS101`, `MA101`, `CS102`) |
| **Year 2 Student** | `25CS2001` | *(auto-generated `@bennett.edu.in`)* | Batch `Y2-B01` (`CS201`, `CS202`, `CS203`) |
| **Year 3 Student** | `24CS3001` | *(auto-generated `@bennett.edu.in`)* | Batch `Y3-B01` (`CS301`, `CS302`, `CS303`) |
| **Year 4 Student** | `23CS4001` | *(auto-generated `@bennett.edu.in`)* | Batch `Y4-B01` (`CS401`, `CS402`, `CS491`) |

### Recommended Evaluation Flow
1. **Log in as `ADMIN-01`**:
   - Explore **Institutional Analytics & Pulse** — view campus-wide metrics for all 520 students / 40 batches / 12 subjects, then click any **Year**, **Batch**, or **Subject** filter (or click a row in the Year-by-Year Cohort Breakdown table) to watch compliance and grading charts recalculate live.
   - Check **Student Registry**, **Faculty Workloads**, **Faculty HR**, **Consultations Ledger**, and the **Audit & Security Trail**.
2. **Log in as `FAC-CS-042`**:
   - Open **Take Attendance** → click Year 1 / 2 / 3 / 4 → observe the Subject dropdown dynamically update to that year's 3 subjects and filter to any batch (`Y2-B01`..`Y2-B10`), sort by Attendance %, and submit attendance.
   - Open **Assignments & Submissions** → click **View Submissions & Class Roster** on any assignment → filter by Batch, preview a submitted PDF in-app, inspect Missing students, and record marks/feedback.
   - Open **Course Gradebook**, **Daily Schedule**, **My Appointments**, and **Manage Slots** to test Year/Batch/Subject filtering and sorting.
3. **Log in as `25CS2001` (Year 2) or `23CS4001` (Year 4)**:
   - Verify the student sees strictly their own year's 3 subjects, attendance risk tracker, 6 assignments (with direct file upload), CGPA transcript, weekly timetable, and **Outlook 365 Mail Hub**.
   - Test the top **Back / Return to Dashboard** bar and browser Back button across views.

---

## 10. Automated Testing & Verification

### Database Verification
```bash
python scripts/verify_sost_db.py
```

### Frontend TypeScript & Production Build Check
```bash
cd frontend
npm run build
```

### Backend Pytest Suite
```bash
cd backend
pip install -r requirements-dev.txt
pytest tests -v
```
Tests cover authentication & RBAC guards (`test_a0_stabilise.py`), Alembic migrations & academic structure constraints (`test_a1_structure.py`), Admin CRUD, staged CSV/XLSX imports & audit logs (`test_a2_admin.py`), and file submission validation & isolation (`test_a3_pdf_and_rbac.py`).

---

## 11. Future Scope & Known Limitations

- **Database Engine**: Uses SQLite by default for zero-config local evaluation; migrating to PostgreSQL in production only requires updating `ERP_DATABASE_URL` in `backend/.env`.
- **File Storage**: Assignment and submission files are stored on the local filesystem (`backend/storage/uploads/`); production deployments can swap `storage.py` to an S3/GCS bucket backend.
- **Email Integration**: The **Outlook 365 Mail Hub** uses deep-link Outlook Web composition and local institutional directory lookup; adding Microsoft Graph API OAuth2 would enable real-time inbox sync inside the portal.
- **Automated Timetable Solver**: The academic structure tables (`rooms`, `timetable_periods`, `course_offerings`, `faculty_unavailability`, `faculty_preferences`) are already modeled in SQLAlchemy and ready for a constraint-based auto-scheduler module.

---

See [`docs/PROJECT_REPORT.md`](docs/PROJECT_REPORT.md) for the complete academic project report.
