"""Tests for the one-time interactive initial ADMIN bootstrap CLI."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.cli.bootstrap_admin import bootstrap_initial_admin
from app.core.database import Base, create_db_engine, create_session_factory
from app.core.security import verify_password
from app.models.user import User, UserRole


def test_bootstrap_initial_admin_creates_single_admin_and_refuses_second(tmp_path) -> None:
    db_file = tmp_path / "bootstrap.db"
    engine = create_db_engine(f"sqlite+pysqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    sf = create_session_factory(engine)

    inputs = iter(["Initial System Admin", "0911000099", "admin.init@example.org"])
    passwords = iter(["AdminPass123", "AdminPass123"])

    with sf() as db:
        admin = bootstrap_initial_admin(
            db,
            input_fn=lambda _p: next(inputs),
            password_fn=lambda _p: next(passwords),
        )
        assert admin.role == UserRole.ADMIN
        assert admin.phone_number == "+251911000099"
        assert verify_password("AdminPass123", admin.hashed_password) is True

        # Second attempt must be refused
        with pytest.raises(RuntimeError, match="already exists"):
            bootstrap_initial_admin(
                db,
                input_fn=lambda _p: "Second Admin",
                password_fn=lambda _p: "AdminPass123",
            )

        admins = db.scalars(select(User).where(User.role == UserRole.ADMIN)).all()
        assert len(admins) == 1

    engine.dispose()
