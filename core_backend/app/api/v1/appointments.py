"""Patient appointment booking, viewing, cancellation, and rescheduling endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.appointment import AppointmentStatus
from app.models.user import User, UserRole
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
)
from app.schemas.common import PaginatedResponse
from app.services import appointment_service

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post(
    "",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Book an appointment (PATIENT only)",
)
def book_appointment(
    payload: AppointmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> AppointmentResponse:
    """Book an appointment slot for the authenticated patient in Africa/Addis_Ababa time."""
    return appointment_service.book_appointment(db, payload, current_user)


@router.get(
    "/my",
    response_model=PaginatedResponse[AppointmentResponse],
    summary="List the authenticated patient's own appointments",
)
def list_my_appointments(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> PaginatedResponse[AppointmentResponse]:
    """Retrieve paginated appointments belonging solely to the authenticated patient."""
    items, total = appointment_service.list_patient_appointments(
        db,
        current_user,
        skip=skip,
        limit=limit,
        status_filter=status_filter,
    )
    return PaginatedResponse[AppointmentResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    summary="Get patient appointment details (owner only)",
)
def get_my_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> AppointmentResponse:
    """Retrieve a single appointment owned by the authenticated patient."""
    return appointment_service.get_appointment_for_patient(
        db, appointment_id, current_user
    )


@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    summary="Cancel an eligible patient appointment (owner only)",
)
def cancel_my_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> AppointmentResponse:
    """Cancel a BOOKED or CONFIRMED appointment owned by the authenticated patient."""
    return appointment_service.cancel_appointment(
        db, appointment_id, payload, current_user
    )


@router.post(
    "/{appointment_id}/reschedule",
    response_model=AppointmentResponse,
    summary="Reschedule an eligible patient appointment (owner only)",
)
def reschedule_my_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentRescheduleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> AppointmentResponse:
    """Reschedule a BOOKED or CONFIRMED appointment into a new open slot."""
    return appointment_service.reschedule_appointment(
        db, appointment_id, payload, current_user
    )
