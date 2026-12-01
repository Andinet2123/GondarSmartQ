"""Isolated adapter contract for a future real Ethiopian SMS provider.

IMPORTANT: No real Ethiopian SMS gateway URL, authentication scheme, or payload
format is fabricated here. Supply official provider documentation and
credentials via environment variables before implementing external HTTP calls.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.notifications.base import SmsProvider, SmsSendResult


class SmsConfigurationError(ValueError):
    """Raised when a real SMS provider is enabled with incomplete configuration."""


@dataclass(frozen=True)
class RealSmsAdapterConfig:
    """Validated configuration contract for a future external SMS gateway."""

    provider_name: str
    api_base_url: str
    api_key: str
    sender_id: str
    timeout_seconds: float = 15.0

    def validate(self) -> None:
        if not self.api_base_url.strip():
            raise SmsConfigurationError("SMS_API_BASE_URL must be configured.")
        if not self.api_base_url.strip().startswith(("https://", "http://")):
            raise SmsConfigurationError("SMS_API_BASE_URL must be a valid HTTP(S) URL.")
        if not self.api_key.strip():
            raise SmsConfigurationError("SMS_API_KEY must be configured.")
        if not self.sender_id.strip():
            raise SmsConfigurationError("SMS_SENDER_ID must be configured.")


class FutureEthiopianSmsAdapter(SmsProvider):
    """Placeholder contract isolating future Ethiopian SMS gateway integration."""

    def __init__(self, config: RealSmsAdapterConfig) -> None:
        config.validate()
        self._config = config

    @property
    def provider_name(self) -> str:
        return self._config.provider_name

    def send_sms(
        self,
        recipient_phone: str,
        message: str,
        *,
        idempotency_key: str,
    ) -> SmsSendResult:
        # Never fabricate an external request format or call an undocumented gateway.
        return SmsSendResult(
            accepted=False,
            provider_name=self.provider_name,
            temporary_failure=False,
            error_code="PROVIDER_NOT_IMPLEMENTED",
            error_message=(
                "External Ethiopian SMS gateway integration is pending official provider specification."
            ),
        )
