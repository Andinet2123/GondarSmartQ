"""Add staff_facility_assignments table for facility-level STAFF authorization.

Revision ID: 0003_add_staff_assignments
Revises: 0002_add_refresh_tokens
Create Date: 2026-11-28 10:12:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_add_staff_assignments"
down_revision: str | Sequence[str] | None = "0002_add_refresh_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "staff_facility_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_staff_facility_assignments_facility_id"),
        "staff_facility_assignments",
        ["facility_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_staff_facility_assignments_user_id"),
        "staff_facility_assignments",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "uq_staff_facility_active_assignment",
        "staff_facility_assignments",
        ["user_id", "facility_id"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
        sqlite_where=sa.text("is_active = 1"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_staff_facility_active_assignment",
        table_name="staff_facility_assignments",
    )
    op.drop_index(
        op.f("ix_staff_facility_assignments_user_id"),
        table_name="staff_facility_assignments",
    )
    op.drop_index(
        op.f("ix_staff_facility_assignments_facility_id"),
        table_name="staff_facility_assignments",
    )
    op.drop_table("staff_facility_assignments")
