"""Staff appointment workflow endpoints (facility-scoped via staff_facility_assignments)."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.appointment import AppointmentStatus
from app.models.user import User, UserRole
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
)
from app.schemas.common import PaginatedResponse
from app.services import appointment_service, queue_service

router = APIRouter(prefix="/staff/appointments", tags=["Staff Appointments"])


@router.get(
    "",
    response_model=PaginatedResponse[AppointmentResponse],
    summary="List and filter appointments in assigned facilities (STAFF only)",
)
def list_staff_appointments(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    reference_number: str | None = Query(default=None, max_length=32),
    appointment_date: date | None = Query(default=None, alias="date"),
    department_id: uuid.UUID | None = Query(default=None),
    service_id: uuid.UUID | None = Query(default=None),
    provider_id: uuid.UUID | None = Query(default=None),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> PaginatedResponse[AppointmentResponse]:
    """List appointments strictly scoped to facilities assigned to the staff user."""
    items, total = appointment_service.list_staff_appointments(
        db,
        current_user,
        skip=skip,
        limit=limit,
        reference_number=reference_number,
        appointment_date=appointment_date,
        department_id=department_id,
        service_id=service_id,
        provider_id=provider_id,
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
    summary="Get appointment details in an assigned facility (STAFF only)",
)
def get_staff_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """View an appointment belonging to an authorized facility."""
    return appointment_service.get_appointment_for_staff(
        db, appointment_id, current_user
    )


@router.patch(
    "/{appointment_id}/confirm",
    response_model=AppointmentResponse,
    summary="Confirm a BOOKED appointment (STAFF only)",
)
def confirm_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """Transition BOOKED -> CONFIRMED."""
    return appointment_service.transition_appointment_status(
        db,
        appointment_id,
        AppointmentStatus.CONFIRMED,
        current_user,
        notes="Confirmed by facility staff.",
    )


@router.patch(
    "/{appointment_id}/check-in",
    response_model=AppointmentResponse,
    summary="Check in an eligible appointment and issue a queue ticket (STAFF only)",
)
def check_in_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """Transition BOOKED or CONFIRMED -> CHECKED_IN and create its queue ticket atomically."""
    return queue_service.staff_check_in_appointment(db, appointment_id, current_user)


@router.patch(
    "/{appointment_id}/complete",
    response_model=AppointmentResponse,
    summary="Mark a CHECKED_IN appointment as COMPLETED (STAFF only)",
)
def complete_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """Transition CHECKED_IN -> COMPLETED."""
    return appointment_service.transition_appointment_status(
        db,
        appointment_id,
        AppointmentStatus.COMPLETED,
        current_user,
        notes="Completed by facility staff.",
    )


@router.patch(
    "/{appointment_id}/no-show",
    response_model=AppointmentResponse,
    summary="Mark a BOOKED or CONFIRMED appointment as NO_SHOW (STAFF only)",
)
def mark_appointment_no_show(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """Transition BOOKED or CONFIRMED -> NO_SHOW."""
    return appointment_service.transition_appointment_status(
        db,
        appointment_id,
        AppointmentStatus.NO_SHOW,
        current_user,
        notes="Marked as NO_SHOW by facility staff.",
    )


@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    summary="Cancel an eligible appointment in an assigned facility (STAFF only)",
)
def staff_cancel_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """Cancel an eligible appointment inside an assigned facility."""
    return appointment_service.cancel_appointment(
        db, appointment_id, payload, current_user
    )


@router.post(
    "/{appointment_id}/reschedule",
    response_model=AppointmentResponse,
    summary="Reschedule an eligible appointment in an assigned facility (STAFF only)",
)
def staff_reschedule_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentRescheduleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> AppointmentResponse:
    """Reschedule an eligible appointment inside an assigned facility."""
    return appointment_service.reschedule_appointment(
        db, appointment_id, payload, current_user
    )
