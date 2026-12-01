"""SQLAlchemy 2.x engine, session management, and safe connectivity helpers."""

from __future__ import annotations

import logging
from collections.abc import Generator

from fastapi import Request
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

logger = logging.getLogger("gondarsmartq.core_backend.database")


class Base(DeclarativeBase):
    """Declarative base class for all GondarSmartQ Core Backend ORM models."""


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy Engine configured for PostgreSQL (psycopg 3) or SQLite test DB."""
    if not database_url or not database_url.strip():
        raise ValueError("database_url must be a non-empty connection string.")

    connect_args: dict[str, object] = {}
    engine_kwargs: dict[str, object] = {"pool_pre_ping": True}

    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        connect_args["connect_timeout"] = 5

    return create_engine(
        database_url,
        connect_args=connect_args,
        **engine_kwargs,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a configured SQLAlchemy SessionLocal factory."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )


def check_database_connection(session_factory: sessionmaker[Session] | None) -> tuple[bool, str]:
    """Safely verify database connectivity without exposing credentials or tracebacks."""
    if session_factory is None:
        return False, "unconfigured"

    try:
        with session_factory() as session:
            session.execute(text("SELECT 1"))
        return True, "connected"
    except SQLAlchemyError as exc:
        # Log only the exception class name, never connection strings or credentials
        logger.warning("Database health check failed (%s).", exc.__class__.__name__)
        return False, "unavailable"
    except Exception as exc:
        logger.warning("Unexpected database health check error (%s).", exc.__class__.__name__)
        return False, "unavailable"


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy Session."""
    session_factory: sessionmaker[Session] | None = getattr(
        request.app.state, "session_factory", None
    )
    if session_factory is None:
        raise RuntimeError("Database session factory is not configured.")

    session = session_factory()
    try:
        yield session
    finally:
        session.close()
