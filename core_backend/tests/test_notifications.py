"""Comprehensive tests for Phase 2.6 SMS Notification Fallback Module."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.core.config import Settings
from app.core.database import Base
from app.core.datetime_utils import CLINIC_TIMEZONE, clinic_now, utc_now
from app.core.security import hash_password
from app.main import create_app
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
from app.models.service import Service, ServiceType
from app.models.staff_assignment import StaffFacilityAssignment
from app.models.user import User, UserRole
from app.services.notifications.future_http_provider import (
    FutureEthiopianSmsAdapter,
    RealSmsAdapterConfig,
    SmsConfigurationError,
)
from app.services.notifications.mock_provider import MockSmsProvider
from app.services.notifications.phone_utils import (
    InvalidSmsRecipientError,
    mask_phone_number,
    validate_ethiopian_mobile_e164,
)
from app.services.notifications.provider_factory import SMSConfig, build_sms_provider
from app.services.notifications.sms_service import (
    enqueue_notification,
    process_pending_notifications,
)
from app.services.notifications.templates import (
    format_queue_checkin_text,
    render_sms_template,
)
from app.workers.notification_worker import run_worker_once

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


def _build_sms_env(tmp_path, *, near_turn_threshold: int = 2):
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "notifications_test.db"
    return create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        sms_near_turn_threshold=near_turn_threshold,
    )


def _seed_world(app):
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
            full_name="SMS Admin",
            phone_number="+251933000001",
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        staff_a = User(
            full_name="SMS Staff A",
            phone_number="+251933000002",
            hashed_password=hash_password("StaffPass123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        staff_b = User(
            full_name="SMS Staff B",
            phone_number="+251933000003",
            hashed_password=hash_password("StaffPass123"),
            role=UserRole.STAFF,
            is_active=True,
        )
        prov_user_a = User(
            full_name="Dr. SMS A",
            phone_number="+251933000004",
            hashed_password=hash_password("ProviderPass123"),
            role=UserRole.PROVIDER,
            is_active=True,
        )
        prov_user_b = User(
            full_name="Dr. SMS B",
            phone_number="+251933000005",
            hashed_password=hash_password("ProviderPass123"),
            role=UserRole.PROVIDER,
            is_active=True,
        )
        patients = [
            User(
                full_name=f"SMS Patient {i}",
                phone_number=f"+25193300010{i}",
                hashed_password=hash_password("PatientPass123"),
                role=UserRole.PATIENT,
                is_active=True,
            )
            for i in range(1, 6)
        ]
        landline_patient = User(
            full_name="Landline Patient",
            phone_number="+251581110099",
            hashed_password=hash_password("PatientPass123"),
            role=UserRole.PATIENT,
            is_active=True,
        )
        db.add_all(
            [admin, staff_a, staff_b, prov_user_a, prov_user_b, landline_patient, *patients]
        )
        db.flush()

        fac_a = Facility(
            facility_name="Gondar Facility A",
            address="Gondar",
            contact_phone="+251581110001",
            is_active=True,
        )
        fac_b = Facility(
            facility_name="Gondar Facility B",
            address="Gondar",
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

        dept_a = Department(facility_id=fac_a.id, department_name="OPD A", is_active=True)
        dept_b = Department(facility_id=fac_b.id, department_name="OPD B", is_active=True)
        db.add_all([dept_a, dept_b])
        db.flush()

        svc_a = Service(
            department_id=dept_a.id,
            service_name="General OPD",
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
        svc_b = Service(
            department_id=dept_b.id,
            service_name="Pediatric OPD B",
            service_type=ServiceType.PEDIATRIC,
            average_consultation_minutes=15.0,
            is_active=True,
        )
        db.add_all([svc_a, svc_emg, svc_b])
        db.flush()

        prov_a = Provider(user_id=prov_user_a.id, department_id=dept_a.id, is_active=True)
        prov_b = Provider(user_id=prov_user_b.id, department_id=dept_b.id, is_active=True)
        db.add_all([prov_a, prov_b])
        db.flush()

        # Weekly schedule covering all 7 days so booking/rescheduling on any day succeeds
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
            db.add(
                ProviderSchedule(
                    provider_id=prov_b.id,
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
            "prov_b_id": prov_b.id,
            "fac_a_id": fac_a.id,
            "fac_b_id": fac_b.id,
            "dept_a_id": dept_a.id,
            "dept_b_id": dept_b.id,
            "svc_a_id": svc_a.id,
            "svc_emg_id": svc_emg.id,
            "svc_b_id": svc_b.id,
            "patient_ids": [p.id for p in patients],
            "landline_patient_id": landline_patient.id,
        }


def test_ethiopian_mobile_validation_and_masking() -> None:
    assert validate_ethiopian_mobile_e164("0911223344") == "+251911223344"
    assert validate_ethiopian_mobile_e164("+251911223344") == "+251911223344"
    assert validate_ethiopian_mobile_e164("0712345678") == "+251712345678"
    assert validate_ethiopian_mobile_e164("+251712345678") == "+251712345678"

    for invalid in ("0581110011", "+251581110011", "0115510000", "+251115510000", "abc", "09123"):
        with pytest.raises(InvalidSmsRecipientError):
            validate_ethiopian_mobile_e164(invalid)

    masked = mask_phone_number("+251911223344")
    assert masked == "+2519****344"
    assert "11223" not in masked


def test_templates_are_concise_and_privacy_safe() -> None:
    _, booked_msg = render_sms_template(
        NotificationType.APPOINTMENT_BOOKED,
        date="2026-12-01",
        time="09:00",
        reference="GSQ-20261201-ABC123",
    )
    assert "GSQ-20261201-ABC123" in booked_msg
    assert len(booked_msg) <= 160

    checkin_msg = format_queue_checkin_text(
        ticket_number="GEN-20261201-001-AAA",
        estimated_minutes=14.6,
        is_emergency=False,
    )
    assert "Your estimated waiting time is 15 minutes." in checkin_msg
    assert "This estimate may change." in checkin_msg

    emergency_msg = format_queue_checkin_text(
        ticket_number="EMG-20261201-001-BBB",
        estimated_minutes=5.0,
        is_emergency=True,
    )
    assert "emergency" in emergency_msg.lower()
    assert "guaranteed" not in emergency_msg.lower()


def test_real_provider_config_validation_and_safe_failure() -> None:
    with pytest.raises(ValueError):
        Settings(
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key=TEST_JWT_SECRET,
            sms_provider="ethio_telecom",
            sms_enabled=True,
            sms_mock_mode=False,
            sms_api_base_url="",
            sms_api_key="",
            sms_sender_id="",
        )

    with pytest.raises(SmsConfigurationError):
        build_sms_provider(
            SMSConfig(
                provider="ethio_telecom",
                enabled=True,
                mock_mode=False,
                api_base_url="",
                api_key="",
                sender_id="",
            )
        )

    adapter = FutureEthiopianSmsAdapter(
        RealSmsAdapterConfig(
            provider_name="ethio_telecom",
            api_base_url="https://sms.example.invalid",
            api_key="dummy-key",
            sender_id="GondarSmartQ",
        )
    )
    result = adapter.send_sms(
        "+251911223344",
        "Test message",
        idempotency_key="test:adapter:1",
    )
    assert result.accepted is False
    assert result.temporary_failure is False
    assert result.error_code == "PROVIDER_NOT_IMPLEMENTED"


def test_mock_provider_modes_and_outbox_retries_and_stale_recovery(tmp_path) -> None:
    app = _build_sms_env(tmp_path)
    with TestClient(app):
        world = _seed_world(app)
        with app.state.session_factory() as db:
            patient = db.get(User, world["patient_ids"][0])
            assert patient is not None

            # Idempotent enqueue prevents duplicates
            first = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=patient,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Your GondarSmartQ appointment is booked.",
                idempotency_key="idem:dup:1",
                max_attempts=3,
            )
            second = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=patient,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Your GondarSmartQ appointment is booked.",
                idempotency_key="idem:dup:1",
                max_attempts=3,
            )
            db.commit()
            assert first is not None and second is not None and first.id == second.id

            # Permanent failure after temporary retries exhausted
            temp_provider = MockSmsProvider(mode="temporary_failure")
            cfg = SMSConfig(enabled=True, mock_mode=True, worker_stale_seconds=60)
            t0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
            stats1 = process_pending_notifications(
                db, temp_provider, cfg, base_backoff_seconds=30, now_override=t0
            )
            assert stats1["retried"] == 1
            notif = db.get(Notification, first.id)
            assert notif is not None
            assert notif.status == NotificationStatus.PENDING
            assert notif.attempt_count == 1
            assert notif.next_retry_at is not None

            # Attempt 2 still temporary failure -> backoff 60s
            t1 = t0 + timedelta(seconds=31)
            stats2 = process_pending_notifications(
                db, temp_provider, cfg, base_backoff_seconds=30, now_override=t1
            )
            assert stats2["retried"] == 1
            db.refresh(notif)
            assert notif.attempt_count == 2

            # Attempt 3 temporary failure -> max_attempts=3 -> FAILED
            t2 = t1 + timedelta(seconds=61)
            stats3 = process_pending_notifications(
                db, temp_provider, cfg, base_backoff_seconds=30, now_override=t2
            )
            assert stats3["failed"] == 1
            db.refresh(notif)
            assert notif.status == NotificationStatus.FAILED
            assert notif.attempt_count == 3

            # Immediate permanent rejection -> FAILED on attempt 1
            rejected = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_CANCELLED,
                patient=patient,
                facility_id=world["fac_a_id"],
                template_id="appt_cancelled_en_v1",
                message_body="Cancelled.",
                idempotency_key="idem:reject:1",
                max_attempts=3,
            )
            db.commit()
            assert rejected is not None
            rej_stats = process_pending_notifications(
                db, MockSmsProvider(mode="rejected"), cfg
            )
            assert rej_stats["failed"] == 1
            db.refresh(rejected)
            assert rejected.status == NotificationStatus.FAILED
            assert rejected.attempt_count == 1
            assert rejected.failure_code == "MOCK_PROVIDER_REJECTED"

            # Stale PROCESSING lock recovery followed by mock success
            stuck = enqueue_notification(
                db,
                notification_type=NotificationType.QUEUE_CALLED,
                patient=patient,
                facility_id=world["fac_a_id"],
                template_id="queue_called_en_v1",
                message_body="Ticket is now called.",
                idempotency_key="idem:stale:1",
                max_attempts=3,
            )
            assert stuck is not None
            stuck.status = NotificationStatus.PROCESSING
            stuck.processing_started_at = utc_now() - timedelta(minutes=10)
            stuck.attempt_count = 1
            db.commit()

            ok_provider = MockSmsProvider(mode="success")
            rec_stats = process_pending_notifications(db, ok_provider, cfg)
            assert rec_stats["recovered"] == 1
            assert rec_stats["submitted"] == 1
            db.refresh(stuck)
            assert stuck.status == NotificationStatus.SUBMITTED
            assert stuck.provider_name == "mock"
            assert stuck.provider_message_ref is not None
            assert stuck.provider_message_ref.startswith("mock-")
            assert len(ok_provider.sent_messages) == 1

            # Running worker again sends 0 duplicates
            again = run_worker_once(app.state.session_factory, ok_provider, cfg)
            assert again["claimed"] == 0
            assert len(ok_provider.sent_messages) == 1


def test_quiet_hours_and_patient_preferences_and_landline_safety(tmp_path) -> None:
    app = _build_sms_env(tmp_path)
    with TestClient(app) as client:
        world = _seed_world(app)
        p1_token = _login(client, "+251933000101", "PatientPass123")
        p2_token = _login(client, "+251933000102", "PatientPass123")

        # Cannot enable opt-in and opt-out simultaneously
        bad_pref = client.put(
            "/api/v1/notifications/my/preferences",
            headers=_headers(p1_token),
            json={
                "sms_opted_in": True,
                "sms_opted_out": True,
                "allow_essential_operational_sms": True,
                "allow_informational_sms": True,
                "quiet_hours_enabled": False,
            },
        )
        assert bad_pref.status_code == 422

        # Patient 1 opts out completely
        opt_out_resp = client.put(
            "/api/v1/notifications/my/preferences",
            headers=_headers(p1_token),
            json={
                "sms_opted_in": False,
                "sms_opted_out": True,
                "allow_essential_operational_sms": True,
                "allow_informational_sms": True,
                "quiet_hours_enabled": False,
            },
        )
        assert opt_out_resp.status_code == 200
        assert opt_out_resp.json()["sms_opted_out"] is True
        assert opt_out_resp.json()["allow_essential_operational_sms"] is False

        # Patient 2 enables quiet hours, essential SMS only (no informational)
        p2_pref_resp = client.put(
            "/api/v1/notifications/my/preferences",
            headers=_headers(p2_token),
            json={
                "sms_opted_in": False,
                "sms_opted_out": False,
                "allow_essential_operational_sms": True,
                "allow_informational_sms": False,
                "quiet_hours_enabled": True,
            },
        )
        assert p2_pref_resp.status_code == 200

        with app.state.session_factory() as db:
            p1 = db.get(User, world["patient_ids"][0])
            p2 = db.get(User, world["patient_ids"][1])
            landline = db.get(User, world["landline_patient_id"])
            assert p1 is not None and p2 is not None and landline is not None

            # Landline patient records INVALID_MOBILE_NUMBER instead of raising
            n_landline = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=landline,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Booked.",
                idempotency_key="pref:landline:1",
            )
            # P1 opted out -> will become CANCELLED
            n_p1 = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=p1,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Booked.",
                idempotency_key="pref:p1:1",
            )
            # P2 informational without opt-in -> CANCELLED
            n_p2_info = enqueue_notification(
                db,
                notification_type=NotificationType.QUEUE_APPROACHING,
                patient=p2,
                facility_id=world["fac_a_id"],
                template_id="queue_approaching_en_v1",
                message_body="Approaching.",
                idempotency_key="pref:p2:info",
            )
            # P2 essential during quiet hours (22:30 clinic time) -> deferred
            n_p2_appt = enqueue_notification(
                db,
                notification_type=NotificationType.APPOINTMENT_BOOKED,
                patient=p2,
                facility_id=world["fac_a_id"],
                template_id="appt_booked_en_v1",
                message_body="Booked.",
                idempotency_key="pref:p2:appt",
            )
            # P2 urgent QUEUE_CALLED bypasses quiet hours
            n_p2_called = enqueue_notification(
                db,
                notification_type=NotificationType.QUEUE_CALLED,
                patient=p2,
                facility_id=world["fac_a_id"],
                template_id="queue_called_en_v1",
                message_body="Ticket called.",
                idempotency_key="pref:p2:called",
            )
            db.commit()

            assert n_landline is not None and n_landline.status == NotificationStatus.FAILED
            assert n_landline.failure_code == "INVALID_MOBILE_NUMBER"

            late_night_utc = datetime(2026, 12, 1, 22, 30, tzinfo=CLINIC_TIMEZONE).astimezone(
                timezone.utc
            )
            mock = MockSmsProvider()
            cfg = SMSConfig(
                enabled=True,
                mock_mode=True,
                quiet_hours_enabled=True,
                quiet_hours_start=21,
                quiet_hours_end=7,
            )
            stats = process_pending_notifications(
                db, mock, cfg, now_override=late_night_utc
            )
            assert stats["cancelled"] == 2  # p1 opted out + p2 informational denied
            assert stats["deferred_quiet_hours"] == 1  # p2 appointment booked
            assert stats["submitted"] == 1  # p2 urgent queue called
            assert len(mock.sent_messages) == 1

            assert n_p1 is not None and n_p2_info is not None and n_p2_appt is not None and n_p2_called is not None
            db.refresh(n_p1)
            db.refresh(n_p2_info)
            db.refresh(n_p2_appt)
            db.refresh(n_p2_called)
            assert n_p1.status == NotificationStatus.CANCELLED
            assert n_p2_info.status == NotificationStatus.CANCELLED
            assert n_p2_appt.status == NotificationStatus.PENDING
            assert n_p2_appt.attempt_count == 0
            assert n_p2_appt.next_retry_at is not None
            assert n_p2_called.status == NotificationStatus.SUBMITTED


def test_end_to_end_appointment_and_queue_notifications_and_idor(tmp_path) -> None:
    app = _build_sms_env(tmp_path, near_turn_threshold=2)
    with TestClient(app) as client:
        world = _seed_world(app)
        admin_token = _login(client, "+251933000001", "AdminPass123")
        staff_a_token = _login(client, "+251933000002", "StaffPass123")
        staff_b_token = _login(client, "+251933000003", "StaffPass123")
        p1_token = _login(client, "+251933000101", "PatientPass123")
        p2_token = _login(client, "+251933000102", "PatientPass123")
        p3_token = _login(client, "+251933000103", "PatientPass123")
        p4_token = _login(client, "+251933000104", "PatientPass123")
        p5_token = _login(client, "+251933000105", "PatientPass123")

        # Book appointment for Patient 1 within check-in window (tomorrow vs 2h ahead)
        now_local = clinic_now().replace(second=0, microsecond=0)
        if now_local.hour < 15 and now_local.hour >= 8:
            slot_1 = (now_local + timedelta(minutes=30)).replace(minute=30 if now_local.minute < 30 else 0)
            if slot_1 <= now_local:
                slot_1 += timedelta(hours=1)
        else:
            tomorrow = (now_local + timedelta(days=1)).date()
            slot_1 = datetime.combine(tomorrow, time(9, 0), tzinfo=CLINIC_TIMEZONE)

        slot_2 = slot_1 + timedelta(minutes=30)

        # Separate advance booking for lifecycle confirm/reschedule/cancel test (always future tomorrow)
        tomorrow_date = (now_local + timedelta(days=1)).date()
        future_a = datetime.combine(tomorrow_date, time(10, 0), tzinfo=CLINIC_TIMEZONE)
        future_b = datetime.combine(tomorrow_date, time(10, 30), tzinfo=CLINIC_TIMEZONE)

        book_life = client.post(
            "/api/v1/appointments",
            headers=_headers(p1_token),
            json={
                "facility_id": str(world["fac_a_id"]),
                "department_id": str(world["dept_a_id"]),
                "service_id": str(world["svc_a_id"]),
                "provider_id": str(world["prov_a_id"]),
                "scheduled_at": future_a.isoformat(),
            },
        )
        assert book_life.status_code == 201, book_life.text
        appt_life_id = book_life.json()["id"]

        conf = client.patch(
            f"/api/v1/staff/appointments/{appt_life_id}/confirm",
            headers=_headers(staff_a_token),
        )
        assert conf.status_code == 200

        resched = client.post(
            f"/api/v1/appointments/{appt_life_id}/reschedule",
            headers=_headers(p1_token),
            json={"scheduled_at": future_b.isoformat(), "reason": "Later morning"},
        )
        assert resched.status_code == 200

        canc = client.post(
            f"/api/v1/appointments/{appt_life_id}/cancel",
            headers=_headers(p1_token),
            json={"cancellation_reason": "Cannot attend"},
        )
        assert canc.status_code == 200

        p1_notifs = client.get("/api/v1/notifications/my", headers=_headers(p1_token))
        assert p1_notifs.status_code == 200
        p1_types = [item["notification_type"] for item in p1_notifs.json()["items"]]
        assert set(p1_types) == {
            "APPOINTMENT_BOOKED",
            "APPOINTMENT_CONFIRMED",
            "APPOINTMENT_RESCHEDULED",
            "APPOINTMENT_CANCELLED",
        }

        # Book Facility B appointment for Patient 5 so Staff A/B scoping can be verified
        book_b = client.post(
            "/api/v1/appointments",
            headers=_headers(p5_token),
            json={
                "facility_id": str(world["fac_b_id"]),
                "department_id": str(world["dept_b_id"]),
                "service_id": str(world["svc_b_id"]),
                "provider_id": str(world["prov_b_id"]),
                "scheduled_at": future_a.isoformat(),
            },
        )
        assert book_b.status_code == 201

        # Authorization & IDOR checks
        assert (
            client.get("/api/v1/admin/notifications", headers=_headers(p1_token)).status_code
            == 403
        )
        # Patient 2 cannot see Patient 1's notifications
        p2_notifs = client.get("/api/v1/notifications/my", headers=_headers(p2_token)).json()
        assert p2_notifs["total"] == 0

        # Staff A sees Facility A notifications, forbidden from Facility B
        staff_a_list = client.get("/api/v1/admin/notifications", headers=_headers(staff_a_token))
        assert staff_a_list.status_code == 200
        assert all(
            item["facility_id"] == str(world["fac_a_id"])
            for item in staff_a_list.json()["items"]
        )
        assert (
            client.get(
                f"/api/v1/admin/notifications?facility_id={world['fac_b_id']}",
                headers=_headers(staff_a_token),
            ).status_code
            == 403
        )
        staff_b_list = client.get(
            "/api/v1/admin/notifications", headers=_headers(staff_b_token)
        ).json()
        assert staff_b_list["total"] == 1
        fac_b_notif_id = staff_b_list["items"][0]["id"]
        assert (
            client.get(
                f"/api/v1/admin/notifications/{fac_b_notif_id}",
                headers=_headers(staff_a_token),
            ).status_code
            == 403
        )
        assert (
            client.get("/api/v1/admin/notifications", headers=_headers(admin_token)).json()["total"]
            == 5
        )

        # Queue walk-in flow for threshold=2 & anti-duplicate near-turn checks
        # Register 5 walk-in patients sequentially: P1..P5 in svc_a
        ticket_ids: list[str] = []
        for idx in range(1, 6):
            wi = client.post(
                "/api/v1/staff/queue/walk-ins",
                headers=_headers(staff_a_token),
                json={
                    "facility_id": str(world["fac_a_id"]),
                    "department_id": str(world["dept_a_id"]),
                    "service_id": str(world["svc_a_id"]),
                    "patient_phone": f"+25193300010{idx}",
                    "priority": "NORMAL",
                },
            )
            assert wi.status_code == 201, wi.text
            ticket_ids.append(wi.json()["id"])

        # Repeated patient position polling must NOT generate extra notifications
        for tok in (p1_token, p2_token, p3_token, p4_token):
            pos = client.get("/api/v1/queue/my/position", headers=_headers(tok))
            assert pos.status_code == 200
            pos_again = client.get("/api/v1/queue/my/position", headers=_headers(tok))
            assert pos_again.status_code == 200

        with app.state.session_factory() as db:
            approaching_before_call = list(
                db.scalars(
                    select(Notification).where(
                        Notification.notification_type == NotificationType.QUEUE_APPROACHING
                    )
                ).all()
            )
            assert len(approaching_before_call) == 0

        # Call next (P1 called): remaining WAITING are P2(ahead=0), P3(ahead=1), P4(ahead=2), P5(ahead=3)
        c1 = client.post("/api/v1/staff/queue/call-next", headers=_headers(staff_a_token), json={})
        assert c1.status_code == 200
        assert c1.json()["id"] == ticket_ids[0]

        with app.state.session_factory() as db:
            called_notifs = list(
                db.scalars(
                    select(Notification).where(
                        Notification.notification_type == NotificationType.QUEUE_CALLED
                    )
                ).all()
            )
            assert len(called_notifs) == 1
            assert str(called_notifs[0].queue_ticket_id) == ticket_ids[0]

            approaching = list(
                db.scalars(
                    select(Notification).where(
                        Notification.notification_type == NotificationType.QUEUE_APPROACHING
                    )
                ).all()
            )
            approaching_tickets = {str(n.queue_ticket_id) for n in approaching}
            # P2(0), P3(1), P4(2) are within threshold=2; P5(3) is NOT yet notified
            assert approaching_tickets == {ticket_ids[1], ticket_ids[2], ticket_ids[3]}

        # Call next again (P2 called): P5 enters threshold (ahead=2), P3/P4 NOT duplicated
        c2 = client.post("/api/v1/staff/queue/call-next", headers=_headers(staff_a_token), json={})
        assert c2.status_code == 200
        assert c2.json()["id"] == ticket_ids[1]

        with app.state.session_factory() as db:
            approaching_after = list(
                db.scalars(
                    select(Notification).where(
                        Notification.notification_type == NotificationType.QUEUE_APPROACHING
                    )
                ).all()
            )
            assert len(approaching_after) == 4
            assert {str(n.queue_ticket_id) for n in approaching_after} == {
                ticket_ids[1],
                ticket_ids[2],
                ticket_ids[3],
                ticket_ids[4],
            }

        # Run worker once in mock mode: submits essential operational SMS without sending real ones;
        # QUEUE_APPROACHING is cancelled by default until patients opt in to informational SMS.
        provider = MockSmsProvider()
        stats = run_worker_once(app.state.session_factory, provider, SMSConfig())
        assert stats["submitted"] > 0
        assert stats["cancelled"] == 4
        assert stats["failed"] == 0

        # Ensure OpenAPI exposes no arbitrary public send-SMS endpoint or secret field
        openapi = client.get("/openapi.json").json()
        assert "/api/v1/notifications/send" not in openapi["paths"]
        assert "api_key" not in str(openapi)
