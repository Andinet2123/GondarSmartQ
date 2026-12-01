"""FastAPI waiting-time prediction service for GondarSmartQ Phase 1."""

from __future__ import annotations

import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from src.config import (
    DATA_SOURCE_LABEL,
    FEATURE_COLUMNS,
    METADATA_PATH,
    MODEL_PATH,
    MODEL_VERSION,
    PREDICTION_DISCLAIMER,
)

logger = logging.getLogger("gondarsmartq.api")

ServiceTypeLiteral = Literal["GENERAL", "PEDIATRIC", "MATERNITY", "EMERGENCY"]


class HealthResponse(BaseModel):
    """Response schema for the /health endpoint."""

    status: str = Field(..., description="Overall API service health status.")
    model_available: bool = Field(
        ..., description="Whether the trained waiting-time model is loaded."
    )
    model_version: str | None = Field(
        None, description="Loaded model version string, or null if unavailable."
    )
    data_source: str = Field(
        ..., description="Origin of training data used for the model."
    )


class PredictRequest(BaseModel):
    """Input queue snapshot for waiting-time estimation."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "queue_ahead": 8,
                "active_providers": 3,
                "average_consultation_minutes": 15,
                "service_type": "GENERAL",
                "hour_of_day": 10,
                "day_of_week": 2,
                "new_arrivals_last_30min": 5,
            }
        }
    )

    queue_ahead: int = Field(
        ..., ge=0, le=500, description="Number of patients currently ahead in queue."
    )
    active_providers: int = Field(
        ..., ge=1, le=100, description="Number of active clinicians serving the queue."
    )
    average_consultation_minutes: float = Field(
        ...,
        gt=0,
        le=240,
        description="Estimated average consultation duration in minutes.",
    )
    service_type: ServiceTypeLiteral = Field(
        ..., description="Clinic service category."
    )
    hour_of_day: int = Field(
        ..., ge=0, le=23, description="Hour of the day in 24-hour format (0-23)."
    )
    day_of_week: int = Field(
        ..., ge=0, le=6, description="Day of week (0=Monday, 6=Sunday)."
    )
    new_arrivals_last_30min: int = Field(
        ..., ge=0, le=500, description="Patient arrivals observed in the last 30 minutes."
    )


class PredictResponse(BaseModel):
    """Response schema for waiting-time estimation."""

    estimated_wait_minutes: float = Field(
        ..., ge=0.0, description="Predicted waiting time in minutes."
    )
    unit: str = Field(default="minutes", description="Time unit of the estimate.")
    model_version: str = Field(..., description="Version of the model that produced the estimate.")
    prediction_status: str = Field(default="success", description="Prediction outcome status.")
    data_source: str = Field(
        default=DATA_SOURCE_LABEL,
        description="Training data source label.",
    )
    disclaimer: str = Field(
        default=PREDICTION_DISCLAIMER,
        description="Responsible AI disclaimer clarifying estimate limitations.",
    )


def _load_model_and_metadata(
    model_path: Path,
    metadata_path: Path,
) -> tuple[Any | None, dict[str, Any]]:
    """Safely attempt to load the serialized pipeline and metadata JSON."""
    if not model_path.exists():
        logger.warning("Model file not found at %s", model_path)
        return None, {}

    try:
        model = joblib.load(model_path)
    except Exception:
        logger.exception("Failed to load model artifact from %s", model_path)
        return None, {}

    metadata: dict[str, Any] = {}
    if metadata_path.exists():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception:
            logger.exception("Failed to read metadata file at %s", metadata_path)

    return model, metadata


def create_app(
    model_path: Path | None = None,
    metadata_path: Path | None = None,
) -> FastAPI:
    """Create and configure the GondarSmartQ FastAPI application."""
    resolved_model_path = Path(
        model_path or os.getenv("GONDARSMARTQ_MODEL_PATH", str(MODEL_PATH))
    )
    resolved_metadata_path = Path(
        metadata_path or os.getenv("GONDARSMARTQ_METADATA_PATH", str(METADATA_PATH))
    )

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        model, metadata = _load_model_and_metadata(
            resolved_model_path, resolved_metadata_path
        )
        fastapi_app.state.model = model
        fastapi_app.state.metadata = metadata
        fastapi_app.state.model_version = (
            metadata.get("model_version", MODEL_VERSION) if model is not None else None
        )
        yield

    application = FastAPI(
        title="GondarSmartQ AI Waiting-Time Prediction API",
        description=(
            "Experimental Phase 1 microservice estimating clinic queue waiting times "
            "using a model trained on synthetic queue data. Does not provide medical "
            "diagnoses, treatment advice, or guaranteed wait durations."
        ),
        version=MODEL_VERSION,
        lifespan=lifespan,
    )

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["Health"],
        summary="Check API and model availability",
    )
    async def health_check(request: Request) -> HealthResponse:
        model = getattr(request.app.state, "model", None)
        model_version = getattr(request.app.state, "model_version", None)
        model_available = model is not None
        return HealthResponse(
            status="ok" if model_available else "degraded",
            model_available=model_available,
            model_version=model_version,
            data_source=DATA_SOURCE_LABEL,
        )

    @application.post(
        "/predict",
        response_model=PredictResponse,
        tags=["Prediction"],
        summary="Estimate patient queue waiting time in minutes",
    )
    async def predict_wait_time(
        payload: PredictRequest,
        request: Request,
    ) -> PredictResponse:
        model = getattr(request.app.state, "model", None)
        if model is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Prediction model is unavailable. Ensure the model artifact is trained and loaded.",
            )

        input_df = pd.DataFrame([payload.model_dump()])[FEATURE_COLUMNS]
        try:
            raw_prediction = model.predict(input_df)
            estimated_minutes = round(max(0.0, float(raw_prediction[0])), 1)
        except Exception:
            logger.exception("Prediction execution failed.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to generate waiting-time estimate at this time.",
            )

        model_version = getattr(request.app.state, "model_version", None) or MODEL_VERSION
        return PredictResponse(
            estimated_wait_minutes=estimated_minutes,
            unit="minutes",
            model_version=model_version,
            prediction_status="success",
            data_source=DATA_SOURCE_LABEL,
            disclaimer=PREDICTION_DISCLAIMER,
        )

    return application


app = create_app()
