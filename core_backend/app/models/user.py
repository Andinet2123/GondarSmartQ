"""User ORM model for clinic patients, staff, providers, and administrators."""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.notification import Notification, NotificationPreference
    from app.models.provider import Provider
    from app.models.queue_ticket import QueueTicket
    from app.models.refresh_token import RefreshToken
    from app.models.staff_assignment import StaffFacilityAssignment


class UserRole(str, enum.Enum):
    """Supported application user roles."""

    PATIENT = "PATIENT"
    STAFF = "STAFF"
    PROVIDER = "PROVIDER"
    ADMIN = "ADMIN"


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered system user (never stores plain-text passwords)."""

    __tablename__ = "users"

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone_number: Mapped[str] = mapped_column(
        String(20), nullable=False, unique=True, index=True
    )
    email: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", native_enum=False),
        nullable=False,
        default=UserRole.PATIENT,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    provider_profile: Mapped[Provider | None] = relationship(
        "Provider",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    staff_assignments: Mapped[list[StaffFacilityAssignment]] = relationship(
        "StaffFacilityAssignment",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    appointments: Mapped[list[Appointment]] = relationship(
        "Appointment",
        back_populates="patient",
        cascade="all, delete-orphan",
    )
    queue_tickets: Mapped[list[QueueTicket]] = relationship(
        "QueueTicket",
        foreign_keys="QueueTicket.patient_id",
        back_populates="patient",
        cascade="all, delete-orphan",
    )
    notification_preference: Mapped[NotificationPreference | None] = relationship(
        "NotificationPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list[Notification]] = relationship(
        "Notification",
        back_populates="patient",
        cascade="all, delete-orphan",
    )
