"""One-time interactive CLI to bootstrap the initial ADMIN user securely.

Refuses execution if any ADMIN user already exists, prompts for password
without echoing to the terminal, validates inputs, and stores only an Argon2id
password hash.
"""

from __future__ import annotations

import getpass
import sys
from collections.abc import Callable

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_db_engine, create_session_factory
from app.core.security import (
    hash_password,
    normalize_phone_number,
    validate_password_complexity,
)
from app.models.user import User, UserRole

_EMAIL_ADAPTER = TypeAdapter(EmailStr)


def bootstrap_initial_admin(
    db: Session,
    *,
    input_fn: Callable[[str], str] = input,
    password_fn: Callable[[str], str] = getpass.getpass,
) -> User:
    """Create the first ADMIN account interactively if none exists."""
    existing_admins = db.scalar(
        select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)
    )
    if existing_admins and existing_admins > 0:
        raise RuntimeError(
            "An ADMIN account already exists. Initial bootstrap is disabled to prevent duplicate privileged accounts."
        )

    full_name = " ".join(input_fn("Admin full name: ").split())
    if len(full_name) < 2:
        raise ValueError("Full name must contain at least 2 characters.")

    raw_phone = input_fn("Admin phone number (e.g. 0912345678 or +251912345678): ")
    phone_number = normalize_phone_number(raw_phone)

    raw_email = input_fn("Admin email (optional, press Enter to skip): ").strip()
    email: str | None = None
    if raw_email:
        try:
            email = str(_EMAIL_ADAPTER.validate_python(raw_email)).lower()
        except ValidationError as exc:
            raise ValueError("Invalid email address format.") from exc

    if db.scalar(select(User).where(User.phone_number == phone_number)) is not None:
        raise ValueError("An account with this phone number already exists.")
    if email is not None and db.scalar(select(User).where(User.email == email)) is not None:
        raise ValueError("An account with this email address already exists.")

    password = password_fn("Admin password (hidden): ")
    password_confirm = password_fn("Confirm admin password (hidden): ")
    if password != password_confirm:
        raise ValueError("Password and confirmation do not match.")
    validate_password_complexity(password)

    admin_user = User(
        full_name=full_name,
        phone_number=phone_number,
        email=email,
        hashed_password=hash_password(password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)
    return admin_user


def main() -> int:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        with session_factory() as db:
            admin = bootstrap_initial_admin(db)
            print(
                f"Initial ADMIN account created successfully: id={admin.id}, phone={admin.phone_number}"
            )
            return 0
    except (RuntimeError, ValueError) as exc:
        print(f"Bootstrap aborted: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
