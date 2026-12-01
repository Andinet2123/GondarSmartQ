"""Add notification_preferences and notifications outbox tables.

Revision ID: 0006_add_notifications
Revises: 0005_add_queue_management
Create Date: 2026-11-28 11:38:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_add_notifications"
down_revision: str | Sequence[str] | None = "0005_add_queue_management"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "sms_opted_in",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "sms_opted_out",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "allow_essential_operational_sms",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "allow_informational_sms",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "quiet_hours_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("consent_updated_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_notification_preferences_user_id"),
        "notification_preferences",
        ["user_id"],
        unique=True,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "notification_type",
            sa.Enum(
                "APPOINTMENT_BOOKED",
                "APPOINTMENT_CONFIRMED",
                "APPOINTMENT_CANCELLED",
                "APPOINTMENT_RESCHEDULED",
                "QUEUE_CHECKED_IN",
                "QUEUE_APPROACHING",
                "QUEUE_CALLED",
                name="notification_type_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "channel",
            sa.Enum("SMS", name="notification_channel_enum", native_enum=False),
            nullable=False,
        ),
        sa.Column("recipient_phone", sa.String(length=20), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("facility_id", sa.Uuid(), nullable=True),
        sa.Column("appointment_id", sa.Uuid(), nullable=True),
        sa.Column("queue_ticket_id", sa.Uuid(), nullable=True),
        sa.Column("template_id", sa.String(length=64), nullable=False),
        sa.Column("message_body", sa.String(length=500), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "PROCESSING",
                "SUBMITTED",
                "DELIVERED",
                "FAILED",
                "CANCELLED",
                name="notification_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("provider_name", sa.String(length=64), nullable=True),
        sa.Column("provider_message_ref", sa.String(length=128), nullable=True),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "max_attempts",
            sa.Integer(),
            server_default=sa.text("3"),
            nullable=False,
        ),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(length=64), nullable=True),
        sa.Column("failure_reason", sa.String(length=500), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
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
            "attempt_count >= 0", name="ck_notifications_attempt_non_neg"
        ),
        sa.CheckConstraint(
            "max_attempts >= 1", name="ck_notifications_max_attempts_pos"
        ),
        sa.ForeignKeyConstraint(
            ["appointment_id"], ["appointments.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"], ["facilities.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["patient_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["queue_ticket_id"], ["queue_tickets.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_notifications_appointment_id"),
        "notifications",
        ["appointment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_facility_id"),
        "notifications",
        ["facility_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_idempotency_key"),
        "notifications",
        ["idempotency_key"],
        unique=True,
    )
    op.create_index(
        op.f("ix_notifications_next_retry_at"),
        "notifications",
        ["next_retry_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_notification_type"),
        "notifications",
        ["notification_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_patient_id"),
        "notifications",
        ["patient_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_provider_message_ref"),
        "notifications",
        ["provider_message_ref"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_queue_ticket_id"),
        "notifications",
        ["queue_ticket_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_recipient_phone"),
        "notifications",
        ["recipient_phone"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_status"), "notifications", ["status"], unique=False
    )
    op.create_index(
        "ix_notifications_status_next_retry",
        "notifications",
        ["status", "next_retry_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_status_next_retry", table_name="notifications")
    op.drop_index(op.f("ix_notifications_status"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_recipient_phone"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_queue_ticket_id"), table_name="notifications")
    op.drop_index(
        op.f("ix_notifications_provider_message_ref"), table_name="notifications"
    )
    op.drop_index(op.f("ix_notifications_patient_id"), table_name="notifications")
    op.drop_index(
        op.f("ix_notifications_notification_type"), table_name="notifications"
    )
    op.drop_index(op.f("ix_notifications_next_retry_at"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_idempotency_key"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_facility_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_appointment_id"), table_name="notifications")
    op.drop_table("notifications")

    op.drop_index(
        op.f("ix_notification_preferences_user_id"),
        table_name="notification_preferences",
    )
    op.drop_table("notification_preferences")
