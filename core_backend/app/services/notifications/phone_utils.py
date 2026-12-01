"""Ethiopian mobile phone validation and privacy-safe masking utilities."""

from __future__ import annotations

import re

from app.core.security import normalize_phone_number

_ETH_MOBILE_E164_RE = re.compile(r"^\+251(9|7)\d{8}$")


class InvalidSmsRecipientError(ValueError):
    """Raised when a phone number is not a valid SMS-capable Ethiopian mobile number."""


def validate_ethiopian_mobile_e164(phone: str) -> str:
    """Validate and normalize an Ethiopian mobile number to E.164 (+2519... or +2517...).

    Rejects landlines (such as +25158... or +25111...) and malformed numbers so
    SMS dispatch never targets non-mobile or invalid recipients.
    """
    try:
        normalized = normalize_phone_number(phone)
    except ValueError as exc:
        raise InvalidSmsRecipientError(
            "Recipient phone number is not a valid Ethiopian mobile number."
        ) from exc

    if not _ETH_MOBILE_E164_RE.match(normalized):
        raise InvalidSmsRecipientError(
            "SMS notifications require an Ethiopian mobile number (+2519... or +2517...); landlines are not SMS-capable."
        )
    return normalized


def mask_phone_number(phone: str) -> str:
    """Mask middle digits of a phone number for safe application logging."""
    cleaned = phone.strip()
    if len(cleaned) <= 6:
        return "***"
    return f"{cleaned[:5]}****{cleaned[-3:]}"
