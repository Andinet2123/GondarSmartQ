"""Medical service management API v1 endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_roles
from app.models.service import ServiceType
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.service import ServiceCreate, ServiceResponse, ServiceUpdate
from app.services import service_service

router = APIRouter(prefix="/services", tags=["Services"])


@router.post(
    "",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a medical service (ADMIN only)",
)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ServiceResponse:
    """Create a medical service under an active department (requires ADMIN role)."""
    service = service_service.create_service(db, payload)
    return ServiceResponse.model_validate(service)


@router.get(
    "",
    response_model=PaginatedResponse[ServiceResponse],
    summary="List medical services scoped by user permissions",
)
def list_services(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    department_id: uuid.UUID | None = Query(default=None),
    facility_id: uuid.UUID | None = Query(default=None),
    service_type: ServiceType | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> PaginatedResponse[ServiceResponse]:
    """List services with filtering by department, facility, service_type, and search."""
    items, total = service_service.list_services(
        db,
        current_user,
        skip=skip,
        limit=limit,
        department_id=department_id,
        facility_id=facility_id,
        service_type=service_type,
        search=search,
        is_active=is_active,
    )
    return PaginatedResponse[ServiceResponse](
        items=[ServiceResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{service_id}",
    response_model=ServiceResponse,
    summary="Get a medical service by ID",
)
def get_service(
    service_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> ServiceResponse:
    """Retrieve medical service details if authorized."""
    service = service_service.get_service_for_user(db, service_id, current_user)
    return ServiceResponse.model_validate(service)


@router.put(
    "/{service_id}",
    response_model=ServiceResponse,
    summary="Update a medical service (ADMIN only)",
)
def update_service(
    service_id: uuid.UUID,
    payload: ServiceUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ServiceResponse:
    """Update service metadata and consultation duration (requires ADMIN role)."""
    service = service_service.update_service(db, service_id, payload)
    return ServiceResponse.model_validate(service)


@router.patch(
    "/{service_id}/status",
    response_model=ServiceResponse,
    summary="Activate or deactivate a medical service (ADMIN only)",
)
def update_service_status(
    service_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ServiceResponse:
    """Soft-toggle service `is_active` status while enforcing operational rules."""
    service = service_service.set_service_status(db, service_id, payload.is_active)
    return ServiceResponse.model_validate(service)
