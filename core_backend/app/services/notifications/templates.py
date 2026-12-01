"""Centralized, privacy-conscious SMS message templates (extensible for Amharic)."""

from __future__ import annotations

from app.models.notification import NotificationType

DEFAULT_LANGUAGE = "en"

# Keep templates concise, non-clinical, and free of secrets or guaranteed-time claims.
_TEMPLATES: dict[str, dict[NotificationType, tuple[str, str]]] = {
    "en": {
        NotificationType.APPOINTMENT_BOOKED: (
            "appt_booked_en_v1",
            "Your GondarSmartQ appointment is booked for {date} at {time}. Ref: {reference}.",
        ),
        NotificationType.APPOINTMENT_CONFIRMED: (
            "appt_confirmed_en_v1",
            "Your GondarSmartQ appointment {reference} for {date} at {time} is confirmed.",
        ),
        NotificationType.APPOINTMENT_CANCELLED: (
            "appt_cancelled_en_v1",
            "Your GondarSmartQ appointment {reference} has been cancelled.",
        ),
        NotificationType.APPOINTMENT_RESCHEDULED: (
            "appt_rescheduled_en_v1",
            "Your GondarSmartQ appointment {reference} has been rescheduled to {date} at {time}.",
        ),
        NotificationType.QUEUE_CHECKED_IN: (
            "queue_checked_in_en_v1",
            "{message_text}",
        ),
        NotificationType.QUEUE_APPROACHING: (
            "queue_approaching_en_v1",
            "Your turn is approaching for ticket {ticket_number}. Please remain near the service area.",
        ),
        NotificationType.QUEUE_CALLED: (
            "queue_called_en_v1",
            "Ticket {ticket_number} is now called. Please proceed to the designated service area.",
        ),
    }
}


def render_sms_template(
    notification_type: NotificationType,
    *,
    language: str = DEFAULT_LANGUAGE,
    **params: object,
) -> tuple[str, str]:
    """Render `(template_id, rendered_message)` safely within SMS length limits."""
    lang_map = _TEMPLATES.get(language) or _TEMPLATES[DEFAULT_LANGUAGE]
    template_id, template_str = lang_map[notification_type]
    rendered = template_str.format(**params).strip()
    if len(rendered) > 480:
        rendered = rendered[:477] + "..."
    return template_id, rendered


def format_queue_checkin_text(
    *,
    ticket_number: str,
    estimated_minutes: float | None = None,
    is_emergency: bool = False,
) -> str:
    """Build privacy-safe check-in SMS text without guaranteeing wait times."""
    if is_emergency:
        return (
            f"Your queue ticket is {ticket_number}. "
            "Please proceed immediately for emergency clinical attention."
        )
    if estimated_minutes is not None:
        rounded = max(1, int(round(estimated_minutes)))
        return (
            f"Your queue ticket is {ticket_number}. "
            f"Your estimated waiting time is {rounded} minutes. This estimate may change."
        )
    return (
        f"Your queue ticket is {ticket_number}. "
        "You are checked in at GondarSmartQ. Please monitor queue announcements."
    )
