"""Business logic for clinic queue check-in, walk-ins, ordering, lifecycle, and AI estimates."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.datetime_utils import as_utc, clinic_now, to_clinic_local, utc_now
from app.models.appointment import Appointment, AppointmentStatus
from app.models.appointment_audit import AppointmentAuditLog
from app.models.department import Department
from app.models.facility import Facility
from app.models.notification import NotificationType
from app.models.provider import Provider
from app.models.queue_ticket import (
    ACTIVE_QUEUE_STATUSES,
    QueueCounter,
    QueueEvent,
    QueuePriority,
    QueueStatus,
    QueueTicket,
)
from app.models.service import Service, ServiceType
from app.models.user import User, UserRole
from app.schemas.queue import (
    PatientQueueTicketResponse,
    QueueEventResponse,
    QueuePositionResponse,
    StaffQueueTicketResponse,
    WaitingTimeEstimateResponse,
    WalkInCreateRequest,
)
from app.services.ai_client import (
    AIPredictPayload,
    AIServiceConfig,
    request_wait_time_prediction,
)
from app.services.authorization import (
    get_active_provider_for_user,
    get_authorized_staff_facility_ids,
    paginate_scalars,
)
from app.services.notifications.sms_service import enqueue_queue_notification

EMERGENCY_QUEUE_GUIDANCE = (
    "IMMEDIATE CLINICAL ATTENTION REQUIRED: Emergency patients bypass ordinary "
    "queue ordering and waiting-time estimates. Clinical staff must attend immediately."
)

ALLOWED_QUEUE_TRANSITIONS: dict[QueueStatus, set[QueueStatus]] = {
    QueueStatus.WAITING: {QueueStatus.CALLED, QueueStatus.CANCELLED},
    QueueStatus.CALLED: {
        QueueStatus.IN_SERVICE,
        QueueStatus.SKIPPED,
        QueueStatus.CANCELLED,
    },
    QueueStatus.SKIPPED: {QueueStatus.WAITING, QueueStatus.CANCELLED},
    QueueStatus.IN_SERVICE: {QueueStatus.COMPLETED},
    QueueStatus.COMPLETED: set(),
    QueueStatus.CANCELLED: set(),
}

_PRIORITY_RANK: dict[QueuePriority, int] = {
    QueuePriority.EMERGENCY: 0,
    QueuePriority.PRIORITY: 1,
    QueuePriority.NORMAL: 2,
}

_SERVICE_PREFIX: dict[ServiceType, str] = {
    ServiceType.GENERAL: "GEN",
    ServiceType.PEDIATRIC: "PED",
    ServiceType.MATERNITY: "MAT",
    ServiceType.EMERGENCY: "EMG",
}


def _allocate_next_queue_number(
    db: Session,
    *,
    facility_id: uuid.UUID,
    service_id: uuid.UUID,
    queue_date: date,
) -> int:
    """Atomically increment and return the next daily queue sequence number."""
    dialect_name = db.bind.dialect.name if db.bind is not None else ""
    if dialect_name == "postgresql":
        stmt = (
            pg_insert(QueueCounter)
            .values(
                id=uuid.uuid4(),
                facility_id=facility_id,
                service_id=service_id,
                queue_date=queue_date,
                last_number=1,
            )
            .on_conflict_do_update(
                constraint="uq_queue_counters_facility_service_date",
                set_={"last_number": QueueCounter.last_number + 1},
            )
            .returning(QueueCounter.last_number)
        )
        return int(db.execute(stmt).scalar_one())

    # SQLite fallback for isolated tests
    counter = db.scalar(
        select(QueueCounter).where(
            QueueCounter.facility_id == facility_id,
            QueueCounter.service_id == service_id,
            QueueCounter.queue_date == queue_date,
        )
    )
    if counter is None:
        counter = QueueCounter(
            facility_id=facility_id,
            service_id=service_id,
            queue_date=queue_date,
            last_number=1,
        )
        db.add(counter)
        db.flush()
        return 1

    counter.last_number += 1
    db.flush()
    return int(counter.last_number)


def _format_ticket_number(
    service_type: ServiceType, queue_date: date, queue_number: int
) -> str:
    prefix = _SERVICE_PREFIX[service_type]
    short_svc = uuid.uuid4().hex[:3].upper()
    return f"{prefix}-{queue_date.strftime('%Y%m%d')}-{queue_number:03d}-{short_svc}"


def _load_ticket(db: Session, ticket_id: uuid.UUID) -> QueueTicket:
    ticket = db.scalar(
        select(QueueTicket)
        .options(
            joinedload(QueueTicket.patient),
            joinedload(QueueTicket.facility),
            joinedload(QueueTicket.department),
            joinedload(QueueTicket.service),
            joinedload(QueueTicket.provider).joinedload(Provider.user),
        )
        .where(QueueTicket.id == ticket_id)
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Queue ticket not found.",
        )
    return ticket


def _waiting_tickets_ordered(
    db: Session,
    *,
    facility_id: uuid.UUID,
    service_id: uuid.UUID,
    queue_date: date,
    provider_id: uuid.UUID | None = None,
) -> list[QueueTicket]:
    stmt = select(QueueTicket).where(
        QueueTicket.facility_id == facility_id,
        QueueTicket.service_id == service_id,
        QueueTicket.queue_date == queue_date,
        QueueTicket.status == QueueStatus.WAITING,
    )
    if provider_id is not None:
        stmt = stmt.where(
            (QueueTicket.provider_id == provider_id)
            | (QueueTicket.provider_id.is_(None))
        )

    tickets = list(db.scalars(stmt).all())
    tickets.sort(
        key=lambda t: (
            _PRIORITY_RANK[t.priority],
            as_utc(t.checked_in_at),
            t.queue_number,
        )
    )
    return tickets


def compute_queue_position(db: Session, ticket: QueueTicket) -> tuple[int | None, int]:
    """Dynamically calculate 1-based queue position and queue_ahead count."""
    if ticket.status != QueueStatus.WAITING:
        return None, 0

    ordered = _waiting_tickets_ordered(
        db,
        facility_id=ticket.facility_id,
        service_id=ticket.service_id,
        queue_date=ticket.queue_date,
        provider_id=ticket.provider_id,
    )
    for idx, candidate in enumerate(ordered):
        if candidate.id == ticket.id:
            return idx + 1, idx
    return None, 0


def _to_patient_ticket_response(
    db: Session, ticket: QueueTicket
) -> PatientQueueTicketResponse:
    position, queue_ahead = compute_queue_position(db, ticket)
    guidance = EMERGENCY_QUEUE_GUIDANCE if ticket.emergency_escalated else None
    return PatientQueueTicketResponse(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        facility_id=ticket.facility_id,
        facility_name=ticket.facility.facility_name,
        department_id=ticket.department_id,
        department_name=ticket.department.department_name,
        service_id=ticket.service_id,
        service_name=ticket.service.service_name,
        service_type=ticket.service.service_type,
        provider_id=ticket.provider_id,
        provider_name=ticket.provider.user.full_name if ticket.provider else None,
        appointment_id=ticket.appointment_id,
        queue_date=ticket.queue_date,
        queue_number=ticket.queue_number,
        priority=ticket.priority,
        status=ticket.status,
        is_walk_in=ticket.is_walk_in,
        emergency_escalated=ticket.emergency_escalated,
        emergency_guidance=guidance,
        queue_position=position,
        queue_ahead=queue_ahead,
        called=ticket.status == QueueStatus.CALLED,
        checked_in_at=as_utc(ticket.checked_in_at),
        called_at=as_utc(ticket.called_at) if ticket.called_at else None,
        service_started_at=(
            as_utc(ticket.service_started_at) if ticket.service_started_at else None
        ),
        completed_at=as_utc(ticket.completed_at) if ticket.completed_at else None,
        cancelled_at=as_utc(ticket.cancelled_at) if ticket.cancelled_at else None,
    )


def _to_staff_ticket_response(
    db: Session, ticket: QueueTicket
) -> StaffQueueTicketResponse:
    base = _to_patient_ticket_response(db, ticket)
    return StaffQueueTicketResponse(
        **base.model_dump(),
        patient_id=ticket.patient_id,
        patient_name=ticket.patient.full_name,
        registered_by_user_id=ticket.registered_by_user_id,
        notes=ticket.notes,
    )


def _load_appointment_for_checkin(db: Session, appointment_id: uuid.UUID) -> Appointment:
    appt = db.scalar(
        select(Appointment)
        .options(
            joinedload(Appointment.patient),
            joinedload(Appointment.facility),
            joinedload(Appointment.department),
            joinedload(Appointment.service),
            joinedload(Appointment.provider).joinedload(Provider.user),
        )
        .where(Appointment.id == appointment_id)
    )
    if appt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found.",
        )
    return appt


def _issue_queue_ticket_for_appointment(
    db: Session,
    appt: Appointment,
    *,
    actor_user: User,
    enforce_checkin_window: bool,
    checkin_max_early_hours: int = 24,
    audit_note_prefix: str = "Checked in",
    queue_reason: str = "Appointment check-in",
) -> QueueTicket:
    """Validate eligibility and atomically issue a QueueTicket + audit/outbox entries."""
    existing_active = db.scalar(
        select(QueueTicket).where(
            QueueTicket.appointment_id == appt.id,
            QueueTicket.status.in_(ACTIVE_QUEUE_STATUSES),
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active queue ticket already exists for this appointment.",
        )

    if appt.status not in {AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Appointments with status {appt.status.value} are not eligible for check-in.",
        )

    if (
        not appt.facility.is_active
        or not appt.department.is_active
        or not appt.service.is_active
        or not appt.provider.is_active
        or not appt.provider.user.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot check in while the facility, department, service, or provider is inactive.",
        )

    now_utc = utc_now()
    if enforce_checkin_window:
        scheduled_utc = as_utc(appt.scheduled_at)
        if scheduled_utc - now_utc > timedelta(hours=checkin_max_early_hours):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Check-in is only permitted within {checkin_max_early_hours} hours before the scheduled appointment.",
            )
        if now_utc - scheduled_utc > timedelta(hours=4):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Check-in window for this appointment has passed.",
            )

    today_clinic = clinic_now().date()
    is_emergency = appt.service.service_type == ServiceType.EMERGENCY
    priority = QueuePriority.EMERGENCY if is_emergency else QueuePriority.NORMAL

    try:
        seq_num = _allocate_next_queue_number(
            db,
            facility_id=appt.facility_id,
            service_id=appt.service_id,
            queue_date=today_clinic,
        )
        ticket = QueueTicket(
            ticket_number=_format_ticket_number(
                appt.service.service_type, today_clinic, seq_num
            ),
            patient_id=appt.patient_id,
            facility_id=appt.facility_id,
            department_id=appt.department_id,
            service_id=appt.service_id,
            provider_id=appt.provider_id,
            appointment_id=appt.id,
            registered_by_user_id=actor_user.id,
            queue_date=today_clinic,
            queue_number=seq_num,
            priority=priority,
            status=QueueStatus.WAITING,
            is_walk_in=False,
            emergency_escalated=is_emergency,
            checked_in_at=now_utc,
        )
        db.add(ticket)
        db.flush()

        previous_appt_status = appt.status
        appt.status = AppointmentStatus.CHECKED_IN
        appt.checked_in_at = now_utc

        db.add(
            AppointmentAuditLog(
                appointment_id=appt.id,
                changed_by_user_id=actor_user.id,
                action="CHECKED_IN",
                from_status=previous_appt_status.value,
                to_status=AppointmentStatus.CHECKED_IN.value,
                notes=f"{audit_note_prefix} to queue ticket {ticket.ticket_number}.",
            )
        )
        db.add(
            QueueEvent(
                ticket_id=ticket.id,
                actor_user_id=actor_user.id,
                event_type="EMERGENCY_ESCALATION" if is_emergency else "CHECKED_IN",
                from_status=None,
                to_status=QueueStatus.WAITING.value,
                reason=queue_reason,
                event_metadata={
                    "priority": priority.value,
                    "emergency_escalated": is_emergency,
                },
            )
        )
        enqueue_queue_notification(
            db,
            ticket=ticket,
            patient=appt.patient,
            notification_type=NotificationType.QUEUE_CHECKED_IN,
            idempotency_key=f"ticket:{ticket.id}:checked_in",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A duplicate active queue ticket exists for this appointment or service today.",
        ) from exc
    except Exception:
        db.rollback()
        raise

    return ticket


def check_in_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    patient_user: User,
    *,
    checkin_max_early_hours: int = 24,
) -> PatientQueueTicketResponse:
    """Check in an eligible patient appointment and issue a queue ticket transactionally."""
    appt = _load_appointment_for_checkin(db, appointment_id)
    if appt.patient_id != patient_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only check in for your own appointments.",
        )

    ticket = _issue_queue_ticket_for_appointment(
        db,
        appt,
        actor_user=patient_user,
        enforce_checkin_window=True,
        checkin_max_early_hours=checkin_max_early_hours,
        audit_note_prefix="Patient checked in",
        queue_reason="Appointment check-in",
    )
    return _to_patient_ticket_response(db, _load_ticket(db, ticket.id))


def staff_check_in_appointment(
    db: Session,
    appointment_id: uuid.UUID,
    staff_user: User,
):
    """Check in an appointment from staff desk and issue its QueueTicket atomically."""
    if staff_user.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned facility staff can perform staff appointment check-in.",
        )

    appt = _load_appointment_for_checkin(db, appointment_id)
    assigned_facilities = get_authorized_staff_facility_ids(db, staff_user.id)
    if appt.facility_id not in assigned_facilities:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff access is restricted to appointments in assigned facilities.",
        )

    _issue_queue_ticket_for_appointment(
        db,
        appt,
        actor_user=staff_user,
        enforce_checkin_window=False,
        audit_note_prefix="Staff checked in",
        queue_reason="Staff appointment check-in",
    )
    from app.services import appointment_service

    db.expire_all()
    return appointment_service.get_appointment_for_staff(db, appt.id, staff_user)


def register_walk_in(
    db: Session,
    payload: WalkInCreateRequest,
    staff_user: User,
) -> StaffQueueTicketResponse:
    """Register a walk-in patient into an authorized facility service queue (STAFF only)."""
    assigned_facilities = get_authorized_staff_facility_ids(db, staff_user.id)
    if payload.facility_id not in assigned_facilities:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff can only register walk-in patients in assigned facilities.",
        )

    patient = db.scalar(select(User).where(User.phone_number == payload.patient_phone))
    if patient is None or patient.role != UserRole.PATIENT or not patient.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active patient account with this phone number was not found.",
        )

    facility = db.get(Facility, payload.facility_id)
    department = db.get(Department, payload.department_id)
    service = db.get(Service, payload.service_id)
    if facility is None or not facility.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Active facility required.")
    if department is None or department.facility_id != facility.id or not department.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active department belonging to the selected facility is required.",
        )
    if service is None or service.department_id != department.id or not service.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active service belonging to the selected department is required.",
        )

    if payload.provider_id is not None:
        provider = db.scalar(
            select(Provider).options(joinedload(Provider.user)).where(Provider.id == payload.provider_id)
        )
        if (
            provider is None
            or provider.department_id != department.id
            or not provider.is_active
            or not provider.user.is_active
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected provider must be active and belong to the service department.",
            )

    today_clinic = clinic_now().date()
    existing_active = db.scalar(
        select(QueueTicket).where(
            QueueTicket.patient_id == patient.id,
            QueueTicket.service_id == service.id,
            QueueTicket.queue_date == today_clinic,
            QueueTicket.status.in_(ACTIVE_QUEUE_STATUSES),
        )
    )
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Patient already has an active queue ticket for this service today.",
        )

    is_emergency = service.service_type == ServiceType.EMERGENCY
    priority = (
        QueuePriority.EMERGENCY if is_emergency else QueuePriority(payload.priority)
    )
    now_utc = utc_now()

    try:
        seq_num = _allocate_next_queue_number(
            db,
            facility_id=facility.id,
            service_id=service.id,
            queue_date=today_clinic,
        )
        ticket = QueueTicket(
            ticket_number=_format_ticket_number(
                service.service_type, today_clinic, seq_num
            ),
            patient_id=patient.id,
            facility_id=facility.id,
            department_id=department.id,
            service_id=service.id,
            provider_id=payload.provider_id,
            appointment_id=None,
            registered_by_user_id=staff_user.id,
            queue_date=today_clinic,
            queue_number=seq_num,
            priority=priority,
            status=QueueStatus.WAITING,
            is_walk_in=True,
            emergency_escalated=is_emergency,
            notes=payload.notes,
            checked_in_at=now_utc,
        )
        db.add(ticket)
        db.flush()

        db.add(
            QueueEvent(
                ticket_id=ticket.id,
                actor_user_id=staff_user.id,
                event_type="EMERGENCY_ESCALATION" if is_emergency else "WALK_IN_REGISTERED",
                from_status=None,
                to_status=QueueStatus.WAITING.value,
                reason=payload.notes or "Staff walk-in registration",
                event_metadata={
                    "priority": priority.value,
                    "emergency_escalated": is_emergency,
                    "is_walk_in": True,
                },
            )
        )
        enqueue_queue_notification(
            db,
            ticket=ticket,
            patient=patient,
            notification_type=NotificationType.QUEUE_CHECKED_IN,
            idempotency_key=f"ticket:{ticket.id}:checked_in",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate active walk-in queue ticket.",
        ) from exc

    return _to_staff_ticket_response(db, _load_ticket(db, ticket.id))


def get_patient_active_tickets(
    db: Session, patient_user: User
) -> list[PatientQueueTicketResponse]:
    """Return active queue tickets owned by the authenticated patient."""
    tickets = list(
        db.scalars(
            select(QueueTicket)
            .options(
                joinedload(QueueTicket.facility),
                joinedload(QueueTicket.department),
                joinedload(QueueTicket.service),
                joinedload(QueueTicket.provider).joinedload(Provider.user),
            )
            .where(
                QueueTicket.patient_id == patient_user.id,
                QueueTicket.status.in_(ACTIVE_QUEUE_STATUSES),
            )
            .order_by(QueueTicket.checked_in_at.desc())
        ).all()
    )
    return [_to_patient_ticket_response(db, t) for t in tickets]


def get_patient_primary_active_ticket(
    db: Session, patient_user: User
) -> QueueTicket:
    """Fetch the authenticated patient's most recent active queue ticket."""
    ticket = db.scalar(
        select(QueueTicket)
        .options(
            joinedload(QueueTicket.facility),
            joinedload(QueueTicket.department),
            joinedload(QueueTicket.service),
            joinedload(QueueTicket.provider).joinedload(Provider.user),
        )
        .where(
            QueueTicket.patient_id == patient_user.id,
            QueueTicket.status.in_(ACTIVE_QUEUE_STATUSES),
        )
        .order_by(QueueTicket.checked_in_at.desc())
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active queue ticket found for your account.",
        )
    return ticket


def get_patient_position(db: Session, patient_user: User) -> QueuePositionResponse:
    """Compute real-time queue position for the patient's active ticket."""
    ticket = get_patient_primary_active_ticket(db, patient_user)
    position, queue_ahead = compute_queue_position(db, ticket)
    return QueuePositionResponse(
        ticket_id=ticket.id,
        ticket_number=ticket.ticket_number,
        status=ticket.status,
        priority=ticket.priority,
        queue_date=ticket.queue_date,
        queue_position=position,
        queue_ahead=queue_ahead,
        called=ticket.status == QueueStatus.CALLED,
        emergency_escalated=ticket.emergency_escalated,
        emergency_guidance=EMERGENCY_QUEUE_GUIDANCE if ticket.emergency_escalated else None,
        checked_in_at=as_utc(ticket.checked_in_at),
    )


def get_patient_ticket_by_id(
    db: Session, ticket_id: uuid.UUID, patient_user: User
) -> PatientQueueTicketResponse:
    """Fetch a single queue ticket verifying patient ownership."""
    ticket = _load_ticket(db, ticket_id)
    if ticket.patient_id != patient_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this queue ticket.",
        )
    return _to_patient_ticket_response(db, ticket)


def _ensure_staff_or_admin_ticket_scope(
    db: Session, ticket: QueueTicket, actor: User
) -> None:
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.STAFF:
        assigned = get_authorized_staff_facility_ids(db, actor.id)
        if ticket.facility_id in assigned:
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff access is restricted to queues in assigned facilities.",
        )
    if actor.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, actor.id)
        if provider is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Active provider assignment required.",
            )
        if ticket.provider_id == provider.id or (
            ticket.provider_id is None and ticket.department_id == provider.department_id
        ):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Providers can only access tickets in their own assigned queue.",
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions.",
    )


def list_staff_queue(
    db: Session,
    actor: User,
    *,
    skip: int = 0,
    limit: int = 20,
    facility_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    queue_date: date | None = None,
    status_filter: QueueStatus | None = None,
    ticket_number: str | None = None,
) -> tuple[list[StaffQueueTicketResponse], int]:
    """List queue tickets scoped strictly by staff facility assignments or ADMIN."""
    stmt = (
        select(QueueTicket)
        .options(
            joinedload(QueueTicket.patient),
            joinedload(QueueTicket.facility),
            joinedload(QueueTicket.department),
            joinedload(QueueTicket.service),
            joinedload(QueueTicket.provider).joinedload(Provider.user),
        )
        .order_by(QueueTicket.checked_in_at.asc(), QueueTicket.queue_number.asc())
    )

    if actor.role == UserRole.STAFF:
        assigned_ids = get_authorized_staff_facility_ids(db, actor.id)
        if facility_id is not None and facility_id not in assigned_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to assigned facilities.",
            )
        if not assigned_ids:
            return [], 0
        stmt = stmt.where(QueueTicket.facility_id.in_(assigned_ids))
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions.",
        )

    if facility_id is not None:
        stmt = stmt.where(QueueTicket.facility_id == facility_id)
    if department_id is not None:
        stmt = stmt.where(QueueTicket.department_id == department_id)
    if service_id is not None:
        stmt = stmt.where(QueueTicket.service_id == service_id)
    if provider_id is not None:
        stmt = stmt.where(QueueTicket.provider_id == provider_id)
    if queue_date is not None:
        stmt = stmt.where(QueueTicket.queue_date == queue_date)
    if status_filter is not None:
        stmt = stmt.where(QueueTicket.status == status_filter)
    if ticket_number and ticket_number.strip():
        stmt = stmt.where(
            QueueTicket.ticket_number.ilike(f"%{ticket_number.strip()}%")
        )

    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_staff_ticket_response(db, row) for row in rows], total


def list_provider_queue(
    db: Session,
    provider_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    queue_date: date | None = None,
    status_filter: QueueStatus | None = None,
) -> tuple[list[StaffQueueTicketResponse], int]:
    """List queue tickets assigned to the authenticated provider (or unassigned in their department)."""
    provider = get_active_provider_for_user(db, provider_user.id)
    if provider is None:
        return [], 0

    stmt = (
        select(QueueTicket)
        .options(
            joinedload(QueueTicket.patient),
            joinedload(QueueTicket.facility),
            joinedload(QueueTicket.department),
            joinedload(QueueTicket.service),
            joinedload(QueueTicket.provider).joinedload(Provider.user),
        )
        .where(
            (QueueTicket.provider_id == provider.id)
            | (
                (QueueTicket.provider_id.is_(None))
                & (QueueTicket.department_id == provider.department_id)
            )
        )
        .order_by(QueueTicket.checked_in_at.asc(), QueueTicket.queue_number.asc())
    )
    if queue_date is not None:
        stmt = stmt.where(QueueTicket.queue_date == queue_date)
    if status_filter is not None:
        stmt = stmt.where(QueueTicket.status == status_filter)

    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [_to_staff_ticket_response(db, row) for row in rows], total


def get_staff_ticket_by_id(
    db: Session, ticket_id: uuid.UUID, actor: User
) -> StaffQueueTicketResponse:
    """Fetch operational ticket details enforcing facility/provider scope."""
    ticket = _load_ticket(db, ticket_id)
    _ensure_staff_or_admin_ticket_scope(db, ticket, actor)
    return _to_staff_ticket_response(db, ticket)


def get_ticket_history(
    db: Session, ticket_id: uuid.UUID, actor: User
) -> list[QueueEventResponse]:
    """Return chronological queue events for an authorized staff or admin user."""
    ticket = _load_ticket(db, ticket_id)
    _ensure_staff_or_admin_ticket_scope(db, ticket, actor)
    events = list(
        db.scalars(
            select(QueueEvent)
            .where(QueueEvent.ticket_id == ticket.id)
            .order_by(QueueEvent.created_at.asc())
        ).all()
    )
    return [QueueEventResponse.model_validate(ev) for ev in events]


def _enqueue_approaching_notifications_for_queue(
    db: Session,
    *,
    facility_id: uuid.UUID,
    service_id: uuid.UUID,
    queue_date: date,
    near_turn_threshold: int,
) -> None:
    """Enqueue once-per-ticket near-turn SMS alerts for WAITING patients within threshold."""
    if near_turn_threshold < 0:
        return
    waiting_candidates = list(
        db.scalars(
            select(QueueTicket)
            .options(joinedload(QueueTicket.patient), joinedload(QueueTicket.service))
            .where(
                QueueTicket.facility_id == facility_id,
                QueueTicket.service_id == service_id,
                QueueTicket.queue_date == queue_date,
                QueueTicket.status == QueueStatus.WAITING,
            )
        ).all()
    )
    for candidate in waiting_candidates:
        _, ahead = compute_queue_position(db, candidate)
        if 0 <= ahead <= near_turn_threshold:
            enqueue_queue_notification(
                db,
                ticket=candidate,
                patient=candidate.patient,
                notification_type=NotificationType.QUEUE_APPROACHING,
                idempotency_key=f"ticket:{candidate.id}:approaching",
            )


def transition_queue_ticket(
    db: Session,
    ticket_id: uuid.UUID,
    target_status: QueueStatus,
    actor: User,
    *,
    event_type: str,
    reason: str | None = None,
    near_turn_threshold: int = 2,
) -> StaffQueueTicketResponse:
    """Enforce centralized queue status transitions, timestamps, and audit logging."""
    ticket = _load_ticket(db, ticket_id)
    _ensure_staff_or_admin_ticket_scope(db, ticket, actor)

    if actor.role == UserRole.PROVIDER and target_status not in {
        QueueStatus.CALLED,
        QueueStatus.IN_SERVICE,
        QueueStatus.COMPLETED,
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Providers can only call, start, or complete tickets in their queue.",
        )

    allowed_targets = ALLOWED_QUEUE_TRANSITIONS.get(ticket.status, set())
    if target_status not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid queue status transition from {ticket.status.value} to {target_status.value}.",
        )

    now = utc_now()
    previous_status = ticket.status
    ticket.status = target_status

    if target_status == QueueStatus.CALLED:
        ticket.called_at = now
        if actor.role == UserRole.PROVIDER and ticket.provider_id is None:
            provider = get_active_provider_for_user(db, actor.id)
            if provider is not None:
                ticket.provider_id = provider.id
    elif target_status == QueueStatus.IN_SERVICE:
        ticket.service_started_at = now
    elif target_status == QueueStatus.COMPLETED:
        ticket.completed_at = now
        if ticket.appointment_id is not None:
            appt = db.get(Appointment, ticket.appointment_id)
            if appt is not None and appt.status == AppointmentStatus.CHECKED_IN:
                appt.status = AppointmentStatus.COMPLETED
                appt.completed_at = now
    elif target_status == QueueStatus.CANCELLED:
        ticket.cancelled_at = now

    db.add(
        QueueEvent(
            ticket_id=ticket.id,
            actor_user_id=actor.id,
            event_type=event_type,
            from_status=previous_status.value,
            to_status=target_status.value,
            reason=reason,
        )
    )
    db.flush()
    if target_status == QueueStatus.CALLED:
        enqueue_queue_notification(
            db,
            ticket=ticket,
            patient=ticket.patient,
            notification_type=NotificationType.QUEUE_CALLED,
            idempotency_key=f"ticket:{ticket.id}:called",
        )
    if target_status in {QueueStatus.CALLED, QueueStatus.CANCELLED, QueueStatus.COMPLETED}:
        _enqueue_approaching_notifications_for_queue(
            db,
            facility_id=ticket.facility_id,
            service_id=ticket.service_id,
            queue_date=ticket.queue_date,
            near_turn_threshold=near_turn_threshold,
        )
    db.commit()
    db.expire_all()
    return _to_staff_ticket_response(db, _load_ticket(db, ticket.id))


def call_next_ticket(
    db: Session,
    actor: User,
    *,
    facility_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    near_turn_threshold: int = 2,
) -> StaffQueueTicketResponse:
    """Call the highest-priority earliest-checked-in WAITING patient in scope."""
    today_clinic = clinic_now().date()
    stmt = select(QueueTicket).where(
        QueueTicket.queue_date == today_clinic,
        QueueTicket.status == QueueStatus.WAITING,
    )

    if actor.role == UserRole.STAFF:
        assigned = get_authorized_staff_facility_ids(db, actor.id)
        if facility_id is not None and facility_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to assigned facilities.",
            )
        if not assigned:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No waiting patients in assigned facilities.",
            )
        stmt = stmt.where(QueueTicket.facility_id.in_(assigned))
    elif actor.role == UserRole.PROVIDER:
        provider = get_active_provider_for_user(db, actor.id)
        if provider is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Active provider assignment required.",
            )
        stmt = stmt.where(
            (QueueTicket.provider_id == provider.id)
            | (
                (QueueTicket.provider_id.is_(None))
                & (QueueTicket.department_id == provider.department_id)
            )
        )
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions.",
        )

    if facility_id is not None:
        stmt = stmt.where(QueueTicket.facility_id == facility_id)
    if department_id is not None:
        stmt = stmt.where(QueueTicket.department_id == department_id)
    if service_id is not None:
        stmt = stmt.where(QueueTicket.service_id == service_id)
    if provider_id is not None:
        stmt = stmt.where(QueueTicket.provider_id == provider_id)

    candidates = list(db.scalars(stmt).all())
    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No waiting queue tickets match the criteria.",
        )

    candidates.sort(
        key=lambda t: (
            _PRIORITY_RANK[t.priority],
            as_utc(t.checked_in_at),
            t.queue_number,
        )
    )
    return transition_queue_ticket(
        db,
        candidates[0].id,
        QueueStatus.CALLED,
        actor,
        event_type="CALLED_NEXT",
        reason="Called next eligible patient in queue order.",
        near_turn_threshold=near_turn_threshold,
    )


def _build_ai_payload_from_db(
    db: Session,
    ticket: QueueTicket,
    queue_ahead: int,
) -> AIPredictPayload:
    """Compute all 7 AI model features strictly from authoritative DB state and Gondar time."""
    active_providers_count = int(
        db.scalar(
            select(func.count())
            .select_from(Provider)
            .join(User, Provider.user_id == User.id)
            .where(
                Provider.department_id == ticket.department_id,
                Provider.is_active.is_(True),
                User.is_active.is_(True),
            )
        )
        or 0
    )
    active_providers = max(1, min(active_providers_count, 100))

    now_utc = utc_now()
    cutoff_30m = now_utc - timedelta(minutes=30)
    arrivals_30m = int(
        db.scalar(
            select(func.count())
            .select_from(QueueTicket)
            .where(
                QueueTicket.facility_id == ticket.facility_id,
                QueueTicket.service_id == ticket.service_id,
                QueueTicket.checked_in_at >= cutoff_30m,
                QueueTicket.status != QueueStatus.CANCELLED,
            )
        )
        or 0
    )

    now_clinic = to_clinic_local(now_utc)
    return AIPredictPayload(
        queue_ahead=min(max(0, queue_ahead), 500),
        active_providers=active_providers,
        average_consultation_minutes=min(
            max(1.0, float(ticket.service.average_consultation_minutes)), 240.0
        ),
        service_type=ticket.service.service_type.value,  # type: ignore[arg-type]
        hour_of_day=now_clinic.hour,
        day_of_week=now_clinic.weekday(),
        new_arrivals_last_30min=min(max(0, arrivals_30m), 500),
    )


async def estimate_wait_time_for_ticket(
    db: Session,
    ticket: QueueTicket,
    ai_config: AIServiceConfig,
    *,
    ai_transport: httpx.AsyncBaseTransport | None = None,
) -> WaitingTimeEstimateResponse:
    """Compute queue position and request an experimental AI estimate (never for EMERGENCY)."""
    now = utc_now()
    position, queue_ahead = compute_queue_position(db, ticket)

    if (
        ticket.emergency_escalated
        or ticket.priority == QueuePriority.EMERGENCY
        or ticket.service.service_type == ServiceType.EMERGENCY
    ):
        return WaitingTimeEstimateResponse(
            ticket_id=ticket.id,
            ticket_number=ticket.ticket_number,
            queue_status=ticket.status,
            queue_position=position,
            queue_ahead=queue_ahead,
            estimated_wait_minutes=None,
            prediction_status="excluded_emergency",
            is_ai_prediction=False,
            model_version=None,
            data_source=None,
            generated_at=now,
            disclaimer="Emergency tickets are excluded from ordinary waiting-time prediction.",
            emergency_guidance=EMERGENCY_QUEUE_GUIDANCE,
        )

    if ticket.status != QueueStatus.WAITING:
        return WaitingTimeEstimateResponse(
            ticket_id=ticket.id,
            ticket_number=ticket.ticket_number,
            queue_status=ticket.status,
            queue_position=position,
            queue_ahead=queue_ahead,
            estimated_wait_minutes=None,
            prediction_status="not_applicable",
            is_ai_prediction=False,
            model_version=None,
            data_source=None,
            generated_at=now,
            disclaimer=f"Waiting-time estimate is not applicable for ticket status {ticket.status.value}.",
        )

    payload = _build_ai_payload_from_db(db, ticket, queue_ahead)
    ai_result = await request_wait_time_prediction(
        payload, ai_config, transport=ai_transport
    )
    return WaitingTimeEstimateResponse(
        ticket_id=ticket.id,
        ticket_number=ticket.ticket_number,
        queue_status=ticket.status,
        queue_position=position,
        queue_ahead=queue_ahead,
        estimated_wait_minutes=ai_result.estimated_wait_minutes,
        prediction_status=ai_result.prediction_status,
        is_ai_prediction=ai_result.is_ai_prediction,
        model_version=ai_result.model_version,
        data_source=ai_result.data_source,
        generated_at=ai_result.generated_at,
        disclaimer=ai_result.disclaimer,
        emergency_guidance=ai_result.emergency_guidance,
    )
