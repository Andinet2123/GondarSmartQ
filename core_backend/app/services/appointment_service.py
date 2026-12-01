"""Business logic for appointment booking, availability validation, rescheduling, and lifecycle."""

from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.datetime_utils import (
    as_utc,
    local_date_bounds_to_utc,
    to_clinic_local,
    to_utc,
    utc_now,
)
from app.models.appointment import (
    ACTIVE_APPOINTMENT_STATUSES,
    Appointment,
    AppointmentStatus,
)
from app.models.appointment_audit import AppointmentAuditLog
from app.models.department import Department
from app.models.facility import Facility
from app.models.notification import NotificationType
from app.models.provider import Provider
from app.models.provider_schedule import ProviderSchedule
from app.models.service import Service, ServiceType
from app.models.user import User, UserRole
from app.schemas.appointment import (
    AppointmentAuditLogResponse,
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentRescheduleRequest,
    AppointmentResponse,
)
from app.services.authorization import (
    get_active_provider_for_user,
    get_authorized_staff_facility_ids,
    paginate_scalars,
)
from app.services.notifications.sms_service import enqueue_appointment_notification
from app.services.schedule_service import EMERGENCY_AVAILABILITY_NOTICE

ALLOWED_STATUS_TRANSITIONS: dict[AppointmentStatus, set[AppointmentStatus]] = {
    AppointmentStatus.BOOKED: {
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.CHECKED_IN,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.CONFIRMED: {
        AppointmentStatus.CHECKED_IN,
        AppointmentStatus.CANCELLED,
        AppointmentStatus.NO_SHOW,
    },
    AppointmentStatus.CHECKED_IN: {
        AppointmentStatus.COMPLETED,
    },
    AppointmentStatus.CANCELLED: set(),
    AppointmentStatus.COMPLETED: set(),
    AppointmentStatus.NO_SHOW: set(),
}

RESCHEDULABLE_STATUSES = {AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED}
CANCELLABLE_STATUSES = {AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED}


def _generate_reference_number(scheduled_local: datetime) -> str:
    suffix = secrets.token_hex(3).upper()
    return f"GSQ-{scheduled_local.strftime('%Y%m%d')}-{suffix}"


def _to_appointment_response(appointment: Appointment) -> AppointmentResponse:
    return AppointmentResponse(
        id=appointment.id,
        reference_number=appointment.reference_number,
        patient_id=appointment.patient_id,
        patient_name=appointment.patient.full_name,
        facility_id=appointment.facility_id,
        facility_name=appointment.facility.facility_name,
        department_id=appointment.department_id,
        department_name=appointment.department.department_name,
        service_id=appointment.service_id,
        service_name=appointment.service.service_name,
        provider_id=appointment.provider_id,
        provider_name=appointment.provider.user.full_name,
        scheduled_at=as_utc(appointment.scheduled_at),
        scheduled_end_at=as_utc(appointment.scheduled_end_at),
        scheduled_at_clinic=to_clinic_local(as_utc(appointment.scheduled_at)),
        patient_notes=appointment.patient_notes,
        status=appointment.status,
        cancellation_reason=appointment.cancellation_reason,
        cancelled_at=as_utc(appointment.cancelled_at) if appointment.cancelled_at else None,
        checked_in_at=as_utc(appointment.checked_in_at) if appointment.checked_in_at else None,
        completed_at=as_utc(appointment.completed_at) if appointment.completed_at else None,
        created_at=as_utc(appointment.created_at),
        updated_at=as_utc(appointment.updated_at),
        audit_logs=[
            AppointmentAuditLogResponse.model_validate(log)
            for log in appointment.audit_logs
        ],
    )


def _load_appointment(db: Session, appointment_id: uuid.UUID) -> Appointment:
    appointment = db.scalar(
        select(Appointment)
        .options(
            joinedload(Appointment.patient),
            joinedload(Appointment.facility),
            joinedload(Appointment.department),
            joinedload(Appointment.service),
            joinedload(Appointment.provider).joinedload(Provider.user),
            selectinload(Appointment.audit_logs),
        )
        .where(Appointment.id == appointment_id)
    )
    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )
    return appointment


def _lock_provider_for_booking(db: Session, provider_id: uuid.UUID) -> Provider:
    stmt = (
        select(Provider)
        .options(
            selectinload(Provider.user),
            selectinload(Provider.department).selectinload(Department.facility),
        )
        .where(Provider.id == provider_id)
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(of=Provider)

    provider = db.scalar(stmt)
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found.",
        )
    return provider


def _validate_slot_against_schedule(
    db: Session,
    *,
    provider_id: uuid.UUID,
    scheduled_at_utc: datetime,
) -> tuple[datetime, datetime]:
    scheduled_local = to_clinic_local(scheduled_at_utc)
    if scheduled_at_utc <= utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Appointments cannot be scheduled in the past.",
        )

    if scheduled_local.second != 0 or scheduled_local.microsecond != 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Appointment start time must align to exact minute slots.",
        )

    target_date = scheduled_local.date()
    weekday = target_date.weekday()
    schedules = list(
        db.scalars(
            select(ProviderSchedule).where(
                ProviderSchedule.provider_id == provider_id,
                ProviderSchedule.day_of_week == weekday,
                ProviderSchedule.is_active.is_(True),
            )
        ).all()
    )

    matching_slot_minutes: int | None = None
    for sched in schedules:
        if sched.effective_from is not None and target_date < sched.effective_from:
            continue
        if sched.effective_until is not None and target_date > sched.effective_until:
            continue

        window_start = datetime.combine(
            target_date, sched.start_time, tzinfo=scheduled_local.tzinfo
        )
        window_end = datetime.combine(
            target_date, sched.end_time, tzinfo=scheduled_local.tzinfo
        )
        slot_delta = timedelta(minutes=sched.slot_duration_minutes)

        if scheduled_local < window_start or scheduled_local + slot_delta > window_end:
            continue

        offset_seconds = int((scheduled_local - window_start).total_seconds())
        if offset_seconds % (sched.slot_duration_minutes * 60) == 0:
            matching_slot_minutes = sched.slot_duration_minutes
            break

    if matching_slot_minutes is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Requested appointment time is outside the provider's configured availability slots.",
        )

    return scheduled_at_utc, scheduled_at_utc + timedelta(minutes=matching_slot_minutes)


def _ensure_no_slot_conflict(
    db: Session,
    *,
    provider_id: uuid.UUID,
    start_utc: datetime,
    end_utc: datetime,
    exclude_appointment_id: uuid.UUID | None = None,
) -> None:
    stmt = select(Appointment).where(
        Appointment.provider_id == provider_id,
        Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        Appointment.scheduled_at < end_utc,
        Appointment.scheduled_end_at > start_utc,
    )
    if exclude_appointment_id is not None:
        stmt = stmt.where(Appointment.id != exclude_appointment_id)

    if db.scalar(stmt) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested provider time slot is already booked.",
        )


def _validate_clinic_hierarchy_for_booking(
    db: Session,
    *,
    facility_id: uuid.UUID,
    department_id: uuid.UUID,
    service_id: uuid.UUID,
    provider_id: uuid.UUID,
) -> Provider:
    facility = db.get(Facility, facility_id)
    if facility is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Facility not found.")
    if not facility.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book an appointment at an inactive facility.",
        )

    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")
    if department.facility_id != facility.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department does not belong to the selected facility.",
        )
    if not department.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book an appointment in an inactive department.",
        )

    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")
    if service.department_id != department.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Service does not belong to the selected department.",
        )
    if not service.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book an appointment for an inactive service.",
        )
    if service.service_type == ServiceType.EMERGENCY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=EMERGENCY_AVAILABILITY_NOTICE,
        )

    provider = _lock_provider_for_booking(db, provider_id)
    if provider.department_id != department.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provider does not belong to the selected department.",
        )
    if not provider.is_active or not provider.user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot book an appointment with an inactive provider.",
        )

    return provider


def book_appointment(
    db: Session,
    payload: AppointmentCreateRequest,
    current_user: User,
) -> AppointmentResponse:
    """Book a new appointment for the authenticated patient safely inside a transaction."""
    if current_user.role != UserRole.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patient accounts can self-book appointments through this endpoint.",
        )

    _validate_clinic_hierarchy_for_booking(
        db,
        facility_id=payload.facility_id,
        department_id=payload.department_id,
        service_id=payload.service_id,
        provider_id=payload.provider_id,
    )

    start_utc, end_utc = _validate_slot_against_schedule(
        db,
        provider_id=payload.provider_id,
        scheduled_at_utc=to_utc(payload.scheduled_at),
    )
    _ensure_no_slot_conflict(
        db,
        provider_id=payload.provider_id,
        start_utc=start_utc,
        end_utc=end_utc,
    )

    appointment = Appointment(
        reference_number=_generate_reference_number(to_clinic_local(start_utc)),
        patient_id=current_user.id,
        facility_id=payload.facility_id,
        department_id=payload.department_id,
        service_id=payload.service_id,
        provider_id=payload.provider_id,
        scheduled_at=start_utc,
        scheduled_end_at=end_utc,
        patient_notes=payload.patient_notes,
        status=AppointmentStatus.BOOKED,
    )
    try:
        db.add(appointment)
        db.flush()

        db.add(
            AppointmentAuditLog(
                appointment_id=appointment.id,
                changed_by_user_id=current_user.id,
                action="BOOKED",
                from_status=None,
                to_status=AppointmentStatus.BOOKED.value,
                notes="Initial appointment booking.",
            )
        )
        enqueue_appointment_notification(
            db,
            appointment=appointment,
            patient=current_user,
            notification_type=NotificationType.APPOINTMENT_BOOKED,
            idempotency_key=f"appt:{appointment.id}:booked",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested provider time slot is already booked.",
        ) from exc

    return _to_appointment_response(_load_appointment(db, appointment.id))


def list_patient_appointments(
    db: Session,
    patient_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    status_filter: AppointmentStatus | None = None,
) -> tuple[list[AppointmentResponse], int]:
    """List appointments belonging solely to the authenticated patient."""
    stmt = (
        select(Appointment)
        .options(
            joinedload(Appointment.patient),
            joinedload(Appointment.facility),
            joinedload(Appointment.department),
            joinedload(Appointment.service),
            joinedload(Appointment.provider).joinedload(Provider.user),
            selectinload(Appointment.audit_logs),
        )
        .where(Appointment.patient_id == patient_user.id)
        .order_by(Appointment.scheduled_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(Appointment.status == status_filter)

    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_appointment_response(row) for row in rows], total


def _ensure_staff_facility_access(
    db: Session, staff_user: User, facility_id: uuid.UUID
) -> None:
    assigned = get_authorized_staff_facility_ids(db, staff_user.id)
    if facility_id not in assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff access is restricted to appointments in assigned facilities.",
        )


def get_appointment_for_patient(
    db: Session, appointment_id: uuid.UUID, patient_user: User
) -> AppointmentResponse:
    """Fetch appointment ensuring patient ownership."""
    appt = _load_appointment(db, appointment_id)
    if appt.patient_id != patient_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this appointment.",
        )
    return _to_appointment_response(appt)


def get_appointment_for_staff(
    db: Session, appointment_id: uuid.UUID, staff_user: User
) -> AppointmentResponse:
    """Fetch appointment ensuring staff facility assignment."""
    appt = _load_appointment(db, appointment_id)
    _ensure_staff_facility_access(db, staff_user, appt.facility_id)
    return _to_appointment_response(appt)


def get_appointment_for_admin(
    db: Session, appointment_id: uuid.UUID
) -> AppointmentResponse:
    """Fetch any appointment for ADMIN review."""
    return _to_appointment_response(_load_appointment(db, appointment_id))


def list_staff_appointments(
    db: Session,
    staff_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    reference_number: str | None = None,
    appointment_date: date | None = None,
    department_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    status_filter: AppointmentStatus | None = None,
) -> tuple[list[AppointmentResponse], int]:
    """List appointments inside the staff member's assigned active facilities."""
    assigned_ids = get_authorized_staff_facility_ids(db, staff_user.id)
    if not assigned_ids:
        return [], 0

    stmt = _build_filtered_appointment_query(
        facility_ids=assigned_ids,
        reference_number=reference_number,
        appointment_date=appointment_date,
        department_id=department_id,
        service_id=service_id,
        provider_id=provider_id,
        status_filter=status_filter,
    )
    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_appointment_response(row) for row in rows], total


def list_provider_appointments(
    db: Session,
    provider_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    appointment_date: date | None = None,
    status_filter: AppointmentStatus | None = None,
) -> tuple[list[AppointmentResponse], int]:
    """List appointments belonging solely to the authenticated provider."""
    provider = get_active_provider_for_user(db, provider_user.id)
    if provider is None:
        return [], 0

    stmt = _build_filtered_appointment_query(
        provider_id=provider.id,
        appointment_date=appointment_date,
        status_filter=status_filter,
    )
    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_appointment_response(row) for row in rows], total


def list_admin_appointments(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    facility_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    patient_id: uuid.UUID | None = None,
    appointment_date: date | None = None,
    status_filter: AppointmentStatus | None = None,
    reference_number: str | None = None,
) -> tuple[list[AppointmentResponse], int]:
    """List all appointments with full filtering for ADMIN users."""
    stmt = _build_filtered_appointment_query(
        facility_id=facility_id,
        department_id=department_id,
        provider_id=provider_id,
        patient_id=patient_id,
        appointment_date=appointment_date,
        status_filter=status_filter,
        reference_number=reference_number,
    )
    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_appointment_response(row) for row in rows], total


def _build_filtered_appointment_query(
    *,
    facility_id: uuid.UUID | None = None,
    facility_ids: set[uuid.UUID] | None = None,
    department_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    patient_id: uuid.UUID | None = None,
    appointment_date: date | None = None,
    status_filter: AppointmentStatus | None = None,
    reference_number: str | None = None,
):
    stmt = (
        select(Appointment)
        .options(
            joinedload(Appointment.patient),
            joinedload(Appointment.facility),
            joinedload(Appointment.department),
            joinedload(Appointment.service),
            joinedload(Appointment.provider).joinedload(Provider.user),
            selectinload(Appointment.audit_logs),
        )
        .order_by(Appointment.scheduled_at.asc())
    )
    if facility_ids is not None:
        stmt = stmt.where(Appointment.facility_id.in_(facility_ids))
    if facility_id is not None:
        stmt = stmt.where(Appointment.facility_id == facility_id)
    if department_id is not None:
        stmt = stmt.where(Appointment.department_id == department_id)
    if service_id is not None:
        stmt = stmt.where(Appointment.service_id == service_id)
    if provider_id is not None:
        stmt = stmt.where(Appointment.provider_id == provider_id)
    if patient_id is not None:
        stmt = stmt.where(Appointment.patient_id == patient_id)
    if status_filter is not None:
        stmt = stmt.where(Appointment.status == status_filter)
    if reference_number and reference_number.strip():
        stmt = stmt.where(
            Appointment.reference_number.ilike(f"%{reference_number.strip()}%")
        )
    if appointment_date is not None:
        start_utc, end_utc = local_date_bounds_to_utc(appointment_date)
        stmt = stmt.where(
            Appointment.scheduled_at >= start_utc,
            Appointment.scheduled_at < end_utc,
        )
    return stmt


def transition_appointment_status(
    db: Session,
    appointment_id: uuid.UUID,
    target_status: AppointmentStatus,
    actor: User,
    *,
    notes: str | None = None,
) -> AppointmentResponse:
    """Enforce centralized status transitions and role/scope authorization."""
    appt = _load_appointment(db, appointment_id)

    if actor.role == UserRole.STAFF:
        _ensure_staff_facility_access(db, actor, appt.facility_id)
    elif actor.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, actor.id)
        if provider is None or provider.id != appt.provider_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Providers can only update their own assigned appointments.",
            )
        if target_status != AppointmentStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Providers can only mark checked-in appointments as completed.",
            )
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to change appointment status.",
        )

    allowed_targets = ALLOWED_STATUS_TRANSITIONS.get(appt.status, set())
    if target_status not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid status transition from {appt.status.value} to {target_status.value}.",
        )
    if target_status == AppointmentStatus.CHECKED_IN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Appointment check-in must be performed through the queue check-in workflow.",
        )

    now = utc_now()
    previous_status = appt.status
    appt.status = target_status
    if target_status == AppointmentStatus.CHECKED_IN:
        appt.checked_in_at = now
    elif target_status == AppointmentStatus.COMPLETED:
        appt.completed_at = now

    db.add(
        AppointmentAuditLog(
            appointment_id=appt.id,
            changed_by_user_id=actor.id,
            action=target_status.value,
            from_status=previous_status.value,
            to_status=target_status.value,
            notes=notes,
        )
    )
    if target_status == AppointmentStatus.CONFIRMED:
        enqueue_appointment_notification(
            db,
            appointment=appt,
            patient=appt.patient,
            notification_type=NotificationType.APPOINTMENT_CONFIRMED,
            idempotency_key=f"appt:{appt.id}:confirmed",
        )
    db.commit()
    db.expire_all()
    return _to_appointment_response(_load_appointment(db, appt.id))


def cancel_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    payload: AppointmentCancelRequest,
    actor: User,
) -> AppointmentResponse:
    """Cancel an eligible appointment while preserving cancellation timestamp and reason."""
    appt = _load_appointment(db, appointment_id)

    if actor.role == UserRole.PATIENT:
        if appt.patient_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot cancel another patient's appointment.",
            )
    elif actor.role == UserRole.STAFF:
        _ensure_staff_facility_access(db, actor, appt.facility_id)
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to cancel this appointment.",
        )

    if appt.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Appointments with status {appt.status.value} cannot be cancelled.",
        )

    now = utc_now()
    previous_status = appt.status
    appt.status = AppointmentStatus.CANCELLED
    appt.cancellation_reason = payload.cancellation_reason
    appt.cancelled_at = now

    db.add(
        AppointmentAuditLog(
            appointment_id=appt.id,
            changed_by_user_id=actor.id,
            action="CANCELLED",
            from_status=previous_status.value,
            to_status=AppointmentStatus.CANCELLED.value,
            notes=payload.cancellation_reason,
        )
    )
    enqueue_appointment_notification(
        db,
        appointment=appt,
        patient=appt.patient,
        notification_type=NotificationType.APPOINTMENT_CANCELLED,
        idempotency_key=f"appt:{appt.id}:cancelled",
    )
    db.commit()
    db.expire_all()
    return _to_appointment_response(_load_appointment(db, appt.id))


def reschedule_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    payload: AppointmentRescheduleRequest,
    actor: User,
) -> AppointmentResponse:
    """Transactionally reschedule an eligible appointment and record previous slot in audit log."""
    appt = _load_appointment(db, appointment_id)

    if actor.role == UserRole.PATIENT:
        if appt.patient_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot reschedule another patient's appointment.",
            )
    elif actor.role == UserRole.STAFF:
        _ensure_staff_facility_access(db, actor, appt.facility_id)
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to reschedule this appointment.",
        )

    if appt.status not in RESCHEDULABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Appointments with status {appt.status.value} cannot be rescheduled.",
        )

    target_provider_id = payload.provider_id or appt.provider_id
    _validate_clinic_hierarchy_for_booking(
        db,
        facility_id=appt.facility_id,
        department_id=appt.department_id,
        service_id=appt.service_id,
        provider_id=target_provider_id,
    )

    new_start_utc, new_end_utc = _validate_slot_against_schedule(
        db,
        provider_id=target_provider_id,
        scheduled_at_utc=to_utc(payload.scheduled_at),
    )
    _ensure_no_slot_conflict(
        db,
        provider_id=target_provider_id,
        start_utc=new_start_utc,
        end_utc=new_end_utc,
        exclude_appointment_id=appt.id,
    )

    prev_provider_id = appt.provider_id
    prev_scheduled_at = as_utc(appt.scheduled_at)

    appt.provider_id = target_provider_id
    appt.scheduled_at = new_start_utc
    appt.scheduled_end_at = new_end_utc

    db.add(
        AppointmentAuditLog(
            appointment_id=appt.id,
            changed_by_user_id=actor.id,
            action="RESCHEDULED",
            from_status=appt.status.value,
            to_status=appt.status.value,
            previous_provider_id=prev_provider_id,
            previous_scheduled_at=prev_scheduled_at,
            notes=payload.reason or "Appointment rescheduled.",
        )
    )
    enqueue_appointment_notification(
        db,
        appointment=appt,
        patient=appt.patient,
        notification_type=NotificationType.APPOINTMENT_RESCHEDULED,
        idempotency_key=(
            f"appt:{appt.id}:rescheduled:{new_start_utc.isoformat()}:{prev_scheduled_at.isoformat()}"
        ),
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested provider time slot is already booked.",
        ) from exc

    db.expire_all()
    return _to_appointment_response(_load_appointment(db, appt.id))
