"""Tests for SQLAlchemy ORM model definitions, constraints, and relationships."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from app.core.database import Base, create_db_engine, create_session_factory
from app.models import Department, Facility, Provider, Service, ServiceType, User, UserRole


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "models_test.db"
    engine = create_db_engine(f"sqlite+pysqlite:///{db_file}")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_model_tables_and_relationships(db_session) -> None:
    facility = Facility(
        facility_name="Gondar Demo Health Center",
        address="Kebele 01, Gondar",
        contact_phone="+251580000001",
    )
    db_session.add(facility)
    db_session.flush()

    department = Department(
        facility_id=facility.id,
        department_name="Outpatient Unit",
        description="Synthetic test department",
    )
    db_session.add(department)
    db_session.flush()

    service = Service(
        department_id=department.id,
        service_name="General Triage",
        service_type=ServiceType.GENERAL,
        average_consultation_minutes=15.0,
    )
    user = User(
        full_name="Test Clinician Account",
        phone_number="+251900000001",
        email="clinician.test@example.org",
        hashed_password="pbkdf2_sha256$not_a_real_password_hash",
        role=UserRole.PROVIDER,
    )
    db_session.add_all([service, user])
    db_session.flush()

    provider = Provider(user_id=user.id, department_id=department.id)
    db_session.add(provider)
    db_session.commit()

    db_session.refresh(facility)
    assert isinstance(facility.id, uuid.UUID)
    assert facility.created_at is not None
    assert len(facility.departments) == 1
    assert facility.departments[0].services[0].service_type == ServiceType.GENERAL
    assert facility.departments[0].providers[0].user.role == UserRole.PROVIDER


def test_unique_and_positive_consultation_constraints(db_session) -> None:
    facility = Facility(
        facility_name="Constraint Test Facility",
        address="Gondar",
        contact_phone="+251580000002",
    )
    db_session.add(facility)
    db_session.flush()

    department = Department(facility_id=facility.id, department_name="Pediatrics")
    db_session.add(department)
    db_session.flush()

    bad_service = Service(
        department_id=department.id,
        service_name="Invalid Duration Service",
        service_type=ServiceType.PEDIATRIC,
        average_consultation_minutes=0.0,
    )
    db_session.add(bad_service)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
