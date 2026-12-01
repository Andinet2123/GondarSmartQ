"""Business logic for Provider profiles and department assignments."""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.department import Department
from app.models.facility import Facility
from app.models.provider import Provider
from app.models.user import User, UserRole
from app.schemas.provider import ProviderCreate, ProviderResponse
from app.services.authorization import (
    get_authorized_staff_facility_ids,
    paginate_scalars,
)


def _to_provider_response(provider: Provider) -> ProviderResponse:
    return ProviderResponse(
        id=provider.id,
        user_id=provider.user_id,
        department_id=provider.department_id,
        facility_id=provider.department.facility_id,
        full_name=provider.user.full_name,
        department_name=provider.department.department_name,
        facility_name=provider.department.facility.facility_name,
        is_active=provider.is_active,
        created_at=provider.created_at,
        updated_at=provider.updated_at,
    )


def _load_provider(db: Session, provider_id: uuid.UUID) -> Provider:
    provider = db.scalar(
        select(Provider)
        .options(
            joinedload(Provider.user),
            joinedload(Provider.department).joinedload(Department.facility),
        )
        .where(Provider.id == provider_id)
    )
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found.",
        )
    return provider


def create_provider(db: Session, payload: ProviderCreate) -> ProviderResponse:
    """Create a provider assignment linking a PROVIDER user to an active department."""
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    if user.role != UserRole.PROVIDER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only users with the PROVIDER role can be assigned as providers.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create a provider profile for an inactive user.",
        )

    existing = db.scalar(select(Provider).where(Provider.user_id == payload.user_id))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user already has a provider assignment.",
        )

    department = db.scalar(
        select(Department)
        .options(joinedload(Department.facility))
        .where(Department.id == payload.department_id)
    )
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    if not department.is_active or not department.facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign a provider to an inactive department or facility.",
        )

    provider = Provider(
        user_id=payload.user_id,
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(provider)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate provider assignment.",
        ) from exc

    return _to_provider_response(_load_provider(db, provider.id))


def list_providers(
    db: Session,
    current_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    facility_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    search: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[ProviderResponse], int]:
    """List providers strictly scoped by role and facility/ownership."""
    if current_user.role == UserRole.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients cannot access provider directory records.",
        )

    stmt = (
        select(Provider)
        .join(User, Provider.user_id == User.id)
        .join(Department, Provider.department_id == Department.id)
        .join(Facility, Department.facility_id == Facility.id)
        .options(
            joinedload(Provider.user),
            joinedload(Provider.department).joinedload(Department.facility),
        )
        .order_by(User.full_name.asc())
    )

    if current_user.role == UserRole.ADMIN:
        if is_active is not None:
            stmt = stmt.where(Provider.is_active.is_(is_active))
    elif current_user.role == UserRole.STAFF:
        assigned_ids = get_authorized_staff_facility_ids(db, current_user.id)
        if facility_id is not None and facility_id not in assigned_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to providers in assigned facilities.",
            )
        if department_id is not None:
            dept = db.get(Department, department_id)
            if dept is not None and dept.facility_id not in assigned_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Staff access is restricted to providers in assigned facilities.",
                )
        if not assigned_ids:
            return [], 0
        stmt = stmt.where(
            Provider.is_active.is_(True),
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
            Department.facility_id.in_(assigned_ids),
        )
    elif current_user.role == UserRole.PROVIDER:
        stmt = stmt.where(Provider.user_id == current_user.id)

    if facility_id is not None:
        stmt = stmt.where(Department.facility_id == facility_id)
    if department_id is not None:
        stmt = stmt.where(Provider.department_id == department_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(User.full_name.ilike(pattern))

    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_provider_response(row) for row in rows], total


def get_provider_for_user(
    db: Session, provider_id: uuid.UUID, current_user: User
) -> ProviderResponse:
    """Fetch a provider record if authorized by role, facility, or ownership."""
    if current_user.role == UserRole.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients cannot access provider records.",
        )

    provider = _load_provider(db, provider_id)

    if current_user.role == UserRole.ADMIN:
        return _to_provider_response(provider)

    if current_user.role == UserRole.PROVIDER:
        if provider.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Providers can only view their own provider profile.",
            )
        return _to_provider_response(provider)

    if current_user.role == UserRole.STAFF:
        assigned_ids = get_authorized_staff_facility_ids(db, current_user.id)
        if (
            not provider.is_active
            or not provider.department.is_active
            or not provider.department.facility.is_active
            or provider.department.facility_id not in assigned_ids
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to providers in assigned facilities.",
            )
        return _to_provider_response(provider)

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions.",
    )


def update_provider_department(
    db: Session, provider_id: uuid.UUID, department_id: uuid.UUID
) -> ProviderResponse:
    """Reassign a provider to a new active department (ADMIN only)."""
    provider = _load_provider(db, provider_id)
    department = db.scalar(
        select(Department)
        .options(joinedload(Department.facility))
        .where(Department.id == department_id)
    )
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target department not found.",
        )
    if not department.is_active or not department.facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign a provider to an inactive department or facility.",
        )

    provider.department_id = department_id
    db.commit()
    db.expire_all()
    return _to_provider_response(_load_provider(db, provider_id))


def set_provider_status(
    db: Session, provider_id: uuid.UUID, is_active: bool
) -> ProviderResponse:
    """Activate or deactivate a provider assignment (ADMIN only)."""
    provider = _load_provider(db, provider_id)
    if is_active and (
        not provider.user.is_active
        or not provider.department.is_active
        or not provider.department.facility.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot activate provider while user, department, or facility is inactive.",
        )
    provider.is_active = is_active
    db.commit()
    return _to_provider_response(_load_provider(db, provider_id))
