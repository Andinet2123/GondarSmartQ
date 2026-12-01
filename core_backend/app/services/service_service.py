"""Business logic for medical service CRUD and facility/department scoping."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.department import Department
from app.models.facility import Facility
from app.models.provider import Provider
from app.models.service import Service, ServiceType
from app.models.user import User, UserRole
from app.schemas.service import ServiceCreate, ServiceUpdate
from app.services.authorization import (
    ensure_service_access,
    get_active_provider_for_user,
    get_authorized_staff_facility_ids,
    paginate_scalars,
)


def create_service(db: Session, payload: ServiceCreate) -> Service:
    """Create a medical service under an active department and facility."""
    department = db.scalar(
        select(Department)
        .options(joinedload(Department.facility))
        .where(Department.id == payload.department_id)
    )
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target department not found.",
        )
    if not department.is_active or not department.facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create a service under an inactive department or facility.",
        )

    duplicate = db.scalar(
        select(Service).where(
            Service.department_id == payload.department_id,
            func.lower(Service.service_name) == payload.service_name.lower(),
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A service with this name already exists in the selected department.",
        )

    service = Service(
        department_id=payload.department_id,
        service_name=payload.service_name,
        service_type=payload.service_type,
        average_consultation_minutes=payload.average_consultation_minutes,
        is_active=True,
    )
    db.add(service)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A service with this name already exists in the selected department.",
        ) from exc

    db.refresh(service)
    return service


def list_services(
    db: Session,
    current_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    department_id: uuid.UUID | None = None,
    facility_id: uuid.UUID | None = None,
    service_type: ServiceType | None = None,
    search: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[Service], int]:
    """List services visible to the current user with filtering and pagination."""
    stmt = (
        select(Service)
        .join(Department, Service.department_id == Department.id)
        .join(Facility, Department.facility_id == Facility.id)
        .order_by(Service.service_name.asc())
    )

    if current_user.role == UserRole.ADMIN:
        if is_active is not None:
            stmt = stmt.where(Service.is_active.is_(is_active))
    elif current_user.role == UserRole.PATIENT:
        stmt = stmt.where(
            Service.is_active.is_(True),
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
        )
    elif current_user.role == UserRole.STAFF:
        assigned_ids = get_authorized_staff_facility_ids(db, current_user.id)
        if facility_id is not None and facility_id not in assigned_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to assigned facilities.",
            )
        if department_id is not None:
            dept = db.get(Department, department_id)
            if dept is not None and dept.facility_id not in assigned_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Staff access is restricted to assigned facilities.",
                )
        if not assigned_ids:
            return [], 0
        stmt = stmt.where(
            Service.is_active.is_(True),
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
            Department.facility_id.in_(assigned_ids),
        )
    elif current_user.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, current_user.id)
        if provider is None:
            return [], 0
        if department_id is not None and department_id != provider.department_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Provider access is restricted to their assigned department.",
            )
        if facility_id is not None and facility_id != provider.department.facility_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Provider access is restricted to their assigned facility.",
            )
        stmt = stmt.where(
            Service.is_active.is_(True),
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
            Service.department_id == provider.department_id,
        )

    if department_id is not None:
        stmt = stmt.where(Service.department_id == department_id)
    if facility_id is not None:
        stmt = stmt.where(Department.facility_id == facility_id)
    if service_type is not None:
        stmt = stmt.where(Service.service_type == service_type)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(Service.service_name.ilike(pattern))

    return paginate_scalars(db, stmt, skip=skip, limit=limit)


def get_service_for_user(
    db: Session, service_id: uuid.UUID, current_user: User
) -> Service:
    """Fetch a service by ID and enforce role/assignment access."""
    service = db.scalar(
        select(Service)
        .options(joinedload(Service.department).joinedload(Department.facility))
        .where(Service.id == service_id)
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )
    ensure_service_access(db, current_user, service)
    return service


def update_service(
    db: Session, service_id: uuid.UUID, payload: ServiceUpdate
) -> Service:
    """Update service properties (ADMIN only)."""
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )

    duplicate = db.scalar(
        select(Service).where(
            Service.department_id == service.department_id,
            func.lower(Service.service_name) == payload.service_name.lower(),
            Service.id != service_id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another service with this name already exists in the department.",
        )

    service.service_name = payload.service_name
    service.service_type = payload.service_type
    service.average_consultation_minutes = payload.average_consultation_minutes
    db.commit()
    db.refresh(service)
    return service


def set_service_status(
    db: Session, service_id: uuid.UUID, is_active: bool
) -> Service:
    """Soft-activate or deactivate a service while enforcing operational rules."""
    service = db.scalar(
        select(Service)
        .options(joinedload(Service.department).joinedload(Department.facility))
        .where(Service.id == service_id)
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found.",
        )

    if is_active and (not service.department.is_active or not service.department.facility.is_active):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot activate a service while its department or facility is inactive.",
        )

    # Operational rule: an active department with active providers should keep at least one active service
    if not is_active and service.is_active:
        active_providers = db.scalar(
            select(func.count())
            .select_from(Provider)
            .where(
                Provider.department_id == service.department_id,
                Provider.is_active.is_(True),
            )
        )
        other_active_services = db.scalar(
            select(func.count())
            .select_from(Service)
            .where(
                Service.department_id == service.department_id,
                Service.id != service.id,
                Service.is_active.is_(True),
            )
        )
        if (active_providers or 0) > 0 and (other_active_services or 0) == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot deactivate the last active service of a department with active providers.",
            )

    service.is_active = is_active
    db.commit()
    db.refresh(service)
    return service
