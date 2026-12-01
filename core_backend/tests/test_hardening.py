"""Phase 2.8 Security Hardening, CORS, Staff Check-In, Rate Limit, and Token Tests."""

from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from starlette.datastructures import Headers

from app.core.config import Settings
from app.core.database import Base
from app.core.datetime_utils import CLINIC_TIMEZONE, clinic_now
from app.core.rate_limit import (
    AuthRateLimitConfig,
    parse_trusted_proxies,
    resolve_client_ip,
)
from app.core.security import hash_password
from app.main import create_app
from app.models.appointment import Appointment, AppointmentStatus
from app.models.department import Department
from app.models.facility import Facility
from app.models.notification import (
    Notification,
    NotificationPreference,
    NotificationStatus,
    NotificationType,
)
from app.models.provider import Provider
from app.models.provider_schedule import ProviderSchedule
from app.models.queue_ticket import QueueEvent, QueuePriority, QueueStatus, QueueTicket
from app.models.refresh_token import RefreshToken
from app.models.service import Service, ServiceType
from app.models.staff_assignment import StaffFacilityAssignment
from app.models.user import User, UserRole
from app.services import queue_service
from app.services.notifications.mock_provider import MockSmsProvider
from app.services.notifications.provider_factory import SMSConfig
from app.services.notifications.sms_service import (
    enqueue_notification,
    process_pending_notifications,
)

TEST_JWT_SECRET = "test-only-super-long-jwt-secret-key-32plus-chars"


def _login(client: TestClient, identifier: str, password: str) -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_hardening_world(app):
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
            full_name="Hardening Admin",
            phone_number="+251944000001",
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        staff_a = User(
            full_name="Hardening Staff A",
            phone_number="+251944000002",
            hashed_password=hash_password("StaffPass123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        staff_b = User(
            full_name="Hardening Staff B",
            phone_number="+251944000003",
            hashed_password=hash_password("StaffPass123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        prov_user_a = User(
            full_name="Dr. Hardening A",
            phone_number="+251944000004",
            hashed_password=hash_password("ProviderPass123"),
            role=UserRole.PROVIDER,
            is_active=True,
        )
        patient_a = User(
            full_name="Hardening Patient A",
            phone_number="+251944000101",
            hashed_password=hash_password("PatientPass123"),
            role=UserRole.PATIENT,
            is_active=True,
        )
        patient_b = User(
            full_name="Hardening Patient B",
            phone_number="+251944000102",
            hashed_password=hash_password("PatientPass123"),
            role=UserRole.PATIENT,
            is_active=True,
        )
        db.add_all([admin, staff_a, staff_b, prov_user_a, patient_a, patient_b])
        db.flush()

        fac_a = Facility(
            facility_name="Gondar Hardening A",
            address="Gondar",
            contact_phone="+251581110010",
            is_active=True,
        )
        fac_b = Facility(
            facility_name="Gondar Hardening B",
            address="Gondar",
            contact_phone="+251581110020",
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
        dept_a = Department(facility_id=fac_a.id, department_name="General OPD", is_active=True)
        dept_b = Department(facility_id=fac_b.id, department_name="Other OPD", is_active=True)
        db.add_all([dept_a, dept_b])
        db.flush()

        svc_a = Service(
            department_id=dept_a.id,
            service_name="General Consultation",
            service_type=ServiceType.GENERAL,
            average_consultation_minutes=15.0,
            is_active=True,
        )
        svc_emg = Service(
            department_id=dept_a.id,
            service_name="Emergency Unit",
            service_type=ServiceType.EMERGENCY,
            average_consultation_minutes=10.0,
            is_active=True,
        )
        db.add_all([svc_a, svc_emg])
        db.flush()

        prov_a = Provider(user_id=prov_user_a.id, department_id=dept_a.id, is_active=True)
        db.add(prov_a)
        db.flush()

        for dow in range(7):
            db.add(
                ProviderSchedule(
                    provider_id=prov_a.id,
                    day_of_week=dow,
                    start_time=time(8, 0),
                    end_time=time(17, 0),
                    slot_duration_minutes=30,
                    is_active=True,
                )
            )
        db.commit()

        return {
            "admin_id": admin.id,
            "staff_a_id": staff_a.id,
            "staff_b_id": staff_b.id,
            "prov_a_id": prov_a.id,
            "fac_a_id": fac_a.id,
            "fac_b_id": fac_b.id,
            "dept_a_id": dept_a.id,
            "svc_a_id": svc_a.id,
            "svc_emg_id": svc_emg.id,
            "patient_a_id": patient_a.id,
            "patient_b_id": patient_b.id,
        }


def test_cors_allowed_and_rejected_origins_and_config_validation(tmp_path) -> None:
    with pytest.raises(ValueError):
        Settings(
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=TEST_JWT_SECRET,
            cors_allowed_origins="*",
        )

    settings = Settings(
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret_key=TEST_JWT_SECRET,
        cors_allowed_origins="http://localhost:5173, https://staff.gondarsmartq.org/",
    )
    assert settings.cors_origins_list == [
        "http://localhost:5173",
        "https://staff.gondarsmartq.org",
    ]

    db_file = tmp_path / "cors.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        cors_allowed_origins="http://localhost:5173,https://staff.gondarsmartq.org",
    )
    with TestClient(app) as client:
        # Allowed React Vite dev preflight
        preflight_ok = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization,Content-Type",
            },
        )
        assert preflight_ok.status_code == 200
        assert (
            preflight_ok.headers.get("access-control-allow-origin")
            == "http://localhost:5173"
        )
        assert preflight_ok.headers.get("access-control-allow-credentials") == "true"

        # Second allowed origin also works
        get_ok = client.get(
            "/api/v1/health",
            headers={"Origin": "https://staff.gondarsmartq.org"},
        )
        assert get_ok.status_code == 200
        assert (
            get_ok.headers.get("access-control-allow-origin")
            == "https://staff.gondarsmartq.org"
        )

        # Disallowed origin is rejected
        preflight_bad = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "https://attacker.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert preflight_bad.status_code == 400
        assert "access-control-allow-origin" not in preflight_bad.headers


def test_security_response_headers_and_swagger_compatibility(tmp_path) -> None:
    db_file = tmp_path / "headers.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(app) as client:
        world = _seed_hardening_world(app)
        assert world["admin_id"]

        health_resp = client.get("/health")
        assert health_resp.status_code == 200
        assert health_resp.headers.get("x-content-type-options") == "nosniff"
        assert health_resp.headers.get("x-frame-options") == "DENY"
        assert (
            health_resp.headers.get("referrer-policy")
            == "strict-origin-when-cross-origin"
        )

        auth_resp = client.post(
            "/api/v1/auth/login",
            json={"identifier": "+251944000001", "password": "AdminPass123"},
        )
        assert auth_resp.status_code == 200
        assert auth_resp.headers.get("cache-control") == "no-store"

        # Swagger and OpenAPI remain intact
        docs_resp = client.get("/docs")
        assert docs_resp.status_code == 200
        assert docs_resp.headers.get("x-content-type-options") == "nosniff"
        openapi_resp = client.get("/openapi.json")
        assert openapi_resp.status_code == 200


def test_unified_staff_appointment_checkin_queue_sms_and_rollback(
    tmp_path, monkeypatch
) -> None:
    db_file = tmp_path / "staff_checkin.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(app) as client:
        world = _seed_hardening_world(app)
        staff_a_tok = _login(client, "+251944000002", "StaffPass123")["access_token"]
        staff_b_tok = _login(client, "+251944000003", "StaffPass123")["access_token"]
        pat_a_tok = _login(client, "+251944000101", "PatientPass123")["access_token"]
        pat_b_tok = _login(client, "+251944000102", "PatientPass123")["access_token"]
        prov_a_tok = _login(client, "+251944000004", "ProviderPass123")["access_token"]

        tomorrow = (clinic_now() + timedelta(days=1)).date()
        slot_1 = datetime.combine(tomorrow, time(9, 0), tzinfo=CLINIC_TIMEZONE).isoformat()
        slot_2 = datetime.combine(tomorrow, time(9, 30), tzinfo=CLINIC_TIMEZONE).isoformat()
        slot_3 = datetime.combine(tomorrow, time(10, 0), tzinfo=CLINIC_TIMEZONE).isoformat()

        appt_1 = client.post(
            "/api/v1/appointments",
            headers=_headers(pat_a_tok),
            json={
                "facility_id": str(world["fac_a_id"]),
                "department_id": str(world["dept_a_id"]),
                "service_id": str(world["svc_a_id"]),
                "provider_id": str(world["prov_a_id"]),
                "scheduled_at": slot_1,
            },
        )
        assert appt_1.status_code == 201
        appt_1_id = appt_1.json()["id"]

        # Patient / Provider / Wrong-facility staff are denied (403)
        assert (
            client.patch(
                f"/api/v1/staff/appointments/{appt_1_id}/check-in",
                headers=_headers(pat_a_tok),
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/staff/appointments/{appt_1_id}/check-in",
                headers=_headers(prov_a_tok),
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/staff/appointments/{appt_1_id}/check-in",
                headers=_headers(staff_b_tok),
            ).status_code
            == 403
        )

        # Successful staff check-in issues Appointment + QueueTicket + QueueEvent + SMS outbox
        checked = client.patch(
            f"/api/v1/staff/appointments/{appt_1_id}/check-in",
            headers=_headers(staff_a_tok),
        )
        assert checked.status_code == 200
        assert checked.json()["status"] == "CHECKED_IN"
        assert checked.json()["checked_in_at"] is not None

        with app.state.session_factory() as db:
            tickets = list(
                db.scalars(
                    select(QueueTicket).where(
                        QueueTicket.appointment_id == uuid.UUID(appt_1_id)
                    )
                ).all()
            )
            assert len(tickets) == 1
            t = tickets[0]
            assert t.registered_by_user_id == world["staff_a_id"]
            assert t.priority == QueuePriority.NORMAL

            events = list(
                db.scalars(select(QueueEvent).where(QueueEvent.ticket_id == t.id)).all()
            )
            assert len(events) == 1
            assert events[0].event_type == "CHECKED_IN"

            sms_rows = list(
                db.scalars(
                    select(Notification).where(
                        Notification.queue_ticket_id == t.id,
                        Notification.notification_type == NotificationType.QUEUE_CHECKED_IN,
                    )
                ).all()
            )
            assert len(sms_rows) == 1

        # Repeated staff check-in or subsequent patient check-in rejected cleanly (409)
        dup_staff = client.patch(
            f"/api/v1/staff/appointments/{appt_1_id}/check-in",
            headers=_headers(staff_a_tok),
        )
        assert dup_staff.status_code == 409
        dup_pat = client.post(
            "/api/v1/queue/check-in",
            headers=_headers(pat_a_tok),
            json={"appointment_id": appt_1_id},
        )
        assert dup_pat.status_code == 409

        # Patient opt-out is preserved on SMS queued from staff check-in
        client.put(
            "/api/v1/notifications/my/preferences",
            headers=_headers(pat_b_tok),
            json={
                "sms_opted_in": False,
                "sms_opted_out": True,
                "allow_essential_operational_sms": True,
                "allow_informational_sms": False,
                "quiet_hours_enabled": False,
            },
        )
        appt_2 = client.post(
            "/api/v1/appointments",
            headers=_headers(pat_b_tok),
            json={
                "facility_id": str(world["fac_a_id"]),
                "department_id": str(world["dept_a_id"]),
                "service_id": str(world["svc_a_id"]),
                "provider_id": str(world["prov_a_id"]),
                "scheduled_at": slot_2,
            },
        ).json()
        assert (
            client.patch(
                f"/api/v1/staff/appointments/{appt_2['id']}/check-in",
                headers=_headers(staff_a_tok),
            ).status_code
            == 200
        )

        # Book appt_3 for a fresh non-conflicting state (mark pat_b's prior ticket cancelled)
        with app.state.session_factory() as db:
            old_t = db.scalar(
                select(QueueTicket).where(QueueTicket.patient_id == world["patient_b_id"])
            )
            assert old_t is not None
            old_t.status = QueueStatus.CANCELLED
            db.commit()

        appt_3 = client.post(
            "/api/v1/appointments",
            headers=_headers(pat_b_tok),
            json={
                "facility_id": str(world["fac_a_id"]),
                "department_id": str(world["dept_a_id"]),
                "service_id": str(world["svc_a_id"]),
                "provider_id": str(world["prov_a_id"]),
                "scheduled_at": slot_3,
            },
        ).json()

        def _boom(*_args, **_kwargs):
            raise RuntimeError("Simulated SMS outbox DB failure")

        monkeypatch.setattr(queue_service, "enqueue_queue_notification", _boom)
        with pytest.raises(RuntimeError):
            client.patch(
                f"/api/v1/staff/appointments/{appt_3['id']}/check-in",
                headers=_headers(staff_a_tok),
            )

        with app.state.session_factory() as db:
            reloaded = db.get(Appointment, uuid.UUID(appt_3["id"]))
            assert reloaded is not None
            assert reloaded.status == AppointmentStatus.BOOKED
            appt3_tickets = list(
                db.scalars(
                    select(QueueTicket).where(QueueTicket.appointment_id == reloaded.id)
                ).all()
            )
            assert len(appt3_tickets) == 0


def test_auth_rate_limiting_nat_safety_and_proxy_ip_resolution(tmp_path) -> None:
    # Verify X-Forwarded-For cannot be spoofed when peer is untrusted
    trusted = parse_trusted_proxies("10.0.0.10")
    untrusted_req = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/login",
            "headers": Headers({"X-Forwarded-For": "203.0.113.5"}).raw,
            "client": ("198.51.100.7", 50000),
        }
    )
    assert (
        resolve_client_ip(
            untrusted_req, trust_proxy_headers=True, trusted_proxies=trusted
        )
        == "198.51.100.7"
    )

    trusted_req = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/login",
            "headers": Headers({"X-Forwarded-For": "198.51.100.99, 203.0.113.5"}).raw,
            "client": ("10.0.0.10", 50000),
        }
    )
    assert (
        resolve_client_ip(
            trusted_req, trust_proxy_headers=True, trusted_proxies=trusted
        )
        == "203.0.113.5"
    )

    db_file = tmp_path / "ratelimit.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        auth_rate_limit_config=AuthRateLimitConfig(
            enabled=True,
            window_seconds=60,
            login_limit=3,
            register_limit=2,
            refresh_limit=2,
        ),
    )
    with TestClient(app) as client:
        world = _seed_hardening_world(app)
        assert world["patient_a_id"]

        # Register rate limit: 2 allowed, 3rd returns 429
        for i in range(2):
            r = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": f"Rate Patient {i}",
                    "phone_number": f"+25195500010{i}",
                    "password": "PatientPass123",
                    "password_confirm": "PatientPass123",
                },
            )
            assert r.status_code == 201
        r_limit = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Rate Patient 2",
                "phone_number": "+251955000109",
                "password": "PatientPass123",
                "password_confirm": "PatientPass123",
            },
        )
        assert r_limit.status_code == 429
        assert "retry-after" in r_limit.headers

        # Login rate limit: 3 failed attempts on Patient A -> 4th hits 429
        for _ in range(3):
            bad = client.post(
                "/api/v1/auth/login",
                json={"identifier": "+251944000101", "password": "WrongPassword1"},
            )
            assert bad.status_code == 401
        blocked_a = client.post(
            "/api/v1/auth/login",
            json={"identifier": "+251944000101", "password": "WrongPassword1"},
        )
        assert blocked_a.status_code == 429

        # Different user behind same clinic NAT IP can STILL log in cleanly
        tok_b = _login(client, "+251944000102", "PatientPass123")
        refresh_tok = tok_b["refresh_token"]

        # Refresh rate limit: 2 allowed (using rotation / replay), 3rd returns 429
        ref_1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
        assert ref_1.status_code == 200
        ref_2 = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": ref_1.json()["refresh_token"]},
        )
        assert ref_2.status_code == 200
        ref_3 = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": ref_2.json()["refresh_token"]},
        )
        assert ref_3.status_code == 429


def test_sms_missing_vs_saved_preference_consistency(tmp_path) -> None:
    db_file = tmp_path / "sms_prefs.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(app):
        world = _seed_hardening_world(app)
        with app.state.session_factory() as db:
            p_no_pref = db.get(User, world["patient_a_id"])
            p_saved_default = db.get(User, world["patient_b_id"])
            assert p_no_pref is not None and p_saved_default is not None

            # p_saved_default creates default row matching NotificationPreference defaults
            db.add(NotificationPreference(user_id=p_saved_default.id))

            # Both patients receive essential operational + informational notification
            e1 = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=p_no_pref,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Booked 1.",
                idempotency_key="consist:e1",
            )
            i1 = enqueue_notification(
                db,
                notification_type=NotificationType.QUEUE_APPROACHING,
                patient=p_no_pref,
                facility_id=world["fac_a_id"],
                template_id="queue_approaching_en_v1",
                message_body="Approaching 1.",
                idempotency_key="consist:i1",
            )
            e2 = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=p_saved_default,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Booked 2.",
                idempotency_key="consist:e2",
            )
            i2 = enqueue_notification(
                db,
                notification_type=NotificationType.QUEUE_APPROACHING,
                patient=p_saved_default,
                facility_id=world["fac_a_id"],
                template_id="queue_approaching_en_v1",
                message_body="Approaching 2.",
                idempotency_key="consist:i2",
            )
            db.commit()

            provider = MockSmsProvider()
            stats = process_pending_notifications(db, provider, SMSConfig())
            assert stats["submitted"] == 2
            assert stats["cancelled"] == 2

            assert e1 and i1 and e2 and i2
            db.refresh(e1)
            db.refresh(i1)
            db.refresh(e2)
            db.refresh(i2)
            assert e1.status == NotificationStatus.SUBMITTED
            assert e2.status == NotificationStatus.SUBMITTED
            assert i1.status == NotificationStatus.CANCELLED
            assert i2.status == NotificationStatus.CANCELLED
            assert i1.failure_code == "OPTED_OUT_OR_CONSENT_DENIED"

            # Explicit informational opt-in allows QUEUE_APPROACHING
            pref = db.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == p_saved_default.id
                )
            )
            assert pref is not None
            pref.sms_opted_in = True
            pref.allow_informational_sms = True
            i3 = enqueue_notification(
                db,
                notification_type=NotificationType.QUEUE_APPROACHING,
                patient=p_saved_default,
                facility_id=world["fac_a_id"],
                template_id="queue_approaching_en_v1",
                message_body="Approaching opted in.",
                idempotency_key="consist:i3",
            )
            db.commit()
            assert i3 is not None
            stats2 = process_pending_notifications(db, provider, SMSConfig())
            assert stats2["submitted"] == 1
            db.refresh(i3)
            assert i3.status == NotificationStatus.SUBMITTED


def test_account_deactivation_provisioning_and_token_revocation(tmp_path) -> None:
    db_file = tmp_path / "deactivation.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
    )
    with TestClient(app) as client:
        world = _seed_hardening_world(app)
        admin_tok = _login(client, "+251944000001", "AdminPass123")["access_token"]

        # Admin provisions STAFF without explicit password -> receives one-time temporary_password
        created = client.post(
            "/api/v1/admin/users",
            headers=_headers(admin_tok),
            json={
                "full_name": "Provisioned Staff",
                "phone_number": "0944000888",
                "role": "STAFF",
            },
        )
        assert created.status_code == 201, created.text
        created_json = created.json()
        assert created.headers.get("cache-control") == "no-store"
        temp_pw = created_json.get("temporary_password")
        assert temp_pw is not None and len(temp_pw) >= 8
        assert "hashed_password" not in created_json

        # Staff logs in with temporary password, then rotates it via /auth/change-password
        staff_login = _login(client, "+251944000888", temp_pw)
        old_refresh = staff_login["refresh_token"]
        staff_access = staff_login["access_token"]

        changed = client.post(
            "/api/v1/auth/change-password",
            headers=_headers(staff_access),
            json={
                "current_password": temp_pw,
                "new_password": "RotatedStaffPass123",
                "new_password_confirm": "RotatedStaffPass123",
            },
        )
        assert changed.status_code == 200
        # Password change revokes old refresh token
        assert (
            client.post(
                "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
            ).status_code
            == 401
        )

        # Staff signs in again with rotated password
        staff_login_2 = _login(client, "+251944000888", "RotatedStaffPass123")
        active_refresh = staff_login_2["refresh_token"]
        active_access = staff_login_2["access_token"]

        # Admin deactivates account -> active refresh tokens are revoked immediately
        deact = client.patch(
            f"/api/v1/admin/users/{created_json['id']}/status",
            headers=_headers(admin_tok),
            json={"is_active": False},
        )
        assert deact.status_code == 200
        assert deact.json()["is_active"] is False

        with app.state.session_factory() as db:
            unrevoked = list(
                db.scalars(
                    select(RefreshToken).where(
                        RefreshToken.user_id == uuid.UUID(created_json["id"]),
                        RefreshToken.revoked_at.is_(None),
                    )
                ).all()
            )
            assert len(unrevoked) == 0

        # Access token rejected while inactive; old refresh token rejected even if reactivated
        assert (
            client.get("/api/v1/auth/me", headers=_headers(active_access)).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/auth/refresh", json={"refresh_token": active_refresh}
            ).status_code
            == 401
        )

        client.patch(
            f"/api/v1/admin/users/{created_json['id']}/status",
            headers=_headers(admin_tok),
            json={"is_active": True},
        )
        assert (
            client.post(
                "/api/v1/auth/refresh", json={"refresh_token": active_refresh}
            ).status_code
            == 401
        )

        # Admin reset password also revokes refresh tokens and forbids non-admin callers
        fresh = _login(client, "+251944000888", "RotatedStaffPass123")
        assert (
            client.post(
                f"/api/v1/admin/users/{world['patient_a_id']}/reset-password",
                headers=_headers(fresh["access_token"]),
                json={
                    "new_password": "HackedPass123",
                    "new_password_confirm": "HackedPass123",
                },
            ).status_code
            == 403
        )
        reset_ok = client.post(
            f"/api/v1/admin/users/{created_json['id']}/reset-password",
            headers=_headers(admin_tok),
            json={
                "new_password": "AdminResetPass123",
                "new_password_confirm": "AdminResetPass123",
            },
        )
        assert reset_ok.status_code == 200
        assert (
            client.post(
                "/api/v1/auth/refresh", json={"refresh_token": fresh["refresh_token"]}
            ).status_code
            == 401
        )
        _login(client, "+251944000888", "AdminResetPass123")
