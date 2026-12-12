"""Secure administrator account provisioning CLI for MediAssist AI.

Usage:
    python -m app.cli.create_admin --email admin@clinic.org --full-name "Clinic Admin"
    python create_admin.py --email admin@clinic.org --full-name "Clinic Admin"
"""

import argparse
import getpass as _getpass_module
import sys
from typing import Callable

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.core.security import hash_password, normalize_email, validate_password_policy
from app.models.user import AccountStatus, User, UserRole
from app.repositories.auth_repository import AuthRepository

getpass = _getpass_module.getpass
_ORIGINAL_GETPASS: Callable[..., str] = _getpass_module.getpass


def create_admin_account(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
) -> User:
    """Create a single administrator account in PostgreSQL safely."""
    try:
        validated = validate_email(email, check_deliverability=False)
        normalized_email = normalize_email(validated.normalized)
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid email address: {exc}") from exc

    cleaned_name = " ".join(full_name.split())
    if len(cleaned_name) < 2:
        raise ValueError("Full name must be at least 2 characters long.")

    validate_password_policy(password)

    repo = AuthRepository(db)
    if repo.get_user_by_email(normalized_email) is not None:
        raise ValueError("An account with this email already exists.")

    password_hash = hash_password(password)
    admin_user = repo.create_user(
        email=normalized_email,
        password_hash=password_hash,
        full_name=cleaned_name,
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
        is_active=True,
    )
    db.commit()
    db.refresh(admin_user)
    return admin_user


def _read_secret(prompt: str) -> str:
    """Read password securely from the interactive terminal."""
    is_mocked = (
        getpass is not _ORIGINAL_GETPASS
        or _getpass_module.getpass is not _ORIGINAL_GETPASS
    )

    if is_mocked:
        fn = getpass if getpass is not _ORIGINAL_GETPASS else _getpass_module.getpass
        return fn(prompt)

    try:
        return _getpass_module.getpass(prompt, stream=sys.stderr)
    except (EOFError, KeyboardInterrupt):
        raise
    except Exception:
        raise RuntimeError(
            "Unable to read password securely. Run this command in a normal terminal."
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Provision an administrator account for MediAssist AI."
    )
    parser.add_argument("--email", help="Administrator email address")
    parser.add_argument("--full-name", help="Administrator full name")
    args = parser.parse_args(argv)

    email = (args.email or input("Admin email: ")).strip()
    full_name = (args.full_name or input("Admin full name: ")).strip()
    password = _read_secret("Admin password (min 10 chars, hidden): ")
    confirm = _read_secret("Confirm admin password (hidden): ")

    if not password:
        print("Error: Admin password cannot be empty.", file=sys.stderr)
        return 1
    if password != confirm:
        print("Error: Passwords do not match.", file=sys.stderr)
        return 1

    try:
        session_factory = get_session_factory()
    except Exception as exc:  # noqa: BLE001
        print(f"Error initializing database connection: {type(exc).__name__}", file=sys.stderr)
        return 1

    if session_factory is None:
        print(
            "Error: DATABASE_URL is not configured in backend/.env.",
            file=sys.stderr,
        )
        return 1

    db = session_factory()
    try:
        admin_user = create_admin_account(
            db,
            email=email,
            full_name=full_name,
            password=password,
        )
        print(
            f"Admin account created successfully (id={admin_user.id}, email={admin_user.email})."
        )
        return 0
    except SQLAlchemyError as exc:
        db.rollback()
        print(
            f"Database error creating admin account ({type(exc).__name__}). Verify database connection and migrations.",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        print(f"Error creating admin account: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
