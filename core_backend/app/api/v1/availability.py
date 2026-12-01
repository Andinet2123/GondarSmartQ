"""Appointment slot availability query endpoints."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.models.user import User
from app.schemas.schedule import AvailabilityQueryResponse
from app.services import schedule_service

router = APIRouter(prefix="/availability", tags=["Availability"])


@router.get(
    "",
    response_model=AvailabilityQueryResponse,
    summary="Query open appointment slots for a clinic date (Africa/Addis_Ababa)",
)
def query_availability(
    target_date: date = Query(..., alias="date", description="Clinic local date (YYYY-MM-DD)."),
    facility_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    service_id: uuid.UUID | None = Query(default=None),
    provider_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> AvailabilityQueryResponse:
    """Return available booking slots (returns emergency guidance for EMERGENCY services)."""
    return schedule_service.get_available_slots(
        db,
        target_date=target_date,
        facility_id=facility_id,
        department_id=department_id,
        service_id=service_id,
        provider_id=provider_id,
    )
