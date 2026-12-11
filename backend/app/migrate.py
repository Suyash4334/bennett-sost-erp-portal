"""Brings the database schema up to date at startup.

* Brand-new database  -> create all tables from the models, then stamp Alembic at head.
* Pre-Alembic database -> stamp the baseline revision, then run the migrations.
* Alembic-managed DB   -> run any pending migrations.
"""
import os
from typing import Any, Optional

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

from .config import BACKEND_DIR
from .database import Base, engine


def _ensure_dynamic_assignment_columns(connection: Connection) -> None:
    """Ensure new B.Tech Year / Batch / Section / Group & Multi-Format Multi-File columns exist."""
    insp = inspect(connection)
    tables = set(insp.get_table_names())
    if "users" in tables:
        user_cols = {c["name"] for c in insp.get_columns("users")}
        for col_name, col_def in [
            ("academic_year", "INTEGER"),
            ("batch", "VARCHAR(20)"),
        ]:
            if col_name not in user_cols:
                connection.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}"))

    if "courses" in tables:
        course_cols = {c["name"] for c in insp.get_columns("courses")}
        if "academic_year" not in course_cols:
            connection.execute(text("ALTER TABLE courses ADD COLUMN academic_year INTEGER"))

    if "notices" in tables:
        notice_cols = {c["name"] for c in insp.get_columns("notices")}
        for col_name, col_def in [
            ("target_year", "INTEGER"),
            ("target_batch", "VARCHAR(50)"),
        ]:
            if col_name not in notice_cols:
                connection.execute(text(f"ALTER TABLE notices ADD COLUMN {col_name} {col_def}"))

    if "assignments" in tables:
        assign_cols = {c["name"] for c in insp.get_columns("assignments")}
        additions = [
            ("academic_year", "VARCHAR(30) DEFAULT '3rd Year'"),
            ("target_section", "VARCHAR(50) DEFAULT 'Sec-A'"),
            ("target_batch", "VARCHAR(50) DEFAULT 'All Batches'"),
            ("student_group", "VARCHAR(80) DEFAULT 'All Students'"),
            ("allowed_formats", "VARCHAR(255) DEFAULT 'PDF'"),
            ("allow_multiple_files", "BOOLEAN NOT NULL DEFAULT 0"),
            ("max_files", "INTEGER NOT NULL DEFAULT 1"),
        ]
        for col_name, col_def in additions:
            if col_name not in assign_cols:
                connection.execute(text(f"ALTER TABLE assignments ADD COLUMN {col_name} {col_def}"))

    if "submissions" in tables:
        sub_cols = {c["name"] for c in insp.get_columns("submissions")}
        if "submitted_files" not in sub_cols:
            connection.execute(text("ALTER TABLE submissions ADD COLUMN submitted_files JSON"))


def _alembic_config(connection: Optional[Connection] = None) -> Any:
    from alembic.config import Config

    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


def migrate_connection(connection: Connection) -> None:
    """Apply the strategy above on an open connection (also used by tests)."""
    # On Vercel serverless, avoid importing alembic (backend/alembic/ can shadow the pip package)
    if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
        Base.metadata.create_all(bind=connection)
        _ensure_dynamic_assignment_columns(connection)
        return

    from alembic import command

    tables = set(inspect(connection).get_table_names())
    cfg = _alembic_config(connection)
    if "alembic_version" in tables:
        command.upgrade(cfg, "head")
    elif "users" in tables:  # legacy database created by create_all
        command.stamp(cfg, "0001_baseline")
        command.upgrade(cfg, "head")
    else:  # empty database
        Base.metadata.create_all(bind=connection)
        command.stamp(cfg, "head")
    _ensure_dynamic_assignment_columns(connection)


def prepare_database() -> None:
    with engine.begin() as connection:
        migrate_connection(connection)
