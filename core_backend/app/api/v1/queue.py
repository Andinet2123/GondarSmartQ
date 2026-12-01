"""Patient queue check-in, ticket tracking, position, and AI waiting-time estimate endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_ai_service_config,
    get_ai_transport,
    get_checkin_max_early_hours,
    require_roles,
)
from app.models.user import User, UserRole
from app.schemas.queue import (
    PatientQueueTicketResponse,
    QueueCheckInRequest,
    QueuePositionResponse,
    WaitingTimeEstimateResponse,
)
from app.services import queue_service
from app.services.ai_client import AIServiceConfig

router = APIRouter(prefix="/queue", tags=["Queue"])


@router.post(
    "/check-in",
    response_model=PatientQueueTicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Check in for an eligible appointment (PATIENT only)",
)
def check_in(
    payload: QueueCheckInRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
    max_early_hours: int = Depends(get_checkin_max_early_hours),
) -> PatientQueueTicketResponse:
    """Check in a patient appointment and atomically issue a queue ticket."""
    return queue_service.check_in_appointment(
        db,
        payload.appointment_id,
        current_user,
        checkin_max_early_hours=max_early_hours,
    )


@router.get(
    "/my",
    response_model=list[PatientQueueTicketResponse],
    summary="List active queue tickets owned by the authenticated patient",
)
def get_my_queue_tickets(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> list[PatientQueueTicketResponse]:
    """Return active queue tickets belonging solely to the authenticated patient."""
    return queue_service.get_patient_active_tickets(db, current_user)


@router.get(
    "/my/position",
    response_model=QueuePositionResponse,
    summary="Get current queue position for the patient's active ticket",
)
def get_my_queue_position(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> QueuePositionResponse:
    """Calculate live queue position and queue_ahead count dynamically."""
    return queue_service.get_patient_position(db, current_user)


@router.get(
    "/my/estimate",
    response_model=WaitingTimeEstimateResponse,
    summary="Get experimental AI waiting-time estimate for the patient's active ticket",
)
async def get_my_wait_estimate(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
    ai_config: AIServiceConfig = Depends(get_ai_service_config),
    ai_transport=Depends(get_ai_transport),
) -> WaitingTimeEstimateResponse:
    """Compute features server-side and call the internal AI service (excludes EMERGENCY)."""
    ticket = queue_service.get_patient_primary_active_ticket(db, current_user)
    return await queue_service.estimate_wait_time_for_ticket(
        db,
        ticket,
        ai_config,
        ai_transport=ai_transport,
    )


@router.get(
    "/tickets/{ticket_id}",
    response_model=PatientQueueTicketResponse,
    summary="Get a patient's own queue ticket by ID",
)
def get_my_ticket(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.PATIENT)),
) -> PatientQueueTicketResponse:
    """Retrieve a single queue ticket belonging to the authenticated patient."""
    return queue_service.get_patient_ticket_by_id(db, ticket_id, current_user)
