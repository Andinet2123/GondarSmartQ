"""Appointment ORM model and status enum for scheduled clinic visits."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.appointment_audit import AppointmentAuditLog
    from app.models.department import Department
    from app.models.facility import Facility
    from app.models.provider import Provider
    from app.models.service import Service
    from app.models.user import User


class AppointmentStatus(str, enum.Enum):
    """Supported appointment lifecycle statuses."""

    BOOKED = "BOOKED"
    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"


ACTIVE_APPOINTMENT_STATUSES = (
    AppointmentStatus.BOOKED,
    AppointmentStatus.CONFIRMED,
    AppointmentStatus.CHECKED_IN,
)


class Appointment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Scheduled clinic appointment linking patient, facility hierarchy, and provider."""

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            "scheduled_end_at > scheduled_at",
            name="ck_appointments_valid_interval",
        ),
        Index(
            "uq_appointments_provider_active_slot",
            "provider_id",
            "scheduled_at",
            unique=True,
            postgresql_where=text("status IN ('BOOKED', 'CONFIRMED', 'CHECKED_IN')"),
            sqlite_where=text("status IN ('BOOKED', 'CONFIRMED', 'CHECKED_IN')"),
        ),
        Index(
            "ix_appointments_provider_scheduled_status",
            "provider_id",
            "scheduled_at",
            "status",
        ),
    )

    reference_number: Mapped[str] = mapped_column(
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
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("providers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    scheduled_end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    patient_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus, name="appointment_status_enum", native_enum=False),
        nullable=False,
        default=AppointmentStatus.BOOKED,
        index=True,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    checked_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    patient: Mapped[User] = relationship("User", back_populates="appointments")
    facility: Mapped[Facility] = relationship("Facility")
    department: Mapped[Department] = relationship("Department")
    service: Mapped[Service] = relationship("Service")
    provider: Mapped[Provider] = relationship("Provider", back_populates="appointments")
    audit_logs: Mapped[list[AppointmentAuditLog]] = relationship(
        "AppointmentAuditLog",
        back_populates="appointment",
        cascade="all, delete-orphan",
        order_by="AppointmentAuditLog.created_at.asc()",
    )
