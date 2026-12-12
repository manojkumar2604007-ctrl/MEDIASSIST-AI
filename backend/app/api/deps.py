from typing import Callable
from uuid import UUID

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import decode_token, verify_csrf_tokens
from app.models.user import User, UserRole
from app.repositories.auth_repository import AuthRepository
from app.services.auth_service import ensure_user_account_active

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Authenticate Bearer access token and return the authoritative DB User."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError(
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="NOT_AUTHENTICATED",
        )

    payload = decode_token(
        credentials.credentials,
        expected_type="access",
        settings=settings,
    )

    try:
        user_id = UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise AppError(
            message="Invalid access token subject.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_TOKEN",
        ) from exc

    repo = AuthRepository(db)
    user = repo.get_user_by_id(user_id)
    if user is None:
        raise AppError(
            message="Authenticated user no longer exists.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="USER_NOT_FOUND",
        )

    ensure_user_account_active(user)
    return user


def require_role(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Build a FastAPI dependency enforcing authoritative DB role membership."""
    allowed_values = {role.value for role in allowed_roles}

    def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_values:
            raise AppError(
                message="You do not have permission to access this resource.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )
        return current_user

    return _role_guard


require_patient = require_role(UserRole.PATIENT)
require_doctor = require_role(UserRole.DOCTOR)
require_admin = require_role(UserRole.ADMIN)


def verify_csrf_protection(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce origin check and double-submit CSRF validation on cookie-based endpoints."""
    origin = request.headers.get("origin")
    if origin:
        normalized_origin = origin.strip().rstrip("/")
        if normalized_origin not in settings.cors_origins:
            raise AppError(
                message="Request origin is not permitted.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CSRF_ORIGIN_FORBIDDEN",
            )

    csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("x-csrf-token")
    if not verify_csrf_tokens(csrf_cookie, csrf_header):
        raise AppError(
            message="Invalid or missing CSRF token.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CSRF_VALIDATION_FAILED",
        )
