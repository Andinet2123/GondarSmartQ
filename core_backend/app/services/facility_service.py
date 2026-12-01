"""Business logic for Gondar health facility CRUD and scoped queries."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.models.user import User, UserRole
from app.schemas.facility import FacilityCreate, FacilityUpdate
from app.services.authorization import (
    ensure_facility_access,
    get_active_provider_for_user,
    get_authorized_staff_facility_ids,
    paginate_scalars,
)


def create_facility(db: Session, payload: FacilityCreate) -> Facility:
    """Create a new health facility with unique name enforcement."""
    existing = db.scalar(
        select(Facility).where(
            func.lower(Facility.facility_name) == payload.facility_name.lower()
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A facility with this name already exists.",
        )

    facility = Facility(
        facility_name=payload.facility_name,
        address=payload.address,
        contact_phone=payload.contact_phone,
        is_active=True,
    )
    db.add(facility)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A facility with this name already exists.",
        ) from exc

    db.refresh(facility)
    return facility


def list_facilities(
    db: Session,
    current_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    search: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Facility], int]:
    """List facilities visible to the current user with search and pagination."""
    stmt = select(Facility).order_by(Facility.facility_name.asc())

    if current_user.role == UserRole.ADMIN:
        if is_active is not None:
            stmt = stmt.where(Facility.is_active.is_(is_active))
    elif current_user.role == UserRole.PATIENT:
        stmt = stmt.where(Facility.is_active.is_(True))
    elif current_user.role == UserRole.STAFF:
        assigned_ids = get_authorized_staff_facility_ids(db, current_user.id)
        if not assigned_ids:
            return [], 0
        stmt = stmt.where(Facility.is_active.is_(True), Facility.id.in_(assigned_ids))
    elif current_user.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, current_user.id)
        if provider is None:
            return [], 0
        stmt = stmt.where(
            Facility.is_active.is_(True),
            Facility.id == provider.department.facility_id,
        )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Facility.facility_name.ilike(pattern) | Facility.address.ilike(pattern)
        )

    return paginate_scalars(db, stmt, skip=skip, limit=limit)


def get_facility_for_user(
    db: Session, facility_id: uuid.UUID, current_user: User
) -> Facility:
    """Fetch a facility by ID and enforce role/assignment access."""
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
        )
    ensure_facility_access(db, current_user, facility)
    return facility


def update_facility(
    db: Session, facility_id: uuid.UUID, payload: FacilityUpdate
) -> Facility:
    """Update facility metadata (ADMIN only)."""
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
        )

    duplicate = db.scalar(
        select(Facility).where(
            func.lower(Facility.facility_name) == payload.facility_name.lower(),
            Facility.id != facility_id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another facility with this name already exists.",
        )

    facility.facility_name = payload.facility_name
    facility.address = payload.address
    facility.contact_phone = payload.contact_phone
    db.commit()
    db.refresh(facility)
    return facility


def set_facility_status(
    db: Session, facility_id: uuid.UUID, is_active: bool
) -> Facility:
    """Soft-activate or deactivate a facility without deleting historical data."""
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found.",
        )
    facility.is_active = is_active
    db.commit()
    db.refresh(facility)
    return facility
