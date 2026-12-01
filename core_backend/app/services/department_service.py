"""Business logic for clinical department management and scoped queries."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.department import Department
from app.models.facility import Facility
from app.models.user import User, UserRole
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.services.authorization import (
    ensure_department_access,
    get_active_provider_for_user,
    get_authorized_staff_facility_ids,
    paginate_scalars,
)


def create_department(db: Session, payload: DepartmentCreate) -> Department:
    """Create a department inside an existing active facility."""
    facility = db.get(Facility, payload.facility_id)
    if facility is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target facility not found.",
        )
    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create a department under an inactive facility.",
        )

    duplicate = db.scalar(
        select(Department).where(
            Department.facility_id == payload.facility_id,
            func.lower(Department.department_name) == payload.department_name.lower(),
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists in the selected facility.",
        )

    department = Department(
        facility_id=payload.facility_id,
        department_name=payload.department_name,
        description=payload.description,
        is_active=True,
    )
    db.add(department)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists in the selected facility.",
        ) from exc

    db.refresh(department)
    return department


def list_departments(
    db: Session,
    current_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    facility_id: uuid.UUID | None = None,
    search: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Department], int]:
    """List departments scoped by user permissions, facility, search, and status."""
    stmt = (
        select(Department)
        .join(Facility, Department.facility_id == Facility.id)
        .order_by(Department.department_name.asc())
    )

    if current_user.role == UserRole.ADMIN:
        if is_active is not None:
            stmt = stmt.where(Department.is_active.is_(is_active))
    elif current_user.role == UserRole.PATIENT:
        stmt = stmt.where(Department.is_active.is_(True), Facility.is_active.is_(True))
    elif current_user.role == UserRole.STAFF:
        assigned_ids = get_authorized_staff_facility_ids(db, current_user.id)
        if facility_id is not None and facility_id not in assigned_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to assigned facilities.",
            )
        if not assigned_ids:
            return [], 0
        stmt = stmt.where(
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
            Department.facility_id.in_(assigned_ids),
        )
    elif current_user.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, current_user.id)
        if provider is None:
            return [], 0
        if facility_id is not None and facility_id != provider.department.facility_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Provider access is restricted to their assigned department.",
            )
        stmt = stmt.where(
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
            Department.id == provider.department_id,
        )

    if facility_id is not None:
        stmt = stmt.where(Department.facility_id == facility_id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Department.department_name.ilike(pattern)
            | Department.description.ilike(pattern)
        )

    return paginate_scalars(db, stmt, skip=skip, limit=limit)


def get_department_for_user(
    db: Session, department_id: uuid.UUID, current_user: User
) -> Department:
    """Fetch a department by ID and enforce facility/department authorization."""
    department = db.scalar(
        select(Department)
        .options(joinedload(Department.facility))
        .where(Department.id == department_id)
    )
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    ensure_department_access(db, current_user, department)
    return department


def update_department(
    db: Session, department_id: uuid.UUID, payload: DepartmentUpdate
) -> Department:
    """Update department name/description (ADMIN only)."""
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )

    duplicate = db.scalar(
        select(Department).where(
            Department.facility_id == department.facility_id,
            func.lower(Department.department_name) == payload.department_name.lower(),
            Department.id != department_id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another department with this name already exists in the facility.",
        )

    department.department_name = payload.department_name
    department.description = payload.description
    db.commit()
    db.refresh(department)
    return department


def set_department_status(
    db: Session, department_id: uuid.UUID, is_active: bool
) -> Department:
    """Soft-activate or deactivate a department."""
    department = db.scalar(
        select(Department)
        .options(joinedload(Department.facility))
        .where(Department.id == department_id)
    )
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    if is_active and not department.facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot activate a department under an inactive facility.",
        )

    department.is_active = is_active
    db.commit()
    db.refresh(department)
    return department
