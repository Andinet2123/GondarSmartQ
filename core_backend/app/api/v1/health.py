"""Health check endpoints for GondarSmartQ Core Backend."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.database import check_database_connection

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Sanitized health response without credentials or internal paths."""

    status: str = Field(..., description="Application status ('ok' or 'degraded').")
    service: str = Field(..., description="Service name.")
    version: str = Field(..., description="Application version.")
    environment: str = Field(..., description="Runtime environment name.")
    database: str = Field(
        ..., description="Database connectivity status ('connected', 'unavailable', or 'unconfigured')."
    )


def build_health_response(request: Request) -> HealthResponse:
    """Compute application and database health safely."""
    session_factory = getattr(request.app.state, "session_factory", None)
    db_ok, db_status = check_database_connection(session_factory)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=getattr(request.app.state, "app_name", "GondarSmartQ Core Backend API"),
        version=getattr(request.app.state, "app_version", "0.1.0"),
        environment=getattr(request.app.state, "environment", "development"),
        database=db_status,
    )


@router.get("/health", response_model=HealthResponse, summary="API v1 health check")
async def v1_health_check(request: Request) -> HealthResponse:
    """Return service and database connectivity status."""
    return build_health_response(request)
