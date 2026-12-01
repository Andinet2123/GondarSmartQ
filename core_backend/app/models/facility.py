"""Facility ORM model representing a Gondar public health facility."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.department import Department
    from app.models.staff_assignment import StaffFacilityAssignment


class Facility(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Health facility participating in GondarSmartQ."""

    __tablename__ = "facilities"

    facility_name: Mapped[str] = mapped_column(
        String(200), nullable=False, unique=True, index=True
    )
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    departments: Mapped[list[Department]] = relationship(
        "Department",
        back_populates="facility",
        cascade="all, delete-orphan",
    )
    staff_assignments: Mapped[list[StaffFacilityAssignment]] = relationship(
        "StaffFacilityAssignment",
        back_populates="facility",
        cascade="all, delete-orphan",
    )
