"""Brings the database schema up to date at startup.

* Brand-new database  -> create all tables from the models, then stamp Alembic at head.
* Pre-Alembic database -> stamp the baseline revision, then run the migrations.
* Alembic-managed DB   -> run any pending migrations.
"""
import os
from typing import Optional

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Connection

from .config import BACKEND_DIR
from .database import Base, engine


def _alembic_config(connection: Optional[Connection] = None) -> Config:
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


def migrate_connection(connection: Connection) -> None:
    """Apply the strategy above on an open connection (also used by tests)."""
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


def prepare_database() -> None:
    with engine.begin() as connection:
        migrate_connection(connection)
