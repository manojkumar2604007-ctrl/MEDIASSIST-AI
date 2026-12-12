from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.models.doctor_auth_profile import DoctorAuthProfile, DoctorVerificationStatus
from app.models.refresh_session import RefreshSession
from app.models.user import AccountStatus, User, UserRole


class AuthRepository:
    """Database persistence operations for authentication and refresh sessions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_by_email(self, email: str) -> Optional[User]:
        stmt = (
            select(User)
            .options(joinedload(User.doctor_auth_profile))
            .where(User.email == email)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_user_by_id(self, user_id: UUID) -> Optional[User]:
        stmt = (
            select(User)
            .options(joinedload(User.doctor_auth_profile))
            .where(User.id == user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        full_name: str,
        role: UserRole,
        account_status: AccountStatus = AccountStatus.ACTIVE,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email,
            password_hash=password_hash,
            full_name=full_name,
            role=role.value,
            account_status=account_status.value,
            is_active=is_active,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def create_doctor_profile(
        self,
        *,
        user_id: UUID,
        verification_status: DoctorVerificationStatus = DoctorVerificationStatus.PENDING,
    ) -> DoctorAuthProfile:
        profile = DoctorAuthProfile(
            user_id=user_id,
            verification_status=verification_status.value,
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def create_refresh_session(
        self,
        *,
        session_id: UUID,
        user_id: UUID,
        family_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> RefreshSession:
        session = RefreshSession(
            id=session_id,
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db.add(session)
        self.db.flush()
        return session

    def get_refresh_session_by_hash(self, token_hash: str) -> Optional[RefreshSession]:
        stmt = select(RefreshSession).where(RefreshSession.token_hash == token_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_refresh_session_by_id_for_user(
        self,
        session_id: UUID,
        user_id: UUID,
    ) -> Optional[RefreshSession]:
        stmt = select(RefreshSession).where(
            RefreshSession.id == session_id,
            RefreshSession.user_id == user_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_active_sessions_for_user(self, user_id: UUID) -> list[RefreshSession]:
        now = datetime.now(timezone.utc)
        stmt = (
            select(RefreshSession)
            .where(
                RefreshSession.user_id == user_id,
                RefreshSession.revoked_at.is_(None),
                RefreshSession.expires_at > now,
            )
            .order_by(RefreshSession.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def revoke_session_family(self, family_id: UUID, revoked_at: datetime) -> None:
        stmt = (
            update(RefreshSession)
            .where(
                RefreshSession.family_id == family_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        self.db.execute(stmt)

    def revoke_all_user_sessions(self, user_id: UUID, revoked_at: datetime) -> None:
        stmt = (
            update(RefreshSession)
            .where(
                RefreshSession.user_id == user_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        self.db.execute(stmt)
