"""Abstract SMS provider contract and normalized response dataclass."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SmsSendResult:
    """Normalized provider response returned by all SMS provider adapters."""

    accepted: bool
    provider_name: str
    provider_message_ref: str | None = None
    temporary_failure: bool = False
    error_code: str | None = None
    error_message: str | None = None
    confirmed_delivered: bool = False


class SmsProvider(ABC):
    """Abstract base interface decoupling Core Backend from any specific SMS gateway."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier for this SMS provider adapter."""

    @abstractmethod
    def send_sms(
        self,
        recipient_phone: str,
        message: str,
        *,
        idempotency_key: str,
    ) -> SmsSendResult:
        """Submit an SMS to the provider and return a normalized SmsSendResult."""
