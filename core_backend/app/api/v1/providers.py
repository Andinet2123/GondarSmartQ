"""Provider directory, provider appointment queue, and availability endpoints."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_current_active_user,
    get_sms_near_turn_threshold,
    require_roles,
)
from app.models.appointment import AppointmentStatus
from app.models.queue_ticket import QueueStatus
from app.models.user import User, UserRole
from app.schemas.appointment import AppointmentResponse
from app.schemas.common import PaginatedResponse
from app.schemas.provider import ProviderResponse
from app.schemas.queue import QueueActionReasonRequest, StaffQueueTicketResponse
from app.schemas.schedule import AvailabilityQueryResponse
from app.services import appointment_service, provider_service, queue_service, schedule_service

router = APIRouter(prefix="/providers", tags=["Providers"])


@router.get(
    "",
    response_model=PaginatedResponse[ProviderResponse],
    summary="List authorized providers",
)
def list_providers(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    facility_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> PaginatedResponse[ProviderResponse]:
    """List providers (ADMIN: all; STAFF: assigned facility; PROVIDER: self; PATIENT: 403)."""
    items, total = provider_service.list_providers(
        db,
        current_user,
        skip=skip,
        limit=limit,
        facility_id=facility_id,
        department_id=department_id,
        search=search,
        is_active=is_active,
    )
    return PaginatedResponse[ProviderResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/me/appointments",
    response_model=PaginatedResponse[AppointmentResponse],
    summary="List appointments assigned to the authenticated provider",
)
def list_my_provider_appointments(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    appointment_date: date | None = Query(default=None, alias="date"),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
) -> PaginatedResponse[AppointmentResponse]:
    """List appointments assigned solely to the authenticated provider."""
    items, total = appointment_service.list_provider_appointments(
        db,
        current_user,
        skip=skip,
        limit=limit,
        appointment_date=appointment_date,
        status_filter=status_filter,
    )
    return PaginatedResponse[AppointmentResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.patch(
    "/me/appointments/{appointment_id}/complete",
    response_model=AppointmentResponse,
    summary="Mark the provider's own CHECKED_IN appointment as COMPLETED",
)
def complete_my_provider_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
) -> AppointmentResponse:
    """Allow a provider to complete their own CHECKED_IN appointment."""
    return appointment_service.transition_appointment_status(
        db,
        appointment_id,
        AppointmentStatus.COMPLETED,
        current_user,
        notes="Completed by assigned provider.",
    )


@router.get(
    "/me/queue",
    response_model=PaginatedResponse[StaffQueueTicketResponse],
    summary="List queue tickets assigned to the authenticated provider",
)
def list_my_provider_queue(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    queue_date: date | None = Query(default=None, alias="date"),
    status_filter: QueueStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
) -> PaginatedResponse[StaffQueueTicketResponse]:
    """List queue tickets belonging to the provider's own queue."""
    items, total = queue_service.list_provider_queue(
        db,
        current_user,
        skip=skip,
        limit=limit,
        queue_date=queue_date,
        status_filter=status_filter,
    )
    return PaginatedResponse[StaffQueueTicketResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/me/queue/call-next",
    response_model=StaffQueueTicketResponse,
    summary="Call the next eligible WAITING patient in the provider's queue",
)
def provider_call_next(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Call the next WAITING ticket in the authenticated provider's queue."""
    return queue_service.call_next_ticket(
        db,
        current_user,
        near_turn_threshold=near_turn_threshold,
    )


@router.post(
    "/me/queue/{ticket_id}/call",
    response_model=StaffQueueTicketResponse,
    summary="Call a WAITING patient in the provider's queue",
)
def provider_call_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Transition WAITING -> CALLED for the provider's own ticket."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.CALLED,
        current_user,
        event_type="CALLED",
        reason=payload.reason,
        near_turn_threshold=near_turn_threshold,
    )


@router.post(
    "/me/queue/{ticket_id}/start",
    response_model=StaffQueueTicketResponse,
    summary="Start consultation for a CALLED ticket in the provider's queue",
)
def provider_start_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
) -> StaffQueueTicketResponse:
    """Transition CALLED -> IN_SERVICE for the provider's own ticket."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.IN_SERVICE,
        current_user,
        event_type="IN_SERVICE",
        reason=payload.reason,
    )


@router.post(
    "/me/queue/{ticket_id}/complete",
    response_model=StaffQueueTicketResponse,
    summary="Complete consultation for an IN_SERVICE ticket in the provider's queue",
)
def provider_complete_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PROVIDER)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Transition IN_SERVICE -> COMPLETED for the provider's own ticket."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.COMPLETED,
        current_user,
        event_type="COMPLETED",
        reason=payload.reason,
        near_turn_threshold=near_turn_threshold,
    )


@router.get(
    "/{provider_id}/availability",
    response_model=AvailabilityQueryResponse,
    summary="Get open appointment slots for a specific provider",
)
def get_provider_availability(
    provider_id: uuid.UUID,
    target_date: date = Query(..., alias="date", description="Clinic local date (YYYY-MM-DD)."),
    service_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> AvailabilityQueryResponse:
    """Return available appointment slots for the specified provider on a clinic date."""
    return schedule_service.get_available_slots(
        db,
        target_date=target_date,
        provider_id=provider_id,
        service_id=service_id,
    )


@router.get(
    "/{provider_id}",
    response_model=ProviderResponse,
    summary="Get a provider profile by ID",
)
def get_provider(
    provider_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ProviderResponse:
    """Retrieve a provider profile if authorized by role, facility assignment, or ownership."""
    return provider_service.get_provider_for_user(db, provider_id, current_user)
