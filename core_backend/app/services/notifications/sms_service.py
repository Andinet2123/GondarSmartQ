"""Durable database-backed SMS outbox, preferences, retry worker logic, and queries."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.datetime_utils import (
    CLINIC_TIMEZONE,
    as_utc,
    to_clinic_local,
    utc_now,
)
from app.models.appointment import Appointment
from app.models.notification import (
    Notification,
    NotificationChannel,
    NotificationPreference,
    NotificationStatus,
    NotificationType,
)
from app.models.queue_ticket import QueueTicket
from app.models.service import ServiceType
from app.models.user import User, UserRole
from app.schemas.notification import (
    NotificationPreferenceResponse,
    NotificationPreferenceUpdate,
    NotificationResponse,
)
from app.services.authorization import (
    get_authorized_staff_facility_ids,
    paginate_scalars,
)
from app.services.notifications.base import SmsProvider
from app.services.notifications.phone_utils import (
    InvalidSmsRecipientError,
    mask_phone_number,
    validate_ethiopian_mobile_e164,
)
from app.services.notifications.provider_factory import SMSConfig
from app.services.notifications.templates import (
    format_queue_checkin_text,
    render_sms_template,
)

logger = logging.getLogger("gondarsmartq.core_backend.sms")

INFORMATIONAL_TYPES = {NotificationType.QUEUE_APPROACHING}
URGENT_BYPASS_QUIET_HOURS_TYPES = {NotificationType.QUEUE_CALLED}


def _compute_backoff_seconds(attempt_count: int, base_seconds: int = 30) -> int:
    return int(base_seconds * (2 ** max(0, attempt_count - 1)))


def _is_within_quiet_hours(local_dt: datetime, start_hour: int, end_hour: int) -> bool:
    hour = local_dt.hour
    if start_hour == end_hour:
        return False
    if start_hour < end_hour:
        return start_hour <= hour < end_hour
    return hour >= start_hour or hour < end_hour


def _next_quiet_hours_end_utc(now_utc: datetime, start_hour: int, end_hour: int) -> datetime:
    local_now = to_clinic_local(now_utc)
    target_date = local_now.date()
    if start_hour > end_hour and local_now.hour >= start_hour:
        target_date = target_date + timedelta(days=1)
    end_local = datetime.combine(target_date, time(end_hour, 0), tzinfo=CLINIC_TIMEZONE)
    if end_local <= local_now:
        end_local = end_local + timedelta(days=1)
    return end_local.astimezone(as_utc(now_utc).tzinfo)


def enqueue_notification(
    db: Session,
    *,
    notification_type: NotificationType,
    patient: User,
    facility_id: uuid.UUID | None,
    appointment_id: uuid.UUID | None = None,
    queue_ticket_id: uuid.UUID | None = None,
    template_id: str,
    message_body: str,
    idempotency_key: str,
    max_attempts: int = 3,
) -> Notification | None:
    """Idempotently record a durable SMS notification in the current DB transaction.

    Never calls an external SMS provider inside the caller's transaction and
    never raises recipient phone errors so clinic workflows cannot be broken.
    """
    existing = db.scalar(
        select(Notification).where(Notification.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return existing

    try:
        validated_mobile = validate_ethiopian_mobile_e164(patient.phone_number)
    except InvalidSmsRecipientError as exc:
        notif = Notification(
            notification_type=notification_type,
            channel=NotificationChannel.SMS,
            recipient_phone=patient.phone_number[:20],
            patient_id=patient.id,
            facility_id=facility_id,
            appointment_id=appointment_id,
            queue_ticket_id=queue_ticket_id,
            template_id=template_id,
            message_body=message_body,
            status=NotificationStatus.FAILED,
            attempt_count=0,
            max_attempts=max_attempts,
            failure_code="INVALID_MOBILE_NUMBER",
            failure_reason=str(exc),
            idempotency_key=idempotency_key,
        )
        db.add(notif)
        db.flush()
        return notif

    notif = Notification(
        notification_type=notification_type,
        channel=NotificationChannel.SMS,
        recipient_phone=validated_mobile,
        patient_id=patient.id,
        facility_id=facility_id,
        appointment_id=appointment_id,
        queue_ticket_id=queue_ticket_id,
        template_id=template_id,
        message_body=message_body,
        status=NotificationStatus.PENDING,
        attempt_count=0,
        max_attempts=max_attempts,
        next_retry_at=None,
        idempotency_key=idempotency_key,
    )
    db.add(notif)
    db.flush()
    return notif


def enqueue_appointment_notification(
    db: Session,
    *,
    appointment: Appointment,
    patient: User,
    notification_type: NotificationType,
    idempotency_key: str,
    max_attempts: int = 3,
) -> Notification | None:
    """Render appointment SMS template and enqueue durable outbox record."""
    clinic_dt = to_clinic_local(as_utc(appointment.scheduled_at))
    template_id, body = render_sms_template(
        notification_type,
        date=clinic_dt.strftime("%Y-%m-%d"),
        time=clinic_dt.strftime("%H:%M"),
        reference=appointment.reference_number,
    )
    return enqueue_notification(
        db,
        notification_type=notification_type,
        patient=patient,
        facility_id=appointment.facility_id,
        appointment_id=appointment.id,
        template_id=template_id,
        message_body=body,
        idempotency_key=idempotency_key,
        max_attempts=max_attempts,
    )


def enqueue_queue_notification(
    db: Session,
    *,
    ticket: QueueTicket,
    patient: User,
    notification_type: NotificationType,
    idempotency_key: str,
    estimated_minutes: float | None = None,
    max_attempts: int = 3,
) -> Notification | None:
    """Render queue SMS template and enqueue durable outbox record."""
    if notification_type == NotificationType.QUEUE_CHECKED_IN:
        is_emergency = (
            ticket.emergency_escalated
            or ticket.service.service_type == ServiceType.EMERGENCY
        )
        text_body = format_queue_checkin_text(
            ticket_number=ticket.ticket_number,
            estimated_minutes=estimated_minutes,
            is_emergency=is_emergency,
        )
        template_id, body = render_sms_template(
            notification_type,
            message_text=text_body,
        )
    else:
        template_id, body = render_sms_template(
            notification_type,
            ticket_number=ticket.ticket_number,
        )

    return enqueue_notification(
        db,
        notification_type=notification_type,
        patient=patient,
        facility_id=ticket.facility_id,
        appointment_id=ticket.appointment_id,
        queue_ticket_id=ticket.id,
        template_id=template_id,
        message_body=body,
        idempotency_key=idempotency_key,
        max_attempts=max_attempts,
    )


def recover_stale_processing_notifications(
    db: Session,
    *,
    stale_seconds: int = 120,
    now_override: datetime | None = None,
) -> int:
    """Recover notifications stuck in PROCESSING after a worker crash."""
    now = now_override or utc_now()
    cutoff = now - timedelta(seconds=stale_seconds)
    stale_rows = list(
        db.scalars(
            select(Notification).where(
                Notification.status == NotificationStatus.PROCESSING,
                Notification.processing_started_at.is_not(None),
                Notification.processing_started_at <= cutoff,
            )
        ).all()
    )
    recovered = 0
    for row in stale_rows:
        if row.attempt_count >= row.max_attempts:
            row.status = NotificationStatus.FAILED
            row.failure_code = "STALE_PROCESSING_MAX_RETRIES"
            row.failure_reason = "Worker timed out while processing after reaching max attempts."
        else:
            row.status = NotificationStatus.PENDING
            row.next_retry_at = now
        row.processing_started_at = None
        recovered += 1

    if recovered > 0:
        db.commit()
    return recovered


def _claim_due_notification_ids(
    db: Session,
    *,
    batch_size: int,
    now_override: datetime | None = None,
) -> list[uuid.UUID]:
    """Claim due PENDING notifications atomically so concurrent workers cannot collide."""
    now = now_override or utc_now()
    dialect = db.bind.dialect.name if db.bind is not None else ""

    if dialect == "postgresql":
        stmt = (
            select(Notification)
            .where(
                Notification.status == NotificationStatus.PENDING,
                (Notification.next_retry_at.is_(None))
                | (Notification.next_retry_at <= now),
            )
            .order_by(Notification.created_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        rows = list(db.scalars(stmt).all())
        claimed_ids: list[uuid.UUID] = []
        for row in rows:
            row.status = NotificationStatus.PROCESSING
            row.processing_started_at = now
            row.last_attempt_at = now
            row.attempt_count += 1
            claimed_ids.append(row.id)
        if claimed_ids:
            db.commit()
        return claimed_ids

    # SQLite atomic claim via conditional UPDATE
    candidate_ids = list(
        db.scalars(
            select(Notification.id)
            .where(
                Notification.status == NotificationStatus.PENDING,
                (Notification.next_retry_at.is_(None))
                | (Notification.next_retry_at <= now),
            )
            .order_by(Notification.created_at.asc())
            .limit(batch_size)
        ).all()
    )
    claimed: list[uuid.UUID] = []
    for nid in candidate_ids:
        res = db.execute(
            update(Notification)
            .where(
                Notification.id == nid,
                Notification.status == NotificationStatus.PENDING,
            )
            .values(
                status=NotificationStatus.PROCESSING,
                processing_started_at=now,
                last_attempt_at=now,
                attempt_count=Notification.attempt_count + 1,
            )
        )
        if res.rowcount == 1:
            claimed.append(nid)
    if claimed:
        db.commit()
    return claimed


def _should_block_by_preference(
    pref: NotificationPreference | None,
    notification_type: NotificationType,
) -> tuple[bool, str | None]:
    sms_opted_in = pref.sms_opted_in if pref is not None else False
    sms_opted_out = pref.sms_opted_out if pref is not None else False
    allow_essential = (
        pref.allow_essential_operational_sms if pref is not None else True
    )
    allow_informational = pref.allow_informational_sms if pref is not None else False

    if sms_opted_out:
        return True, "Recipient opted out of SMS notifications."
    if notification_type in INFORMATIONAL_TYPES:
        if not sms_opted_in and not allow_informational:
            return True, "Informational SMS requires patient opt-in consent."
    else:
        if not allow_essential:
            return True, "Essential operational SMS disabled by patient preference."
    return False, None


def process_pending_notifications(
    db: Session,
    provider: SmsProvider,
    sms_config: SMSConfig,
    *,
    batch_size: int = 25,
    base_backoff_seconds: int = 30,
    now_override: datetime | None = None,
) -> dict[str, int]:
    """Recover stale locks, claim due notifications, and dispatch via provider interface."""
    stats = {
        "recovered": 0,
        "claimed": 0,
        "submitted": 0,
        "delivered": 0,
        "retried": 0,
        "failed": 0,
        "cancelled": 0,
        "deferred_quiet_hours": 0,
    }
    stats["recovered"] = recover_stale_processing_notifications(
        db, stale_seconds=sms_config.worker_stale_seconds, now_override=now_override
    )

    if not sms_config.enabled:
        return stats

    claimed_ids = _claim_due_notification_ids(
        db, batch_size=batch_size, now_override=now_override
    )
    stats["claimed"] = len(claimed_ids)
    now = now_override or utc_now()

    for nid in claimed_ids:
        notif = db.get(Notification, nid)
        if notif is None:
            continue

        pref = db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == notif.patient_id
            )
        )

        # 1. Enforce patient consent / opt-out before dispatch
        blocked, block_reason = _should_block_by_preference(pref, notif.notification_type)
        if blocked:
            notif.status = NotificationStatus.CANCELLED
            notif.processing_started_at = None
            notif.failure_code = "OPTED_OUT_OR_CONSENT_DENIED"
            notif.failure_reason = block_reason
            db.commit()
            stats["cancelled"] += 1
            continue

        # 2. Enforce quiet hours for non-urgent notifications when enabled
        quiet_enabled = sms_config.quiet_hours_enabled or (
            pref.quiet_hours_enabled if pref is not None else False
        )
        if (
            quiet_enabled
            and notif.notification_type not in URGENT_BYPASS_QUIET_HOURS_TYPES
            and _is_within_quiet_hours(
                to_clinic_local(now),
                sms_config.quiet_hours_start,
                sms_config.quiet_hours_end,
            )
        ):
            # Restore attempt_count since quiet-hours deferral is not a delivery failure
            notif.attempt_count = max(0, notif.attempt_count - 1)
            notif.status = NotificationStatus.PENDING
            notif.processing_started_at = None
            notif.next_retry_at = _next_quiet_hours_end_utc(
                now, sms_config.quiet_hours_start, sms_config.quiet_hours_end
            )
            db.commit()
            stats["deferred_quiet_hours"] += 1
            continue

        # 3. Validate mobile recipient prior to provider dispatch
        try:
            mobile_e164 = validate_ethiopian_mobile_e164(notif.recipient_phone)
        except InvalidSmsRecipientError as exc:
            notif.status = NotificationStatus.FAILED
            notif.processing_started_at = None
            notif.failure_code = "INVALID_MOBILE_NUMBER"
            notif.failure_reason = str(exc)
            db.commit()
            stats["failed"] += 1
            continue

        # 4. Dispatch via abstract SmsProvider
        try:
            result = provider.send_sms(
                mobile_e164,
                notif.message_body,
                idempotency_key=notif.idempotency_key,
            )
        except Exception as exc:
            logger.warning(
                "SMS provider %s raised %s for %s.",
                provider.provider_name,
                exc.__class__.__name__,
                mask_phone_number(mobile_e164),
            )
            _handle_failure(
                notif,
                now=now,
                temporary=True,
                error_code="PROVIDER_EXCEPTION",
                error_message="SMS provider raised an unexpected exception.",
                base_backoff_seconds=base_backoff_seconds,
                stats=stats,
            )
            db.commit()
            continue

        notif.provider_name = result.provider_name
        notif.processing_started_at = None

        if result.accepted:
            notif.provider_message_ref = result.provider_message_ref
            notif.submitted_at = now
            notif.failure_code = None
            notif.failure_reason = None
            if result.confirmed_delivered:
                notif.status = NotificationStatus.DELIVERED
                notif.delivered_at = now
                stats["delivered"] += 1
            else:
                notif.status = NotificationStatus.SUBMITTED
                stats["submitted"] += 1
            db.commit()
            continue

        _handle_failure(
            notif,
            now=now,
            temporary=result.temporary_failure,
            error_code=result.error_code or "SMS_DELIVERY_FAILED",
            error_message=result.error_message or "SMS provider rejected the message.",
            base_backoff_seconds=base_backoff_seconds,
            stats=stats,
        )
        db.commit()

    return stats


def _handle_failure(
    notif: Notification,
    *,
    now: datetime,
    temporary: bool,
    error_code: str,
    error_message: str,
    base_backoff_seconds: int,
    stats: dict[str, int],
) -> None:
    notif.processing_started_at = None
    notif.failure_code = error_code[:64]
    notif.failure_reason = error_message[:500]

    if temporary and notif.attempt_count < notif.max_attempts:
        backoff = _compute_backoff_seconds(notif.attempt_count, base_backoff_seconds)
        notif.status = NotificationStatus.PENDING
        notif.next_retry_at = now + timedelta(seconds=backoff)
        stats["retried"] += 1
    else:
        notif.status = NotificationStatus.FAILED
        notif.next_retry_at = None
        stats["failed"] += 1


def get_patient_preferences(
    db: Session, patient_user: User
) -> NotificationPreferenceResponse:
    """Return existing patient SMS preferences or safe defaults."""
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == patient_user.id
        )
    )
    if pref is None:
        return NotificationPreferenceResponse(
            user_id=patient_user.id,
            sms_opted_in=False,
            sms_opted_out=False,
            allow_essential_operational_sms=True,
            allow_informational_sms=False,
            quiet_hours_enabled=False,
            consent_updated_at=None,
        )
    return NotificationPreferenceResponse.model_validate(pref)


def update_patient_preferences(
    db: Session,
    patient_user: User,
    payload: NotificationPreferenceUpdate,
) -> NotificationPreferenceResponse:
    """Create or update the authenticated patient's SMS consent and preferences."""
    now = utc_now()
    pref = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == patient_user.id
        )
    )
    if pref is None:
        pref = NotificationPreference(user_id=patient_user.id)
        db.add(pref)

    pref.sms_opted_in = payload.sms_opted_in
    pref.sms_opted_out = payload.sms_opted_out
    pref.allow_essential_operational_sms = (
        False if payload.sms_opted_out else payload.allow_essential_operational_sms
    )
    pref.allow_informational_sms = (
        False if payload.sms_opted_out else payload.allow_informational_sms
    )
    pref.quiet_hours_enabled = payload.quiet_hours_enabled
    pref.consent_updated_at = now

    db.commit()
    db.refresh(pref)
    return NotificationPreferenceResponse.model_validate(pref)


def list_patient_notifications(
    db: Session,
    patient_user: User,
    *,
    skip: int = 0,
    limit: int = 20,
    status_filter: NotificationStatus | None = None,
) -> tuple[list[NotificationResponse], int]:
    """List SMS notifications belonging solely to the authenticated patient."""
    stmt = (
        select(Notification)
        .where(Notification.patient_id == patient_user.id)
        .order_by(Notification.created_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(Notification.status == status_filter)
    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [NotificationResponse.model_validate(r) for r in rows], total


def list_notifications_for_admin_or_staff(
    db: Session,
    actor: User,
    *,
    skip: int = 0,
    limit: int = 20,
    facility_id: uuid.UUID | None = None,
    status_filter: NotificationStatus | None = None,
    notification_type: NotificationType | None = None,
) -> tuple[list[NotificationResponse], int]:
    """List notifications scoped by ADMIN (all) or STAFF (assigned facilities only)."""
    stmt = select(Notification).order_by(Notification.created_at.desc())

    if actor.role == UserRole.STAFF:
        assigned = get_authorized_staff_facility_ids(db, actor.id)
        if facility_id is not None and facility_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to notifications in assigned facilities.",
            )
        if not assigned:
            return [], 0
        stmt = stmt.where(Notification.facility_id.in_(assigned))
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions.",
        )

    if facility_id is not None:
        stmt = stmt.where(Notification.facility_id == facility_id)
    if status_filter is not None:
        stmt = stmt.where(Notification.status == status_filter)
    if notification_type is not None:
        stmt = stmt.where(Notification.notification_type == notification_type)

    rows, total = paginate_scalars(db, stmt, skip=skip, limit=limit)
    return [NotificationResponse.model_validate(r) for r in rows], total


def get_notification_for_admin_or_staff(
    db: Session, notification_id: uuid.UUID, actor: User
) -> NotificationResponse:
    """Fetch a single notification enforcing facility-level staff authorization."""
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    if actor.role == UserRole.STAFF:
        assigned = get_authorized_staff_facility_ids(db, actor.id)
        if notif.facility_id not in assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Staff access is restricted to notifications in assigned facilities.",
            )
    elif actor.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions.",
        )
    return NotificationResponse.model_validate(notif)
