from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, verify_csrf_protection
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import generate_csrf_token
from app.models.user import User
from app.schemas.auth import (
    AuthTokenData,
    ChangePasswordRequest,
    CsrfTokenData,
    DoctorRegisterData,
    LoginRequest,
    PatientRegisterData,
    RegisterRequest,
    SessionListData,
    UserPublic,
)
from app.schemas.system import ApiResponse
from app.services.auth_service import AuthService, to_user_public

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _auth_cookie_path(settings: Settings) -> str:
    return f"{settings.API_V1_PREFIX}/auth"


def _set_auth_cookies(
    response: Response,
    *,
    refresh_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    cookie_path = _auth_cookie_path(settings)

    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path=cookie_path,
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path=cookie_path,
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    cookie_path = _auth_cookie_path(settings)
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=cookie_path,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        httponly=True,
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        path=cookie_path,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        httponly=True,
    )


def _extract_client_ip(request: Request, settings: Settings) -> str:
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


@router.get(
    "/csrf",
    response_model=ApiResponse[CsrfTokenData],
    summary="Issue CSRF token for cookie-based auth requests",
)
def get_csrf_token(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> ApiResponse[CsrfTokenData]:
    existing = request.cookies.get(settings.CSRF_COOKIE_NAME)
    csrf_token = existing or generate_csrf_token()
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=_auth_cookie_path(settings),
    )
    return ApiResponse(
        success=True,
        message="CSRF token issued.",
        data=CsrfTokenData(csrf_token=csrf_token),
    )


@router.post(
    "/register/patient",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PatientRegisterData],
    summary="Register a new patient account",
)
def register_patient(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[PatientRegisterData]:
    service = AuthService(db, settings)
    data = service.register_patient(payload)
    return ApiResponse(
        success=True,
        message="Patient account registered successfully.",
        data=data,
    )


@router.post(
    "/register/doctor",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[DoctorRegisterData],
    summary="Register a new doctor account (pending verification)",
)
def register_doctor(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DoctorRegisterData]:
    service = AuthService(db, settings)
    data = service.register_doctor(payload)
    return ApiResponse(
        success=True,
        message="Doctor account registered successfully and is pending credential verification.",
        data=data,
    )


@router.post(
    "/login",
    response_model=ApiResponse[AuthTokenData],
    summary="Authenticate user and issue access token + HttpOnly refresh cookie",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AuthTokenData]:
    service = AuthService(db, settings)
    token_data, refresh_token = service.login(
        payload,
        client_ip=_extract_client_ip(request, settings),
    )
    _set_auth_cookies(
        response,
        refresh_token=refresh_token,
        csrf_token=token_data.csrf_token,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Authenticated successfully.",
        data=token_data,
    )


@router.post(
    "/refresh",
    response_model=ApiResponse[AuthTokenData],
    dependencies=[Depends(verify_csrf_protection)],
    summary="Rotate refresh token and issue a fresh access token",
)
def refresh_tokens(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AuthTokenData]:
    service = AuthService(db, settings)
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    try:
        token_data, new_refresh_token = service.refresh_session(raw_refresh)
    except Exception:
        _clear_auth_cookies(response, settings)
        raise

    _set_auth_cookies(
        response,
        refresh_token=new_refresh_token,
        csrf_token=token_data.csrf_token,
        settings=settings,
    )
    return ApiResponse(
        success=True,
        message="Access token refreshed successfully.",
        data=token_data,
    )


@router.post(
    "/logout",
    response_model=ApiResponse[dict[str, bool]],
    dependencies=[Depends(verify_csrf_protection)],
    summary="Revoke refresh session and clear authentication cookies",
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, bool]]:
    service = AuthService(db, settings)
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    service.logout(raw_refresh)
    _clear_auth_cookies(response, settings)
    return ApiResponse(
        success=True,
        message="Logged out successfully.",
        data={"logged_out": True},
    )


@router.get(
    "/me",
    response_model=ApiResponse[UserPublic],
    summary="Return current authenticated user profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> ApiResponse[UserPublic]:
    return ApiResponse(
        success=True,
        message="Authenticated user retrieved successfully.",
        data=to_user_public(current_user),
    )


@router.get(
    "/sessions",
    response_model=ApiResponse[SessionListData],
    summary="List active refresh sessions for the current user",
)
def list_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[SessionListData]:
    service = AuthService(db, settings)
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    data = service.list_sessions(current_user, current_refresh_token=raw_refresh)
    return ApiResponse(
        success=True,
        message="Active sessions retrieved successfully.",
        data=data,
    )


@router.delete(
    "/sessions/{session_id}",
    response_model=ApiResponse[dict[str, str]],
    summary="Revoke a specific session belonging to the current user",
)
def revoke_session(
    session_id: UUID,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, str]]:
    service = AuthService(db, settings)
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    revoked_current = service.revoke_session(
        user=current_user,
        session_id=session_id,
        current_refresh_token=raw_refresh,
    )
    if revoked_current:
        _clear_auth_cookies(response, settings)
    return ApiResponse(
        success=True,
        message="Session revoked successfully.",
        data={"revoked_session_id": str(session_id)},
    )


@router.post(
    "/change-password",
    response_model=ApiResponse[dict[str, bool]],
    summary="Change password and revoke all active sessions",
)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, bool]]:
    service = AuthService(db, settings)
    service.change_password(current_user, payload)
    _clear_auth_cookies(response, settings)
    return ApiResponse(
        success=True,
        message="Password changed successfully. Please log in again.",
        data={"relogin_required": True},
    )
