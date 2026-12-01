"""Business logic for provider availability schedules and open slot computation."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.datetime_utils import (
    CLINIC_TIMEZONE,
    as_utc,
    local_date_bounds_to_utc,
    utc_now,
)
from app.models.appointment import ACTIVE_APPOINTMENT_STATUSES, Appointment
from app.models.department import Department
from app.models.facility import Facility
from app.models.provider import Provider
from app.models.provider_schedule import ProviderSchedule
from app.models.service import Service, ServiceType
from app.models.user import User, UserRole
from app.schemas.schedule import (
    AvailabilityQueryResponse,
    AvailableSlotResponse,
    ProviderScheduleCreate,
    ProviderScheduleUpdate,
)
from app.services.authorization import get_authorized_staff_facility_ids

EMERGENCY_AVAILABILITY_NOTICE = (
    "EMERGENCY services do not require waiting for an ordinary scheduled appointment slot. "
    "Patients experiencing an emergency should seek immediate clinical attention."
)


def _load_provider_with_hierarchy(db: Session, provider_id: uuid.UUID) -> Provider:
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


def _ensure_schedule_manager_access(
    db: Session, current_user: User, provider: Provider
) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if current_user.role == UserRole.STAFF:
        assigned = get_authorized_staff_facility_ids(db, current_user.id)
        if provider.department.facility_id in assigned:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff can only manage schedules in their assigned facilities.",
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions to manage provider schedules.",
    )


def _ensure_no_schedule_overlap(
    db: Session,
    *,
    provider_id: uuid.UUID,
    day_of_week: int,
    start_time,
    end_time,
    exclude_schedule_id: uuid.UUID | None = None,
) -> None:
    stmt = select(ProviderSchedule).where(
        ProviderSchedule.provider_id == provider_id,
        ProviderSchedule.day_of_week == day_of_week,
        ProviderSchedule.is_active.is_(True),
        ProviderSchedule.start_time < end_time,
        ProviderSchedule.end_time > start_time,
    )
    if exclude_schedule_id is not None:
        stmt = stmt.where(ProviderSchedule.id != exclude_schedule_id)

    if db.scalar(stmt) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Schedule overlaps with an existing active working-hours window for this day.",
        )


def create_provider_schedule(
    db: Session,
    provider_id: uuid.UUID,
    payload: ProviderScheduleCreate,
    current_user: User,
) -> ProviderSchedule:
    """Create a recurring weekly availability window for a provider."""
    provider = _load_provider_with_hierarchy(db, provider_id)
    _ensure_schedule_manager_access(db, current_user, provider)

    if (
        not provider.is_active
        or not provider.user.is_active
        or not provider.department.is_active
        or not provider.department.facility.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create a schedule for an inactive provider, department, or facility.",
        )

    _ensure_no_schedule_overlap(
        db,
        provider_id=provider_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )

    schedule = ProviderSchedule(
        provider_id=provider_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        slot_duration_minutes=payload.slot_duration_minutes,
        effective_from=payload.effective_from,
        effective_until=payload.effective_until,
        is_active=True,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


def list_provider_schedules(
    db: Session,
    provider_id: uuid.UUID,
    current_user: User,
    *,
    is_active: bool | None = None,
) -> list[ProviderSchedule]:
    """List schedules for a provider (ADMIN or facility-assigned STAFF)."""
    provider = _load_provider_with_hierarchy(db, provider_id)
    _ensure_schedule_manager_access(db, current_user, provider)

    stmt = (
        select(ProviderSchedule)
        .where(ProviderSchedule.provider_id == provider_id)
        .order_by(ProviderSchedule.day_of_week.asc(), ProviderSchedule.start_time.asc())
    )
    if is_active is not None:
        stmt = stmt.where(ProviderSchedule.is_active.is_(is_active))
    return list(db.scalars(stmt).all())


def update_provider_schedule(
    db: Session,
    provider_id: uuid.UUID,
    schedule_id: uuid.UUID,
    payload: ProviderScheduleUpdate,
    current_user: User,
) -> ProviderSchedule:
    """Update a provider schedule window."""
    provider = _load_provider_with_hierarchy(db, provider_id)
    _ensure_schedule_manager_access(db, current_user, provider)

    schedule = db.scalar(
        select(ProviderSchedule).where(
            ProviderSchedule.id == schedule_id,
            ProviderSchedule.provider_id == provider_id,
        )
    )
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider schedule not found.",
        )

    if schedule.is_active:
        _ensure_no_schedule_overlap(
            db,
            provider_id=provider_id,
            day_of_week=payload.day_of_week,
            start_time=payload.start_time,
            end_time=payload.end_time,
            exclude_schedule_id=schedule.id,
        )

    schedule.day_of_week = payload.day_of_week
    schedule.start_time = payload.start_time
    schedule.end_time = payload.end_time
    schedule.slot_duration_minutes = payload.slot_duration_minutes
    schedule.effective_from = payload.effective_from
    schedule.effective_until = payload.effective_until
    db.commit()
    db.refresh(schedule)
    return schedule


def set_provider_schedule_status(
    db: Session,
    provider_id: uuid.UUID,
    schedule_id: uuid.UUID,
    is_active: bool,
    current_user: User,
) -> ProviderSchedule:
    """Activate or deactivate a provider schedule window."""
    provider = _load_provider_with_hierarchy(db, provider_id)
    _ensure_schedule_manager_access(db, current_user, provider)

    schedule = db.scalar(
        select(ProviderSchedule).where(
            ProviderSchedule.id == schedule_id,
            ProviderSchedule.provider_id == provider_id,
        )
    )
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider schedule not found.",
        )

    if is_active:
        _ensure_no_schedule_overlap(
            db,
            provider_id=provider_id,
            day_of_week=schedule.day_of_week,
            start_time=schedule.start_time,
            end_time=schedule.end_time,
            exclude_schedule_id=schedule.id,
        )

    schedule.is_active = is_active
    db.commit()
    db.refresh(schedule)
    return schedule


def _compute_slots_for_provider(
    db: Session,
    provider: Provider,
    target_date: date,
) -> list[AvailableSlotResponse]:
    if (
        not provider.is_active
        or not provider.user.is_active
        or not provider.department.is_active
        or not provider.department.facility.is_active
    ):
        return []

    weekday = target_date.weekday()
    schedules = list(
        db.scalars(
            select(ProviderSchedule)
            .where(
                ProviderSchedule.provider_id == provider.id,
                ProviderSchedule.day_of_week == weekday,
                ProviderSchedule.is_active.is_(True),
            )
            .order_by(ProviderSchedule.start_time.asc())
        ).all()
    )

    valid_schedules = [
        sched
        for sched in schedules
        if (sched.effective_from is None or sched.effective_from <= target_date)
        and (sched.effective_until is None or sched.effective_until >= target_date)
    ]
    if not valid_schedules:
        return []

    day_start_utc, day_end_utc = local_date_bounds_to_utc(target_date)
    existing_appointments = list(
        db.scalars(
            select(Appointment).where(
                Appointment.provider_id == provider.id,
                Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
                Appointment.scheduled_end_at > day_start_utc,
                Appointment.scheduled_at < day_end_utc,
            )
        ).all()
    )

    now_utc = utc_now()
    slots: list[AvailableSlotResponse] = []

    for sched in valid_schedules:
        window_start = datetime.combine(target_date, sched.start_time, tzinfo=CLINIC_TIMEZONE)
        window_end = datetime.combine(target_date, sched.end_time, tzinfo=CLINIC_TIMEZONE)
        step = timedelta(minutes=sched.slot_duration_minutes)

        cursor = window_start
        while cursor + step <= window_end:
            slot_end_local = cursor + step
            slot_start_utc = as_utc(cursor)
            slot_end_utc = as_utc(slot_end_local)

            if slot_start_utc > now_utc:
                has_conflict = any(
                    as_utc(appt.scheduled_at) < slot_end_utc
                    and as_utc(appt.scheduled_end_at) > slot_start_utc
                    for appt in existing_appointments
                )
                if not has_conflict:
                    slots.append(
                        AvailableSlotResponse(
                            provider_id=provider.id,
                            provider_name=provider.user.full_name,
                            department_id=provider.department_id,
                            facility_id=provider.department.facility_id,
                            start_at_clinic=cursor,
                            end_at_clinic=slot_end_local,
                            start_at_utc=slot_start_utc,
                            slot_duration_minutes=sched.slot_duration_minutes,
                        )
                    )
            cursor = slot_end_local

    return slots


def get_available_slots(
    db: Session,
    *,
    target_date: date,
    facility_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
) -> AvailabilityQueryResponse:
    """Compute open appointment slots for a local clinic date with optional filters."""
    emergency_notice: str | None = None

    if service_id is not None:
        service = db.scalar(
            select(Service)
            .options(joinedload(Service.department).joinedload(Department.facility))
            .where(Service.id == service_id)
        )
        if service is None or not service.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active service not found.",
            )
        if not service.department.is_active or not service.department.facility.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Service department or facility is inactive.",
            )
        if service.service_type == ServiceType.EMERGENCY:
            return AvailabilityQueryResponse(
                date=target_date,
                emergency_notice=EMERGENCY_AVAILABILITY_NOTICE,
                slots=[],
            )
        if department_id is not None and department_id != service.department_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Service does not belong to the specified department.",
            )
        department_id = service.department_id

    stmt = (
        select(Provider)
        .join(User, Provider.user_id == User.id)
        .join(Department, Provider.department_id == Department.id)
        .join(Facility, Department.facility_id == Facility.id)
        .options(
            joinedload(Provider.user),
            joinedload(Provider.department).joinedload(Department.facility),
        )
        .where(
            Provider.is_active.is_(True),
            User.is_active.is_(True),
            Department.is_active.is_(True),
            Facility.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
    )
    if provider_id is not None:
        stmt = stmt.where(Provider.id == provider_id)
    if department_id is not None:
        stmt = stmt.where(Provider.department_id == department_id)
    if facility_id is not None:
        stmt = stmt.where(Department.facility_id == facility_id)

    providers = list(db.scalars(stmt).all())
    all_slots: list[AvailableSlotResponse] = []
    for prov in providers:
        all_slots.extend(_compute_slots_for_provider(db, prov, target_date))

    all_slots.sort(key=lambda s: (s.start_at_utc, s.provider_name))
    return AvailabilityQueryResponse(
        date=target_date,
        emergency_notice=emergency_notice,
        slots=all_slots,
    )
