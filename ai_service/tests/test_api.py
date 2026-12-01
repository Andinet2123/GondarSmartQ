"""Tests for the GondarSmartQ FastAPI waiting-time prediction service."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app, create_app

VALID_PAYLOAD = {
    "queue_ahead": 8,
    "active_providers": 3,
    "average_consultation_minutes": 15,
    "service_type": "GENERAL",
    "hour_of_day": 10,
    "day_of_week": 2,
    "new_arrivals_last_30min": 5,
}


def test_health_endpoint_with_loaded_model() -> None:
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_available"] is True
    assert body["model_version"] == "1.0.0"
    assert body["data_source"] == "synthetic_development_model"


def test_predict_endpoint_success() -> None:
    with TestClient(app) as client:
        response = client.post("/predict", json=VALID_PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["estimated_wait_minutes"], float)
    assert body["estimated_wait_minutes"] >= 0.0
    assert body["unit"] == "minutes"
    assert body["model_version"] == "1.0.0"
    assert body["prediction_status"] == "success"
    assert body["data_source"] == "synthetic_development_model"
    assert "experimental estimate" in body["disclaimer"].lower()


def test_predict_invalid_service_type_returns_422() -> None:
    bad_payload = {**VALID_PAYLOAD, "service_type": "DENTAL"}
    with TestClient(app) as client:
        response = client.post("/predict", json=bad_payload)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "field,invalid_value",
    [
        ("queue_ahead", -1),
        ("active_providers", 0),
        ("average_consultation_minutes", 0),
        ("average_consultation_minutes", -5.0),
        ("hour_of_day", 24),
        ("hour_of_day", -1),
        ("day_of_week", 7),
        ("new_arrivals_last_30min", -3),
    ],
)
def test_predict_invalid_numeric_values_return_422(field: str, invalid_value: float) -> None:
    bad_payload = {**VALID_PAYLOAD, field: invalid_value}
    with TestClient(app) as client:
        response = client.post("/predict", json=bad_payload)
    assert response.status_code == 422


def test_missing_model_file_graceful_handling(tmp_path) -> None:
    missing_app = create_app(
        model_path=tmp_path / "does_not_exist.joblib",
        metadata_path=tmp_path / "missing_meta.json",
    )
    with TestClient(missing_app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        health_body = health.json()
        assert health_body["status"] == "degraded"
        assert health_body["model_available"] is False
        assert health_body["model_version"] is None

        predict = client.post("/predict", json=VALID_PAYLOAD)
        assert predict.status_code == 503
        assert "unavailable" in predict.json()["detail"].lower()


def test_internal_prediction_error_hides_traceback() -> None:
    class BrokenModel:
        def predict(self, _df):
            raise RuntimeError("sensitive_internal_stack_detail")

    with TestClient(app) as client:
        app.state.model = BrokenModel()
        response = client.post("/predict", json=VALID_PAYLOAD)

    assert response.status_code == 500
    assert "sensitive_internal_stack_detail" not in response.text
    assert "Traceback" not in response.text
