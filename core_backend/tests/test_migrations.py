"""Tests verifying Alembic migration scripts and PostgreSQL DDL generation."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

CORE_BACKEND_ROOT = Path(__file__).resolve().parent.parent


def test_alembic_upgrade_and_downgrade_on_temp_sqlite(tmp_path) -> None:
    db_path = tmp_path / "alembic_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+pysqlite:///{db_path}"
    env["JWT_SECRET_KEY"] = "unit-test-jwt-secret-key-minimum-32-characters-long"

    upgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=CORE_BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert upgrade.returncode == 0, upgrade.stderr

    engine = create_engine(env["DATABASE_URL"])
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert {
        "alembic_version",
        "facilities",
        "users",
        "departments",
        "services",
        "providers",
        "refresh_tokens",
        "staff_facility_assignments",
        "provider_schedules",
        "appointments",
        "appointment_audit_logs",
        "queue_counters",
        "queue_tickets",
        "queue_events",
        "notification_preferences",
        "notifications",
    }.issubset(tables)

    downgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "base"],
        cwd=CORE_BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert downgrade.returncode == 0, downgrade.stderr


def test_alembic_offline_postgresql_sql_generation() -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = (
        "postgresql+psycopg://gondarsmartq_user:test_only@127.0.0.1:5432/gondarsmartq_db"
    )
    env["JWT_SECRET_KEY"] = "unit-test-jwt-secret-key-minimum-32-characters-long"
    offline = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=CORE_BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert offline.returncode == 0, offline.stderr
    sql_out = offline.stdout
    for table_name in (
        "facilities",
        "users",
        "departments",
        "services",
        "providers",
        "refresh_tokens",
        "staff_facility_assignments",
        "provider_schedules",
        "appointments",
        "appointment_audit_logs",
        "queue_counters",
        "queue_tickets",
        "queue_events",
        "notification_preferences",
        "notifications",
    ):
        assert f"CREATE TABLE {table_name}" in sql_out
