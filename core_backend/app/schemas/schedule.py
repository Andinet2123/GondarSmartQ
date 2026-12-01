"""Pydantic schemas for ProviderSchedule management and appointment slot availability."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _ScheduleBase(BaseModel):
    day_of_week: int = Field(
        ..., ge=0, le=6, description="Day of week (0=Monday, 6=Sunday) in Africa/Addis_Ababa."
    )
    start_time: time = Field(
        ..., description="Shift start time in Africa/Addis_Ababa (HH:MM:SS)."
    )
    end_time: time = Field(
        ..., description="Shift end time in Africa/Addis_Ababa (HH:MM:SS)."
    )
    slot_duration_minutes: int = Field(
        default=20, ge=5, le=240, description="Appointment slot length in minutes."
    )
    effective_from: date | None = Field(
        default=None, description="Optional inclusive start date (Africa/Addis_Ababa)."
    )
    effective_until: date | None = Field(
        default=None, description="Optional inclusive end date (Africa/Addis_Ababa)."
    )

    @model_validator(mode="after")
    def validate_ranges(self) -> _ScheduleBase:
        if self.start_time.tzinfo is not None or self.end_time.tzinfo is not None:
            raise ValueError(
                "Schedule start_time and end_time represent Africa/Addis_Ababa wall-clock hours and must not include timezone offsets."
            )
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be strictly after start_time.")
        if (
            self.effective_from is not None
            and self.effective_until is not None
            and self.effective_until < self.effective_from
        ):
            raise ValueError("effective_until must be on or after effective_from.")
        return self


class ProviderScheduleCreate(_ScheduleBase):
    """Create a recurring weekly availability window for a provider."""


class ProviderScheduleUpdate(_ScheduleBase):
    """Update an existing provider schedule window."""


class ProviderScheduleResponse(BaseModel):
    """Provider schedule configuration response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_id: uuid.UUID
    day_of_week: int
    start_time: time
    end_time: time
    slot_duration_minutes: int
    is_active: bool
    effective_from: date | None
    effective_until: date | None
    created_at: datetime
    updated_at: datetime


class AvailableSlotResponse(BaseModel):
    """Single bookable appointment slot."""

    provider_id: uuid.UUID
    provider_name: str
    department_id: uuid.UUID
    facility_id: uuid.UUID
    start_at_clinic: datetime = Field(
        ..., description="Slot start timestamp in Africa/Addis_Ababa (+03:00)."
    )
    end_at_clinic: datetime = Field(
        ..., description="Slot end timestamp in Africa/Addis_Ababa (+03:00)."
    )
    start_at_utc: datetime = Field(..., description="Slot start timestamp in UTC.")
    slot_duration_minutes: int


class AvailabilityQueryResponse(BaseModel):
    """Available slots response including clinic timezone and emergency safety notice."""

    date: date
    timezone: str = "Africa/Addis_Ababa"
    emergency_notice: str | None = None
    slots: list[AvailableSlotResponse]
