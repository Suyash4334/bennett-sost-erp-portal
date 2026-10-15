"""Baseline: the schema as it was before Alembic was introduced.

Existing databases created by `Base.metadata.create_all` are *stamped* with this
revision (see app/migrate.py); nothing is executed here.

Revision ID: 0001_baseline
Revises:
"""
from typing import Sequence, Union

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
