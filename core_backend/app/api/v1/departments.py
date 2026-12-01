"""Department management API v1 endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_roles
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.department import DepartmentCreate, DepartmentResponse, DepartmentUpdate
from app.services import department_service

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a clinical department (ADMIN only)",
)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> DepartmentResponse:
    """Create a department under an active facility (requires ADMIN role)."""
    department = department_service.create_department(db, payload)
    return DepartmentResponse.model_validate(department)


@router.get(
    "",
    response_model=PaginatedResponse[DepartmentResponse],
    summary="List departments scoped by user permissions",
)
def list_departments(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    facility_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> PaginatedResponse[DepartmentResponse]:
    """List departments with pagination, filtering, and role-based facility scoping."""
    items, total = department_service.list_departments(
        db,
        current_user,
        skip=skip,
        limit=limit,
        facility_id=facility_id,
        search=search,
        is_active=is_active,
    )
    return PaginatedResponse[DepartmentResponse](
        items=[DepartmentResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{department_id}",
    response_model=DepartmentResponse,
    summary="Get a department by ID",
)
def get_department(
    department_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> DepartmentResponse:
    """Retrieve department details if authorized."""
    department = department_service.get_department_for_user(
        db, department_id, current_user
    )
    return DepartmentResponse.model_validate(department)


@router.put(
    "/{department_id}",
    response_model=DepartmentResponse,
    summary="Update a department (ADMIN only)",
)
def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> DepartmentResponse:
    """Update department name and description (requires ADMIN role)."""
    department = department_service.update_department(db, department_id, payload)
    return DepartmentResponse.model_validate(department)


@router.patch(
    "/{department_id}/status",
    response_model=DepartmentResponse,
    summary="Activate or deactivate a department (ADMIN only)",
)
def update_department_status(
    department_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> DepartmentResponse:
    """Soft-toggle department `is_active` status."""
    department = department_service.set_department_status(
        db, department_id, payload.is_active
    )
    return DepartmentResponse.model_validate(department)
