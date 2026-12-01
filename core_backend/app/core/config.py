"""Environment-driven settings for GondarSmartQ Core Backend."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

CORE_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_ENV_FILE = CORE_BACKEND_ROOT / ".env"

ALLOWED_DB_PREFIXES = (
    "postgresql+psycopg://",
    "postgresql://",
    "sqlite://",
    "sqlite+pysqlite://",
)

ALLOWED_JWT_ALGORITHMS = ("HS256", "HS384", "HS512")


def parse_cors_origins(raw: str | list[str]) -> list[str]:
    """Parse and validate comma-separated CORS origins (forbids wildcard '*')."""
    items = raw.split(",") if isinstance(raw, str) else list(raw)
    origins: list[str] = []
    for item in items:
        cleaned = item.strip().rstrip("/")
        if not cleaned:
            continue
        if cleaned == "*" or "*" in cleaned:
            raise ValueError(
                "CORS_ALLOWED_ORIGINS must not contain wildcard '*' when credentials are enabled."
            )
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError(
                f"Invalid CORS origin '{cleaned}': must start with http:// or https://."
            )
        if cleaned not in origins:
            origins.append(cleaned)
    return origins


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="GondarSmartQ Core Backend API")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)
    database_url: str = Field(..., min_length=1)
    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    ai_service_base_url: str = Field(
        default="http://127.0.0.1:8000",
        validation_alias=AliasChoices("AI_SERVICE_BASE_URL", "AI_SERVICE_URL"),
    )
    ai_service_timeout_seconds: float = Field(default=5.0, gt=0.1, le=60.0)
    checkin_max_early_hours: int = Field(default=24, ge=1, le=168)

    # SMS notification fallback configuration (defaults safely to mock mode)
    sms_provider: str = Field(default="mock")
    sms_enabled: bool = Field(default=True)
    sms_mock_mode: bool = Field(default=True)
    sms_api_base_url: str = Field(default="")
    sms_api_key: str = Field(default="")
    sms_sender_id: str = Field(default="")
    sms_timeout_seconds: float = Field(default=15.0, gt=0.1, le=120.0)
    sms_max_retries: int = Field(default=3, ge=1, le=10)
    sms_near_turn_threshold: int = Field(default=2, ge=1, le=20)
    sms_quiet_hours_enabled: bool = Field(default=False)
    sms_quiet_hours_start: int = Field(default=21, ge=0, le=23)
    sms_quiet_hours_end: int = Field(default=7, ge=0, le=23)
    sms_worker_poll_seconds: float = Field(default=2.0, gt=0.1, le=60.0)
    sms_worker_stale_seconds: int = Field(default=120, ge=10, le=3600)

    # CORS configuration (explicit origins required; dev defaults to local Vite origin)
    cors_allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )

    # Authentication rate limiting and trusted reverse proxy configuration
    auth_rate_limit_enabled: bool = Field(default=True)
    auth_rate_limit_window_seconds: int = Field(default=60, ge=10, le=3600)
    auth_login_rate_limit: int = Field(default=10, ge=1, le=500)
    auth_register_rate_limit: int = Field(default=8, ge=1, le=500)
    auth_refresh_rate_limit: int = Field(default=30, ge=1, le=1000)
    trust_proxy_headers: bool = Field(default=False)
    trusted_proxy_ips: str = Field(default="127.0.0.1,::1")

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith(ALLOWED_DB_PREFIXES):
            raise ValueError(
                "DATABASE_URL must use a supported scheme such as 'postgresql+psycopg://'."
            )
        if any(marker in cleaned for marker in ("CHANGE_ME", "YOUR_PASSWORD")):
            raise ValueError(
                "DATABASE_URL contains a placeholder password; set a real local password in .env."
            )
        return cleaned

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long.")
        upper = cleaned.upper()
        if any(marker in upper for marker in ("CHANGE_ME", "YOUR_SECRET", "REPLACE_ME")):
            raise ValueError(
                "JWT_SECRET_KEY contains a placeholder value; generate a strong secret locally."
            )
        return cleaned

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if cleaned not in ALLOWED_JWT_ALGORITHMS:
            raise ValueError(
                f"JWT_ALGORITHM must be one of {', '.join(ALLOWED_JWT_ALGORITHMS)}."
            )
        return cleaned

    @field_validator("ai_service_base_url")
    @classmethod
    def validate_ai_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("AI_SERVICE_BASE_URL must start with http:// or https://.")
        return cleaned

    @field_validator("sms_provider")
    @classmethod
    def normalize_sms_provider(cls, value: str) -> str:
        return value.strip().lower() or "mock"

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        parsed = parse_cors_origins(value)
        return ",".join(parsed)

    @property
    def cors_origins_list(self) -> list[str]:
        return parse_cors_origins(self.cors_allowed_origins)

    @model_validator(mode="after")
    def validate_sms_provider_config(self) -> Settings:
        if self.sms_enabled and not self.sms_mock_mode and self.sms_provider != "mock":
            if not self.sms_api_base_url.strip() or not self.sms_api_key.strip() or not self.sms_sender_id.strip():
                raise ValueError(
                    "Real SMS provider requires SMS_API_BASE_URL, SMS_API_KEY, and SMS_SENDER_ID."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
