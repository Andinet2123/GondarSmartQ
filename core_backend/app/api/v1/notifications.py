"""Patient SMS preference/history and Admin/Staff notification audit endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.notification import NotificationStatus, NotificationType
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.notification import (
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.services.notifications import sms_service

router = APIRouter(tags=["Notifications"])


@router.get(
    "/notifications/my",
    response_model=PaginatedResponse[NotificationResponse],
    summary="List the authenticated patient's own SMS notifications",
)
def list_my_notifications(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: NotificationStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> PaginatedResponse[NotificationResponse]:
    """Retrieve notification history owned solely by the authenticated patient."""
    items, total = sms_service.list_patient_notifications(
        db,
        current_user,
        skip=skip,
        limit=limit,
        status_filter=status_filter,
    )
    return PaginatedResponse[NotificationResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/notifications/my/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Get the authenticated patient's SMS consent and notification preferences",
)
def get_my_notification_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> NotificationPreferenceResponse:
    """Return the patient's SMS opt-in/opt-out and quiet-hours preferences."""
    return sms_service.get_patient_preferences(db, current_user)


@router.put(
    "/notifications/my/preferences",
    response_model=NotificationPreferenceResponse,
    summary="Update the authenticated patient's SMS consent and notification preferences",
)
def update_my_notification_preferences(
    payload: NotificationPreferenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> NotificationPreferenceResponse:
    """Update SMS opt-in, opt-out, and quiet-hours settings."""
    return sms_service.update_patient_preferences(db, current_user, payload)


@router.get(
    "/admin/notifications",
    response_model=PaginatedResponse[NotificationResponse],
    summary="List SMS outbox notifications (ADMIN all; STAFF assigned facilities)",
)
def list_admin_notifications(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    facility_id: uuid.UUID | None = Query(default=None),
    status_filter: NotificationStatus | None = Query(default=None, alias="status"),
    notification_type: NotificationType | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STAFF)),
) -> PaginatedResponse[NotificationResponse]:
    """List outbox notifications scoped by role and staff facility assignments."""
    items, total = sms_service.list_notifications_for_admin_or_staff(
        db,
        current_user,
        skip=skip,
        limit=limit,
        facility_id=facility_id,
        status_filter=status_filter,
        notification_type=notification_type,
    )
    return PaginatedResponse[NotificationResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/admin/notifications/{notification_id}",
    response_model=NotificationResponse,
    summary="Inspect a single notification record (ADMIN or assigned facility STAFF)",
)
def get_admin_notification(
    notification_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STAFF)),
) -> NotificationResponse:
    """Retrieve a notification record within authorized facility scope."""
    return sms_service.get_notification_for_admin_or_staff(
        db, notification_id, current_user
    )
