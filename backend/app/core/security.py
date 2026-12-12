from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any
from uuid import UUID, uuid4

from fastapi import status
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

_password_hasher = PasswordHash((Argon2Hasher(),))


def normalize_email(email: str) -> str:
    """Normalize an email address for consistent uniqueness and lookup."""
    return email.strip().lower()


def validate_password_policy(password: str) -> None:
    """Enforce password length bounds before hashing."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must not exceed {MAX_PASSWORD_LENGTH} characters."
        )


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    validate_password_policy(password)
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    if not plain_password or not password_hash:
        return False
    if len(plain_password) > MAX_PASSWORD_LENGTH:
        return False
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except Exception:  # noqa: BLE001
        return False


def hash_token(raw_token: str) -> str:
    """Return a SHA-256 hex digest of a refresh token for database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a cryptographically random CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_tokens(cookie_token: str | None, header_token: str | None) -> bool:
    """Compare CSRF cookie and request header tokens in constant time."""
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token, header_token)


def create_access_token(
    *,
    user_id: UUID,
    role: str,
    settings: Settings | None = None,
) -> tuple[str, int]:
    """Create a short-lived signed JWT access token and return (token, expires_in_seconds)."""
    resolved = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=resolved.ACCESS_TOKEN_EXPIRE_MINUTES)
    exp = now + expires_delta

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid4()),
    }
    if resolved.JWT_ISSUER.strip():
        payload["iss"] = resolved.JWT_ISSUER.strip()
    if resolved.JWT_AUDIENCE.strip():
        payload["aud"] = resolved.JWT_AUDIENCE.strip()
    token = jwt.encode(
        payload,
        resolved.jwt_signing_key,
        algorithm=resolved.JWT_ALGORITHM,
    )
    return token, int(expires_delta.total_seconds())


def create_refresh_token(
    *,
    user_id: UUID,
    session_id: UUID,
    family_id: UUID,
    settings: Settings | None = None,
) -> tuple[str, datetime]:
    """Create a signed, high-entropy JWT refresh token and return (token, expires_at)."""
    resolved = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=resolved.REFRESH_TOKEN_EXPIRE_DAYS)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "fid": str(family_id),
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": secrets.token_urlsafe(32),
    }
    if resolved.JWT_ISSUER.strip():
        payload["iss"] = resolved.JWT_ISSUER.strip()
    if resolved.JWT_AUDIENCE.strip():
        payload["aud"] = resolved.JWT_AUDIENCE.strip()
    token = jwt.encode(
        payload,
        resolved.jwt_signing_key,
        algorithm=resolved.JWT_ALGORITHM,
    )
    return token, expires_at


def decode_token(
    token: str,
    *,
    expected_type: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Decode and validate a JWT signature, expiration, and explicit token type."""
    resolved = settings or get_settings()
    decode_kwargs: dict[str, Any] = {
        "algorithms": [resolved.JWT_ALGORITHM],
        "options": {"require": ["exp", "sub", "type", "jti"]},
    }
    if resolved.JWT_ISSUER.strip():
        decode_kwargs["issuer"] = resolved.JWT_ISSUER.strip()
    if resolved.JWT_AUDIENCE.strip():
        decode_kwargs["audience"] = resolved.JWT_AUDIENCE.strip()

    try:
        payload = jwt.decode(
            token,
            resolved.jwt_signing_key,
            **decode_kwargs,
        )
    except ExpiredSignatureError as exc:
        raise AppError(
            message="Token has expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="TOKEN_EXPIRED",
        ) from exc
    except InvalidTokenError as exc:
        raise AppError(
            message="Invalid authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_TOKEN",
        ) from exc

    token_type = payload.get("type")
    if token_type != expected_type:
        raise AppError(
            message="Invalid token type.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_TOKEN_TYPE",
        )

    return payload
