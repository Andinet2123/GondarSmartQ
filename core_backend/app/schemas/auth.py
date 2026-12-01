"""Pydantic request and response schemas for authentication endpoints."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import normalize_phone_number, validate_password_complexity
from app.schemas.user import UserResponse


class RegisterRequest(BaseModel):
    """Public patient registration request (role is always forced to PATIENT)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(
        ..., min_length=2, max_length=150, description="Patient full name."
    )
    phone_number: str = Field(
        ...,
        min_length=9,
        max_length=25,
        description="Phone number (e.g., 0912345678 or +251912345678).",
    )
    email: EmailStr | None = Field(
        default=None, description="Optional email address."
    )
    password: str = Field(
        ..., min_length=8, max_length=128, description="Account password."
    )
    password_confirm: str = Field(
        ..., min_length=8, max_length=128, description="Password confirmation."
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        return normalize_phone_number(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_complexity(value)

    @model_validator(mode="after")
    def verify_passwords_match(self) -> RegisterRequest:
        if self.password != self.password_confirm:
            raise ValueError("Password and password confirmation do not match.")
        return self


class LoginRequest(BaseModel):
    """Login credentials supporting phone number or email."""

    identifier: str = Field(
        ...,
        min_length=3,
        max_length=255,
        description="Registered phone number or email address.",
    )
    password: str = Field(..., min_length=1, max_length=128, description="Account password.")


class TokenPairResponse(BaseModel):
    """Issued JWT access/refresh token pair with safe user metadata."""

    access_token: str = Field(..., description="Short-lived JWT access token.")
    refresh_token: str = Field(..., description="Rotatable JWT refresh token.")
    token_type: str = Field(default="bearer", description="Authorization scheme.")
    expires_in: int = Field(..., description="Access token lifetime in seconds.")
    user: UserResponse = Field(..., description="Authenticated user profile.")


class RefreshRequest(BaseModel):
    """Request payload for rotating a refresh token."""

    refresh_token: str = Field(..., min_length=10, description="Active refresh JWT.")


class LogoutRequest(BaseModel):
    """Request payload for revoking a refresh token on logout."""

    refresh_token: str = Field(..., min_length=10, description="Refresh JWT to revoke.")


class MessageResponse(BaseModel):
    """Standard status message response."""

    detail: str


class ChangePasswordRequest(BaseModel):
    """Authenticated user password rotation payload."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)
    new_password_confirm: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return validate_password_complexity(value)

    @model_validator(mode="after")
    def verify_passwords_match(self) -> ChangePasswordRequest:
        if self.new_password != self.new_password_confirm:
            raise ValueError("New password and password confirmation do not match.")
        return self
