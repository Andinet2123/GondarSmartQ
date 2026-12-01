"""Pydantic schemas for Queue check-in, walk-ins, positions, transitions, and AI estimates."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import normalize_phone_number
from app.models.queue_ticket import QueuePriority, QueueStatus
from app.models.service import ServiceType


class QueueCheckInRequest(BaseModel):
    """Patient appointment check-in request."""

    appointment_id: uuid.UUID


class WalkInCreateRequest(BaseModel):
    """Staff walk-in registration request for an existing patient."""

    patient_phone: str = Field(..., min_length=9, max_length=25)
    facility_id: uuid.UUID
    department_id: uuid.UUID
    service_id: uuid.UUID
    provider_id: uuid.UUID | None = None
    priority: Literal["NORMAL", "PRIORITY"] = Field(
        default="NORMAL",
        description="Clinical staff priority (EMERGENCY services auto-escalate to EMERGENCY).",
    )
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("patient_phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone_number(value)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class QueueActionReasonRequest(BaseModel):
    """Optional or required reason payload for skip/cancel/call-next operations."""

    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class CallNextRequest(BaseModel):
    """Filter for calling the next eligible WAITING patient."""

    facility_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    provider_id: uuid.UUID | None = None


class QueueEventResponse(BaseModel):
    """Audit event entry for a queue ticket."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    event_type: str
    from_status: str | None
    to_status: str
    reason: str | None
    event_metadata: dict[str, Any] | None
    created_at: datetime


class PatientQueueTicketResponse(BaseModel):
    """Patient-safe queue ticket view (contains no other patients' data)."""

    id: uuid.UUID
    ticket_number: str
    facility_id: uuid.UUID
    facility_name: str
    department_id: uuid.UUID
    department_name: str
    service_id: uuid.UUID
    service_name: str
    service_type: ServiceType
    provider_id: uuid.UUID | None
    provider_name: str | None
    appointment_id: uuid.UUID | None
    queue_date: date
    queue_number: int
    priority: QueuePriority
    status: QueueStatus
    is_walk_in: bool
    emergency_escalated: bool
    emergency_guidance: str | None = None
    queue_position: int | None = Field(
        None, description="1-based position among active WAITING patients, or null if not waiting."
    )
    queue_ahead: int = Field(
        ..., ge=0, description="Number of active WAITING patients ahead in queue."
    )
    called: bool = Field(..., description="True when ticket status is CALLED.")
    checked_in_at: datetime
    called_at: datetime | None
    service_started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None


class StaffQueueTicketResponse(PatientQueueTicketResponse):
    """Operational queue view for authorized STAFF, PROVIDER, and ADMIN users."""

    patient_id: uuid.UUID
    patient_name: str
    registered_by_user_id: uuid.UUID | None
    notes: str | None


class QueuePositionResponse(BaseModel):
    """Dynamic queue position summary for the authenticated patient."""

    ticket_id: uuid.UUID
    ticket_number: str
    status: QueueStatus
    priority: QueuePriority
    queue_date: date
    queue_position: int | None
    queue_ahead: int
    called: bool
    emergency_escalated: bool
    emergency_guidance: str | None = None
    update_mechanism: str = "polling"
    checked_in_at: datetime


class WaitingTimeEstimateResponse(BaseModel):
    """Waiting-time estimate returned via Core Backend -> internal AI Service."""

    ticket_id: uuid.UUID
    ticket_number: str
    queue_status: QueueStatus
    queue_position: int | None
    queue_ahead: int
    estimated_wait_minutes: float | None = None
    unit: str = "minutes"
    prediction_status: Literal[
        "success",
        "ai_unavailable",
        "invalid_ai_response",
        "not_applicable",
        "excluded_emergency",
    ]
    is_ai_prediction: bool
    model_version: str | None = None
    data_source: str | None = None
    generated_at: datetime
    disclaimer: str
    emergency_guidance: str | None = None
