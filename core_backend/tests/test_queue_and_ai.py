"""Comprehensive tests for Phase 2.5 Queue Management, Emergency Safety, and AI Integration."""

from __future__ import annotations

import json
from datetime import datetime, time, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.core.database import Base
from app.core.datetime_utils import CLINIC_TIMEZONE, clinic_now
from app.core.security import hash_password
from app.main import create_app
from app.models.appointment import Appointment, AppointmentStatus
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


def _build_queue_env(tmp_path, ai_transport=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "queue_test.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        ai_service_base_url="http://ai-mock.internal",
        ai_service_timeout_seconds=2.0,
        ai_transport=ai_transport,
    )
    return app


def _seed_queue_world(app, client: TestClient):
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
            full_name="Queue Admin",
            phone_number="+251922000001",
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        patient_a = User(
            full_name="Queue Patient A",
            phone_number="+251922000002",
            hashed_password=hash_password("PatientPass123"),
            role=UserRole.PATIENT,
            is_active=True,
        )
        patient_b = User(
            full_name="Queue Patient B",
            phone_number="+251922000003",
            hashed_password=hash_password("PatientPass123"),
            role=UserRole.PATIENT,
            is_active=True,
        )
        patient_c = User(
            full_name="Queue Patient C",
            phone_number="+251922000004",
            hashed_password=hash_password("PatientPass123"),
            role=UserRole.PATIENT,
            is_active=True,
        )
        staff_a = User(
            full_name="Staff A",
            phone_number="+251922000005",
            hashed_password=hash_password("StaffPass123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        staff_b = User(
            full_name="Staff B",
            phone_number="+251922000006",
            hashed_password=hash_password("StaffPass123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        prov_user_a = User(
            full_name="Dr. Queue A",
            phone_number="+251922000007",
            hashed_password=hash_password("ProviderPass123"),
            role=UserRole.PROVIDER,
            is_active=True,
        )
        prov_user_b = User(
            full_name="Dr. Queue B",
            phone_number="+251922000008",
            hashed_password=hash_password("ProviderPass123"),
            role=UserRole.PROVIDER,
            is_active=True,
        )
        db.add_all(
            [admin, patient_a, patient_b, patient_c, staff_a, staff_b, prov_user_a, prov_user_b]
        )
        db.flush()

        fac_a = Facility(
            facility_name="Gondar Queue Clinic A",
            address="Gondar",
            contact_phone="+251581110011",
            is_active=True,
        )
        fac_b = Facility(
            facility_name="Gondar Queue Clinic B",
            address="Gondar",
            contact_phone="+251581110012",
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

        dept_a = Department(facility_id=fac_a.id, department_name="OPD A", is_active=True)
        dept_b = Department(facility_id=fac_b.id, department_name="OPD B", is_active=True)
        db.add_all([dept_a, dept_b])
        db.flush()

        svc_general = Service(
            department_id=dept_a.id,
            service_name="General OPD",
            service_type=ServiceType.GENERAL,
            average_consultation_minutes=15.0,
            is_active=True,
        )
        svc_emergency = Service(
            department_id=dept_a.id,
            service_name="Emergency Unit",
            service_type=ServiceType.EMERGENCY,
            average_consultation_minutes=12.0,
            is_active=True,
        )
        svc_b = Service(
            department_id=dept_b.id,
            service_name="Facility B OPD",
            service_type=ServiceType.PEDIATRIC,
            average_consultation_minutes=18.0,
            is_active=True,
        )
        db.add_all([svc_general, svc_emergency, svc_b])
        db.flush()

        prov_a = Provider(user_id=prov_user_a.id, department_id=dept_a.id, is_active=True)
        prov_b = Provider(user_id=prov_user_b.id, department_id=dept_b.id, is_active=True)
        db.add_all([prov_a, prov_b])
        db.flush()

        sched_start = (clinic_now() + timedelta(hours=1)).replace(second=0, microsecond=0)
        appt_a = Appointment(
            reference_number="GSQ-TEST-0001",
            patient_id=patient_a.id,
            facility_id=fac_a.id,
            department_id=dept_a.id,
            service_id=svc_general.id,
            provider_id=prov_a.id,
            scheduled_at=sched_start,
            scheduled_end_at=sched_start + timedelta(minutes=20),
            status=AppointmentStatus.CONFIRMED,
        )
        appt_too_early = Appointment(
            reference_number="GSQ-TEST-0002",
            patient_id=patient_b.id,
            facility_id=fac_a.id,
            department_id=dept_a.id,
            service_id=svc_general.id,
            provider_id=prov_a.id,
            scheduled_at=sched_start + timedelta(days=5),
            scheduled_end_at=sched_start + timedelta(days=5, minutes=20),
            status=AppointmentStatus.BOOKED,
        )
        db.add_all([appt_a, appt_too_early])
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
            "appt_a": str(appt_a.id),
            "appt_too_early": str(appt_too_early.id),
        }

    tokens = {
        "admin": _login(client, "+251922000001", "AdminPass123"),
        "patient_a": _login(client, "+251922000002", "PatientPass123"),
        "patient_b": _login(client, "+251922000003", "PatientPass123"),
        "patient_c": _login(client, "+251922000004", "PatientPass123"),
        "staff_a": _login(client, "+251922000005", "StaffPass123"),
        "staff_b": _login(client, "+251922000006", "StaffPass123"),
        "prov_a": _login(client, "+251922000007", "ProviderPass123"),
        "prov_b": _login(client, "+251922000008", "ProviderPass123"),
    }
    return tokens, ctx


def test_checkin_walkin_position_ordering_lifecycle_and_idor(tmp_path) -> None:
    app = _build_queue_env(tmp_path)
    with TestClient(app) as client:
        tokens, ctx = _seed_queue_world(app, client)

        # Patient B cannot check in for Patient A's appointment
        assert (
            client.post(
                "/api/v1/queue/check-in",
                headers=_headers(tokens["patient_b"]),
                json={"appointment_id": ctx["appt_a"]},
            ).status_code
            == 403
        )

        # Too-early appointment (> 24h ahead) rejected
        assert (
            client.post(
                "/api/v1/queue/check-in",
                headers=_headers(tokens["patient_b"]),
                json={"appointment_id": ctx["appt_too_early"]},
            ).status_code
            == 400
        )

        # Patient A checks in -> creates ticket #1 and updates appointment to CHECKED_IN
        ci = client.post(
            "/api/v1/queue/check-in",
            headers=_headers(tokens["patient_a"]),
            json={"appointment_id": ctx["appt_a"]},
        )
        assert ci.status_code == 201, ci.text
        t1 = ci.json()
        assert t1["queue_number"] == 1
        assert t1["queue_position"] == 1
        assert t1["queue_ahead"] == 0
        assert t1["status"] == "WAITING"

        # Duplicate check-in for same appointment rejected
        assert (
            client.post(
                "/api/v1/queue/check-in",
                headers=_headers(tokens["patient_a"]),
                json={"appointment_id": ctx["appt_a"]},
            ).status_code
            == 409
        )

        # Verify appointment status updated to CHECKED_IN
        appt_after = client.get(
            f"/api/v1/appointments/{ctx['appt_a']}",
            headers=_headers(tokens["patient_a"]),
        )
        assert appt_after.status_code == 200
        assert appt_after.json()["status"] == "CHECKED_IN"

        # Staff B cannot register walk-in in Facility A
        assert (
            client.post(
                "/api/v1/staff/queue/walk-ins",
                headers=_headers(tokens["staff_b"]),
                json={
                    "patient_phone": "0922000003",
                    "facility_id": ctx["fac_a"],
                    "department_id": ctx["dept_a"],
                    "service_id": ctx["svc_general"],
                },
            ).status_code
            == 403
        )

        # Staff A registers Patient B (NORMAL) and Patient C (PRIORITY) as walk-ins
        w_b = client.post(
            "/api/v1/staff/queue/walk-ins",
            headers=_headers(tokens["staff_a"]),
            json={
                "patient_phone": "0922000003",
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
                "priority": "NORMAL",
            },
        )
        assert w_b.status_code == 201, w_b.text
        t2 = w_b.json()
        assert t2["queue_number"] == 2
        assert t2["is_walk_in"] is True

        # Duplicate active walk-in for same patient/service/day rejected
        assert (
            client.post(
                "/api/v1/staff/queue/walk-ins",
                headers=_headers(tokens["staff_a"]),
                json={
                    "patient_phone": "0922000003",
                    "facility_id": ctx["fac_a"],
                    "department_id": ctx["dept_a"],
                    "service_id": ctx["svc_general"],
                },
            ).status_code
            == 409
        )

        w_c = client.post(
            "/api/v1/staff/queue/walk-ins",
            headers=_headers(tokens["staff_a"]),
            json={
                "patient_phone": "0922000004",
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
                "priority": "PRIORITY",
            },
        )
        assert w_c.status_code == 201
        t3 = w_c.json()
        assert t3["queue_number"] == 3
        # Priority ticket C should be ahead of NORMAL tickets A and B
        assert t3["queue_position"] == 1
        assert t3["queue_ahead"] == 0

        pos_a = client.get("/api/v1/queue/my/position", headers=_headers(tokens["patient_a"])).json()
        pos_b = client.get("/api/v1/queue/my/position", headers=_headers(tokens["patient_b"])).json()
        assert pos_a["queue_position"] == 2
        assert pos_a["queue_ahead"] == 1
        assert pos_b["queue_position"] == 3
        assert pos_b["queue_ahead"] == 2

        # Patient B cannot view Patient A's ticket or mutate queue state
        assert (
            client.get(
                f"/api/v1/queue/tickets/{t1['id']}",
                headers=_headers(tokens["patient_b"]),
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/staff/queue/{t1['id']}/call",
                headers=_headers(tokens["patient_a"]),
            ).status_code
            == 403
        )

        # Staff B and Provider B cannot access Facility A / Provider A queue
        assert (
            client.get(
                f"/api/v1/staff/queue/{t1['id']}",
                headers=_headers(tokens["staff_b"]),
            ).status_code
            == 403
        )
        assert (
            client.get("/api/v1/providers/me/queue", headers=_headers(tokens["prov_b"])).json()[
                "total"
            ]
            == 0
        )
        assert (
            client.post(
                f"/api/v1/providers/me/queue/{t1['id']}/call",
                headers=_headers(tokens["prov_b"]),
            ).status_code
            == 403
        )

        # Call next selects Priority ticket t3 first
        next_called = client.post(
            "/api/v1/staff/queue/call-next",
            headers=_headers(tokens["staff_a"]),
            json={"service_id": ctx["svc_general"]},
        )
        assert next_called.status_code == 200
        assert next_called.json()["id"] == t3["id"]
        assert next_called.json()["status"] == "CALLED"

        # Patient A now moves up to position 1
        pos_a2 = client.get("/api/v1/queue/my/position", headers=_headers(tokens["patient_a"])).json()
        assert pos_a2["queue_position"] == 1
        assert pos_a2["queue_ahead"] == 0

        # Skip -> Requeue -> Start -> Complete lifecycle + audit trail
        assert (
            client.post(
                f"/api/v1/staff/queue/{t3['id']}/skip",
                headers=_headers(tokens["staff_a"]),
                json={"reason": "Patient stepped outside"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/staff/queue/{t3['id']}/requeue",
                headers=_headers(tokens["staff_a"]),
            ).status_code
            == 200
        )

        # Provider A calls, starts, and completes t1
        assert (
            client.post(
                f"/api/v1/providers/me/queue/{t1['id']}/call",
                headers=_headers(tokens["prov_a"]),
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/providers/me/queue/{t1['id']}/start",
                headers=_headers(tokens["prov_a"]),
            ).status_code
            == 200
        )
        done = client.post(
            f"/api/v1/providers/me/queue/{t1['id']}/complete",
            headers=_headers(tokens["prov_a"]),
        )
        assert done.status_code == 200
        assert done.json()["status"] == "COMPLETED"

        # Completed ticket cannot be called again; cancelled cannot be started
        assert (
            client.post(
                f"/api/v1/staff/queue/{t1['id']}/call",
                headers=_headers(tokens["staff_a"]),
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/api/v1/staff/queue/{t2['id']}/cancel",
                headers=_headers(tokens["staff_a"]),
                json={"reason": "Left clinic"},
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"/api/v1/staff/queue/{t2['id']}/start",
                headers=_headers(tokens["staff_a"]),
            ).status_code
            == 409
        )

        # Queue audit history recorded
        hist = client.get(
            f"/api/v1/staff/queue/{t1['id']}/history",
            headers=_headers(tokens["admin"]),
        )
        assert hist.status_code == 200
        assert [ev["event_type"] for ev in hist.json()] == [
            "CHECKED_IN",
            "CALLED",
            "IN_SERVICE",
            "COMPLETED",
        ]


def test_ai_prediction_integration_and_failure_modes(tmp_path) -> None:
    captured_payloads: list[dict] = []

    def _success_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_payloads.append(body)
        return httpx.Response(
            200,
            json={
                "estimated_wait_minutes": 18.5,
                "unit": "minutes",
                "model_version": "1.0.0",
                "prediction_status": "success",
                "data_source": "synthetic_development_model",
                "disclaimer": "This is an experimental estimate and not a guaranteed waiting time.",
            },
        )

    app_ok = _build_queue_env(tmp_path / "ok", ai_transport=httpx.MockTransport(_success_handler))
    with TestClient(app_ok) as client:
        tokens, ctx = _seed_queue_world(app_ok, client)
        assert (
            client.post(
                "/api/v1/queue/check-in",
                headers=_headers(tokens["patient_a"]),
                json={"appointment_id": ctx["appt_a"]},
            ).status_code
            == 201
        )
        w_b = client.post(
            "/api/v1/staff/queue/walk-ins",
            headers=_headers(tokens["staff_a"]),
            json={
                "patient_phone": "0922000003",
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_general"],
                "provider_id": ctx["prov_a"],
            },
        )
        assert w_b.status_code == 201
        t_b_id = w_b.json()["id"]

        # Patient B requests AI estimate -> Core Backend builds all 7 features from DB
        est_b = client.get("/api/v1/queue/my/estimate", headers=_headers(tokens["patient_b"]))
        assert est_b.status_code == 200
        eb = est_b.json()
        assert eb["estimated_wait_minutes"] == 18.5
        assert eb["prediction_status"] == "success"
        assert eb["is_ai_prediction"] is True
        assert eb["data_source"] == "synthetic_development_model"
        assert len(captured_payloads) == 1
        sent = captured_payloads[0]
        assert sent["queue_ahead"] == 1
        assert sent["active_providers"] == 1
        assert sent["average_consultation_minutes"] == 15.0
        assert sent["service_type"] == "GENERAL"
        assert sent["new_arrivals_last_30min"] == 2
        assert 0 <= sent["hour_of_day"] <= 23
        assert 0 <= sent["day_of_week"] <= 6

        # Emergency walk-in MUST NOT call AI service
        emerg = client.post(
            "/api/v1/staff/queue/walk-ins",
            headers=_headers(tokens["staff_a"]),
            json={
                "patient_phone": "0922000004",
                "facility_id": ctx["fac_a"],
                "department_id": ctx["dept_a"],
                "service_id": ctx["svc_emergency"],
            },
        )
        assert emerg.status_code == 201
        emerg_ticket = emerg.json()
        assert emerg_ticket["priority"] == "EMERGENCY"
        assert emerg_ticket["emergency_escalated"] is True
        assert "immediate clinical attention" in emerg_ticket["emergency_guidance"].lower()

        emerg_est = client.get(
            "/api/v1/queue/my/estimate", headers=_headers(tokens["patient_c"])
        )
        assert emerg_est.status_code == 200
        assert emerg_est.json()["prediction_status"] == "excluded_emergency"
        assert emerg_est.json()["estimated_wait_minutes"] is None
        assert emerg_est.json()["is_ai_prediction"] is False
        assert len(captured_payloads) == 1  # AI service was NOT called for emergency

        # Staff estimate for completed/called ticket returns not_applicable when non-waiting
        client.post(
            f"/api/v1/staff/queue/{t_b_id}/call",
            headers=_headers(tokens["staff_a"]),
        )
        est_called = client.get(
            f"/api/v1/staff/queue/{t_b_id}/estimate",
            headers=_headers(tokens["staff_a"]),
        )
        assert est_called.status_code == 200
        assert est_called.json()["prediction_status"] == "not_applicable"

    # Timeout / unavailable / 503 missing model / invalid JSON never break queue operations
    def _timeout_handler(_req):
        raise httpx.ReadTimeout("timed out")

    def _down_handler(_req):
        raise httpx.ConnectError("connection refused")

    def _missing_model_handler(_req):
        return httpx.Response(503, json={"detail": "Model unavailable"})

    def _bad_json_handler(_req):
        return httpx.Response(200, json={"unexpected": "schema"})

    for idx, (handler, expected_status) in enumerate(
        [
            (_timeout_handler, "ai_unavailable"),
            (_down_handler, "ai_unavailable"),
            (_missing_model_handler, "ai_unavailable"),
            (_bad_json_handler, "invalid_ai_response"),
        ]
    ):
        sub_dir = tmp_path / f"fail_{idx}"
        sub_dir.mkdir()
        app_fail = _build_queue_env(sub_dir, ai_transport=httpx.MockTransport(handler))
        with TestClient(app_fail) as client:
            tokens, ctx = _seed_queue_world(app_fail, client)
            ci = client.post(
                "/api/v1/queue/check-in",
                headers=_headers(tokens["patient_a"]),
                json={"appointment_id": ctx["appt_a"]},
            )
            assert ci.status_code == 201  # Queue check-in succeeds even when AI fails

            est = client.get("/api/v1/queue/my/estimate", headers=_headers(tokens["patient_a"]))
            assert est.status_code == 200
            body = est.json()
            assert body["prediction_status"] == expected_status
            assert body["estimated_wait_minutes"] is None
            assert body["is_ai_prediction"] is False
