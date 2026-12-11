"""Vercel Serverless ASGI entrypoint for the Bennett University SOST ERP Portal."""
import gzip
import os
import shutil
import sys
from pathlib import Path

# Preload installed `alembic` package before adding backend/ (which has a local alembic/ scripts dir)
import alembic  # noqa: F401
import alembic.command  # noqa: F401

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    # Append (not insert at 0) so backend/alembic/ never shadows the installed `alembic` package
    sys.path.append(str(BACKEND_DIR))

if os.environ.get("VERCEL"):
    tmp_db = Path("/tmp/erp_portal.db")
    tmp_uploads = Path("/tmp/erp_uploads")
    tmp_uploads.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("ERP_DATABASE_URL", f"sqlite:///{tmp_db}")
    os.environ.setdefault("ERP_UPLOAD_DIR", str(tmp_uploads))
    os.environ.setdefault("ERP_DEMO_MODE", "false")
    os.environ.setdefault("ERP_SEED_DEMO", "true")

    if not tmp_db.exists():
        snapshot_gz = BACKEND_DIR / "seed_snapshot.db.gz"
        if snapshot_gz.exists():
            with gzip.open(snapshot_gz, "rb") as src, open(tmp_db, "wb") as dst:
                shutil.copyfileobj(src, dst)
            os.environ["ERP_SKIP_STARTUP_MIGRATE"] = "1"
    else:
        os.environ["ERP_SKIP_STARTUP_MIGRATE"] = "1"

from app.main import app  # noqa: E402, F401
