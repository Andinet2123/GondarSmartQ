"""Deterministic MockSmsProvider for development and automated testing."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Literal

from app.services.notifications.base import SmsProvider, SmsSendResult
from app.services.notifications.phone_utils import mask_phone_number

logger = logging.getLogger("gondarsmartq.core_backend.sms.mock")

MockBehaviorMode = Literal["success", "temporary_failure", "rejected"]


@dataclass(frozen=True)
class MockRecordedMessage:
    """In-memory record captured during development/test mock dispatches."""

    recipient_phone: str
    message: str
    idempotency_key: str
    provider_message_ref: str


class MockSmsProvider(SmsProvider):
    """Simulates SMS gateway submission locally without ever making network calls."""

    def __init__(self, mode: MockBehaviorMode = "success") -> None:
        self._mode: MockBehaviorMode = mode
        self.sent_messages: list[MockRecordedMessage] = []

    @property
    def provider_name(self) -> str:
        return "mock"

    def set_mode(self, mode: MockBehaviorMode) -> None:
        self._mode = mode

    def send_sms(
        self,
        recipient_phone: str,
        message: str,
        *,
        idempotency_key: str,
    ) -> SmsSendResult:
        masked = mask_phone_number(recipient_phone)

        if self._mode == "temporary_failure":
            logger.info(
                "MockSmsProvider simulated temporary failure for %s (key=%s).",
                masked,
                idempotency_key,
            )
            return SmsSendResult(
                accepted=False,
                provider_name=self.provider_name,
                temporary_failure=True,
                error_code="MOCK_TEMPORARY_UNAVAILABLE",
                error_message="Simulated temporary SMS gateway timeout or outage.",
            )

        if self._mode == "rejected":
            logger.info(
                "MockSmsProvider simulated rejection for %s (key=%s).",
                masked,
                idempotency_key,
            )
            return SmsSendResult(
                accepted=False,
                provider_name=self.provider_name,
                temporary_failure=False,
                error_code="MOCK_PROVIDER_REJECTED",
                error_message="Simulated permanent SMS gateway rejection.",
            )

        message_ref = f"mock-{uuid.uuid4().hex[:16]}"
        self.sent_messages.append(
            MockRecordedMessage(
                recipient_phone=recipient_phone,
                message=message,
                idempotency_key=idempotency_key,
                provider_message_ref=message_ref,
            )
        )
        logger.info(
            "MockSmsProvider accepted SMS for %s (ref=%s, key=%s).",
            masked,
            message_ref,
            idempotency_key,
        )
        return SmsSendResult(
            accepted=True,
            provider_name=self.provider_name,
            provider_message_ref=message_ref,
            confirmed_delivered=False,
        )
