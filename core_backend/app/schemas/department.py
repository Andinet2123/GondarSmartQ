"""Pydantic schemas for Department management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _DepartmentBase(BaseModel):
    department_name: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("department_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Department name must contain at least 2 characters.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None


class DepartmentCreate(_DepartmentBase):
    """Payload to create a department inside an existing active facility."""

    facility_id: uuid.UUID


class DepartmentUpdate(_DepartmentBase):
    """Payload to update an existing department."""


class DepartmentResponse(BaseModel):
    """Department representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    facility_id: uuid.UUID
    department_name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
