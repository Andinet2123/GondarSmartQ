"""Export all ORM models so SQLAlchemy and Alembic discover metadata cleanly."""

from app.models.appointment import Appointment, AppointmentStatus
from app.models.appointment_audit import AppointmentAuditLog
from app.models.department import Department
from app.models.facility import Facility
from app.models.notification import (
    Notification,
    NotificationChannel,
    NotificationPreference,
    NotificationStatus,
    NotificationType,
)
from app.models.provider import Provider
from app.models.provider_schedule import ProviderSchedule
from app.models.queue_ticket import (
    QueueCounter,
    QueueEvent,
    QueuePriority,
    QueueStatus,
    QueueTicket,
)
from app.models.refresh_token import RefreshToken
from app.models.service import Service, ServiceType
from app.models.staff_assignment import StaffFacilityAssignment
from app.models.user import User, UserRole

__all__ = [
    "User",
    "UserRole",
    "RefreshToken",
    "Facility",
    "Department",
    "Service",
    "ServiceType",
    "Provider",
    "StaffFacilityAssignment",
    "ProviderSchedule",
    "Appointment",
    "AppointmentStatus",
    "AppointmentAuditLog",
    "QueueCounter",
    "QueueTicket",
    "QueueEvent",
    "QueuePriority",
    "QueueStatus",
    "Notification",
    "NotificationPreference",
    "NotificationType",
    "NotificationChannel",
    "NotificationStatus",
]
