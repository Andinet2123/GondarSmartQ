"""Pydantic schemas for Appointment booking, rescheduling, cancellation, and audit logs."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.datetime_utils import ensure_aware_datetime
from app.models.appointment import AppointmentStatus


class AppointmentCreateRequest(BaseModel):
    """Patient appointment booking request (patient_id is always taken from JWT)."""

    facility_id: uuid.UUID
    department_id: uuid.UUID
    service_id: uuid.UUID
    provider_id: uuid.UUID
    scheduled_at: datetime = Field(
        ...,
        description=(
            "Timezone-aware ISO-8601 appointment start datetime "
            "(e.g. '2026-12-01T09:00:00+03:00' for Africa/Addis_Ababa or UTC 'Z')."
        ),
    )
    patient_notes: str | None = Field(default=None, max_length=500)

    @field_validator("scheduled_at")
    @classmethod
    def validate_aware_scheduled_at(cls, value: datetime) -> datetime:
        return ensure_aware_datetime(value)

    @field_validator("patient_notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class AppointmentCancelRequest(BaseModel):
    """Cancellation payload requiring a clear reason."""

    cancellation_reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("cancellation_reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("Cancellation reason must contain at least 3 characters.")
        return cleaned


class AppointmentRescheduleRequest(BaseModel):
    """Reschedule request specifying new provider (optional, defaults to current) and slot."""

    provider_id: uuid.UUID | None = Field(
        default=None, description="Optional target provider ID (defaults to existing provider)."
    )
    scheduled_at: datetime = Field(
        ...,
        description="Timezone-aware ISO-8601 datetime for the new slot.",
    )
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("scheduled_at")
    @classmethod
    def validate_aware_scheduled_at(cls, value: datetime) -> datetime:
        return ensure_aware_datetime(value)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class AppointmentAuditLogResponse(BaseModel):
    """Audit trail entry for appointment lifecycle changes."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    changed_by_user_id: uuid.UUID | None
    action: str
    from_status: str | None
    to_status: str
    previous_provider_id: uuid.UUID | None
    previous_scheduled_at: datetime | None
    notes: str | None
    created_at: datetime


class AppointmentResponse(BaseModel):
    """Full authorized appointment response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference_number: str
    patient_id: uuid.UUID
    patient_name: str
    facility_id: uuid.UUID
    facility_name: str
    department_id: uuid.UUID
    department_name: str
    service_id: uuid.UUID
    service_name: str
    provider_id: uuid.UUID
    provider_name: str
    scheduled_at: datetime
    scheduled_end_at: datetime
    scheduled_at_clinic: datetime = Field(
        ..., description="Appointment start in Africa/Addis_Ababa (+03:00)."
    )
    patient_notes: str | None
    status: AppointmentStatus
    cancellation_reason: str | None
    cancelled_at: datetime | None
    checked_in_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    audit_logs: list[AppointmentAuditLogResponse] = Field(default_factory=list)
