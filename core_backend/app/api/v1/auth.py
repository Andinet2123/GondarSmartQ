"""Authentication API v1 endpoints (register, login, refresh, logout, me)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, get_jwt_settings
from app.core.rate_limit import enforce_auth_rate_limit
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
)
from app.schemas.user import UserResponse
from app.services.auth_service import (
    JWTSettings,
    authenticate_user,
    change_own_password,
    issue_token_pair,
    logout_user_session,
    refresh_user_session,
    register_patient,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient account",
)
def register(
    request: Request,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Create a PATIENT account (public registration cannot assign privileged roles)."""
    enforce_auth_rate_limit(request, action="register")
    user = register_patient(db, payload)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenPairResponse,
    summary="Authenticate user and issue JWT access and refresh tokens",
)
def login(
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db),
    jwt_settings: JWTSettings = Depends(get_jwt_settings),
) -> TokenPairResponse:
    """Authenticate using phone number or email and password."""
    enforce_auth_rate_limit(
        request, action="login", subject=payload.identifier.strip().lower()
    )
    user = authenticate_user(db, payload.identifier, payload.password)
    access_token, refresh_token, expires_in = issue_token_pair(
        db, user, jwt_settings
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    summary="Rotate refresh token and issue a fresh token pair",
)
def refresh(
    request: Request,
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    jwt_settings: JWTSettings = Depends(get_jwt_settings),
) -> TokenPairResponse:
    """Exchange a valid unrevoked refresh token for a new access and refresh pair."""
    enforce_auth_rate_limit(request, action="refresh", subject=payload.refresh_token)
    access_token, refresh_token, expires_in, user = refresh_user_session(
        db, payload.refresh_token, jwt_settings
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke refresh token and log out session",
)
def logout(
    payload: LogoutRequest,
    db: Session = Depends(get_db),
    jwt_settings: JWTSettings = Depends(get_jwt_settings),
) -> MessageResponse:
    """Revoke the supplied refresh token to prevent subsequent refresh calls."""
    logout_user_session(db, payload.refresh_token, jwt_settings)
    return MessageResponse(detail="Successfully logged out.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the currently authenticated user's profile",
)
def read_current_user(
    current_user: User = Depends(get_current_active_user),
) -> UserResponse:
    """Return safe profile details for the authenticated user."""
    return UserResponse.model_validate(current_user)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Change authenticated user's password and revoke active refresh tokens",
)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Rotate password after verifying current credentials and revoke all active refresh tokens."""
    change_own_password(
        db,
        current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    return MessageResponse(detail="Password changed successfully. Please sign in again on other devices.")
