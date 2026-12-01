"""Factory constructing the configured SMS provider without leaking secrets."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.notifications.base import SmsProvider
from app.services.notifications.future_http_provider import (
    FutureEthiopianSmsAdapter,
    RealSmsAdapterConfig,
    SmsConfigurationError,
)
from app.services.notifications.mock_provider import MockSmsProvider


@dataclass(frozen=True)
class SMSConfig:
    """Runtime SMS configuration snapshot."""

    provider: str = "mock"
    enabled: bool = True
    mock_mode: bool = True
    api_base_url: str = ""
    api_key: str = ""
    sender_id: str = ""
    timeout_seconds: float = 15.0
    max_retries: int = 3
    near_turn_threshold: int = 2
    quiet_hours_enabled: bool = False
    quiet_hours_start: int = 21
    quiet_hours_end: int = 7
    worker_poll_seconds: float = 2.0
    worker_stale_seconds: int = 120


def build_sms_provider(config: SMSConfig) -> SmsProvider:
    """Return MockSmsProvider in development/mock mode or validated future adapter."""
    if config.mock_mode or config.provider == "mock":
        return MockSmsProvider()

    if not config.enabled:
        raise SmsConfigurationError("SMS dispatch is disabled by configuration.")

    adapter_cfg = RealSmsAdapterConfig(
        provider_name=config.provider,
        api_base_url=config.api_base_url,
        api_key=config.api_key,
        sender_id=config.sender_id,
        timeout_seconds=config.timeout_seconds,
    )
    return FutureEthiopianSmsAdapter(adapter_cfg)
