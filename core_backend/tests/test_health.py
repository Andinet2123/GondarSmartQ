"""Tests for Core Backend FastAPI startup and health endpoints."""

from __future__ import annotations

from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.main import create_app


def test_health_endpoints_with_connected_db(tmp_path) -> None:
    db_file = tmp_path / "health_test.db"
    app = create_app(database_url=f"sqlite+pysqlite:///{db_file}")

    with TestClient(app) as client:
        for path in ("/health", "/api/v1/health"):
            response = client.get(path)
            assert response.status_code == 200
            body = response.json()
            assert body["status"] == "ok"
            assert body["database"] == "connected"
            assert body["service"] == "GondarSmartQ Core Backend API"


def test_health_endpoints_when_db_unconfigured(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app = create_app(database_url="")

    with TestClient(app) as client:
        for path in ("/health", "/api/v1/health"):
            response = client.get(path)
            assert response.status_code == 200
            body = response.json()
            assert body["status"] == "degraded"
            assert body["database"] == "unconfigured"


def test_health_endpoints_hide_credentials_when_db_unreachable() -> None:
    secret_pw = "SuperSecretLocalTestPw99"
    bad_url = f"postgresql+psycopg://gondarsmartq_user:{secret_pw}@127.0.0.1:59999/nonexistent_db"
    app = create_app(database_url=bad_url)

    with TestClient(app) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "degraded"
        assert body["database"] == "unavailable"
        assert secret_pw not in response.text
        assert "postgresql" not in response.text.lower()


def test_get_db_dependency_yields_working_session(tmp_path) -> None:
    db_file = tmp_path / "dep_test.db"
    app = create_app(database_url=f"sqlite+pysqlite:///{db_file}")

    @app.get("/_test/ping-db")
    def _ping_db(db: Session = Depends(get_db)):
        return {"ok": db.execute(text("SELECT 1")).scalar_one() == 1}

    with TestClient(app) as client:
        response = client.get("/_test/ping-db")
        assert response.status_code == 200
        assert response.json() == {"ok": True}
