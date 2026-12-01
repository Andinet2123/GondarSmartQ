"""Provider ORM model linking a clinician user to a department."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.appointment import Appointment
    from app.models.department import Department
    from app.models.provider_schedule import ProviderSchedule
    from app.models.user import User


class Provider(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Clinician/provider assignment within a clinic department."""

    __tablename__ = "providers"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    user: Mapped[User] = relationship(
        "User",
        back_populates="provider_profile",
    )
    department: Mapped[Department] = relationship(
        "Department",
        back_populates="providers",
    )
    schedules: Mapped[list[ProviderSchedule]] = relationship(
        "ProviderSchedule",
        back_populates="provider",
        cascade="all, delete-orphan",
    )
    appointments: Mapped[list[Appointment]] = relationship(
        "Appointment",
        back_populates="provider",
    )
