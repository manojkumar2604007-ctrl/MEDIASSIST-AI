from typing import Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.patient_profile import PatientProfile


class PatientRepository:
    """Data access layer for patient profiles."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_user_id(self, user_id: UUID) -> Optional[PatientProfile]:
        stmt = (
            select(PatientProfile)
            .options(joinedload(PatientProfile.user))
            .where(PatientProfile.user_id == user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_by_id_or_user_id(self, identifier: UUID) -> Optional[PatientProfile]:
        stmt = (
            select(PatientProfile)
            .options(joinedload(PatientProfile.user))
            .where(
                or_(
                    PatientProfile.id == identifier,
                    PatientProfile.user_id == identifier,
                )
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create(self, profile: PatientProfile) -> PatientProfile:
        self.db.add(profile)
        self.db.flush()
        return profile
