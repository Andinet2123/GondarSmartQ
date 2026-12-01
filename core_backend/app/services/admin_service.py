"""Administrative business logic for STAFF/PROVIDER accounts and facility assignments."""

from __future__ import annotations

import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password
from app.models.facility import Facility
from app.models.staff_assignment import StaffFacilityAssignment
from app.models.user import User, UserRole
from app.schemas.admin import AdminUserCreate, StaffAssignmentCreate, StaffAssignmentResponse
from app.services.auth_service import revoke_all_user_refresh_tokens
from app.services.authorization import paginate_scalars


def _generate_initial_password() -> str:
    # Guaranteed to satisfy complexity (letters + digits, >= 8 chars)
    return f"{secrets.token_urlsafe(14)}A1"


def create_staff_or_provider_user(
    db: Session, payload: AdminUserCreate
) -> tuple[User, str | None]:
    """Create a STAFF or PROVIDER user account (ADMIN only) and return one-time temp password if generated."""
    if db.scalar(select(User).where(User.phone_number == payload.phone_number)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number already exists.",
        )

    if payload.email is not None:
        if db.scalar(select(User).where(User.email == payload.email)) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

    temporary_password: str | None = None
    if payload.password is not None:
        raw_password = payload.password
    else:
        raw_password = _generate_initial_password()
        temporary_password = raw_password

    user = User(
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=payload.email,
        hashed_password=hash_password(raw_password),
        role=UserRole(payload.role),
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with the provided contact details already exists.",
        ) from exc

    db.refresh(user)
    return user, temporary_password


def list_users_for_admin(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    role: UserRole | None = None,
    search: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[User], int]:
    """List users for administrative management with filtering and pagination."""
    stmt = select(User).order_by(User.created_at.desc())

    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            User.full_name.ilike(pattern)
            | User.phone_number.ilike(pattern)
            | User.email.ilike(pattern)
        )

    return paginate_scalars(db, stmt, skip=skip, limit=limit)


def get_user_for_admin(db: Session, user_id: uuid.UUID) -> User:
    """Fetch any user account by ID for ADMIN inspection."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return user


def set_user_status_for_admin(
    db: Session,
    user_id: uuid.UUID,
    is_active: bool,
    *,
    acting_admin_id: uuid.UUID,
) -> User:
    """Activate or deactivate a user account and revoke active refresh tokens upon deactivation."""
    user = get_user_for_admin(db, user_id)
    if user.id == acting_admin_id and not is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active account.",
        )
    user.is_active = is_active
    if not is_active:
        revoke_all_user_refresh_tokens(db, user.id, commit=False)
    db.commit()
    db.refresh(user)
    return user


def admin_reset_user_password(
    db: Session,
    user_id: uuid.UUID,
    *,
    new_password: str,
    acting_admin_id: uuid.UUID,
) -> User:
    """Reset a user's password as ADMIN and revoke all active refresh tokens."""
    user = get_user_for_admin(db, user_id)
    if user.id == acting_admin_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators should rotate their own password via /api/v1/auth/change-password.",
        )
    user.hashed_password = hash_password(new_password)
    revoke_all_user_refresh_tokens(db, user.id, commit=False)
    db.commit()
    db.refresh(user)
    return user


def _to_assignment_response(assignment: StaffFacilityAssignment) -> StaffAssignmentResponse:
    return StaffAssignmentResponse(
        id=assignment.id,
        user_id=assignment.user_id,
        facility_id=assignment.facility_id,
        staff_name=assignment.user.full_name,
        facility_name=assignment.facility.facility_name,
        is_active=assignment.is_active,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


def create_staff_assignment(
    db: Session, payload: StaffAssignmentCreate
) -> StaffAssignmentResponse:
    """Assign an active STAFF user to an active health facility."""
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff user not found.",
        )
    if user.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only users with the STAFF role can receive facility staff assignments.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign an inactive staff user.",
        )

    facility = db.get(Facility, payload.facility_id)
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
        )
    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign staff to an inactive facility.",
        )

    existing_active = db.scalar(
        select(StaffFacilityAssignment).where(
            StaffFacilityAssignment.user_id == payload.user_id,
            StaffFacilityAssignment.facility_id == payload.facility_id,
            StaffFacilityAssignment.is_active.is_(True),
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This staff member already has an active assignment to this facility.",
        )

    assignment = StaffFacilityAssignment(
        user_id=payload.user_id,
        facility_id=payload.facility_id,
        is_active=True,
    )
    db.add(assignment)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate active staff facility assignment.",
        ) from exc

    loaded = db.scalar(
        select(StaffFacilityAssignment)
        .options(
            joinedload(StaffFacilityAssignment.user),
            joinedload(StaffFacilityAssignment.facility),
        )
        .where(StaffFacilityAssignment.id == assignment.id)
    )
    assert loaded is not None
    return _to_assignment_response(loaded)


def list_staff_assignments(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    user_id: uuid.UUID | None = None,
    facility_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> tuple[list[StaffAssignmentResponse], int]:
    """List staff facility assignments for ADMIN management."""
    stmt = (
        select(StaffFacilityAssignment)
        .options(
            joinedload(StaffFacilityAssignment.user),
            joinedload(StaffFacilityAssignment.facility),
        )
        .order_by(StaffFacilityAssignment.created_at.desc())
    )
    if user_id is not None:
        stmt = stmt.where(StaffFacilityAssignment.user_id == user_id)
    if facility_id is not None:
        stmt = stmt.where(StaffFacilityAssignment.facility_id == facility_id)
    if is_active is not None:
        stmt = stmt.where(StaffFacilityAssignment.is_active.is_(is_active))

    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_assignment_response(row) for row in rows], total


def update_staff_assignment_facility(
    db: Session,
    assignment_id: uuid.UUID,
    facility_id: uuid.UUID,
) -> StaffAssignmentResponse:
    """Reassign a staff assignment to another active facility."""
    assignment = db.scalar(
        select(StaffFacilityAssignment)
        .options(
            joinedload(StaffFacilityAssignment.user),
            joinedload(StaffFacilityAssignment.facility),
        )
        .where(StaffFacilityAssignment.id == assignment_id)
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff facility assignment not found.",
        )

    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target facility not found.",
        )
    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reassign staff to an inactive facility.",
        )

    if assignment.is_active and assignment.facility_id != facility_id:
        duplicate = db.scalar(
            select(StaffFacilityAssignment).where(
                StaffFacilityAssignment.user_id == assignment.user_id,
                StaffFacilityAssignment.facility_id == facility_id,
                StaffFacilityAssignment.is_active.is_(True),
                StaffFacilityAssignment.id != assignment_id,
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This staff member already has an active assignment to the target facility.",
            )

    assignment.facility_id = facility_id
    db.commit()
    db.expire_all()
    loaded = db.scalar(
        select(StaffFacilityAssignment)
        .options(
            joinedload(StaffFacilityAssignment.user),
            joinedload(StaffFacilityAssignment.facility),
        )
        .where(StaffFacilityAssignment.id == assignment.id)
    )
    assert loaded is not None
    return _to_assignment_response(loaded)


def set_staff_assignment_status(
    db: Session,
    assignment_id: uuid.UUID,
    is_active: bool,
) -> StaffAssignmentResponse:
    """Activate or deactivate a staff facility assignment."""
    assignment = db.scalar(
        select(StaffFacilityAssignment)
        .options(
            joinedload(StaffFacilityAssignment.user),
            joinedload(StaffFacilityAssignment.facility),
        )
        .where(StaffFacilityAssignment.id == assignment_id)
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff facility assignment not found.",
        )

    if is_active:
        if not assignment.facility.is_active or not assignment.user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot activate assignment while the staff user or facility is inactive.",
            )
        duplicate = db.scalar(
            select(StaffFacilityAssignment).where(
                StaffFacilityAssignment.user_id == assignment.user_id,
                StaffFacilityAssignment.facility_id == assignment.facility_id,
                StaffFacilityAssignment.is_active.is_(True),
                StaffFacilityAssignment.id != assignment_id,
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another active assignment already exists for this staff user and facility.",
            )

    assignment.is_active = is_active
    db.commit()
    db.refresh(assignment)
    return _to_assignment_response(assignment)
