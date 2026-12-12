from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import login_rate_limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_csrf_token,
    hash_password,
    hash_token,
    normalize_email,
    verify_password,
)
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.user import AccountStatus, User, UserRole
from app.repositories.auth_repository import AuthRepository
from app.schemas.auth import (
    AuthTokenData,
    ChangePasswordRequest,
    DoctorRegisterData,
    LoginRequest,
    PatientRegisterData,
    RegisterRequest,
    SessionItem,
    SessionListData,
    UserPublic,
)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_user_public(user: User) -> UserPublic:
    verification_status: Optional[str] = None
    if user.role == UserRole.DOCTOR.value and user.doctor_auth_profile is not None:
        verification_status = user.doctor_auth_profile.verification_status

    return UserPublic(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        account_status=user.account_status,
        is_active=user.is_active,
        verification_status=verification_status,
        created_at=user.created_at,
        updated_at=user.updated_at,
        last_login_at=user.last_login_at,
    )


def ensure_user_account_active(user: User) -> None:
    if not user.is_active or user.account_status != AccountStatus.ACTIVE.value:
        raise AppError(
            message="Account is suspended or disabled. Please contact an administrator.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="ACCOUNT_INACTIVE",
        )


class AuthService:
    """Authentication and session lifecycle business logic."""

    def __init__(self, db: Session, settings: Optional[Settings] = None) -> None:
        self.db = db
        self.repo = AuthRepository(db)
        self.settings = settings or get_settings()

    def register_patient(self, payload: RegisterRequest) -> PatientRegisterData:
        email = normalize_email(str(payload.email))
        if self.repo.get_user_by_email(email) is not None:
            raise AppError(
                message="An account with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="EMAIL_ALREADY_EXISTS",
            )

        password_hash = hash_password(payload.password)
        try:
            user = self.repo.create_user(
                email=email,
                password_hash=password_hash,
                full_name=payload.full_name,
                role=UserRole.PATIENT,
                account_status=AccountStatus.ACTIVE,
                is_active=True,
            )
            self.db.commit()
            self.db.refresh(user)
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="An account with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="EMAIL_ALREADY_EXISTS",
            ) from exc

        return PatientRegisterData(user=to_user_public(user))

    def register_doctor(self, payload: RegisterRequest) -> DoctorRegisterData:
        email = normalize_email(str(payload.email))
        if self.repo.get_user_by_email(email) is not None:
            raise AppError(
                message="An account with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="EMAIL_ALREADY_EXISTS",
            )

        password_hash = hash_password(payload.password)
        try:
            user = self.repo.create_user(
                email=email,
                password_hash=password_hash,
                full_name=payload.full_name,
                role=UserRole.DOCTOR,
                account_status=AccountStatus.ACTIVE,
                is_active=True,
            )
            profile = self.repo.create_doctor_profile(
                user_id=user.id,
                verification_status=DoctorVerificationStatus.PENDING,
            )
            self.db.commit()
            self.db.refresh(user)
            self.db.refresh(profile)
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="An account with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="EMAIL_ALREADY_EXISTS",
            ) from exc

        return DoctorRegisterData(
            user=to_user_public(user),
            verification_status=profile.verification_status,
        )

    def login(
        self,
        payload: LoginRequest,
        *,
        client_ip: str = "unknown",
    ) -> tuple[AuthTokenData, str]:
        email = normalize_email(str(payload.email))
        ip_key = f"login_ip:{client_ip}"
        pair_key = f"login_pair:{client_ip}:{email}"
        email_key = f"login_email:{email}"
        max_attempts = self.settings.LOGIN_RATE_LIMIT_ATTEMPTS
        window_seconds = self.settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS

        login_rate_limiter.check_limit(ip_key, max_attempts * 4, window_seconds)
        login_rate_limiter.check_limit(pair_key, max_attempts, window_seconds)
        login_rate_limiter.check_limit(email_key, max_attempts * 2, window_seconds)

        user = self.repo.get_user_by_email(email)
        if user is None or not verify_password(payload.password, user.password_hash):
            login_rate_limiter.record_attempt(ip_key, window_seconds)
            login_rate_limiter.record_attempt(pair_key, window_seconds)
            login_rate_limiter.record_attempt(email_key, window_seconds)
            raise AppError(
                message="Invalid email or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="INVALID_CREDENTIALS",
            )

        ensure_user_account_active(user)

        login_rate_limiter.reset_key(pair_key)
        login_rate_limiter.reset_key(email_key)

        now = datetime.now(timezone.utc)
        user.last_login_at = now

        session_id = uuid4()
        family_id = uuid4()
        refresh_token, refresh_expires_at = create_refresh_token(
            user_id=user.id,
            session_id=session_id,
            family_id=family_id,
            settings=self.settings,
        )
        self.repo.create_refresh_session(
            session_id=session_id,
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_expires_at,
        )
        self.db.commit()
        self.db.refresh(user)

        access_token, expires_in = create_access_token(
            user_id=user.id,
            role=user.role,
            settings=self.settings,
        )
        csrf_token = generate_csrf_token()

        return (
            AuthTokenData(
                user=to_user_public(user),
                access_token=access_token,
                token_type="bearer",
                expires_in=expires_in,
                csrf_token=csrf_token,
            ),
            refresh_token,
        )

    def refresh_session(self, raw_refresh_token: Optional[str]) -> tuple[AuthTokenData, str]:
        if not raw_refresh_token:
            raise AppError(
                message="Refresh token is missing.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="MISSING_REFRESH_TOKEN",
            )

        payload = decode_token(
            raw_refresh_token,
            expected_type="refresh",
            settings=self.settings,
        )

        try:
            token_user_id = UUID(str(payload["sub"]))
        except (KeyError, ValueError) as exc:
            raise AppError(
                message="Invalid refresh token subject.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="INVALID_TOKEN",
            ) from exc

        token_digest = hash_token(raw_refresh_token)
        existing_session = self.repo.get_refresh_session_by_hash(token_digest)
        if existing_session is None:
            raise AppError(
                message="Refresh session not found.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="INVALID_REFRESH_SESSION",
            )

        now = datetime.now(timezone.utc)

        # Reuse detection: an already-revoked or replaced token was presented again
        if (
            existing_session.revoked_at is not None
            or existing_session.replaced_by_session_id is not None
        ):
            self.repo.revoke_session_family(existing_session.family_id, now)
            self.db.commit()
            raise AppError(
                message="Refresh token reuse detected. Session family has been revoked.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="REFRESH_TOKEN_REUSE_DETECTED",
            )

        if _as_utc(existing_session.expires_at) <= now:
            existing_session.revoked_at = now
            self.db.commit()
            raise AppError(
                message="Refresh session has expired.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="REFRESH_SESSION_EXPIRED",
            )

        if existing_session.user_id != token_user_id:
            self.repo.revoke_session_family(existing_session.family_id, now)
            self.db.commit()
            raise AppError(
                message="Refresh session mismatch.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="INVALID_REFRESH_SESSION",
            )

        user = self.repo.get_user_by_id(existing_session.user_id)
        if user is None:
            self.repo.revoke_session_family(existing_session.family_id, now)
            self.db.commit()
            raise AppError(
                message="User account not found.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="USER_NOT_FOUND",
            )

        ensure_user_account_active(user)

        new_session_id = uuid4()
        new_refresh_token, new_expires_at = create_refresh_token(
            user_id=user.id,
            session_id=new_session_id,
            family_id=existing_session.family_id,
            settings=self.settings,
        )
        self.repo.create_refresh_session(
            session_id=new_session_id,
            user_id=user.id,
            family_id=existing_session.family_id,
            token_hash=hash_token(new_refresh_token),
            expires_at=new_expires_at,
        )

        existing_session.revoked_at = now
        existing_session.last_used_at = now
        existing_session.replaced_by_session_id = new_session_id
        self.db.commit()

        access_token, expires_in = create_access_token(
            user_id=user.id,
            role=user.role,
            settings=self.settings,
        )
        csrf_token = generate_csrf_token()

        return (
            AuthTokenData(
                user=to_user_public(user),
                access_token=access_token,
                token_type="bearer",
                expires_in=expires_in,
                csrf_token=csrf_token,
            ),
            new_refresh_token,
        )

    def logout(self, raw_refresh_token: Optional[str]) -> None:
        if not raw_refresh_token:
            return
        existing_session = self.repo.get_refresh_session_by_hash(
            hash_token(raw_refresh_token)
        )
        if existing_session is not None and existing_session.revoked_at is None:
            existing_session.revoked_at = datetime.now(timezone.utc)
            self.db.commit()

    def list_sessions(
        self,
        user: User,
        current_refresh_token: Optional[str] = None,
    ) -> SessionListData:
        current_hash = hash_token(current_refresh_token) if current_refresh_token else None
        sessions = self.repo.list_active_sessions_for_user(user.id)
        items = [
            SessionItem(
                id=s.id,
                family_id=s.family_id,
                created_at=s.created_at,
                last_used_at=s.last_used_at,
                expires_at=s.expires_at,
                is_current=(current_hash is not None and s.token_hash == current_hash),
            )
            for s in sessions
        ]
        return SessionListData(sessions=items)

    def revoke_session(
        self,
        *,
        user: User,
        session_id: UUID,
        current_refresh_token: Optional[str] = None,
    ) -> bool:
        target = self.repo.get_refresh_session_by_id_for_user(session_id, user.id)
        if target is None:
            raise AppError(
                message="Session not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="SESSION_NOT_FOUND",
            )

        now = datetime.now(timezone.utc)
        if target.revoked_at is None:
            target.revoked_at = now
            self.db.commit()

        revoked_current = bool(
            current_refresh_token and target.token_hash == hash_token(current_refresh_token)
        )
        return revoked_current

    def change_password(self, user: User, payload: ChangePasswordRequest) -> None:
        if not verify_password(payload.current_password, user.password_hash):
            raise AppError(
                message="Current password is incorrect.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_CURRENT_PASSWORD",
            )

        user.password_hash = hash_password(payload.new_password)
        now = datetime.now(timezone.utc)
        self.repo.revoke_all_user_sessions(user.id, now)
        self.db.commit()
