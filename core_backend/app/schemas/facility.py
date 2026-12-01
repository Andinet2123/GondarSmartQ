"""Pydantic schemas for Facility management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import normalize_phone_number


class _FacilityBase(BaseModel):
    facility_name: str = Field(..., min_length=2, max_length=200)
    address: str = Field(..., min_length=2, max_length=255)
    contact_phone: str = Field(..., min_length=9, max_length=25)

    @field_validator("facility_name", "address")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("contact_phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone_number(value)


class FacilityCreate(_FacilityBase):
    """Payload to create a new Gondar health facility."""


class FacilityUpdate(_FacilityBase):
    """Payload to update an existing health facility."""


class FacilityResponse(BaseModel):
    """Public/authorized representation of a health facility."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    facility_name: str
    address: str
    contact_phone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
