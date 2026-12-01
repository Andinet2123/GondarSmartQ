"""Facility management API v1 endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_roles
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.facility import FacilityCreate, FacilityResponse, FacilityUpdate
from app.services import facility_service

router = APIRouter(prefix="/facilities", tags=["Facilities"])


@router.post(
    "",
    response_model=FacilityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a health facility (ADMIN only)",
)
def create_facility(
    payload: FacilityCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> FacilityResponse:
    """Register a new Gondar health facility (requires ADMIN role)."""
    facility = facility_service.create_facility(db, payload)
    return FacilityResponse.model_validate(facility)


@router.get(
    "",
    response_model=PaginatedResponse[FacilityResponse],
    summary="List facilities scoped by user permissions",
)
def list_facilities(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> PaginatedResponse[FacilityResponse]:
    """List facilities with pagination and search, scoped by role and assignments."""
    items, total = facility_service.list_facilities(
        db,
        current_user,
        skip=skip,
        limit=limit,
        search=search,
        is_active=is_active,
    )
    return PaginatedResponse[FacilityResponse](
        items=[FacilityResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{facility_id}",
    response_model=FacilityResponse,
    summary="Get a facility by ID",
)
def get_facility(
    facility_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> FacilityResponse:
    """Retrieve facility details if authorized."""
    facility = facility_service.get_facility_for_user(db, facility_id, current_user)
    return FacilityResponse.model_validate(facility)


@router.put(
    "/{facility_id}",
    response_model=FacilityResponse,
    summary="Update a health facility (ADMIN only)",
)
def update_facility(
    facility_id: uuid.UUID,
    payload: FacilityUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> FacilityResponse:
    """Update facility name, address, and contact phone (requires ADMIN role)."""
    facility = facility_service.update_facility(db, facility_id, payload)
    return FacilityResponse.model_validate(facility)


@router.patch(
    "/{facility_id}/status",
    response_model=FacilityResponse,
    summary="Activate or deactivate a health facility (ADMIN only)",
)
def update_facility_status(
    facility_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> FacilityResponse:
    """Soft-toggle facility `is_active` status while preserving historical records."""
    facility = facility_service.set_facility_status(db, facility_id, payload.is_active)
    return FacilityResponse.model_validate(facility)
