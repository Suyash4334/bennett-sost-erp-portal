"""Alembic environment.

The database URL comes from the app (ERP_DATABASE_URL / default SQLite file), so
`alembic upgrade head` and the app always talk to the same database.
A connection can also be injected via `config.attributes["connection"]` (used by tests).
"""
import os
import sys
from logging.config import fileConfig

from alembic import context

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, engine  # noqa: E402
from app import models  # noqa: E402,F401  (registers all tables on Base.metadata)

config = context.config
injected_connection = config.attributes.get("connection")
if config.config_file_name is not None and injected_connection is None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite cannot ALTER most things in place
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    if injected_connection is not None:
        _run(injected_connection)
    else:
        with engine.connect() as connection:
            _run(connection)


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported; run against a database.")
run_migrations_online()
