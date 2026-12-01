"""FastAPI application entrypoint for GondarSmartQ Core Backend."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.api.v1.admin import router as v1_admin_router
from app.api.v1.appointments import router as v1_appointments_router
from app.api.v1.auth import router as v1_auth_router
from app.api.v1.availability import router as v1_availability_router
from app.api.v1.departments import router as v1_departments_router
from app.api.v1.facilities import router as v1_facilities_router
from app.api.v1.health import HealthResponse, build_health_response, router as v1_health_router
from app.api.v1.notifications import router as v1_notifications_router
from app.api.v1.providers import router as v1_providers_router
from app.api.v1.queue import router as v1_queue_router
from app.api.v1.services import router as v1_services_router
from app.api.v1.staff_appointments import router as v1_staff_appointments_router
from app.api.v1.staff_queue import router as v1_staff_queue_router
from app.api.v1.users import router as v1_users_router
from app.core.config import Settings, get_settings, parse_cors_origins
from app.core.database import create_db_engine, create_session_factory
from app.core.rate_limit import AuthRateLimitConfig, SlidingWindowRateLimiter
from app.services.ai_client import AIServiceConfig
from app.services.auth_service import JWTSettings

logger = logging.getLogger("gondarsmartq.core_backend")


DEFAULT_DEV_CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
_NO_STORE_PATH_PREFIXES = (
    "/api/v1/auth/",
    "/api/v1/users/",
    "/api/v1/notifications/",
    "/api/v1/admin/",
)


def _resolve_runtime_settings(
    database_url: str | None,
    jwt_secret_key: str | None,
    jwt_algorithm: str,
    access_token_expire_minutes: int,
    refresh_token_expire_days: int,
    ai_service_base_url: str | None,
    ai_service_timeout_seconds: float,
    checkin_max_early_hours: int,
    sms_near_turn_threshold: int,
    cors_allowed_origins: list[str] | str | None,
    auth_rate_limit_config: AuthRateLimitConfig | None,
) -> tuple[
    str,
    str,
    str,
    str | None,
    JWTSettings | None,
    AIServiceConfig,
    int,
    int,
    list[str],
    AuthRateLimitConfig,
]:
    """Load non-sensitive app metadata, database URL, JWT, CORS, rate-limit, and AI client settings safely."""
    env_cors_raw = os.getenv("CORS_ALLOWED_ORIGINS")
    explicit_cors = (
        parse_cors_origins(cors_allowed_origins)
        if cors_allowed_origins is not None
        else (parse_cors_origins(env_cors_raw) if env_cors_raw is not None else None)
    )
    fallback_rate_cfg = auth_rate_limit_config or AuthRateLimitConfig()

    if database_url is not None or jwt_secret_key is not None:
        resolved_jwt = (
            JWTSettings(
                secret_key=jwt_secret_key,
                algorithm=jwt_algorithm,
                access_token_expire_minutes=access_token_expire_minutes,
                refresh_token_expire_days=refresh_token_expire_days,
            )
            if jwt_secret_key
            else None
        )
        ai_cfg = AIServiceConfig(
            base_url=ai_service_base_url or os.getenv("AI_SERVICE_BASE_URL", "http://127.0.0.1:8000"),
            timeout_seconds=ai_service_timeout_seconds,
        )
        return (
            os.getenv("APP_NAME", "GondarSmartQ Core Backend API"),
            os.getenv("APP_VERSION", "0.1.0"),
            os.getenv("ENVIRONMENT", "development"),
            database_url,
            resolved_jwt,
            ai_cfg,
            checkin_max_early_hours,
            sms_near_turn_threshold,
            explicit_cors if explicit_cors is not None else list(DEFAULT_DEV_CORS_ORIGINS),
            fallback_rate_cfg,
        )

    try:
        settings: Settings = get_settings()
        env_origins = settings.cors_origins_list
        resolved_rate_cfg = auth_rate_limit_config or AuthRateLimitConfig(
            enabled=settings.auth_rate_limit_enabled,
            window_seconds=settings.auth_rate_limit_window_seconds,
            login_limit=settings.auth_login_rate_limit,
            register_limit=settings.auth_register_rate_limit,
            refresh_limit=settings.auth_refresh_rate_limit,
            trust_proxy_headers=settings.trust_proxy_headers,
            trusted_proxy_ips=tuple(
                p.strip() for p in settings.trusted_proxy_ips.split(",") if p.strip()
            ),
        )
        return (
            settings.app_name,
            settings.app_version,
            settings.environment,
            settings.database_url,
            JWTSettings(
                secret_key=settings.jwt_secret_key,
                algorithm=settings.jwt_algorithm,
                access_token_expire_minutes=settings.access_token_expire_minutes,
                refresh_token_expire_days=settings.refresh_token_expire_days,
            ),
            AIServiceConfig(
                base_url=settings.ai_service_base_url,
                timeout_seconds=settings.ai_service_timeout_seconds,
            ),
            settings.checkin_max_early_hours,
            settings.sms_near_turn_threshold,
            explicit_cors if explicit_cors is not None else env_origins,
            resolved_rate_cfg,
        )
    except (ValidationError, ValueError) as exc:
        logger.warning("Core Backend settings incomplete (%s).", exc.__class__.__name__)
        return (
            os.getenv("APP_NAME", "GondarSmartQ Core Backend API"),
            os.getenv("APP_VERSION", "0.1.0"),
            os.getenv("ENVIRONMENT", "development"),
            None,
            None,
            AIServiceConfig(),
            checkin_max_early_hours,
            sms_near_turn_threshold,
            explicit_cors if explicit_cors is not None else list(DEFAULT_DEV_CORS_ORIGINS),
            fallback_rate_cfg,
        )


def create_app(
    database_url: str | None = None,
    *,
    jwt_secret_key: str | None = None,
    jwt_algorithm: str = "HS256",
    access_token_expire_minutes: int = 15,
    refresh_token_expire_days: int = 7,
    ai_service_base_url: str | None = None,
    ai_service_timeout_seconds: float = 5.0,
    ai_transport=None,
    checkin_max_early_hours: int = 24,
    sms_near_turn_threshold: int = 2,
    cors_allowed_origins: list[str] | str | None = None,
    auth_rate_limit_config: AuthRateLimitConfig | None = None,
) -> FastAPI:
    """Construct the GondarSmartQ Core Backend FastAPI application."""
    (
        app_name,
        app_version,
        environment,
        resolved_db_url,
        resolved_jwt_settings,
        resolved_ai_config,
        resolved_checkin_hours,
        resolved_near_turn_threshold,
        resolved_cors_origins,
        resolved_rate_limit_config,
    ) = _resolve_runtime_settings(
        database_url,
        jwt_secret_key,
        jwt_algorithm,
        access_token_expire_minutes,
        refresh_token_expire_days,
        ai_service_base_url,
        ai_service_timeout_seconds,
        checkin_max_early_hours,
        sms_near_turn_threshold,
        cors_allowed_origins,
        auth_rate_limit_config,
    )
    rate_limiter = SlidingWindowRateLimiter()

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        fastapi_app.state.app_name = app_name
        fastapi_app.state.app_version = app_version
        fastapi_app.state.environment = environment
        fastapi_app.state.engine = None
        fastapi_app.state.session_factory = None
        fastapi_app.state.jwt_settings = resolved_jwt_settings
        fastapi_app.state.ai_service_config = resolved_ai_config
        fastapi_app.state.ai_transport = ai_transport
        fastapi_app.state.checkin_max_early_hours = resolved_checkin_hours
        fastapi_app.state.sms_near_turn_threshold = resolved_near_turn_threshold
        fastapi_app.state.auth_rate_limit_config = resolved_rate_limit_config
        fastapi_app.state.auth_rate_limiter = rate_limiter

        if resolved_db_url:
            try:
                engine = create_db_engine(resolved_db_url)
                fastapi_app.state.engine = engine
                fastapi_app.state.session_factory = create_session_factory(engine)
            except Exception as exc:
                logger.warning(
                    "Failed to initialize SQLAlchemy engine (%s).",
                    exc.__class__.__name__,
                )

        try:
            yield
        finally:
            engine = getattr(fastapi_app.state, "engine", None)
            if engine is not None:
                engine.dispose()

    application = FastAPI(
        title=app_name,
        version=app_version,
        description=(
            "GondarSmartQ Central Core Backend API: PostgreSQL foundation, "
            "JWT/RBAC, clinic management, appointments, live queue, and internal AI integration."
        ),
        lifespan=lifespan,
    )
    application.state.auth_rate_limit_config = resolved_rate_limit_config
    application.state.auth_rate_limiter = rate_limiter

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        if request.url.path.startswith(_NO_STORE_PATH_PREFIXES):
            response.headers["Cache-Control"] = "no-store"
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "Origin"],
    )

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["Health"],
        summary="Root health check",
    )
    async def root_health_check(request: Request) -> HealthResponse:
        return build_health_response(request)

    application.include_router(v1_health_router, prefix="/api/v1")
    application.include_router(v1_auth_router, prefix="/api/v1")
    application.include_router(v1_users_router, prefix="/api/v1")
    application.include_router(v1_facilities_router, prefix="/api/v1")
    application.include_router(v1_departments_router, prefix="/api/v1")
    application.include_router(v1_services_router, prefix="/api/v1")
    application.include_router(v1_admin_router, prefix="/api/v1")
    application.include_router(v1_providers_router, prefix="/api/v1")
    application.include_router(v1_availability_router, prefix="/api/v1")
    application.include_router(v1_appointments_router, prefix="/api/v1")
    application.include_router(v1_staff_appointments_router, prefix="/api/v1")
    application.include_router(v1_queue_router, prefix="/api/v1")
    application.include_router(v1_staff_queue_router, prefix="/api/v1")
    application.include_router(v1_notifications_router, prefix="/api/v1")

    return application


app = create_app()
