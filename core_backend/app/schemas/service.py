"""Pydantic schemas for Medical Service management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.service import ServiceType


class _ServiceBase(BaseModel):
    service_name: str = Field(..., min_length=2, max_length=150)
    service_type: ServiceType
    average_consultation_minutes: float = Field(..., gt=0.0, le=240.0)

    @field_validator("service_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Service name must contain at least 2 characters.")
        return cleaned


class ServiceCreate(_ServiceBase):
    """Payload to create a medical service under an existing active department."""

    department_id: uuid.UUID


class ServiceUpdate(_ServiceBase):
    """Payload to update a medical service."""


class ServiceResponse(BaseModel):
    """Medical service representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    department_id: uuid.UUID
    service_name: str
    service_type: ServiceType
    average_consultation_minutes: float
    is_active: bool
    created_at: datetime
    updated_at: datetime
