"""A1: academic structure tables + data migration from legacy string columns.

Revision ID: 0002_academic_structure
Revises: 0001_baseline
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.legacy_backfill import backfill_academic_structure

revision: str = "0002_academic_structure"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("code", sa.String(20), nullable=False, unique=True),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "programs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("department_id", sa.Integer, sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("duration_semesters", sa.Integer, nullable=False, server_default="8"),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("department_id", "name", name="uq_program_dept_name"),
    )
    op.create_index("ix_programs_department_id", "programs", ["department_id"])
    op.create_table(
        "sections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("program_id", sa.Integer, sa.ForeignKey("programs.id"), nullable=False),
        sa.Column("semester", sa.Integer, nullable=False),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("student_strength", sa.Integer, nullable=False, server_default="0"),
        sa.Column("department_id", sa.Integer, sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("program_id", "semester", "name", name="uq_section_program_sem_name"),
    )
    op.create_index("ix_sections_program_id", "sections", ["program_id"])
    op.create_index("ix_sections_department_id", "sections", ["department_id"])
    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
        sa.Column("building", sa.String(100)),
        sa.Column("capacity", sa.Integer, nullable=False),
        sa.Column("room_type", sa.String(20), nullable=False, server_default="LECTURE"),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.CheckConstraint("room_type IN ('LECTURE', 'LAB')", name="ck_room_type"),
        sa.CheckConstraint("capacity > 0", name="ck_room_capacity_positive"),
    )
    op.create_table(
        "timetable_periods",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("day_of_week", sa.Integer, nullable=False),
        sa.Column("period_no", sa.Integer, nullable=False),
        sa.Column("start_time", sa.String(5), nullable=False),
        sa.Column("end_time", sa.String(5), nullable=False),
        sa.UniqueConstraint("day_of_week", "period_no", name="uq_period_day_no"),
        sa.CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_period_day_range"),
    )
    op.create_table(
        "course_offerings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("section_id", sa.Integer, sa.ForeignKey("sections.id"), nullable=False),
        sa.Column("faculty_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("weekly_hours", sa.Integer, nullable=False, server_default="3"),
        sa.Column("session_type", sa.String(20), nullable=False, server_default="LECTURE"),
        sa.Column("lab_block_size", sa.Integer, nullable=False, server_default="1"),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("course_id", "section_id", "session_type", name="uq_offering_course_section_type"),
        sa.CheckConstraint("session_type IN ('LECTURE', 'LAB', 'TUTORIAL')", name="ck_offering_session_type"),
        sa.CheckConstraint("weekly_hours > 0", name="ck_offering_hours_positive"),
        sa.CheckConstraint("lab_block_size >= 1", name="ck_offering_block_positive"),
    )
    op.create_index("ix_course_offerings_course_id", "course_offerings", ["course_id"])
    op.create_index("ix_course_offerings_section_id", "course_offerings", ["section_id"])
    op.create_index("ix_course_offerings_faculty_id", "course_offerings", ["faculty_id"])
    op.create_table(
        "faculty_unavailability",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("faculty_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("day_of_week", sa.Integer, nullable=False),
        sa.Column("period_no", sa.Integer, nullable=False),
        sa.Column("reason", sa.String(255)),
        sa.UniqueConstraint("faculty_id", "day_of_week", "period_no", name="uq_unavail_faculty_slot"),
    )
    op.create_index("ix_faculty_unavailability_faculty_id", "faculty_unavailability", ["faculty_id"])
    op.create_table(
        "faculty_preferences",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("faculty_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("max_hours_per_day", sa.Integer),
        sa.Column("max_hours_per_week", sa.Integer),
        sa.Column("preferred_slots", sa.JSON),
    )

    # New nullable links on existing tables. The old string columns stay.
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("department_id", sa.Integer))
        batch.add_column(sa.Column("section_id", sa.Integer))
        batch.create_foreign_key("fk_users_department_id", "departments", ["department_id"], ["id"])
        batch.create_foreign_key("fk_users_section_id", "sections", ["section_id"], ["id"])
        batch.create_index("ix_users_department_id", ["department_id"])
        batch.create_index("ix_users_section_id", ["section_id"])
    with op.batch_alter_table("courses") as batch:
        batch.add_column(sa.Column("department_id", sa.Integer))
        batch.add_column(sa.Column("section_id", sa.Integer))
        batch.create_foreign_key("fk_courses_department_id", "departments", ["department_id"], ["id"])
        batch.create_foreign_key("fk_courses_section_id", "sections", ["section_id"], ["id"])
        batch.create_index("ix_courses_department_id", ["department_id"])
        batch.create_index("ix_courses_section_id", ["section_id"])

    # Data migration: legacy strings -> relational rows (see app/legacy_backfill.py)
    backfill_academic_structure(op.get_bind(), mark_demo=False)


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_index("ix_courses_section_id")
        batch.drop_index("ix_courses_department_id")
        batch.drop_constraint("fk_courses_section_id", type_="foreignkey")
        batch.drop_constraint("fk_courses_department_id", type_="foreignkey")
        batch.drop_column("section_id")
        batch.drop_column("department_id")
    with op.batch_alter_table("users") as batch:
        batch.drop_index("ix_users_section_id")
        batch.drop_index("ix_users_department_id")
        batch.drop_constraint("fk_users_section_id", type_="foreignkey")
        batch.drop_constraint("fk_users_department_id", type_="foreignkey")
        batch.drop_column("section_id")
        batch.drop_column("department_id")
    for table in (
        "faculty_preferences", "faculty_unavailability", "course_offerings",
        "timetable_periods", "rooms", "sections", "programs", "departments",
    ):
        op.drop_table(table)
