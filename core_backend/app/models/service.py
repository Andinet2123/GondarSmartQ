"""Service ORM model representing queueable clinic services."""

from __future__ import annotations

import enum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.department import Department


class ServiceType(str, enum.Enum):
    """Queue service categories aligned with the Phase 1 AI prediction service."""

    GENERAL = "GENERAL"
    PEDIATRIC = "PEDIATRIC"
    MATERNITY = "MATERNITY"
    EMERGENCY = "EMERGENCY"


class Service(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Specific outpatient service offered by a department."""

    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "service_name",
            name="uq_services_department_name",
        ),
        CheckConstraint(
            "average_consultation_minutes > 0",
            name="ck_services_positive_consult_minutes",
        ),
    )

    department_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_name: Mapped[str] = mapped_column(String(150), nullable=False)
    service_type: Mapped[ServiceType] = mapped_column(
        Enum(ServiceType, name="service_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    average_consultation_minutes: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=15.0,
        server_default=text("15.0"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    department: Mapped[Department] = relationship(
        "Department",
        back_populates="services",
    )
