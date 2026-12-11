import os
import sys
import traceback

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="Bennett University ERP Portal - Academic Operating System API",
    description="""
# Bennett University — Academic Operating System API
An enterprise-grade, role-based REST API powering a university academic ecosystem across three hierarchical tiers:
- **ADMIN**: Academic ecosystem oversight, faculty workload balancing, course curriculum & section allocation.
- **FACULTY**: Course gradebook matrix, tests & examinations, schedule-linked attendance requirements, student consultations, faculty HR logs.
- **STUDENT**: Attendance risk recovery calculations, deadline prioritization, academic transcripts with CGPA, appointment bookings.

### AI Agent Resources:
- **LLM Manifest**: [/llms.txt](/llms.txt)
- **Comprehensive Agent Spec**: [/llms-full.txt](/llms-full.txt)
- **JSON Manifest & Selectors**: [/api/agent/manifest](/api/agent/manifest)
- **Robots Directive**: [/robots.txt](/robots.txt)
    """,
    version="2.4.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={
        "name": "Academic Affairs & ERP Office",
        "email": "admin@college.edu",
    },
)

# B-05 FIX: CORS must not use wildcard origins when allow_credentials=True.
# Load allowed origins from ERP_ALLOWED_ORIGINS env var (comma-separated) or default to localhost dev origins.
_origins_env = os.environ.get("ERP_ALLOWED_ORIGINS", "")
if _origins_env.strip():
    ALLOWED_ORIGINS = [o.strip() for o in _origins_env.split(",") if o.strip()]
else:
    # Development defaults — tighten this for production
    ALLOWED_ORIGINS = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:5000",
        "http://127.0.0.1:5000",
        "https://suyash4334.github.io",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^(chrome-extension|moz-extension)://.*$|^https://[a-z0-9-]+\.(hf\.space|vercel\.app)$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

SNAPSHOT_LOADED = False
SessionLocal = None
User = None
_STARTUP_ERROR = None
_STARTUP_TRACEBACK = None

try:
    from app.config import SNAPSHOT_LOADED as _SNAP
    from app.database import SessionLocal as _SL
    from app.models import User as _User
    from app.migrate import prepare_database
    from app.seed import seed_database
    from app.seed_academic import seed_academic_structure
    from app.routers import (
        auth, appointments, slots, users, schedule, attendance,
        submissions, communication, faculty_hr, gradebook, notifications,
        calendar, admin_management, insights, agent_meta,
        admin_people, admin_academics, admin_imports,
    )

    SNAPSHOT_LOADED = _SNAP
    SessionLocal = _SL
    User = _User

    # Initialize database schema & seed (skipped on serverless cold starts using pre-seeded snapshot)
    if os.environ.get("ERP_SKIP_STARTUP_MIGRATE") != "1":
        prepare_database()  # create/stamp/upgrade the schema with Alembic (or create_all on Vercel)
        seed_database()
        seed_academic_structure()

    # Register AI Agent Meta Router (Must precede generic frontend handlers)
    app.include_router(agent_meta.router)

    # Register Core Routers
    app.include_router(auth.router)
    app.include_router(appointments.router)
    app.include_router(slots.router)
    app.include_router(users.router)
    app.include_router(schedule.router)
    app.include_router(attendance.router)
    app.include_router(submissions.router)
    app.include_router(submissions.assignments_router)
    app.include_router(communication.router)
    app.include_router(faculty_hr.router)
    app.include_router(gradebook.router)
    app.include_router(notifications.router)
    app.include_router(calendar.router)
    app.include_router(admin_management.router)
    app.include_router(insights.router)
    app.include_router(admin_people.router)
    app.include_router(admin_academics.router)
    app.include_router(admin_imports.router)
except Exception as e:
    _STARTUP_ERROR = f"{type(e).__name__}: {e}"
    _STARTUP_TRACEBACK = traceback.format_exc()
    print(f"Database/Router startup error: {_STARTUP_ERROR}\n{_STARTUP_TRACEBACK}")

@app.get("/api/health")
def health_check():
    # B-12 FIX: Return real current timestamp instead of hardcoded stale value.
    import datetime as _dt
    user_count = None
    if SessionLocal is not None and User is not None:
        try:
            db = SessionLocal()
            try:
                user_count = db.query(User).count()
            finally:
                db.close()
        except Exception as e:
            user_count = f"err:{e}"
    return {
        "status": "healthy" if _STARTUP_ERROR is None else "degraded",
        "timestamp": _dt.datetime.utcnow().isoformat() + "Z",
        "snapshot_loaded": SNAPSHOT_LOADED,
        "users": user_count,
        "startup_error": _STARTUP_ERROR,
        "startup_traceback": _STARTUP_TRACEBACK,
    }

# Serve frontend build if dist exists
dist_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
assets_dir = os.path.join(dist_dir, "assets")

if os.path.exists(assets_dir):
    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

if os.path.exists(os.path.join(dist_dir, "index.html")):
    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
    def serve_frontend(full_path: str = ""):
        file_path = os.path.join(dist_dir, full_path)
        if full_path and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(dist_dir, "index.html"))
else:
    @app.get("/")
    def root():
        return {
            "portal": "College ERP Appointment Booking System",
            "status": "Operational",
            "academic_session": "2026-27 (Odd Semester)",
            "docs_url": "/docs"
        }
