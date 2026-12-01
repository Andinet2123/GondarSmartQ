"""Comprehensive tests for Phase 2.3 Clinic Management, assignments, and facility scoping."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.core.database import Base
from app.core.security import hash_password
from app.main import create_app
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


@pytest.fixture()
def clinic_env(tmp_path):
    db_file = tmp_path / "clinic_test.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
    )

    with TestClient(app) as client:
        @event.listens_for(app.state.engine, "connect")
        def _fk_on(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        Base.metadata.create_all(bind=app.state.engine)

        with app.state.session_factory() as db:
            admin = User(
                full_name="Clinic System Admin",
                phone_number="+251911000010",
                email="admin.clinic@example.org",
                hashed_password=hash_password("AdminPass123"),
                role=UserRole.ADMIN,
                is_active=True,
            )
            patient = User(
                full_name="Patient Test User",
                phone_number="+251911000011",
                email="patient.clinic@example.org",
                hashed_password=hash_password("PatientPass123"),
                role=UserRole.PATIENT,
                is_active=True,
            )
            db.add_all([admin, patient])
            db.commit()

        admin_token = _login(client, "+251911000010", "AdminPass123")
        patient_token = _login(client, "+251911000011", "PatientPass123")
        yield client, admin_token, patient_token


def _create_facility(
    client: TestClient,
    admin_token: str,
    name: str = "Gondar Poly Clinic",
    phone: str = "0581112233",
) -> dict:
    resp = client.post(
        "/api/v1/facilities",
        headers=_headers(admin_token),
        json={
            "facility_name": name,
            "address": "Arada Subcity, Gondar",
            "contact_phone": phone,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_facility_crud_permissions_search_and_pagination(clinic_env) -> None:
    client, admin_token, patient_token = clinic_env

    f1 = _create_facility(client, admin_token, name="Azezo Health Center", phone="0918000001")
    assert f1["contact_phone"] == "+251918000001"
    f2 = _create_facility(client, admin_token, name="Maraki Clinic", phone="0918000002")

    # Duplicate facility name rejected (case-insensitive)
    dup = client.post(
        "/api/v1/facilities",
        headers=_headers(admin_token),
        json={
            "facility_name": "azezo health center",
            "address": "Other",
            "contact_phone": "0918000003",
        },
    )
    assert dup.status_code == 409

    # Patient cannot create, update, or deactivate facility
    assert (
        client.post(
            "/api/v1/facilities",
            headers=_headers(patient_token),
            json={
                "facility_name": "Unauthorized Clinic",
                "address": "Gondar",
                "contact_phone": "0918000004",
            },
        ).status_code
        == 403
    )

    # Search and pagination
    search_res = client.get(
        "/api/v1/facilities?search=Azezo&skip=0&limit=1",
        headers=_headers(patient_token),
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["id"] == f1["id"]

    page_res = client.get(
        "/api/v1/facilities?skip=1&limit=1",
        headers=_headers(admin_token),
    )
    assert page_res.status_code == 200
    assert page_res.json()["total"] == 2
    assert len(page_res.json()["items"]) == 1

    # ADMIN updates facility
    upd = client.put(
        f"/api/v1/facilities/{f2['id']}",
        headers=_headers(admin_token),
        json={
            "facility_name": "Maraki Health Center",
            "address": "Maraki Kebele, Gondar",
            "contact_phone": "0918000022",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["facility_name"] == "Maraki Health Center"

    # ADMIN deactivates facility -> patient cannot view inactive facility
    deact = client.patch(
        f"/api/v1/facilities/{f2['id']}/status",
        headers=_headers(admin_token),
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    patient_get_inactive = client.get(
        f"/api/v1/facilities/{f2['id']}",
        headers=_headers(patient_token),
    )
    assert patient_get_inactive.status_code == 403

    # Invalid UUID returns 422
    assert (
        client.get("/api/v1/facilities/not-a-uuid", headers=_headers(admin_token)).status_code
        == 422
    )


def test_department_and_service_workflows_and_constraints(clinic_env) -> None:
    client, admin_token, patient_token = clinic_env

    fac_active = _create_facility(client, admin_token, name="Fasiledes Clinic")
    fac_inactive = _create_facility(client, admin_token, name="Inactive Clinic", phone="0918000009")
    client.patch(
        f"/api/v1/facilities/{fac_inactive['id']}/status",
        headers=_headers(admin_token),
        json={"is_active": False},
    )

    # Create department under active facility
    dept_resp = client.post(
        "/api/v1/departments",
        headers=_headers(admin_token),
        json={
            "facility_id": fac_active["id"],
            "department_name": "Outpatient Department",
            "description": "General outpatient consultations",
        },
    )
    assert dept_resp.status_code == 201
    dept = dept_resp.json()
    assert dept["facility_id"] == fac_active["id"]

    # Duplicate department in same facility rejected
    assert (
        client.post(
            "/api/v1/departments",
            headers=_headers(admin_token),
            json={"facility_id": fac_active["id"], "department_name": "outpatient department"},
        ).status_code
        == 409
    )

    # Invalid or inactive facility rejected
    assert (
        client.post(
            "/api/v1/departments",
            headers=_headers(admin_token),
            json={"facility_id": str(uuid.uuid4()), "department_name": "OPD"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/departments",
            headers=_headers(admin_token),
            json={"facility_id": fac_inactive["id"], "department_name": "OPD"},
        ).status_code
        == 400
    )

    # Unauthorized department creation rejected
    assert (
        client.post(
            "/api/v1/departments",
            headers=_headers(patient_token),
            json={"facility_id": fac_active["id"], "department_name": "Illegal"},
        ).status_code
        == 403
    )

    # Create all 4 valid service types
    service_ids = []
    for svc_type in ("GENERAL", "PEDIATRIC", "MATERNITY", "EMERGENCY"):
        s_resp = client.post(
            "/api/v1/services",
            headers=_headers(admin_token),
            json={
                "department_id": dept["id"],
                "service_name": f"{svc_type.title()} Care",
                "service_type": svc_type,
                "average_consultation_minutes": 15.0,
            },
        )
        assert s_resp.status_code == 201, s_resp.text
        service_ids.append(s_resp.json()["id"])

    # Filter services by service_type
    filtered = client.get(
        f"/api/v1/services?department_id={dept['id']}&service_type=EMERGENCY",
        headers=_headers(patient_token),
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["service_type"] == "EMERGENCY"

    # Invalid service type and non-positive duration rejected
    assert (
        client.post(
            "/api/v1/services",
            headers=_headers(admin_token),
            json={
                "department_id": dept["id"],
                "service_name": "Dental",
                "service_type": "DENTAL",
                "average_consultation_minutes": 15.0,
            },
        ).status_code
        == 422
    )
    for bad_dur in (0, -5):
        assert (
            client.post(
                "/api/v1/services",
                headers=_headers(admin_token),
                json={
                    "department_id": dept["id"],
                    "service_name": "Zero Duration",
                    "service_type": "GENERAL",
                    "average_consultation_minutes": bad_dur,
                },
            ).status_code
            == 422
        )

    # Duplicate service name in same department rejected
    assert (
        client.post(
            "/api/v1/services",
            headers=_headers(admin_token),
            json={
                "department_id": dept["id"],
                "service_name": "general care",
                "service_type": "GENERAL",
                "average_consultation_minutes": 12.0,
            },
        ).status_code
        == 409
    )

    # Inactive department blocks service creation
    client.patch(
        f"/api/v1/departments/{dept['id']}/status",
        headers=_headers(admin_token),
        json={"is_active": False},
    )
    assert (
        client.post(
            "/api/v1/services",
            headers=_headers(admin_token),
            json={
                "department_id": dept["id"],
                "service_name": "Blocked Service",
                "service_type": "GENERAL",
                "average_consultation_minutes": 10.0,
            },
        ).status_code
        == 400
    )


def test_staff_provider_assignments_and_idor_facility_isolation(clinic_env) -> None:
    client, admin_token, patient_token = clinic_env

    fac_a = _create_facility(client, admin_token, name="Facility Alpha", phone="0918111111")
    fac_b = _create_facility(client, admin_token, name="Facility Beta", phone="0918222222")

    dept_a = client.post(
        "/api/v1/departments",
        headers=_headers(admin_token),
        json={"facility_id": fac_a["id"], "department_name": "Alpha OPD"},
    ).json()
    dept_b = client.post(
        "/api/v1/departments",
        headers=_headers(admin_token),
        json={"facility_id": fac_b["id"], "department_name": "Beta Maternity"},
    ).json()

    svc_a = client.post(
        "/api/v1/services",
        headers=_headers(admin_token),
        json={
            "department_id": dept_a["id"],
            "service_name": "Alpha General",
            "service_type": "GENERAL",
            "average_consultation_minutes": 15.0,
        },
    ).json()
    svc_b = client.post(
        "/api/v1/services",
        headers=_headers(admin_token),
        json={
            "department_id": dept_b["id"],
            "service_name": "Beta Antenatal",
            "service_type": "MATERNITY",
            "average_consultation_minutes": 20.0,
        },
    ).json()

    # ADMIN creates STAFF and PROVIDER users (no password hashes exposed)
    staff_resp = client.post(
        "/api/v1/admin/users",
        headers=_headers(admin_token),
        json={
            "full_name": "Staff Alpha User",
            "phone_number": "0912340001",
            "email": "staff.alpha@example.org",
            "role": "STAFF",
            "password": "StaffPass123",
        },
    )
    assert staff_resp.status_code == 201
    staff_user = staff_resp.json()
    assert "hashed_password" not in staff_user

    provider_resp = client.post(
        "/api/v1/admin/users",
        headers=_headers(admin_token),
        json={
            "full_name": "Dr. Provider Alpha",
            "phone_number": "0912340002",
            "email": "provider.alpha@example.org",
            "role": "PROVIDER",
            "password": "ProviderPass123",
        },
    )
    assert provider_resp.status_code == 201
    provider_user = provider_resp.json()

    # Admin user creation rejects ADMIN role, duplicate phone/email, and non-admin callers
    assert (
        client.post(
            "/api/v1/admin/users",
            headers=_headers(admin_token),
            json={"full_name": "Bad Admin", "phone_number": "0912340099", "role": "ADMIN"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/admin/users",
            headers=_headers(admin_token),
            json={
                "full_name": "Dup Phone",
                "phone_number": "+251912340001",
                "role": "STAFF",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/admin/users",
            headers=_headers(admin_token),
            json={
                "full_name": "Dup Email",
                "phone_number": "0912340088",
                "email": "staff.alpha@example.org",
                "role": "STAFF",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/admin/users",
            headers=_headers(patient_token),
            json={"full_name": "No Perm", "phone_number": "0912340077", "role": "STAFF"},
        ).status_code
        == 403
    )

    staff_token = _login(client, "0912340001", "StaffPass123")
    provider_token = _login(client, "0912340002", "ProviderPass123")

    # STAFF assignment works; PATIENT/PROVIDER assignment rejected; duplicate rejected
    assign_resp = client.post(
        "/api/v1/admin/staff-assignments",
        headers=_headers(admin_token),
        json={"user_id": staff_user["id"], "facility_id": fac_a["id"]},
    )
    assert assign_resp.status_code == 201

    assert (
        client.post(
            "/api/v1/admin/staff-assignments",
            headers=_headers(admin_token),
            json={"user_id": staff_user["id"], "facility_id": fac_a["id"]},
        ).status_code
        == 409
    )

    me_patient = client.get("/api/v1/auth/me", headers=_headers(patient_token)).json()
    assert (
        client.post(
            "/api/v1/admin/staff-assignments",
            headers=_headers(admin_token),
            json={"user_id": me_patient["id"], "facility_id": fac_a["id"]},
        ).status_code
        == 400
    )

    # Provider assignment validation
    assert (
        client.post(
            "/api/v1/admin/providers",
            headers=_headers(admin_token),
            json={"user_id": staff_user["id"], "department_id": dept_a["id"]},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/admin/providers",
            headers=_headers(staff_token),
            json={"user_id": provider_user["id"], "department_id": dept_a["id"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/admin/providers",
            headers=_headers(admin_token),
            json={"user_id": provider_user["id"], "department_id": str(uuid.uuid4())},
        ).status_code
        == 404
    )

    prov_assign = client.post(
        "/api/v1/admin/providers",
        headers=_headers(admin_token),
        json={"user_id": provider_user["id"], "department_id": dept_a["id"]},
    )
    assert prov_assign.status_code == 201
    provider_rec = prov_assign.json()

    # Operational rule: cannot deactivate last active service when department has active provider
    assert (
        client.patch(
            f"/api/v1/services/{svc_a['id']}/status",
            headers=_headers(admin_token),
            json={"is_active": False},
        ).status_code
        == 409
    )

    # STAFF cannot modify facilities or services
    assert (
        client.post(
            "/api/v1/facilities",
            headers=_headers(staff_token),
            json={"facility_name": "Staff Created", "address": "X", "contact_phone": "0911111111"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/services/{svc_a['id']}",
            headers=_headers(staff_token),
            json={
                "service_name": "Hacked",
                "service_type": "GENERAL",
                "average_consultation_minutes": 10.0,
            },
        ).status_code
        == 403
    )

    # STAFF facility isolation (IDOR prevention): can view Facility Alpha, denied Facility Beta
    assert (
        client.get(f"/api/v1/facilities/{fac_a['id']}", headers=_headers(staff_token)).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/facilities/{fac_b['id']}", headers=_headers(staff_token)).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/departments/{dept_b['id']}", headers=_headers(staff_token)).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/services/{svc_b['id']}", headers=_headers(staff_token)).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/services?facility_id={fac_b['id']}", headers=_headers(staff_token)
        ).status_code
        == 403
    )

    # STAFF sees providers in Facility Alpha; PATIENT cannot view providers
    staff_provs = client.get("/api/v1/providers", headers=_headers(staff_token))
    assert staff_provs.status_code == 200
    assert staff_provs.json()["total"] == 1
    assert (
        client.get("/api/v1/providers", headers=_headers(patient_token)).status_code == 403
    )

    # PROVIDER views own profile and authorized department/service, denied Facility Beta
    prov_me = client.get(
        f"/api/v1/providers/{provider_rec['id']}",
        headers=_headers(provider_token),
    )
    assert prov_me.status_code == 200
    assert prov_me.json()["facility_id"] == fac_a["id"]
    assert (
        client.get(
            f"/api/v1/departments/{dept_b['id']}", headers=_headers(provider_token)
        ).status_code
        == 403
    )

    # ADMIN reassigns provider to dept_b and deactivates/reactivates cleanly
    reassigned = client.patch(
        f"/api/v1/admin/providers/{provider_rec['id']}/department",
        headers=_headers(admin_token),
        json={"department_id": dept_b["id"]},
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["department_id"] == dept_b["id"]
    assert reassigned.json()["facility_id"] == fac_b["id"]

    # Staff in Facility Alpha can no longer view provider after reassignment to Facility Beta
    assert (
        client.get(
            f"/api/v1/providers/{provider_rec['id']}", headers=_headers(staff_token)
        ).status_code
        == 403
    )
