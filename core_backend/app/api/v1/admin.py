"""Administrative endpoints for staff/provider users, provider assignments, and facility scope."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.appointment import AppointmentStatus
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminPasswordResetRequest,
    AdminUserCreate,
    AdminUserProvisionResponse,
    StaffAssignmentCreate,
    StaffAssignmentFacilityUpdate,
    StaffAssignmentResponse,
)
from app.schemas.auth import MessageResponse
from app.schemas.appointment import (
    AppointmentCancelRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
)
from app.schemas.common import PaginatedResponse, StatusUpdateRequest
from app.schemas.provider import (
    ProviderCreate,
    ProviderDepartmentUpdate,
    ProviderResponse,
)
from app.schemas.schedule import (
    ProviderScheduleCreate,
    ProviderScheduleResponse,
    ProviderScheduleUpdate,
)
from app.schemas.user import UserResponse
from app.services import admin_service, appointment_service, provider_service, schedule_service

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.post(
    "/users",
    response_model=AdminUserProvisionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a STAFF or PROVIDER user account (ADMIN only)",
)
def create_staff_or_provider_user(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> AdminUserProvisionResponse:
    """Create a STAFF or PROVIDER account securely (returns one-time temporary password only if auto-generated)."""
    user, temp_password = admin_service.create_staff_or_provider_user(db, payload)
    base = UserResponse.model_validate(user)
    return AdminUserProvisionResponse(
        **base.model_dump(),
        temporary_password=temp_password,
    )


@router.get(
    "/users",
    response_model=PaginatedResponse[UserResponse],
    summary="List system users (ADMIN only)",
)
def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    role: UserRole | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> PaginatedResponse[UserResponse]:
    """List users with optional role, status, and search filters."""
    items, total = admin_service.list_users_for_admin(
        db,
        skip=skip,
        limit=limit,
        role=role,
        search=search,
        is_active=is_active,
    )
    return PaginatedResponse[UserResponse](
        items=[UserResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Get a user account by ID (ADMIN only)",
)
def get_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> UserResponse:
    """Retrieve a user account safely without password hashes."""
    user = admin_service.get_user_for_admin(db, user_id)
    return UserResponse.model_validate(user)


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    summary="Activate or deactivate a user account (ADMIN only)",
)
def update_user_status(
    user_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> UserResponse:
    """Toggle a user's `is_active` status (revokes active refresh tokens when deactivated)."""
    user = admin_service.set_user_status_for_admin(
        db, user_id, payload.is_active, acting_admin_id=admin_user.id
    )
    return UserResponse.model_validate(user)


@router.post(
    "/users/{user_id}/reset-password",
    response_model=MessageResponse,
    summary="Reset a user's password and revoke active refresh tokens (ADMIN only)",
)
def reset_user_password(
    user_id: uuid.UUID,
    payload: AdminPasswordResetRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> MessageResponse:
    """Set a new explicit password for a target account and revoke its refresh tokens."""
    admin_service.admin_reset_user_password(
        db,
        user_id,
        new_password=payload.new_password,
        acting_admin_id=admin_user.id,
    )
    return MessageResponse(detail="User password updated and active refresh sessions revoked.")


@router.post(
    "/providers",
    response_model=ProviderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Assign a PROVIDER user to a department (ADMIN only)",
)
def create_provider(
    payload: ProviderCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ProviderResponse:
    """Create a provider profile linking a PROVIDER account to an active department."""
    return provider_service.create_provider(db, payload)


@router.patch(
    "/providers/{provider_id}/department",
    response_model=ProviderResponse,
    summary="Reassign a provider to another department (ADMIN only)",
)
def reassign_provider_department(
    provider_id: uuid.UUID,
    payload: ProviderDepartmentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ProviderResponse:
    """Move an existing provider assignment to another active department."""
    return provider_service.update_provider_department(
        db, provider_id, payload.department_id
    )


@router.patch(
    "/providers/{provider_id}/status",
    response_model=ProviderResponse,
    summary="Activate or deactivate a provider assignment (ADMIN only)",
)
def update_provider_status(
    provider_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> ProviderResponse:
    """Soft-toggle a provider assignment's `is_active` status."""
    return provider_service.set_provider_status(db, provider_id, payload.is_active)


@router.post(
    "/staff-assignments",
    response_model=StaffAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Assign a STAFF user to a facility (ADMIN only)",
)
def create_staff_assignment(
    payload: StaffAssignmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StaffAssignmentResponse:
    """Bind a STAFF user to an authorized active facility."""
    return admin_service.create_staff_assignment(db, payload)


@router.get(
    "/staff-assignments",
    response_model=PaginatedResponse[StaffAssignmentResponse],
    summary="List facility staff assignments (ADMIN only)",
)
def list_staff_assignments(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    user_id: uuid.UUID | None = Query(default=None),
    facility_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> PaginatedResponse[StaffAssignmentResponse]:
    """List staff-to-facility assignments."""
    items, total = admin_service.list_staff_assignments(
        db,
        skip=skip,
        limit=limit,
        user_id=user_id,
        facility_id=facility_id,
        is_active=is_active,
    )
    return PaginatedResponse[StaffAssignmentResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.patch(
    "/staff-assignments/{assignment_id}/facility",
    response_model=StaffAssignmentResponse,
    summary="Change a staff assignment's facility (ADMIN only)",
)
def reassign_staff_facility(
    assignment_id: uuid.UUID,
    payload: StaffAssignmentFacilityUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StaffAssignmentResponse:
    """Reassign an existing staff facility assignment to another active facility."""
    return admin_service.update_staff_assignment_facility(
        db, assignment_id, payload.facility_id
    )


@router.patch(
    "/staff-assignments/{assignment_id}/status",
    response_model=StaffAssignmentResponse,
    summary="Activate or deactivate a staff facility assignment (ADMIN only)",
)
def update_staff_assignment_status(
    assignment_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> StaffAssignmentResponse:
    """Soft-toggle a staff facility assignment."""
    return admin_service.set_staff_assignment_status(
        db, assignment_id, payload.is_active
    )


@router.post(
    "/providers/{provider_id}/schedules",
    response_model=ProviderScheduleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a provider availability schedule (ADMIN or facility STAFF)",
)
def create_provider_schedule(
    provider_id: uuid.UUID,
    payload: ProviderScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STAFF)),
) -> ProviderScheduleResponse:
    """Create a recurring weekly clinic schedule window for a provider."""
    schedule = schedule_service.create_provider_schedule(
        db, provider_id, payload, current_user
    )
    return ProviderScheduleResponse.model_validate(schedule)


@router.get(
    "/providers/{provider_id}/schedules",
    response_model=list[ProviderScheduleResponse],
    summary="List a provider's availability schedules (ADMIN or facility STAFF)",
)
def list_provider_schedules(
    provider_id: uuid.UUID,
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STAFF)),
) -> list[ProviderScheduleResponse]:
    """List schedule windows configured for a provider."""
    items = schedule_service.list_provider_schedules(
        db, provider_id, current_user, is_active=is_active
    )
    return [ProviderScheduleResponse.model_validate(item) for item in items]


@router.put(
    "/providers/{provider_id}/schedules/{schedule_id}",
    response_model=ProviderScheduleResponse,
    summary="Update a provider availability schedule (ADMIN or facility STAFF)",
)
def update_provider_schedule(
    provider_id: uuid.UUID,
    schedule_id: uuid.UUID,
    payload: ProviderScheduleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STAFF)),
) -> ProviderScheduleResponse:
    """Update working hours or slot duration for a provider schedule."""
    schedule = schedule_service.update_provider_schedule(
        db, provider_id, schedule_id, payload, current_user
    )
    return ProviderScheduleResponse.model_validate(schedule)


@router.patch(
    "/providers/{provider_id}/schedules/{schedule_id}/status",
    response_model=ProviderScheduleResponse,
    summary="Activate or deactivate a provider schedule (ADMIN or facility STAFF)",
)
def update_provider_schedule_status(
    provider_id: uuid.UUID,
    schedule_id: uuid.UUID,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.STAFF)),
) -> ProviderScheduleResponse:
    """Soft-toggle a provider availability schedule."""
    schedule = schedule_service.set_provider_schedule_status(
        db, provider_id, schedule_id, payload.is_active, current_user
    )
    return ProviderScheduleResponse.model_validate(schedule)


@router.get(
    "/appointments",
    response_model=PaginatedResponse[AppointmentResponse],
    summary="List all appointments with filtering (ADMIN only)",
)
def list_admin_appointments(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    facility_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    provider_id: uuid.UUID | None = Query(default=None),
    patient_id: uuid.UUID | None = Query(default=None),
    appointment_date: date | None = Query(default=None, alias="date"),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    reference_number: str | None = Query(default=None, max_length=32),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> PaginatedResponse[AppointmentResponse]:
    """List appointments across all facilities for administrative oversight."""
    items, total = appointment_service.list_admin_appointments(
        db,
        skip=skip,
        limit=limit,
        facility_id=facility_id,
        department_id=department_id,
        provider_id=provider_id,
        patient_id=patient_id,
        appointment_date=appointment_date,
        status_filter=status_filter,
        reference_number=reference_number,
    )
    return PaginatedResponse[AppointmentResponse](
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/appointments/{appointment_id}",
    response_model=AppointmentResponse,
    summary="Get any appointment by ID (ADMIN only)",
)
def get_admin_appointment(
    appointment_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> AppointmentResponse:
    """Retrieve full appointment details and audit trail (ADMIN only)."""
    return appointment_service.get_appointment_for_admin(db, appointment_id)


@router.post(
    "/appointments/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    summary="Cancel an eligible appointment (ADMIN only)",
)
def admin_cancel_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> AppointmentResponse:
    """Cancel an eligible appointment administratively."""
    return appointment_service.cancel_appointment(
        db, appointment_id, payload, current_user
    )


@router.post(
    "/appointments/{appointment_id}/reschedule",
    response_model=AppointmentResponse,
    summary="Reschedule an eligible appointment (ADMIN only)",
)
def admin_reschedule_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentRescheduleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> AppointmentResponse:
    """Reschedule an eligible appointment administratively."""
    return appointment_service.reschedule_appointment(
        db, appointment_id, payload, current_user
    )
