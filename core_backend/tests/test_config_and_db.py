"""Tests for configuration validation, SQLAlchemy engine, and session handling."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import (
    check_database_connection,
    create_db_engine,
    create_session_factory,
)

TEST_JWT_SECRET = "unit-test-jwt-secret-key-minimum-32-characters-long"
TEST_DB_URL = "postgresql+psycopg://app_user:local_dev_pw@127.0.0.1:5432/gondarsmartq_db"


def test_settings_rejects_missing_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key=TEST_JWT_SECRET)


def test_settings_rejects_unsupported_scheme() -> None:
    with pytest.raises(ValidationError, match="supported scheme"):
        Settings(
            _env_file=None,
            database_url="mysql://user:pass@localhost:3306/db",
            jwt_secret_key=TEST_JWT_SECRET,
        )


def test_settings_rejects_placeholder_password() -> None:
    with pytest.raises(ValidationError, match="placeholder password"):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://gondarsmartq_user:YOUR_PASSWORD@127.0.0.1:5432/gondarsmartq_db",
            jwt_secret_key=TEST_JWT_SECRET,
        )


def test_settings_rejects_missing_or_weak_jwt_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=TEST_DB_URL)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=TEST_DB_URL, jwt_secret_key="short-secret")

    with pytest.raises(ValidationError, match="placeholder"):
        Settings(
            _env_file=None,
            database_url=TEST_DB_URL,
            jwt_secret_key="CHANGE_ME_GENERATE_AT_LEAST_32_CHAR_RANDOM_SECRET",
        )


def test_settings_accepts_valid_psycopg_and_jwt_config() -> None:
    settings = Settings(
        _env_file=None,
        database_url=TEST_DB_URL,
        jwt_secret_key=TEST_JWT_SECRET,
    )
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.jwt_algorithm == "HS256"


def test_database_connectivity_and_session_behavior(tmp_path) -> None:
    db_file = tmp_path / "session_test.db"
    engine = create_db_engine(f"sqlite+pysqlite:///{db_file}")
    session_factory = create_session_factory(engine)

    ok, status = check_database_connection(session_factory)
    assert ok is True
    assert status == "connected"

    with session_factory() as session:
        result = session.execute(text("SELECT 1")).scalar_one()
        assert result == 1

    engine.dispose()


def test_check_database_connection_handles_unconfigured_and_unreachable() -> None:
    ok_none, status_none = check_database_connection(None)
    assert ok_none is False
    assert status_none == "unconfigured"

    class BrokenSessionContext:
        def __enter__(self):
            raise RuntimeError("secret_password_should_not_leak")

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

    ok_err, status_err = check_database_connection(lambda: BrokenSessionContext())  # type: ignore[arg-type]
    assert ok_err is False
    assert status_err == "unavailable"
