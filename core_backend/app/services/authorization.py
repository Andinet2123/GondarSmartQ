"""Shared facility/department scoping and pagination helpers (prevents IDOR)."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.department import Department
from app.models.facility import Facility
from app.models.provider import Provider
from app.models.service import Service
from app.models.staff_assignment import StaffFacilityAssignment
from app.models.user import User, UserRole


def paginate_scalars(
    db: Session,
    stmt: Select[tuple[Any]],
    *,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Any], int]:
    """Execute a SQLAlchemy select with total count and offset/limit pagination."""
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.scalar(count_stmt) or 0)
    items = list(db.scalars(stmt.offset(skip).limit(limit)).all())
    return items, total


def get_authorized_staff_facility_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    """Return active facility IDs assigned to a STAFF user."""
    rows = db.scalars(
        select(StaffFacilityAssignment.facility_id)
        .join(Facility, StaffFacilityAssignment.facility_id == Facility.id)
        .where(
            StaffFacilityAssignment.user_id == user_id,
            StaffFacilityAssignment.is_active.is_(True),
            Facility.is_active.is_(True),
        )
    ).all()
    return set(rows)


def get_active_provider_for_user(db: Session, user_id: uuid.UUID) -> Provider | None:
    """Return active Provider profile with department and facility eagerly loaded."""
    return db.scalar(
        select(Provider)
        .options(joinedload(Provider.department).joinedload(Department.facility))
        .where(Provider.user_id == user_id, Provider.is_active.is_(True))
    )


def ensure_facility_access(db: Session, user: User, facility: Facility) -> None:
    """Enforce facility read authorization based on user role and assignments."""
    if user.role == UserRole.ADMIN:
        return

    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this facility.",
        )

    if user.role == UserRole.PATIENT:
        return

    if user.role == UserRole.STAFF:
        if facility.id not in get_authorized_staff_facility_ids(db, user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to assigned facilities.",
            )
        return

    if user.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, user.id)
        if provider is None or provider.department.facility_id != facility.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Provider access is restricted to their assigned facility.",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions.",
    )


def ensure_department_access(db: Session, user: User, department: Department) -> None:
    """Enforce department read authorization based on facility/department scope."""
    if user.role == UserRole.ADMIN:
        return

    if not department.is_active or not department.facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this department.",
        )

    if user.role == UserRole.PATIENT:
        return

    if user.role == UserRole.STAFF:
        if department.facility_id not in get_authorized_staff_facility_ids(db, user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to departments in assigned facilities.",
            )
        return

    if user.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, user.id)
        if provider is None or provider.department_id != department.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Provider access is restricted to their assigned department.",
            )
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions.",
    )


def ensure_service_access(db: Session, user: User, service: Service) -> None:
    """Enforce service read authorization via parent department and active state."""
    if user.role == UserRole.ADMIN:
        return

    if not service.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this service.",
        )

    ensure_department_access(db, user, service.department)
