"""Queue management ORM models: QueueCounter, QueueTicket, and QueueEvent."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.department import Department
    from app.models.facility import Facility
    from app.models.provider import Provider
    from app.models.service import Service
    from app.models.user import User


class QueuePriority(str, enum.Enum):
    """Clinic queue priority tiers (emergency bypasses ordinary ordering)."""

    NORMAL = "NORMAL"
    PRIORITY = "PRIORITY"
    EMERGENCY = "EMERGENCY"


class QueueStatus(str, enum.Enum):
    """Queue ticket lifecycle states."""

    WAITING = "WAITING"
    CALLED = "CALLED"
    IN_SERVICE = "IN_SERVICE"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"


ACTIVE_QUEUE_STATUSES = (
    QueueStatus.WAITING,
    QueueStatus.CALLED,
    QueueStatus.IN_SERVICE,
    QueueStatus.SKIPPED,
)


class QueueCounter(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Atomic daily queue sequence counter scoped by (facility, service, date)."""

    __tablename__ = "queue_counters"
    __table_args__ = (
        UniqueConstraint(
            "facility_id",
            "service_id",
            "queue_date",
            name="uq_queue_counters_facility_service_date",
        ),
        CheckConstraint("last_number >= 0", name="ck_queue_counters_non_negative"),
    )

    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("facilities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    queue_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    last_number: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )


class QueueTicket(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Patient queue ticket created from appointment check-in or staff walk-in registration."""

    __tablename__ = "queue_tickets"
    __table_args__ = (
        UniqueConstraint(
            "facility_id",
            "service_id",
            "queue_date",
            "queue_number",
            name="uq_queue_tickets_daily_sequence",
        ),
        CheckConstraint("queue_number >= 1", name="ck_queue_tickets_positive_number"),
        Index(
            "uq_queue_tickets_active_appointment",
            "appointment_id",
            unique=True,
            postgresql_where=text(
                "appointment_id IS NOT NULL AND status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"
            ),
            sqlite_where=text(
                "appointment_id IS NOT NULL AND status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"
            ),
        ),
        Index(
            "uq_queue_tickets_active_patient_service_day",
            "patient_id",
            "service_id",
            "queue_date",
            unique=True,
            postgresql_where=text("status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"),
            sqlite_where=text("status IN ('WAITING', 'CALLED', 'IN_SERVICE', 'SKIPPED')"),
        ),
        Index(
            "ix_queue_tickets_service_date_status",
            "facility_id",
            "service_id",
            "queue_date",
            "status",
        ),
    )

    ticket_number: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, index=True
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("services.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    provider_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("providers.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    registered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    queue_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    queue_number: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[QueuePriority] = mapped_column(
        Enum(QueuePriority, name="queue_priority_enum", native_enum=False),
        nullable=False,
        default=QueuePriority.NORMAL,
        index=True,
    )
    status: Mapped[QueueStatus] = mapped_column(
        Enum(QueueStatus, name="queue_status_enum", native_enum=False),
        nullable=False,
        default=QueueStatus.WAITING,
        index=True,
    )
    is_walk_in: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    emergency_escalated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    checked_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    called_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    service_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    patient: Mapped[User] = relationship(
        "User", foreign_keys=[patient_id], back_populates="queue_tickets"
    )
    facility: Mapped[Facility] = relationship("Facility")
    department: Mapped[Department] = relationship("Department")
    service: Mapped[Service] = relationship("Service")
    provider: Mapped[Provider | None] = relationship("Provider")
    appointment: Mapped[Appointment | None] = relationship("Appointment")
    events: Mapped[list[QueueEvent]] = relationship(
        "QueueEvent",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="QueueEvent.created_at.asc()",
    )


class QueueEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audit event history for queue check-ins, calls, escalations, skips, and completions."""

    __tablename__ = "queue_events"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("queue_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    ticket: Mapped[QueueTicket] = relationship("QueueTicket", back_populates="events")
