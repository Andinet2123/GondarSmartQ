"""Role-based access control (RBAC) and patient data ownership tests."""

from __future__ import annotations

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.core.database import Base
from app.core.dependencies import require_roles
from app.core.security import hash_password
from app.main import create_app
from app.models.user import User, UserRole

TEST_JWT_SECRET = "test-only-super-long-jwt-secret-key-32plus-chars"


@pytest.fixture()
def rbac_env(tmp_path):
    db_file = tmp_path / "rbac_test.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
    )

    @app.get("/_test/patient-area")
    def _patient_area(user: User = Depends(require_roles(UserRole.PATIENT))):
        return {"role": user.role.value}

    @app.get("/_test/staff-area")
    def _staff_area(user: User = Depends(require_roles(UserRole.STAFF))):
        return {"role": user.role.value}

    @app.get("/_test/provider-area")
    def _provider_area(user: User = Depends(require_roles(UserRole.PROVIDER))):
        return {"role": user.role.value}

    @app.get("/_test/admin-area")
    def _admin_area(user: User = Depends(require_roles(UserRole.ADMIN))):
        return {"role": user.role.value}

    with TestClient(app) as client:
        Base.metadata.create_all(bind=app.state.engine)
        tokens: dict[str, str] = {}
        user_ids: dict[str, str] = {}
        with app.state.session_factory() as db:
            specs = [
                ("patient_a", "+251911000001", UserRole.PATIENT),
                ("patient_b", "+251911000002", UserRole.PATIENT),
                ("staff", "+251911000003", UserRole.STAFF),
                ("provider", "+251911000004", UserRole.PROVIDER),
                ("admin", "+251911000005", UserRole.ADMIN),
            ]
            for label, phone, role in specs:
                user = User(
                    full_name=f"Test {label}",
                    phone_number=phone,
                    email=f"{label}@example.org",
                    hashed_password=hash_password("RoleTest123"),
                    role=role,
                    is_active=True,
                )
                db.add(user)
            db.commit()

        for label, phone, _ in specs:
            login_resp = client.post(
                "/api/v1/auth/login",
                json={"identifier": phone, "password": "RoleTest123"},
            )
            assert login_resp.status_code == 200
            body = login_resp.json()
            tokens[label] = body["access_token"]
            user_ids[label] = body["user"]["id"]

        yield client, tokens, user_ids


@pytest.mark.parametrize(
    "endpoint,allowed_actor,forbidden_actors",
    [
        ("/_test/patient-area", "patient_a", ["staff", "provider", "admin"]),
        ("/_test/staff-area", "staff", ["patient_a", "provider", "admin"]),
        ("/_test/provider-area", "provider", ["patient_a", "staff", "admin"]),
        ("/_test/admin-area", "admin", ["patient_a", "staff", "provider"]),
    ],
)
def test_role_authorization_matrix(
    rbac_env, endpoint: str, allowed_actor: str, forbidden_actors: list[str]
) -> None:
    client, tokens, _ = rbac_env
    ok = client.get(endpoint, headers={"Authorization": f"Bearer {tokens[allowed_actor]}"})
    assert ok.status_code == 200

    for actor in forbidden_actors:
        denied = client.get(endpoint, headers={"Authorization": f"Bearer {tokens[actor]}"})
        assert denied.status_code == 403


def test_patient_cannot_access_another_patients_private_profile(rbac_env) -> None:
    client, tokens, user_ids = rbac_env

    own = client.get(
        f"/api/v1/users/{user_ids['patient_a']}",
        headers={"Authorization": f"Bearer {tokens['patient_a']}"},
    )
    assert own.status_code == 200
    assert own.json()["id"] == user_ids["patient_a"]
    assert "hashed_password" not in own.json()

    other = client.get(
        f"/api/v1/users/{user_ids['patient_b']}",
        headers={"Authorization": f"Bearer {tokens['patient_a']}"},
    )
    assert other.status_code == 403

    admin_view = client.get(
        f"/api/v1/users/{user_ids['patient_b']}",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert admin_view.status_code == 200
