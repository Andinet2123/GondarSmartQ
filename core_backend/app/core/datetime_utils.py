"""Timezone and date/time conversion helpers for GondarSmartQ (Africa/Addis_Ababa)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

CLINIC_TIMEZONE_NAME = "Africa/Addis_Ababa"
CLINIC_TIMEZONE = ZoneInfo(CLINIC_TIMEZONE_NAME)


def utc_now() -> datetime:
    """Return current UTC-aware datetime."""
    return datetime.now(timezone.utc)


def clinic_now() -> datetime:
    """Return current datetime in the clinic business timezone (Africa/Addis_Ababa)."""
    return datetime.now(CLINIC_TIMEZONE)


def as_utc(dt: datetime) -> datetime:
    """Normalize a datetime from PostgreSQL or SQLite into UTC-aware form."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ensure_aware_datetime(dt: datetime) -> datetime:
    """Reject naive/ambiguous datetimes that omit timezone offsets."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(
            "Datetime must include an explicit timezone offset (e.g. +03:00 for Africa/Addis_Ababa or Z for UTC)."
        )
    return dt


def to_clinic_local(dt: datetime) -> datetime:
    """Convert an aware datetime to Africa/Addis_Ababa local clinic time."""
    aware = ensure_aware_datetime(dt)
    return aware.astimezone(CLINIC_TIMEZONE)


def to_utc(dt: datetime) -> datetime:
    """Convert an aware datetime to UTC for persistent storage."""
    aware = ensure_aware_datetime(dt)
    return aware.astimezone(timezone.utc)


def local_date_bounds_to_utc(target_date: date) -> tuple[datetime, datetime]:
    """Return [start_utc, end_utc) bounds corresponding to a clinic local calendar day."""
    local_start = datetime.combine(target_date, time.min, tzinfo=CLINIC_TIMEZONE)
    local_end = local_start + timedelta(days=1)
    return local_start.astimezone(timezone.utc), local_end.astimezone(timezone.utc)
