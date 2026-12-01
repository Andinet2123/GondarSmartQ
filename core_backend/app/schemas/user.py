"""Safe user response schemas (never exposing password hashes)."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class UserResponse(BaseModel):
    """Publicly safe representation of an authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique user identifier (UUID).")
    full_name: str = Field(..., description="User's full name.")
    phone_number: str = Field(..., description="Normalized phone number.")
    email: EmailStr | None = Field(None, description="Optional email address.")
    role: UserRole = Field(..., description="Assigned authorization role.")
    is_active: bool = Field(..., description="Whether the account is active.")
    created_at: datetime = Field(..., description="Account creation timestamp (UTC).")
