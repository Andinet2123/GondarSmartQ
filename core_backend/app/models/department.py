"""Department ORM model belonging to a health facility."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.provider import Provider
    from app.models.service import Service


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Clinical department within a facility (e.g., Outpatient, Pediatrics)."""

    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint(
            "facility_id",
            "department_name",
            name="uq_departments_facility_name",
        ),
    )

    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("facilities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    department_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    facility: Mapped[Facility] = relationship(
        "Facility",
        back_populates="departments",
    )
    services: Mapped[list[Service]] = relationship(
        "Service",
        back_populates="department",
        cascade="all, delete-orphan",
    )
    providers: Mapped[list[Provider]] = relationship(
        "Provider",
        back_populates="department",
        cascade="all, delete-orphan",
    )
