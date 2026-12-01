"""ProviderSchedule ORM model defining recurring weekly clinic availability."""

from __future__ import annotations

import uuid
from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Time,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.provider import Provider


class ProviderSchedule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Provider working-hour window in Africa/Addis_Ababa local clinic time."""

    __tablename__ = "provider_schedules"
    __table_args__ = (
        CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_provider_schedules_day_of_week",
        ),
        CheckConstraint(
            "end_time > start_time",
            name="ck_provider_schedules_valid_time_range",
        ),
        CheckConstraint(
            "slot_duration_minutes >= 5 AND slot_duration_minutes <= 240",
            name="ck_provider_schedules_slot_duration",
        ),
        CheckConstraint(
            "effective_until IS NULL OR effective_from IS NULL OR effective_until >= effective_from",
            name="ck_provider_schedules_effective_dates",
        ),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("providers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_duration_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=20, server_default=text("20")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    provider: Mapped[Provider] = relationship("Provider", back_populates="schedules")
