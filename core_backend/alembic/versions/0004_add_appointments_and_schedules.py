"""Add provider_schedules, appointments, and appointment_audit_logs tables.

Revision ID: 0004_add_appointments
Revises: 0003_add_staff_assignments
Create Date: 2026-11-28 10:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_add_appointments"
down_revision: str | Sequence[str] | None = "0003_add_staff_assignments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "provider_schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column(
            "slot_duration_minutes",
            sa.Integer(),
            server_default=sa.text("20"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_until", sa.Date(), nullable=True),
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
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_provider_schedules_day_of_week",
        ),
        sa.CheckConstraint(
            "end_time > start_time",
            name="ck_provider_schedules_valid_time_range",
        ),
        sa.CheckConstraint(
            "slot_duration_minutes >= 5 AND slot_duration_minutes <= 240",
            name="ck_provider_schedules_slot_duration",
        ),
        sa.CheckConstraint(
            "effective_until IS NULL OR effective_from IS NULL OR effective_until >= effective_from",
            name="ck_provider_schedules_effective_dates",
        ),
        sa.ForeignKeyConstraint(["provider_id"], ["providers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_provider_schedules_day_of_week"),
        "provider_schedules",
        ["day_of_week"],
        unique=False,
    )
    op.create_index(
        op.f("ix_provider_schedules_provider_id"),
        "provider_schedules",
        ["provider_id"],
        unique=False,
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference_number", sa.String(length=32), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("patient_notes", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "BOOKED",
                "CONFIRMED",
                "CHECKED_IN",
                "CANCELLED",
                "COMPLETED",
                "NO_SHOW",
                name="appointment_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
            "scheduled_end_at > scheduled_at",
            name="ck_appointments_valid_interval",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"], ["departments.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["provider_id"], ["providers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_appointments_department_id"),
        "appointments",
        ["department_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_facility_id"),
        "appointments",
        ["facility_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_patient_id"),
        "appointments",
        ["patient_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_provider_id"),
        "appointments",
        ["provider_id"],
        unique=False,
    )
    op.create_index(
        "ix_appointments_provider_scheduled_status",
        "appointments",
        ["provider_id", "scheduled_at", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_reference_number"),
        "appointments",
        ["reference_number"],
        unique=True,
    )
    op.create_index(
        op.f("ix_appointments_scheduled_at"),
        "appointments",
        ["scheduled_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_service_id"),
        "appointments",
        ["service_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_status"), "appointments", ["status"], unique=False
    )
    op.create_index(
        "uq_appointments_provider_active_slot",
        "appointments",
        ["provider_id", "scheduled_at"],
        unique=True,
        postgresql_where=sa.text("status IN ('BOOKED', 'CONFIRMED', 'CHECKED_IN')"),
        sqlite_where=sa.text("status IN ('BOOKED', 'CONFIRMED', 'CHECKED_IN')"),
    )

    op.create_table(
        "appointment_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("appointment_id", sa.Uuid(), nullable=False),
        sa.Column("changed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("from_status", sa.String(length=20), nullable=True),
        sa.Column("to_status", sa.String(length=20), nullable=False),
        sa.Column("previous_provider_id", sa.Uuid(), nullable=True),
        sa.Column("previous_scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=True),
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
            ["appointment_id"], ["appointments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_appointment_audit_logs_appointment_id"),
        "appointment_audit_logs",
        ["appointment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointment_audit_logs_changed_by_user_id"),
        "appointment_audit_logs",
        ["changed_by_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_appointment_audit_logs_changed_by_user_id"),
        table_name="appointment_audit_logs",
    )
    op.drop_index(
        op.f("ix_appointment_audit_logs_appointment_id"),
        table_name="appointment_audit_logs",
    )
    op.drop_table("appointment_audit_logs")

    op.drop_index("uq_appointments_provider_active_slot", table_name="appointments")
    op.drop_index(op.f("ix_appointments_status"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_service_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_scheduled_at"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_reference_number"), table_name="appointments")
    op.drop_index(
        "ix_appointments_provider_scheduled_status", table_name="appointments"
    )
    op.drop_index(op.f("ix_appointments_provider_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_patient_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_facility_id"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_department_id"), table_name="appointments")
    op.drop_table("appointments")

    op.drop_index(
        op.f("ix_provider_schedules_provider_id"), table_name="provider_schedules"
    )
    op.drop_index(
        op.f("ix_provider_schedules_day_of_week"), table_name="provider_schedules"
    )
    op.drop_table("provider_schedules")
