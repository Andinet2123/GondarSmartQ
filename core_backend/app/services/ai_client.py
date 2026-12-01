"""Internal async HTTP client calling the separate GondarSmartQ AI Prediction Service."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.datetime_utils import utc_now

logger = logging.getLogger("gondarsmartq.core_backend.ai_client")


@dataclass(frozen=True)
class AIServiceConfig:
    """Runtime configuration for internal Core Backend -> AI Service requests."""

    base_url: str = "http://127.0.0.1:8000"
    timeout_seconds: float = 5.0


class AIPredictPayload(BaseModel):
    """Exact feature contract expected by ai_service POST /predict."""

    queue_ahead: int = Field(..., ge=0, le=500)
    active_providers: int = Field(..., ge=1, le=100)
    average_consultation_minutes: float = Field(..., gt=0.0, le=240.0)
    service_type: Literal["GENERAL", "PEDIATRIC", "MATERNITY", "EMERGENCY"]
    hour_of_day: int = Field(..., ge=0, le=23)
    day_of_week: int = Field(..., ge=0, le=6)
    new_arrivals_last_30min: int = Field(..., ge=0, le=500)


class _AIServiceSuccessBody(BaseModel):
    estimated_wait_minutes: float = Field(..., ge=0.0)
    unit: str = "minutes"
    model_version: str | None = None
    prediction_status: str = "success"
    data_source: str | None = None
    disclaimer: str


@dataclass(frozen=True)
class AIPredictionResult:
    """Structured outcome returned by the internal AI client."""

    estimated_wait_minutes: float | None
    prediction_status: Literal[
        "success",
        "ai_unavailable",
        "invalid_ai_response",
        "not_applicable",
        "excluded_emergency",
    ]
    is_ai_prediction: bool
    model_version: str | None
    data_source: str | None
    generated_at: datetime
    disclaimer: str
    emergency_guidance: str | None = None


async def request_wait_time_prediction(
    payload: AIPredictPayload,
    config: AIServiceConfig,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AIPredictionResult:
    """Call ai_service POST /predict asynchronously with explicit timeouts and safe fallback."""
    now = utc_now()
    timeout = httpx.Timeout(
        timeout=config.timeout_seconds,
        connect=min(config.timeout_seconds, 2.0),
        read=config.timeout_seconds,
        write=min(config.timeout_seconds, 2.0),
    )

    try:
        async with httpx.AsyncClient(
            base_url=config.base_url,
            timeout=timeout,
            transport=transport,
        ) as client:
            response = await client.post("/predict", json=payload.model_dump())
    except httpx.TimeoutException:
        logger.warning("AI waiting-time prediction request timed out.")
        return AIPredictionResult(
            estimated_wait_minutes=None,
            prediction_status="ai_unavailable",
            is_ai_prediction=False,
            model_version=None,
            data_source=None,
            generated_at=now,
            disclaimer="AI waiting-time service timed out; queue operations remain active.",
        )
    except httpx.RequestError as exc:
        logger.warning(
            "AI waiting-time service unreachable (%s).", exc.__class__.__name__
        )
        return AIPredictionResult(
            estimated_wait_minutes=None,
            prediction_status="ai_unavailable",
            is_ai_prediction=False,
            model_version=None,
            data_source=None,
            generated_at=now,
            disclaimer="AI waiting-time service is currently unavailable; queue operations remain active.",
        )

    if response.status_code != 200:
        logger.warning(
            "AI waiting-time service returned HTTP %s.", response.status_code
        )
        return AIPredictionResult(
            estimated_wait_minutes=None,
            prediction_status="ai_unavailable",
            is_ai_prediction=False,
            model_version=None,
            data_source=None,
            generated_at=now,
            disclaimer="AI waiting-time service returned an unavailable status; queue operations remain active.",
        )

    try:
        parsed = _AIServiceSuccessBody.model_validate(response.json())
    except (ValueError, ValidationError) as exc:
        logger.warning(
            "AI waiting-time service returned an invalid payload (%s).",
            exc.__class__.__name__,
        )
        return AIPredictionResult(
            estimated_wait_minutes=None,
            prediction_status="invalid_ai_response",
            is_ai_prediction=False,
            model_version=None,
            data_source=None,
            generated_at=now,
            disclaimer="AI waiting-time response could not be validated; no estimate is displayed.",
        )

    return AIPredictionResult(
        estimated_wait_minutes=round(max(0.0, parsed.estimated_wait_minutes), 1),
        prediction_status="success",
        is_ai_prediction=True,
        model_version=parsed.model_version,
        data_source=parsed.data_source,
        generated_at=now,
        disclaimer=parsed.disclaimer,
    )
