"""Durable database-backed polling worker for SMS notification dispatch.

Run locally using:
    C:\\Projects\\gondarsmartq\\core_backend\\.venv\\Scripts\\python.exe -m app.workers.notification_worker
Or run a single batch pass:
    C:\\Projects\\gondarsmartq\\core_backend\\.venv\\Scripts\\python.exe -m app.workers.notification_worker --once
"""

from __future__ import annotations

import argparse
import logging
import time

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import create_db_engine, create_session_factory
from app.services.notifications.base import SmsProvider
from app.services.notifications.provider_factory import SMSConfig, build_sms_provider
from app.services.notifications.sms_service import process_pending_notifications

logger = logging.getLogger("gondarsmartq.core_backend.worker")


def sms_config_from_settings(settings: Settings) -> SMSConfig:
    """Build immutable SMSConfig from validated environment settings."""
    return SMSConfig(
        provider=settings.sms_provider,
        enabled=settings.sms_enabled,
        mock_mode=settings.sms_mock_mode,
        api_base_url=settings.sms_api_base_url,
        api_key=settings.sms_api_key,
        sender_id=settings.sms_sender_id,
        timeout_seconds=settings.sms_timeout_seconds,
        max_retries=settings.sms_max_retries,
        near_turn_threshold=settings.sms_near_turn_threshold,
        quiet_hours_enabled=settings.sms_quiet_hours_enabled,
        quiet_hours_start=settings.sms_quiet_hours_start,
        quiet_hours_end=settings.sms_quiet_hours_end,
        worker_poll_seconds=settings.sms_worker_poll_seconds,
        worker_stale_seconds=settings.sms_worker_stale_seconds,
    )


def run_worker_once(
    session_factory: sessionmaker[Session],
    provider: SmsProvider,
    sms_config: SMSConfig,
    *,
    batch_size: int = 25,
) -> dict[str, int]:
    """Execute one polling cycle against the notification outbox."""
    with session_factory() as db:
        return process_pending_notifications(
            db,
            provider,
            sms_config,
            batch_size=batch_size,
        )


def run_worker_loop(
    session_factory: sessionmaker[Session],
    provider: SmsProvider,
    sms_config: SMSConfig,
    *,
    max_iterations: int | None = None,
) -> None:
    """Continuously poll and dispatch notifications until stopped or max_iterations reached."""
    iteration = 0
    while max_iterations is None or iteration < max_iterations:
        iteration += 1
        try:
            stats = run_worker_once(session_factory, provider, sms_config)
            if any(stats.values()):
                logger.info("SMS worker cycle %d summary: %s", iteration, stats)
        except Exception as exc:
            logger.warning("SMS worker cycle failed (%s).", exc.__class__.__name__)

        if max_iterations is not None and iteration >= max_iterations:
            break
        time.sleep(sms_config.worker_poll_seconds)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="GondarSmartQ durable SMS notification worker."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Process one batch of due notifications and exit.",
    )
    args = parser.parse_args()

    settings = get_settings()
    sms_config = sms_config_from_settings(settings)
    provider = build_sms_provider(sms_config)
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    try:
        logger.info(
            "Starting GondarSmartQ SMS worker (provider=%s, mock_mode=%s).",
            provider.provider_name,
            sms_config.mock_mode,
        )
        if args.once:
            stats = run_worker_once(session_factory, provider, sms_config)
            print("Worker single pass summary:", stats)
        else:
            run_worker_loop(session_factory, provider, sms_config)
        return 0
    except KeyboardInterrupt:
        logger.info("SMS worker stopped by user.")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
