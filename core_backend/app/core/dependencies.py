"""FastAPI authentication and role-based access control (RBAC) dependencies."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenValidationError, decode_access_token
from app.models.user import User, UserRole
from app.services.ai_client import AIServiceConfig
from app.services.auth_service import JWTSettings

bearer_scheme = HTTPBearer(auto_error=False)


def get_jwt_settings(request: Request) -> JWTSettings:
    """Retrieve runtime JWT settings from application state."""
    jwt_settings: JWTSettings | None = getattr(request.app.state, "jwt_settings", None)
    if jwt_settings is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured.",
        )
    return jwt_settings


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT access token and return the database User record."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    jwt_settings = get_jwt_settings(request)
    try:
        payload = decode_access_token(
            credentials.credentials,
            secret_key=jwt_settings.secret_key,
            algorithm=jwt_settings.algorithm,
        )
        user_id = uuid.UUID(str(payload["sub"]))
    except (TokenValidationError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure the authenticated user account is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )
    return current_user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Create a FastAPI dependency enforcing database-backed role membership."""
    if not allowed_roles:
        raise ValueError("require_roles requires at least one UserRole.")

    allowed_set = set(allowed_roles)

    def _role_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _role_checker


def ensure_owner_or_roles(
    target_user_id: uuid.UUID,
    current_user: User,
    *privileged_roles: UserRole,
) -> None:
    """Enforce record ownership unless the user holds an explicitly permitted role."""
    if current_user.id == target_user_id:
        return
    if current_user.role in set(privileged_roles):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this user record.",
    )


def get_ai_service_config(request: Request) -> AIServiceConfig:
    """Retrieve internal AI service URL and timeout configuration."""
    config: AIServiceConfig | None = getattr(request.app.state, "ai_service_config", None)
    return config or AIServiceConfig()


def get_ai_transport(request: Request):
    """Retrieve optional HTTPX transport override (used in unit tests)."""
    return getattr(request.app.state, "ai_transport", None)


def get_checkin_max_early_hours(request: Request) -> int:
    """Retrieve configured check-in window hours."""
    return int(getattr(request.app.state, "checkin_max_early_hours", 24))


def get_sms_near_turn_threshold(request: Request) -> int:
    """Retrieve configured near-turn SMS notification threshold (patients ahead)."""
    return int(getattr(request.app.state, "sms_near_turn_threshold", 2))
