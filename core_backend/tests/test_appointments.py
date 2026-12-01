"""Comprehensive tests for Phase 2.4 Appointment Management, Scheduling, Conflicts, and Lifecycle."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.core.database import Base
from app.core.datetime_utils import CLINIC_TIMEZONE, clinic_now
from app.core.security import hash_password
from app.main import create_app
from app.models.department import Department
from app.models.facility import Facility
from app.models.provider import Provider
from app.models.service import Service, ServiceType
from app.models.staff_assignment import StaffFacilityAssignment
from app.models.user import User, UserRole

TEST_JWT_SECRET = "test-only-super-long-jwt-secret-key-32plus-chars"


def _login(client: TestClient, identifier: str, password: str) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _next_target_date(days_ahead: int = 2) -> date:
    return (clinic_now() + timedelta(days=days_ahead)).date()


@pytest.fixture()
def appt_env(tmp_path):
    db_file = tmp_path / "appointments_test.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
    )

    with TestClient(app) as client:
        @event.listens_for(app.state.engine, "connect")
        def _sqlite_setup(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=5000")
            cur.close()

        Base.metadata.create_all(bind=app.state.engine)

        with app.state.session_factory() as db:
            admin = User(
                full_name="Test Admin",
                phone_number="+251911100001",
                hashed_password=hash_password("AdminPass123"),
                role=UserRole.ADMIN,
                is_active=True,
            )
            patient_a = User(
                full_name="Patient Alpha",
                phone_number="+251911100002",
                hashed_password=hash_password("PatientPass123"),
                role=UserRole.PATIENT,
                is_active=True,
            )
            patient_b = User(
                full_name="Patient Beta",
                phone_number="+251911100003",
                hashed_password=hash_password("PatientPass123"),
                role=UserRole.PATIENT,
                is_active=True,
            )
            staff_a = User(
                full_name="Staff Facility A",
                phone_number="+251911100004",
                hashed_password=hash_password("StaffPass123"),
                role=UserRole.STAFF,
                is_active=True,
            )
            staff_b = User(
                full_name="Staff Facility B",
                phone_number="+251911100005",
                hashed_password=hash_password("StaffPass123"),
                role=UserRole.STAFF,
                is_active=True,
            )
            prov_user_a = User(
                full_name="Dr. Provider A",
                phone_number="+251911100006",
                hashed_password=hash_password("ProviderPass123"),
                role=UserRole.PROVIDER,
                is_active=True,
            )
            prov_user_b = User(
                full_name="Dr. Provider B",
                phone_number="+251911100007",
                hashed_password=hash_password("ProviderPass123"),
                role=UserRole.PROVIDER,
                is_active=True,
            )
            db.add_all(
                [admin, patient_a, patient_b, staff_a, staff_b, prov_user_a, prov_user_b]
            )
            db.flush()

            fac_a = Facility(
                facility_name="Gondar Facility A",
                address="Kebele 01, Gondar",
                contact_phone="+251581110001",
                is_active=True,
            )
            fac_b = Facility(
                facility_name="Gondar Facility B",
                address="Kebele 02, Gondar",
                contact_phone="+251581110002",
                is_active=True,
            )
            db.add_all([fac_a, fac_b])
            db.flush()

            db.add_all(
                [
                    StaffFacilityAssignment(user_id=staff_a.id, facility_id=fac_a.id, is_active=True),
                    StaffFacilityAssignment(user_id=staff_b.id, facility_id=fac_b.id, is_active=True),
                ]
            )

            dept_a = Department(
                facility_id=fac_a.id,
                department_name="Outpatient A",
                is_active=True,
            )
            dept_b = Department(
                facility_id=fac_b.id,
                department_name="Outpatient B",
                is_active=True,
            )
            db.add_all([dept_a, dept_b])
            db.flush()

            svc_general = Service(
                department_id=dept_a.id,
                service_name="General Consultation",
                service_type=ServiceType.GENERAL,
                average_consultation_minutes=20.0,
                is_active=True,
            )
            svc_emergency = Service(
                department_id=dept_a.id,
                service_name="Emergency Triage",
                service_type=ServiceType.EMERGENCY,
                average_consultation_minutes=15.0,
                is_active=True,
            )
            svc_b = Service(
                department_id=dept_b.id,
                service_name="Facility B Pediatric",
                service_type=ServiceType.PEDIATRIC,
                average_consultation_minutes=20.0,
                is_active=True,
            )
            db.add_all([svc_general, svc_emergency, svc_b])
            db.flush()

            prov_a = Provider(user_id=prov_user_a.id, department_id=dept_a.id, is_active=True)
            prov_b = Provider(user_id=prov_user_b.id, department_id=dept_b.id, is_active=True)
            db.add_all([prov_a, prov_b])
            db.commit()

            ctx = {
                "fac_a": str(fac_a.id),
                "fac_b": str(fac_b.id),
                "dept_a": str(dept_a.id),
                "dept_b": str(dept_b.id),
                "svc_general": str(svc_general.id),
                "svc_emergency": str(svc_emergency.id),
                "svc_b": str(svc_b.id),
                "prov_a": str(prov_a.id),
                "prov_b": str(prov_b.id),
            }

        tokens = {
            "admin": _login(client, "+251911100001", "AdminPass123"),
            "patient_a": _login(client, "+251911100002", "PatientPass123"),
            "patient_b": _login(client, "+251911100003", "PatientPass123"),
            "staff_a": _login(client, "+251911100004", "StaffPass123"),
            "staff_b": _login(client, "+251911100005", "StaffPass123"),
            "prov_a": _login(client, "+251911100006", "ProviderPass123"),
            "prov_b": _login(client, "+251911100007", "ProviderPass123"),
        }
        yield client, app, tokens, ctx


def _create_schedule(
    client: TestClient,
    token: str,
    provider_id: str,
    target_date: date,
    start_str: str = "09:00:00",
    end_str: str = "11:00:00",
    slot_minutes: int = 30,
) -> dict:
    resp = client.post(
        f"/api/v1/admin/providers/{provider_id}/schedules",
        headers=_headers(token),
        json={
            "day_of_week": target_date.weekday(),
            "start_time": start_str,
            "end_time": end_str,
            "slot_duration_minutes": slot_minutes,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_schedule_availability_booking_emergency_and_validation(appt_env) -> None:
    client, app, tokens, ctx = appt_env
    target_date = _next_target_date(2)

    # Staff A can configure schedule for Provider A (in Facility A), Staff B cannot
    assert (
        client.post(
            f"/api/v1/admin/providers/{ctx['prov_a']}/schedules",
            headers=_headers(tokens["staff_b"]),
            json={
                "day_of_week": target_date.weekday(),
                "start_time": "09:00:00",
                "end_time": "11:00:00",
                "slot_duration_minutes": 30,
            },
        ).status_code
        == 403
    )

    sched = _create_schedule(client, tokens["staff_a"], ctx["prov_a"], target_date)

    # Overlapping schedule for same provider/day rejected
    assert (
        client.post(
            f"/api/v1/admin/providers/{ctx['prov_a']}/schedules",
            headers=_headers(tokens["admin"]),
            json={
                "day_of_week": target_date.weekday(),
                "start_time": "10:00:00",
                "end_time": "12:00:00",
                "slot_duration_minutes": 30,
            },
        ).status_code
        == 409
    )

    # Query availability in Africa/Addis_Ababa
    avail = client.get(
        f"/api/v1/availability?date={target_date.isoformat()}&service_id={ctx['svc_general']}",
        headers=_headers(tokens["patient_a"]),
    )
    assert avail.status_code == 200
    slots = avail.json()["slots"]
    assert len(slots) == 4  # 09:00, 09:30, 10:00, 10:30
    first_slot = slots[0]["start_at_clinic"]

    # EMERGENCY service returns safety notice and never delays behind ordinary booking
    emerg_avail = client.get(
        f"/api/v1/availability?date={target_date.isoformat()}&service_id={ctx['svc_emergency']}",
        headers=_headers(tokens["patient_a"]),
    )
    assert emerg_avail.status_code == 200
    assert emerg_avail.json()["slots"] == []
    assert "immediate clinical attention" in emerg_avail.json()["emergency_notice"].lower()

    assert (
        client.post(
            "/api/v1/appointments",
            headers=_headers(tokens["patient_a"]),
            json={
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_emergency"],
                "provider_id": ctx["prov_a"],
                "scheduled_at": first_slot,
            },
        ).status_code
        == 400
    )

    # Patient successfully books an available slot
    booked = client.post(
        "/api/v1/appointments",
        headers=_headers(tokens["patient_a"]),
        json={
            "facility_id": ctx["fac_a"],
            "department_id": ctx["dept_a"],
            "service_id": ctx["svc_general"],
            "provider_id": ctx["prov_a"],
            "scheduled_at": first_slot,
            "patient_notes": "Follow-up check",
        },
    )
    assert booked.status_code == 201, booked.text
    appt = booked.json()
    assert appt["reference_number"].startswith("GSQ-")
    assert appt["status"] == "BOOKED"
    assert len(appt["audit_logs"]) == 1

    # Naive datetime rejected (422)
    assert (
        client.post(
            "/api/v1/appointments",
            headers=_headers(tokens["patient_a"]),
            json={
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
                "scheduled_at": f"{target_date.isoformat()}T09:30:00",
            },
        ).status_code
        == 422
    )

    # Past booking rejected (400)
    past_dt = (clinic_now() - timedelta(days=1)).replace(second=0, microsecond=0).isoformat()
    assert (
        client.post(
            "/api/v1/appointments",
            headers=_headers(tokens["patient_a"]),
            json={
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
                "scheduled_at": past_dt,
            },
        ).status_code
        == 400
    )

    # Outside provider hours / unaligned slot rejected (400)
    off_hours = datetime.combine(target_date, time(14, 0), tzinfo=CLINIC_TIMEZONE).isoformat()
    unaligned = datetime.combine(target_date, time(9, 15), tzinfo=CLINIC_TIMEZONE).isoformat()
    for bad_time in (off_hours, unaligned):
        assert (
            client.post(
                "/api/v1/appointments",
                headers=_headers(tokens["patient_a"]),
                json={
                    "facility_id": ctx["fac_a"],
                    "department_id": ctx["dept_a"],
                    "service_id": ctx["svc_general"],
                    "provider_id": ctx["prov_a"],
                    "scheduled_at": bad_time,
                },
            ).status_code
            == 400
        )

    # Mismatched hierarchy (provider B in dept B booked under dept A) rejected
    assert (
        client.post(
            "/api/v1/appointments",
            headers=_headers(tokens["patient_a"]),
            json={
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_b"],
                "scheduled_at": slots[1]["start_at_clinic"],
            },
        ).status_code
        == 400
    )

    # Inactive provider, service, department, or facility blocks booking
    client.patch(
        f"/api/v1/admin/providers/{ctx['prov_a']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": False},
    )
    assert (
        client.post(
            "/api/v1/appointments",
            headers=_headers(tokens["patient_a"]),
            json={
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
                "scheduled_at": slots[1]["start_at_clinic"],
            },
        ).status_code
        == 400
    )
    client.patch(
        f"/api/v1/admin/providers/{ctx['prov_a']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": True},
    )

    # Deactivate schedule disables remaining slots
    client.patch(
        f"/api/v1/admin/providers/{ctx['prov_a']}/schedules/{sched['id']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": False},
    )
    avail_after = client.get(
        f"/api/v1/providers/{ctx['prov_a']}/availability?date={target_date.isoformat()}",
        headers=_headers(tokens["patient_a"]),
    )
    assert avail_after.status_code == 200
    assert avail_after.json()["slots"] == []


def test_inactive_facility_department_service_reject_booking(appt_env) -> None:
    client, _app, tokens, ctx = appt_env
    target_date = _next_target_date(3)
    _create_schedule(client, tokens["admin"], ctx["prov_a"], target_date)
    slot_iso = datetime.combine(target_date, time(9, 0), tzinfo=CLINIC_TIMEZONE).isoformat()

    payload = {
        "facility_id": ctx["fac_a"],
        "department_id": ctx["dept_a"],
        "service_id": ctx["svc_general"],
        "provider_id": ctx["prov_a"],
        "scheduled_at": slot_iso,
    }

    # Deactivate facility -> fails
    client.patch(
        f"/api/v1/facilities/{ctx['fac_a']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": False},
    )
    assert client.post("/api/v1/appointments", headers=_headers(tokens["patient_a"]), json=payload).status_code == 400
    client.patch(
        f"/api/v1/facilities/{ctx['fac_a']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": True},
    )

    # Deactivate department -> fails
    client.patch(
        f"/api/v1/departments/{ctx['dept_a']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": False},
    )
    assert client.post("/api/v1/appointments", headers=_headers(tokens["patient_a"]), json=payload).status_code == 400
    client.patch(
        f"/api/v1/departments/{ctx['dept_a']}/status",
        headers=_headers(tokens["admin"]),
        json={"is_active": True},
    )


def test_conflicts_concurrent_booking_cancel_release_and_reschedule(appt_env) -> None:
    client, _app, tokens, ctx = appt_env
    target_date = _next_target_date(4)
    _create_schedule(client, tokens["admin"], ctx["prov_a"], target_date)

    slot_1 = datetime.combine(target_date, time(9, 0), tzinfo=CLINIC_TIMEZONE).isoformat()
    slot_2 = datetime.combine(target_date, time(9, 30), tzinfo=CLINIC_TIMEZONE).isoformat()

    # Concurrent booking attempts for the exact same slot -> only 1 succeeds (201), 1 conflicts (409)
    def _attempt(tok: str) -> int:
        r = client.post(
            "/api/v1/appointments",
            headers=_headers(tok),
            json={
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
                "scheduled_at": slot_1,
            },
        )
        return r.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_attempt, [tokens["patient_a"], tokens["patient_b"]]))

    assert sorted(results) == [201, 409]

    # Identify winner appointment
    appts_a = client.get("/api/v1/appointments/my", headers=_headers(tokens["patient_a"])).json()["items"]
    appts_b = client.get("/api/v1/appointments/my", headers=_headers(tokens["patient_b"])).json()["items"]
    winner_tok = tokens["patient_a"] if appts_a else tokens["patient_b"]
    other_tok = tokens["patient_b"] if appts_a else tokens["patient_a"]
    winner_appt = (appts_a or appts_b)[0]

    # Other patient cannot view, cancel, or reschedule winner's appointment
    assert (
        client.get(f"/api/v1/appointments/{winner_appt['id']}", headers=_headers(other_tok)).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/appointments/{winner_appt['id']}/cancel",
            headers=_headers(other_tok),
            json={"cancellation_reason": "Trying to hijack"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/appointments/{winner_appt['id']}/reschedule",
            headers=_headers(other_tok),
            json={"scheduled_at": slot_2},
        ).status_code
        == 403
    )

    # Reschedule to slot_2 -> slot_1 becomes free and audit log records previous slot
    resched = client.post(
        f"/api/v1/appointments/{winner_appt['id']}/reschedule",
        headers=_headers(winner_tok),
        json={"scheduled_at": slot_2, "reason": "Morning transport delay"},
    )
    assert resched.status_code == 200
    assert any(log["action"] == "RESCHEDULED" and log["previous_scheduled_at"] for log in resched.json()["audit_logs"])

    # Cancel appointment -> releases slot_2 for booking by other patient
    cancelled = client.post(
        f"/api/v1/appointments/{winner_appt['id']}/cancel",
        headers=_headers(winner_tok),
        json={"cancellation_reason": "Unable to attend"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["cancellation_reason"] == "Unable to attend"
    assert cancelled.json()["cancelled_at"] is not None

    rebooked = client.post(
        "/api/v1/appointments",
        headers=_headers(other_tok),
        json={
            "facility_id": ctx["fac_a"],
            "department_id": ctx["dept_a"],
            "service_id": ctx["svc_general"],
            "provider_id": ctx["prov_a"],
            "scheduled_at": slot_2,
        },
    )
    assert rebooked.status_code == 201


def test_lifecycle_transitions_and_staff_provider_admin_authorization(appt_env) -> None:
    client, _app, tokens, ctx = appt_env
    target_date = _next_target_date(5)
    _create_schedule(client, tokens["admin"], ctx["prov_a"], target_date)

    slot_1 = datetime.combine(target_date, time(9, 0), tzinfo=CLINIC_TIMEZONE).isoformat()
    slot_2 = datetime.combine(target_date, time(9, 30), tzinfo=CLINIC_TIMEZONE).isoformat()
    slot_3 = datetime.combine(target_date, time(10, 0), tzinfo=CLINIC_TIMEZONE).isoformat()

    a1 = client.post(
        "/api/v1/appointments",
        headers=_headers(tokens["patient_a"]),
        json={
            "facility_id": ctx["fac_a"],
            "department_id": ctx["dept_a"],
            "service_id": ctx["svc_general"],
            "provider_id": ctx["prov_a"],
            "scheduled_at": slot_1,
        },
    ).json()
    a2 = client.post(
        "/api/v1/appointments",
        headers=_headers(tokens["patient_a"]),
        json={
            "facility_id": ctx["fac_a"],
            "department_id": ctx["dept_a"],
            "service_id": ctx["svc_general"],
            "provider_id": ctx["prov_a"],
            "scheduled_at": slot_2,
        },
    ).json()
    a3 = client.post(
        "/api/v1/appointments",
        headers=_headers(tokens["patient_b"]),
        json={
            "facility_id": ctx["fac_a"],
            "department_id": ctx["dept_a"],
            "service_id": ctx["svc_general"],
            "provider_id": ctx["prov_a"],
            "scheduled_at": slot_3,
        },
    ).json()

    # Staff B (Facility B) cannot access or modify Facility A appointments
    assert client.get(f"/api/v1/staff/appointments/{a1['id']}", headers=_headers(tokens["staff_b"])).status_code == 403
    assert client.patch(f"/api/v1/staff/appointments/{a1['id']}/confirm", headers=_headers(tokens["staff_b"])).status_code == 403

    # Staff A searches by reference number and filters by date
    search_ref = client.get(
        f"/api/v1/staff/appointments?reference_number={a1['reference_number']}&date={target_date.isoformat()}",
        headers=_headers(tokens["staff_a"]),
    )
    assert search_ref.status_code == 200
    assert search_ref.json()["total"] == 1

    # Patient cannot call staff or provider status endpoints
    assert client.patch(f"/api/v1/staff/appointments/{a1['id']}/confirm", headers=_headers(tokens["patient_a"])).status_code == 403
    assert client.patch(f"/api/v1/providers/me/appointments/{a1['id']}/complete", headers=_headers(tokens["patient_a"])).status_code == 403

    # Cannot jump directly BOOKED -> COMPLETED
    assert client.patch(f"/api/v1/staff/appointments/{a1['id']}/complete", headers=_headers(tokens["staff_a"])).status_code == 409

    # Valid lifecycle: BOOKED -> CONFIRMED -> CHECKED_IN -> COMPLETED (by Provider A)
    assert client.patch(f"/api/v1/staff/appointments/{a1['id']}/confirm", headers=_headers(tokens["staff_a"])).status_code == 200
    assert client.patch(f"/api/v1/staff/appointments/{a1['id']}/check-in", headers=_headers(tokens["staff_a"])).status_code == 200

    # Provider B cannot view Provider A's appointment or complete it
    prov_b_list = client.get("/api/v1/providers/me/appointments", headers=_headers(tokens["prov_b"])).json()
    assert prov_b_list["total"] == 0
    assert client.patch(f"/api/v1/providers/me/appointments/{a1['id']}/complete", headers=_headers(tokens["prov_b"])).status_code == 403

    # Provider A sees own appointments and marks a1 COMPLETED
    prov_a_list = client.get("/api/v1/providers/me/appointments", headers=_headers(tokens["prov_a"])).json()
    assert prov_a_list["total"] == 3
    completed = client.patch(
        f"/api/v1/providers/me/appointments/{a1['id']}/complete",
        headers=_headers(tokens["prov_a"]),
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["completed_at"] is not None

    # Completed appointment cannot be cancelled or rescheduled
    assert (
        client.post(
            f"/api/v1/appointments/{a1['id']}/cancel",
            headers=_headers(tokens["patient_a"]),
            json={"cancellation_reason": "Too late"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/appointments/{a1['id']}/reschedule",
            headers=_headers(tokens["patient_a"]),
            json={"scheduled_at": slot_3},
        ).status_code
        == 409
    )

    # Cancelled appointment cannot be checked in
    client.post(
        f"/api/v1/appointments/{a2['id']}/cancel",
        headers=_headers(tokens["patient_a"]),
        json={"cancellation_reason": "Cancelled early"},
    )
    assert (
        client.patch(
            f"/api/v1/staff/appointments/{a2['id']}/check-in",
            headers=_headers(tokens["staff_a"]),
        ).status_code
        == 409
    )

    # NO_SHOW appointment cannot be checked in
    assert (
        client.patch(
            f"/api/v1/staff/appointments/{a3['id']}/no-show",
            headers=_headers(tokens["staff_a"]),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/staff/appointments/{a3['id']}/check-in",
            headers=_headers(tokens["staff_a"]),
        ).status_code
        == 409
    )

    # ADMIN can view all appointments with filtering
    admin_view = client.get(
        f"/api/v1/admin/appointments?facility_id={ctx['fac_a']}&status=COMPLETED",
        headers=_headers(tokens["admin"]),
    )
    assert admin_view.status_code == 200
    assert admin_view.json()["total"] == 1
