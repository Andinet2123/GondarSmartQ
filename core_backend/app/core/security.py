"""Cryptographic password hashing, phone normalization, and JWT utilities."""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import InvalidTokenError

_password_hasher = PasswordHasher()

_PHONE_STRIP_RE = re.compile(r"[\s\-().]+")
_ETH_LOCAL_PHONE_RE = re.compile(r"^0[1-9]\d{8}$")
_ETH_INTL_NO_PLUS_RE = re.compile(r"^251[1-9]\d{8}$")
_E164_RE = re.compile(r"^\+[1-9]\d{8,14}$")


class TokenValidationError(Exception):
    """Raised when a JWT fails signature, expiration, structure, or type checks."""


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not plain_password:
        raise ValueError("Password must not be empty.")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash in constant time."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bool(_password_hasher.verify(hashed_password, plain_password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def validate_password_complexity(password: str) -> str:
    """Ensure password meets baseline length and character diversity requirements."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Password must contain at least one letter and one digit.")
    return password


def normalize_phone_number(phone: str) -> str:
    """Normalize local Ethiopian (e.g. 09..., 07..., 058...) and E.164 phone numbers consistently."""
    cleaned = _PHONE_STRIP_RE.sub("", phone.strip())
    if _ETH_LOCAL_PHONE_RE.match(cleaned):
        return f"+251{cleaned[1:]}"
    if _ETH_INTL_NO_PLUS_RE.match(cleaned):
        return f"+{cleaned}"
    if _E164_RE.match(cleaned):
        return cleaned
    raise ValueError(
        "Phone number must be a valid Ethiopian (e.g. 0912345678, 0581112233, +251912345678) or E.164 format."
    )


def hash_refresh_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a raw refresh token for database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: str,
    secret_key: str,
    algorithm: str = "HS256",
    expires_minutes: int = 15,
) -> tuple[str, int]:
    """Create a signed short-lived JWT access token."""
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=expires_minutes)
    exp = now + expires_delta
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token, int(expires_delta.total_seconds())


def create_refresh_token(
    *,
    user_id: uuid.UUID,
    secret_key: str,
    algorithm: str = "HS256",
    expires_days: int = 7,
) -> tuple[str, str, datetime]:
    """Create a signed refresh JWT along with its JTI and UTC expiration."""
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=expires_days)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, secret_key, algorithm=algorithm)
    return token, jti, exp


def _decode_jwt(
    token: str,
    *,
    expected_type: str,
    secret_key: str,
    algorithm: str,
) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[algorithm],
            options={"require": ["sub", "type", "jti", "iat", "exp"]},
        )
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired token.") from exc

    if payload.get("type") != expected_type:
        raise TokenValidationError("Invalid token type.")
    return payload


def decode_access_token(
    token: str,
    *,
    secret_key: str,
    algorithm: str = "HS256",
) -> dict[str, Any]:
    """Decode and validate an access JWT."""
    payload = _decode_jwt(
        token,
        expected_type="access",
        secret_key=secret_key,
        algorithm=algorithm,
    )
    if "role" not in payload:
        raise TokenValidationError("Token missing role claim.")
    return payload


def decode_refresh_token(
    token: str,
    *,
    secret_key: str,
    algorithm: str = "HS256",
) -> dict[str, Any]:
    """Decode and validate a refresh JWT."""
    return _decode_jwt(
        token,
        expected_type="refresh",
        secret_key=secret_key,
        algorithm=algorithm,
    )
