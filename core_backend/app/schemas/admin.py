"""Pydantic schemas for ADMIN staff/provider creation and facility assignments."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import normalize_phone_number, validate_password_complexity
from app.schemas.user import UserResponse


class AdminUserCreate(BaseModel):
    """Payload for ADMIN to create STAFF or PROVIDER accounts."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=150)
    phone_number: str = Field(..., min_length=9, max_length=25)
    email: EmailStr | None = Field(default=None)
    role: Literal["STAFF", "PROVIDER"]
    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Optional initial password; if omitted, a random secure password is generated and hashed.",
    )

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone_number(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_optional_password(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_password_complexity(value)


class AdminUserProvisionResponse(UserResponse):
    """Safe user profile returned when ADMIN provisions an account.

    When ADMIN omits `password`, a random initial temporary password is generated
    and returned once so it can be handed off securely and rotated on first login.
    """

    temporary_password: str | None = Field(
        default=None,
        description="One-time generated temporary password when password was omitted; null if ADMIN supplied a password.",
    )


class AdminPasswordResetRequest(BaseModel):
    """ADMIN-triggered password reset payload requiring explicit new password."""

    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(..., min_length=8, max_length=128)
    new_password_confirm: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return validate_password_complexity(value)

    @field_validator("new_password_confirm")
    @classmethod
    def clean_confirm(cls, value: str) -> str:
        return value

    def model_post_init(self, __context) -> None:
        if self.new_password != self.new_password_confirm:
            raise ValueError("New password and password confirmation do not match.")


class StaffAssignmentCreate(BaseModel):
    """Payload to assign a STAFF user to an active health facility."""

    user_id: uuid.UUID
    facility_id: uuid.UUID


class StaffAssignmentFacilityUpdate(BaseModel):
    """Payload to reassign a staff assignment to another active facility."""

    facility_id: uuid.UUID


class StaffAssignmentResponse(BaseModel):
    """Safe representation of a STAFF user's facility assignment."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    facility_id: uuid.UUID
    staff_name: str
    facility_name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
