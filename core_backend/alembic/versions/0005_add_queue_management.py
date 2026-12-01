"""Add queue_counters, queue_tickets, and queue_events tables.

Revision ID: 0005_add_queue_management
Revises: 0004_add_appointments
Create Date: 2026-11-28 11:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_add_queue_management"
down_revision: str | Sequence[str] | None = "0004_add_appointments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "queue_counters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("queue_date", sa.Date(), nullable=False),
        sa.Column(
            "last_number",
            sa.Integer(),
            server_default=sa.text("0"),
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
        sa.CheckConstraint(
            "last_number >= 0", name="ck_queue_counters_non_negative"
        ),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "facility_id",
            "service_id",
            "queue_date",
            name="uq_queue_counters_facility_service_date",
        ),
    )
    op.create_index(
        op.f("ix_queue_counters_facility_id"),
        "queue_counters",
        ["facility_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_counters_queue_date"),
        "queue_counters",
        ["queue_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_counters_service_id"),
        "queue_counters",
        ["service_id"],
        unique=False,
    )

    op.create_table(
        "queue_tickets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_number", sa.String(length=32), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=True),
        sa.Column("appointment_id", sa.Uuid(), nullable=True),
        sa.Column("registered_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("queue_date", sa.Date(), nullable=False),
        sa.Column("queue_number", sa.Integer(), nullable=False),
        sa.Column(
            "priority",
            sa.Enum(
                "NORMAL",
                "PRIORITY",
                "EMERGENCY",
                name="queue_priority_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "WAITING",
                "CALLED",
                "IN_SERVICE",
                "COMPLETED",
                "SKIPPED",
                "CANCELLED",
                name="queue_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "is_walk_in",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "emergency_escalated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("service_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "queue_number >= 1", name="ck_queue_tickets_positive_number"
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"], ["appointments.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["department_id"], ["departments.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["provider_id"], ["providers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["registered_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "facility_id",
            "service_id",
            "queue_date",
            "queue_number",
            name="uq_queue_tickets_daily_sequence",
        ),
    )
    op.create_index(
        op.f("ix_queue_tickets_appointment_id"),
        "queue_tickets",
        ["appointment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_department_id"),
        "queue_tickets",
        ["department_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_facility_id"),
        "queue_tickets",
        ["facility_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_patient_id"),
        "queue_tickets",
        ["patient_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_priority"),
        "queue_tickets",
        ["priority"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_provider_id"),
        "queue_tickets",
        ["provider_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_queue_date"),
        "queue_tickets",
        ["queue_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_registered_by_user_id"),
        "queue_tickets",
        ["registered_by_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_queue_tickets_service_date_status",
        "queue_tickets",
        ["facility_id", "service_id", "queue_date", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_service_id"),
        "queue_tickets",
        ["service_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_status"),
        "queue_tickets",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_tickets_ticket_number"),
        "queue_tickets",
        ["ticket_number"],
        unique=True,
    )
    op.create_index(
        "uq_queue_tickets_active_appointment",
        "queue_tickets",
        ["appointment_id"],
        unique=True,
        postgresql_where=sa.text(
            "appointment_id IS NOT NULL AND status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"
        ),
        sqlite_where=sa.text(
            "appointment_id IS NOT NULL AND status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"
        ),
    )
    op.create_index(
        "uq_queue_tickets_active_patient_service_day",
        "queue_tickets",
        ["patient_id", "service_id", "queue_date"],
        unique=True,
        postgresql_where=sa.text("status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"),
        sqlite_where=sa.text("status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"),
    )

    op.create_table(
        "queue_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("from_status", sa.String(length=20), nullable=True),
        sa.Column("to_status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("event_metadata", sa.JSON(), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["queue_tickets.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_queue_events_actor_user_id"),
        "queue_events",
        ["actor_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_queue_events_ticket_id"),
        "queue_events",
        ["ticket_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_queue_events_ticket_id"), table_name="queue_events")
    op.drop_index(op.f("ix_queue_events_actor_user_id"), table_name="queue_events")
    op.drop_table("queue_events")

    op.drop_index(
        "uq_queue_tickets_active_patient_service_day", table_name="queue_tickets"
    )
    op.drop_index("uq_queue_tickets_active_appointment", table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_ticket_number"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_status"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_service_id"), table_name="queue_tickets")
    op.drop_index("ix_queue_tickets_service_date_status", table_name="queue_tickets")
    op.drop_index(
        op.f("ix_queue_tickets_registered_by_user_id"), table_name="queue_tickets"
    )
    op.drop_index(op.f("ix_queue_tickets_queue_date"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_provider_id"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_priority"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_patient_id"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_facility_id"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_department_id"), table_name="queue_tickets")
    op.drop_index(op.f("ix_queue_tickets_appointment_id"), table_name="queue_tickets")
    op.drop_table("queue_tickets")

    op.drop_index(op.f("ix_queue_counters_service_id"), table_name="queue_counters")
    op.drop_index(op.f("ix_queue_counters_queue_date"), table_name="queue_counters")
    op.drop_index(op.f("ix_queue_counters_facility_id"), table_name="queue_counters")
    op.drop_table("queue_counters")
