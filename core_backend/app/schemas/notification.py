"""Pydantic schemas for SMS notifications and patient consent preferences."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.notification import (
    NotificationChannel,
    NotificationStatus,
    NotificationType,
)


class NotificationResponse(BaseModel):
    """Sanitized SMS outbox notification view (never exposes provider credentials)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notification_type: NotificationType
    channel: NotificationChannel
    recipient_phone: str
    patient_id: uuid.UUID
    facility_id: uuid.UUID | None
    appointment_id: uuid.UUID | None
    queue_ticket_id: uuid.UUID | None
    template_id: str
    message_body: str
    status: NotificationStatus
    provider_name: str | None
    provider_message_ref: str | None
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None
    last_attempt_at: datetime | None
    submitted_at: datetime | None
    delivered_at: datetime | None
    failure_code: str | None
    failure_reason: str | None
    idempotency_key: str
    created_at: datetime
    updated_at: datetime


class NotificationPreferenceResponse(BaseModel):
    """Patient SMS consent and preference view."""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    sms_opted_in: bool
    sms_opted_out: bool
    allow_essential_operational_sms: bool
    allow_informational_sms: bool
    quiet_hours_enabled: bool
    consent_updated_at: datetime | None


class NotificationPreferenceUpdate(BaseModel):
    """Request to update patient SMS opt-in, opt-out, and quiet-hours settings."""

    sms_opted_in: bool = Field(
        default=False, description="Explicit patient opt-in consent for SMS notifications."
    )
    sms_opted_out: bool = Field(
        default=False, description="Explicit opt-out halting all SMS dispatches."
    )
    allow_essential_operational_sms: bool = Field(
        default=True,
        description="Allow transactional appointment and queue call alerts when not opted out.",
    )
    allow_informational_sms: bool = Field(
        default=False,
        description="Allow optional informational/near-turn alerts.",
    )
    quiet_hours_enabled: bool = Field(
        default=False,
        description="Defer non-urgent SMS during configured clinic quiet hours.",
    )

    @model_validator(mode="after")
    def validate_opt_flags(self) -> NotificationPreferenceUpdate:
        if self.sms_opted_in and self.sms_opted_out:
            raise ValueError("Cannot enable both sms_opted_in and sms_opted_out simultaneously.")
        return self
