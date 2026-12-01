"""StaffFacilityAssignment ORM model binding STAFF users to authorized facilities."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.user import User


class StaffFacilityAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Associates a STAFF user with an authorized health facility."""

    __tablename__ = "staff_facility_assignments"
    __table_args__ = (
        Index(
            "uq_staff_facility_active_assignment",
            "user_id",
            "facility_id",
            unique=True,
            postgresql_where=text("is_active = true"),
            sqlite_where=text("is_active = 1"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("facilities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    user: Mapped[User] = relationship("User", back_populates="staff_assignments")
    facility: Mapped[Facility] = relationship(
        "Facility", back_populates="staff_assignments"
    )
