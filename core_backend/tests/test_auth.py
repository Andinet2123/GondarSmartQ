"""Security tests for registration, Argon2id hashing, JWT lifecycle, refresh rotation, and logout."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import Base
from app.core.security import hash_password, hash_refresh_token, verify_password
from app.main import create_app
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole

TEST_JWT_SECRET = "test-only-super-long-jwt-secret-key-32plus-chars"


@pytest.fixture()
def auth_client(tmp_path):
    db_file = tmp_path / "auth_test.db"
    app = create_app(
        database_url=f"sqlite+pysqlite:///{db_file}",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
    )
    with TestClient(app) as client:
        Base.metadata.create_all(bind=app.state.engine)
        yield client, app


def _register_sample_patient(
    client: TestClient,
    *,
    full_name: str = "Abebe Bikila Test",
    phone_number: str = "0911223344",
    email: str | None = "abebe.test@example.org",
    password: str = "TestPass123",
):
    payload = {
        "full_name": full_name,
        "phone_number": phone_number,
        "password": password,
        "password_confirm": password,
    }
    if email is not None:
        payload["email"] = email
    return client.post("/api/v1/auth/register", json=payload)


def test_successful_patient_registration_and_hash_not_exposed(auth_client) -> None:
    client, app = auth_client
    resp = _register_sample_patient(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["full_name"] == "Abebe Bikila Test"
    assert body["phone_number"] == "+251911223344"
    assert body["email"] == "abebe.test@example.org"
    assert body["role"] == "PATIENT"
    assert body["is_active"] is True
    assert "hashed_password" not in body
    assert "password" not in resp.text

    with app.state.session_factory() as db:
        user = db.scalar(select(User).where(User.phone_number == "+251911223344"))
        assert user is not None
        assert user.hashed_password.startswith("$argon2id$")
        assert user.hashed_password != "TestPass123"


def test_password_hashing_verification() -> None:
    hashed = hash_password("ClinicSecure99")
    assert hashed.startswith("$argon2id$")
    assert verify_password("ClinicSecure99", hashed) is True
    assert verify_password("WrongPassword1", hashed) is False


def test_duplicate_phone_number_rejected(auth_client) -> None:
    client, _ = auth_client
    first = _register_sample_patient(client, phone_number="0911223344", email="one@example.org")
    assert first.status_code == 201
    # Same number in +251 format must normalize and collide
    dup = _register_sample_patient(client, phone_number="+251911223344", email="two@example.org")
    assert dup.status_code == 409


def test_duplicate_email_rejected(auth_client) -> None:
    client, _ = auth_client
    first = _register_sample_patient(client, phone_number="0911223344", email="Dup@Example.org")
    assert first.status_code == 201
    dup = _register_sample_patient(client, phone_number="0911223355", email="dup@example.org")
    assert dup.status_code == 409


@pytest.mark.parametrize(
    "bad_payload",
    [
        {
            "full_name": "A",
            "phone_number": "0911223344",
            "password": "TestPass123",
            "password_confirm": "TestPass123",
        },
        {
            "full_name": "Valid Name",
            "phone_number": "12345",
            "password": "TestPass123",
            "password_confirm": "TestPass123",
        },
        {
            "full_name": "Valid Name",
            "phone_number": "0911223344",
            "password": "weak",
            "password_confirm": "weak",
        },
        {
            "full_name": "Valid Name",
            "phone_number": "0911223344",
            "password": "OnlyLettersPassword",
            "password_confirm": "OnlyLettersPassword",
        },
        {
            "full_name": "Valid Name",
            "phone_number": "0911223344",
            "password": "TestPass123",
            "password_confirm": "Mismatch123",
        },
    ],
)
def test_invalid_registration_data_rejected(auth_client, bad_payload: dict) -> None:
    client, _ = auth_client
    resp = client.post("/api/v1/auth/register", json=bad_payload)
    assert resp.status_code == 422


@pytest.mark.parametrize("attempted_role", ["ADMIN", "STAFF", "PROVIDER"])
def test_public_registration_cannot_create_privileged_accounts(
    auth_client, attempted_role: str
) -> None:
    client, _ = auth_client
    payload = {
        "full_name": "Privileged Attempt",
        "phone_number": "0911223344",
        "password": "TestPass123",
        "password_confirm": "TestPass123",
        "role": attempted_role,
    }
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 422


def test_successful_login_with_phone_and_email_and_no_hash_leak(auth_client) -> None:
    client, app = auth_client
    assert _register_sample_patient(client).status_code == 201

    login_phone = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0911223344", "password": "TestPass123"},
    )
    assert login_phone.status_code == 200
    body = login_phone.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["user"]["role"] == "PATIENT"
    assert "hashed_password" not in body["user"]
    assert "argon2" not in login_phone.text

    login_email = client.post(
        "/api/v1/auth/login",
        json={"identifier": "ABEBE.TEST@example.org", "password": "TestPass123"},
    )
    assert login_email.status_code == 200

    # Refresh token must be stored hashed, never plaintext
    with app.state.session_factory() as db:
        tokens = db.scalars(select(RefreshToken)).all()
        assert len(tokens) == 2
        raw_refresh = body["refresh_token"]
        assert all(t.token_hash != raw_refresh for t in tokens)
        assert any(t.token_hash == hash_refresh_token(raw_refresh) for t in tokens)


def test_incorrect_password_and_unknown_user_return_generic_401(auth_client) -> None:
    client, _ = auth_client
    assert _register_sample_patient(client).status_code == 201

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0911223344", "password": "WrongPassword99"},
    )
    unknown_user = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0999887766", "password": "TestPass123"},
    )
    assert wrong_pw.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_pw.json()["detail"] == unknown_user.json()["detail"] == "Invalid credentials."


def test_inactive_account_login_rejected(auth_client) -> None:
    client, app = auth_client
    assert _register_sample_patient(client).status_code == 201

    with app.state.session_factory() as db:
        user = db.scalar(select(User).where(User.phone_number == "+251911223344"))
        user.is_active = False
        db.commit()

    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0911223344", "password": "TestPass123"},
    )
    assert resp.status_code == 403


def test_me_endpoint_valid_expired_and_invalid_tokens(auth_client) -> None:
    client, _ = auth_client
    assert _register_sample_patient(client).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0911223344", "password": "TestPass123"},
    ).json()

    # Unauthenticated /me rejected
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    # Valid access token succeeds
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["phone_number"] == "+251911223344"
    assert "hashed_password" not in me.json()

    # Refresh token rejected as Bearer access token
    refresh_as_access = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login['refresh_token']}"},
    )
    assert refresh_as_access.status_code == 401

    # Wrong signature rejected
    bad_sig = jwt.encode(
        {
            "sub": login["user"]["id"],
            "role": "PATIENT",
            "type": "access",
            "jti": "fake-jti",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        "wrong-signing-key-32-characters-min",
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_sig}"}).status_code
        == 401
    )

    # Expired access token rejected
    expired = jwt.encode(
        {
            "sub": login["user"]["id"],
            "role": "PATIENT",
            "type": "access",
            "jti": "expired-jti",
            "iat": int((datetime.now(timezone.utc) - timedelta(minutes=20)).timestamp()),
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code
        == 401
    )


def test_refresh_token_rotation_and_revoked_reuse_rejected(auth_client) -> None:
    client, _ = auth_client
    assert _register_sample_patient(client).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0911223344", "password": "TestPass123"},
    ).json()

    old_refresh = login["refresh_token"]
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200
    rotated_body = rotated.json()
    new_refresh = rotated_body["refresh_token"]
    assert new_refresh != old_refresh

    # Access token cannot be passed to /refresh
    assert (
        client.post(
            "/api/v1/auth/refresh", json={"refresh_token": login["access_token"]}
        ).status_code
        == 401
    )

    # Reusing the old rotated refresh token must fail (and revokes active chain)
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401

    # Even the replacement token is revoked after reuse detection
    after_replay = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after_replay.status_code == 401


def test_logout_revokes_refresh_token(auth_client) -> None:
    client, _ = auth_client
    assert _register_sample_patient(client).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "0911223344", "password": "TestPass123"},
    ).json()

    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": login["refresh_token"]},
    )
    assert logout_resp.status_code == 200
    assert logout_resp.json()["detail"] == "Successfully logged out."

    refresh_after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login["refresh_token"]},
    )
    assert refresh_after_logout.status_code == 401
