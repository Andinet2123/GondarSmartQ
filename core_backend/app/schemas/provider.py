"""Pydantic schemas for Provider management and department assignments."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProviderCreate(BaseModel):
    """Payload to link a PROVIDER user account to an active department."""

    user_id: uuid.UUID
    department_id: uuid.UUID


class ProviderDepartmentUpdate(BaseModel):
    """Payload to reassign a provider to another active department."""

    department_id: uuid.UUID


class ProviderResponse(BaseModel):
    """Provider profile with authorized department and facility context (no secrets)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    department_id: uuid.UUID
    facility_id: uuid.UUID = Field(..., description="Facility ID resolved via department.")
    full_name: str = Field(..., description="Provider display name.")
    department_name: str = Field(..., description="Assigned department name.")
    facility_name: str = Field(..., description="Assigned facility name.")
    is_active: bool
    created_at: datetime
    updated_at: datetime
