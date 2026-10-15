"""Central place for environment-based configuration.

Values are read from real environment variables first; a local `backend/.env`
file (see `.env.example`) is loaded for development convenience.
"""
import os

from dotenv import load_dotenv

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_BACKEND_DIR, ".env"))

BACKEND_DIR = _BACKEND_DIR


def env_flag(name: str, default: bool = False) -> bool:
    """Read a boolean flag such as ERP_DEMO_MODE=true."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def is_production() -> bool:
    return os.environ.get("ERP_ENV", "development").strip().lower() == "production"


def demo_mode_enabled() -> bool:
    """Demo helpers (persona switching, demo user list) are off unless explicitly enabled.

    Read at call time (not import time) so it can be toggled in tests.
    """
    return env_flag("ERP_DEMO_MODE", default=False)


def database_url() -> str:
    return os.environ.get(
        "ERP_DATABASE_URL", f"sqlite:///{os.path.join(_BACKEND_DIR, 'erp_portal.db')}"
    )


def seed_demo_enabled() -> bool:
    """Demo academic data (rooms, demo offerings...) is seeded unless ERP_SEED_DEMO=false.

    Defaults to off in production.
    """
    return env_flag("ERP_SEED_DEMO", default=not is_production())
