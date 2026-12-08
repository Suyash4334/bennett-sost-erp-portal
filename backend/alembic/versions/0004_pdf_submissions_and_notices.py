"""A3: PDF assignment & submission metadata, version history, and notice targeting.

Revision ID: 0004_pdf_submissions_and_notices
Revises: 0003_imports_and_audit
"""
from typing import Sequence, Union, Set

import sqlalchemy as sa
from alembic import op

revision: str = "0004_pdf_submissions_and_notices"
down_revision: Union[str, None] = "0003_imports_and_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table_name: str, column_name: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return any(c["name"] == column_name for c in insp.get_columns(table_name))


def _index_names(table_name: str) -> Set[str]:
    insp = sa.inspect(op.get_bind())
    return {i["name"] for i in insp.get_indexes(table_name) if i.get("name")}


def _uq_names(table_name: str) -> Set[str]:
    insp = sa.inspect(op.get_bind())
    return {u["name"] for u in insp.get_unique_constraints(table_name) if u.get("name")}


def _fk_names(table_name: str) -> Set[str]:
    insp = sa.inspect(op.get_bind())
    return {f["name"] for f in insp.get_foreign_keys(table_name) if f.get("name")}


def upgrade() -> None:
    if not _has_column("notices", "target_role"):
        with op.batch_alter_table("notices") as batch:
            batch.add_column(sa.Column("target_role", sa.String(20), server_default="ALL"))
            batch.add_column(sa.Column("department", sa.String(100), server_default="All Departments"))
            batch.add_column(sa.Column("author_id", sa.Integer))
            batch.create_foreign_key("fk_notices_author_id", "users", ["author_id"], ["id"])

    if not _has_column("assignments", "instructions"):
        with op.batch_alter_table("assignments") as batch:
            batch.add_column(sa.Column("instructions", sa.Text))
            batch.add_column(sa.Column("reference_file_name", sa.String(255)))
            batch.add_column(sa.Column("reference_storage_key", sa.String(255)))
            batch.add_column(sa.Column("reference_file_size", sa.Integer))
            batch.add_column(sa.Column("reference_mime_type", sa.String(100)))
            batch.add_column(sa.Column("allow_resubmission", sa.Boolean, nullable=False, server_default=sa.true()))
            batch.add_column(sa.Column("max_file_size_mb", sa.Integer, nullable=False, server_default="10"))
            batch.add_column(sa.Column("updated_at", sa.DateTime))
            batch.create_index("ix_assignments_course_id", ["course_id"])
            batch.create_index("ix_assignments_faculty_id", ["faculty_id"])

    if not _has_column("submissions", "file_storage_key"):
        with op.batch_alter_table("submissions") as batch:
            batch.add_column(sa.Column("file_storage_key", sa.String(255)))
            batch.add_column(sa.Column("original_filename", sa.String(255)))
            batch.add_column(sa.Column("file_size", sa.Integer))
            batch.add_column(sa.Column("mime_type", sa.String(100)))
            batch.add_column(sa.Column("file_sha256", sa.String(64)))
            batch.add_column(sa.Column("version", sa.Integer, nullable=False, server_default="1"))
            batch.add_column(sa.Column("is_late", sa.Boolean, nullable=False, server_default=sa.false()))
            batch.add_column(sa.Column("submission_history", sa.JSON))
            batch.add_column(sa.Column("evaluated_by", sa.Integer))
            batch.create_foreign_key("fk_submissions_evaluated_by", "users", ["evaluated_by"], ["id"])
            batch.create_index("ix_submissions_assignment_id", ["assignment_id"])
            batch.create_index("ix_submissions_student_id", ["student_id"])
            batch.create_unique_constraint(
                "uq_submission_assignment_student", ["assignment_id", "student_id"]
            )


def downgrade() -> None:
    if _has_column("submissions", "file_storage_key"):
        sub_idxs = _index_names("submissions")
        sub_uqs = _uq_names("submissions")
        sub_fks = _fk_names("submissions")
        with op.batch_alter_table("submissions") as batch:
            if "uq_submission_assignment_student" in sub_uqs:
                batch.drop_constraint("uq_submission_assignment_student", type_="unique")
            if "ix_submissions_student_id" in sub_idxs:
                batch.drop_index("ix_submissions_student_id")
            if "ix_submissions_assignment_id" in sub_idxs:
                batch.drop_index("ix_submissions_assignment_id")
            if "fk_submissions_evaluated_by" in sub_fks:
                batch.drop_constraint("fk_submissions_evaluated_by", type_="foreignkey")
            batch.drop_column("evaluated_by")
            batch.drop_column("submission_history")
            batch.drop_column("is_late")
            batch.drop_column("version")
            batch.drop_column("file_sha256")
            batch.drop_column("mime_type")
            batch.drop_column("file_size")
            batch.drop_column("original_filename")
            batch.drop_column("file_storage_key")

    if _has_column("assignments", "instructions"):
        ass_idxs = _index_names("assignments")
        with op.batch_alter_table("assignments") as batch:
            if "ix_assignments_faculty_id" in ass_idxs:
                batch.drop_index("ix_assignments_faculty_id")
            if "ix_assignments_course_id" in ass_idxs:
                batch.drop_index("ix_assignments_course_id")
            batch.drop_column("updated_at")
            batch.drop_column("max_file_size_mb")
            batch.drop_column("allow_resubmission")
            batch.drop_column("reference_mime_type")
            batch.drop_column("reference_file_size")
            batch.drop_column("reference_storage_key")
            batch.drop_column("reference_file_name")
            batch.drop_column("instructions")

    if _has_column("notices", "target_role"):
        not_fks = _fk_names("notices")
        with op.batch_alter_table("notices") as batch:
            if "fk_notices_author_id" in not_fks:
                batch.drop_constraint("fk_notices_author_id", type_="foreignkey")
            batch.drop_column("author_id")
            batch.drop_column("department")
            batch.drop_column("target_role")
