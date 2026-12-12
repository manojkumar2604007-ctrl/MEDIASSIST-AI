from typing import Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.doctor_profile import DoctorProfile
from app.models.user import User


class DoctorRepository:
    """Data access layer for doctor profiles."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_user_id(self, user_id: UUID) -> Optional[DoctorProfile]:
        stmt = (
            select(DoctorProfile)
            .options(joinedload(DoctorProfile.user).joinedload(User.doctor_auth_profile))
            .where(DoctorProfile.user_id == user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_by_id_or_user_id(self, identifier: UUID) -> Optional[DoctorProfile]:
        stmt = (
            select(DoctorProfile)
            .options(joinedload(DoctorProfile.user).joinedload(User.doctor_auth_profile))
            .where(
                or_(
                    DoctorProfile.id == identifier,
                    DoctorProfile.user_id == identifier,
                )
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create(self, profile: DoctorProfile) -> DoctorProfile:
        self.db.add(profile)
        self.db.flush()
        return profile
