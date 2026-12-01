"""Authentication business logic: registration, login, JWT issuance, rotation, and logout."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    TokenValidationError,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    hash_refresh_token,
    normalize_phone_number,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.schemas.auth import RegisterRequest


@dataclass(frozen=True)
class JWTSettings:
    """Runtime JWT configuration passed to auth service functions."""

    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def register_patient(db: Session, payload: RegisterRequest) -> User:
    """Register a new patient account (always assigned PATIENT role)."""
    existing_phone = db.scalar(
        select(User).where(User.phone_number == payload.phone_number)
    )
    if existing_phone is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    if payload.email is not None:
        existing_email = db.scalar(select(User).where(User.email == payload.email))
        if existing_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

    user = User(
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=UserRole.PATIENT,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with the provided contact details already exists.",
        ) from exc

    db.refresh(user)
    return user


def _find_user_by_identifier(db: Session, identifier: str) -> User | None:
    cleaned = identifier.strip()
    if "@" in cleaned:
        return db.scalar(select(User).where(User.email == cleaned.lower()))
    try:
        normalized_phone = normalize_phone_number(cleaned)
    except ValueError:
        return None
    return db.scalar(select(User).where(User.phone_number == normalized_phone))


def authenticate_user(db: Session, identifier: str, password: str) -> User:
    """Verify user credentials without leaking account existence."""
    user = _find_user_by_identifier(db, identifier)
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    return user


def issue_token_pair(
    db: Session,
    user: User,
    jwt_settings: JWTSettings,
) -> tuple[str, str, int]:
    """Issue a new access JWT and persist a hashed refresh JWT."""
    access_token, expires_in = create_access_token(
        user_id=user.id,
        role=user.role.value,
        secret_key=jwt_settings.secret_key,
        algorithm=jwt_settings.algorithm,
        expires_minutes=jwt_settings.access_token_expire_minutes,
    )
    refresh_token, jti, expires_at = create_refresh_token(
        user_id=user.id,
        secret_key=jwt_settings.secret_key,
        algorithm=jwt_settings.algorithm,
        expires_days=jwt_settings.refresh_token_expire_days,
    )

    stored_token = RefreshToken(
        user_id=user.id,
        token_jti=jti,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=expires_at,
    )
    db.add(stored_token)
    db.commit()
    return access_token, refresh_token, expires_in


def refresh_user_session(
    db: Session,
    raw_refresh_token: str,
    jwt_settings: JWTSettings,
) -> tuple[str, str, int, User]:
    """Validate and rotate a refresh token, rejecting revoked or replayed tokens."""
    try:
        payload = decode_refresh_token(
            raw_refresh_token,
            secret_key=jwt_settings.secret_key,
            algorithm=jwt_settings.algorithm,
        )
        user_id = uuid.UUID(str(payload["sub"]))
    except (TokenValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from exc

    token_hash = hash_refresh_token(raw_refresh_token)
    stored = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    now = datetime.now(timezone.utc)

    if stored is None or stored.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    if stored.revoked_at is not None:
        # Revoke all active refresh tokens for this user upon replay/reuse detection
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == stored.user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked.",
        )

    if _as_utc(stored.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired.",
        )

    user = db.get(User, stored.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    new_access, expires_in = create_access_token(
        user_id=user.id,
        role=user.role.value,
        secret_key=jwt_settings.secret_key,
        algorithm=jwt_settings.algorithm,
        expires_minutes=jwt_settings.access_token_expire_minutes,
    )
    new_refresh, new_jti, new_expires_at = create_refresh_token(
        user_id=user.id,
        secret_key=jwt_settings.secret_key,
        algorithm=jwt_settings.algorithm,
        expires_days=jwt_settings.refresh_token_expire_days,
    )

    replacement = RefreshToken(
        user_id=user.id,
        token_jti=new_jti,
        token_hash=hash_refresh_token(new_refresh),
        expires_at=new_expires_at,
    )
    db.add(replacement)
    db.flush()

    stored.revoked_at = now
    stored.replaced_by_token_id = replacement.id
    db.commit()

    return new_access, new_refresh, expires_in, user


def logout_user_session(
    db: Session,
    raw_refresh_token: str,
    jwt_settings: JWTSettings,
) -> None:
    """Revoke the provided refresh token so it cannot be reused."""
    try:
        payload = decode_refresh_token(
            raw_refresh_token,
            secret_key=jwt_settings.secret_key,
            algorithm=jwt_settings.algorithm,
        )
        user_id = uuid.UUID(str(payload["sub"]))
    except (TokenValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from exc

    token_hash = hash_refresh_token(raw_refresh_token)
    stored = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if stored is None or stored.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    if stored.revoked_at is None:
        stored.revoked_at = datetime.now(timezone.utc)
        db.commit()


def revoke_all_user_refresh_tokens(
    db: Session,
    user_id: uuid.UUID,
    *,
    commit: bool = True,
) -> int:
    """Revoke all currently active refresh tokens belonging to a user."""
    now = datetime.now(timezone.utc)
    res = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    if commit:
        db.commit()
    return int(res.rowcount or 0)


def change_own_password(
    db: Session,
    user: User,
    *,
    current_password: str,
    new_password: str,
) -> None:
    """Verify current password, rotate hash, and revoke active refresh tokens."""
    if not verify_password(current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    if verify_password(new_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from your current password.",
        )
    user.hashed_password = hash_password(new_password)
    revoke_all_user_refresh_tokens(db, user.id, commit=False)
    db.commit()
