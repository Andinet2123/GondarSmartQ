"""Staff and Admin operational queue management endpoints."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_ai_service_config,
    get_ai_transport,
    get_sms_near_turn_threshold,
    require_roles,
)
from app.models.queue_ticket import QueueStatus
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse
from app.schemas.queue import (
    CallNextRequest,
    QueueActionReasonRequest,
    QueueEventResponse,
    StaffQueueTicketResponse,
    WaitingTimeEstimateResponse,
    WalkInCreateRequest,
)
from app.services import queue_service
from app.services.ai_client import AIServiceConfig

router = APIRouter(prefix="/staff/queue", tags=["Staff Queue"])


@router.get(
    "",
    response_model=PaginatedResponse[StaffQueueTicketResponse],
    summary="List and filter queues in assigned facilities (STAFF or ADMIN)",
)
def list_staff_queue(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    facility_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    service_id: uuid.UUID | None = Query(default=None),
    provider_id: uuid.UUID | None = Query(default=None),
    queue_date: date | None = Query(default=None, alias="date"),
    status_filter: QueueStatus | None = Query(default=None, alias="status"),
    ticket_number: str | None = Query(default=None, max_length=32),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
) -> PaginatedResponse[StaffQueueTicketResponse]:
    """List queue tickets strictly scoped by staff facility assignments (or all for ADMIN)."""
    items, total = queue_service.list_staff_queue(
        db,
        current_user,
        skip=skip,
        limit=limit,
        facility_id=facility_id,
        department_id=department_id,
        service_id=service_id,
        provider_id=provider_id,
        queue_date=queue_date,
        status_filter=status_filter,
        ticket_number=ticket_number,
    )
    return PaginatedResponse[StaffQueueTicketResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/walk-ins",
    response_model=StaffQueueTicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a walk-in patient into an assigned facility queue (STAFF only)",
)
def register_walk_in(
    payload: WalkInCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> StaffQueueTicketResponse:
    """Register an existing patient as a walk-in queue ticket."""
    return queue_service.register_walk_in(db, payload, current_user)


@router.post(
    "/call-next",
    response_model=StaffQueueTicketResponse,
    summary="Call the next eligible WAITING patient in queue order (STAFF only)",
)
def call_next_patient(
    payload: CallNextRequest = Body(default_factory=CallNextRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Select and call the next WAITING ticket by priority and check-in time."""
    return queue_service.call_next_ticket(
        db,
        current_user,
        facility_id=payload.facility_id,
        department_id=payload.department_id,
        service_id=payload.service_id,
        provider_id=payload.provider_id,
        near_turn_threshold=near_turn_threshold,
    )


@router.get(
    "/{ticket_id}",
    response_model=StaffQueueTicketResponse,
    summary="Get operational queue ticket details (STAFF or ADMIN)",
)
def get_staff_ticket(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
) -> StaffQueueTicketResponse:
    """View queue ticket details within an authorized facility."""
    return queue_service.get_staff_ticket_by_id(db, ticket_id, current_user)


@router.get(
    "/{ticket_id}/estimate",
    response_model=WaitingTimeEstimateResponse,
    summary="Get AI waiting-time estimate for a ticket (STAFF or ADMIN)",
)
async def get_staff_ticket_estimate(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
    ai_config: AIServiceConfig = Depends(get_ai_service_config),
    ai_transport=Depends(get_ai_transport),
) -> WaitingTimeEstimateResponse:
    """Fetch experimental AI waiting-time estimate for an authorized queue ticket."""
    ticket = queue_service._load_ticket(db, ticket_id)
    queue_service._ensure_staff_or_admin_ticket_scope(db, ticket, current_user)
    return await queue_service.estimate_wait_time_for_ticket(
        db,
        ticket,
        ai_config,
        ai_transport=ai_transport,
    )


@router.post(
    "/{ticket_id}/call",
    response_model=StaffQueueTicketResponse,
    summary="Call a specific WAITING patient ticket (STAFF or ADMIN)",
)
def call_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Transition WAITING -> CALLED."""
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
    "/{ticket_id}/start",
    response_model=StaffQueueTicketResponse,
    summary="Start consultation service for a CALLED ticket (STAFF or ADMIN)",
)
def start_ticket_service(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
) -> StaffQueueTicketResponse:
    """Transition CALLED -> IN_SERVICE."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.IN_SERVICE,
        current_user,
        event_type="IN_SERVICE",
        reason=payload.reason,
    )


@router.post(
    "/{ticket_id}/complete",
    response_model=StaffQueueTicketResponse,
    summary="Complete consultation for an IN_SERVICE ticket (STAFF or ADMIN)",
)
def complete_ticket_service(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Transition IN_SERVICE -> COMPLETED."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.COMPLETED,
        current_user,
        event_type="COMPLETED",
        reason=payload.reason,
        near_turn_threshold=near_turn_threshold,
    )


@router.post(
    "/{ticket_id}/skip",
    response_model=StaffQueueTicketResponse,
    summary="Skip a CALLED patient who did not respond (STAFF or ADMIN)",
)
def skip_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
) -> StaffQueueTicketResponse:
    """Transition CALLED -> SKIPPED."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.SKIPPED,
        current_user,
        event_type="SKIPPED",
        reason=payload.reason,
    )


@router.post(
    "/{ticket_id}/requeue",
    response_model=StaffQueueTicketResponse,
    summary="Requeue a SKIPPED patient back to WAITING (STAFF or ADMIN)",
)
def requeue_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
) -> StaffQueueTicketResponse:
    """Transition SKIPPED -> WAITING."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.WAITING,
        current_user,
        event_type="REQUEUED",
        reason=payload.reason,
    )


@router.post(
    "/{ticket_id}/cancel",
    response_model=StaffQueueTicketResponse,
    summary="Cancel an eligible queue ticket (STAFF or ADMIN)",
)
def cancel_ticket(
    ticket_id: uuid.UUID,
    payload: QueueActionReasonRequest = Body(default_factory=QueueActionReasonRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
    near_turn_threshold: int = Depends(get_sms_near_turn_threshold),
) -> StaffQueueTicketResponse:
    """Transition WAITING/CALLED/SKIPPED -> CANCELLED."""
    return queue_service.transition_queue_ticket(
        db,
        ticket_id,
        QueueStatus.CANCELLED,
        current_user,
        event_type="CANCELLED",
        reason=payload.reason,
        near_turn_threshold=near_turn_threshold,
    )


@router.get(
    "/{ticket_id}/history",
    response_model=list[QueueEventResponse],
    summary="View chronological audit history for a queue ticket (STAFF or ADMIN)",
)
def get_ticket_history(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STAFF, UserRole.ADMIN)),
) -> list[QueueEventResponse]:
    """Return audit trail events for an authorized ticket."""
    return queue_service.get_ticket_history(db, ticket_id, current_user)
