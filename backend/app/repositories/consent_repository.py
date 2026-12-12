from typing import Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.consent import ConsentStatus, PatientConsent
from app.models.doctor_auth_profile import DoctorAuthProfile, DoctorVerificationStatus
from app.models.doctor_profile import DoctorProfile
from app.models.user import AccountStatus, User, UserRole


class ConsentRepository:
    """Data access layer for patient-doctor consent relationships and verified doctor directory."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_consent(self, consent: PatientConsent) -> PatientConsent:
        self.db.add(consent)
        self.db.flush()
        return consent

    def get_by_id(self, consent_id: UUID) -> Optional[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .options(
                joinedload(PatientConsent.doctor).joinedload(User.doctor_profile),
                joinedload(PatientConsent.patient),
            )
            .where(PatientConsent.id == consent_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_active_for_pair(
        self,
        *,
        patient_user_id: UUID,
        doctor_user_id: UUID,
    ) -> Optional[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .where(
                PatientConsent.patient_user_id == patient_user_id,
                PatientConsent.doctor_user_id == doctor_user_id,
                PatientConsent.consent_status == ConsentStatus.ACTIVE.value,
            )
            .order_by(PatientConsent.granted_at.desc())
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_for_patient(self, patient_user_id: UUID) -> list[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .options(
                joinedload(PatientConsent.doctor).joinedload(User.doctor_profile),
            )
            .where(PatientConsent.patient_user_id == patient_user_id)
            .order_by(PatientConsent.granted_at.desc())
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def list_for_doctor(self, doctor_user_id: UUID) -> list[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .options(joinedload(PatientConsent.patient))
            .where(PatientConsent.doctor_user_id == doctor_user_id)
            .order_by(PatientConsent.granted_at.desc())
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def get_user_with_auth_profile(self, user_id: UUID) -> Optional[User]:
        stmt = (
            select(User)
            .options(
                joinedload(User.doctor_auth_profile),
                joinedload(User.doctor_profile),
            )
            .where(User.id == user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_verified_doctors_directory(
        self,
        *,
        search: Optional[str] = None,
        specialization: Optional[str] = None,
    ) -> list[User]:
        stmt = (
            select(User)
            .join(DoctorAuthProfile, DoctorAuthProfile.user_id == User.id)
            .outerjoin(DoctorProfile, DoctorProfile.user_id == User.id)
            .options(
                joinedload(User.doctor_auth_profile),
                joinedload(User.doctor_profile),
            )
            .where(
                User.role == UserRole.DOCTOR.value,
                User.is_active.is_(True),
                User.account_status == AccountStatus.ACTIVE.value,
                DoctorAuthProfile.verification_status == DoctorVerificationStatus.VERIFIED.value,
            )
            .order_by(User.full_name.asc())
        )
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    User.full_name.ilike(pattern),
                    DoctorProfile.clinic_name.ilike(pattern),
                    DoctorProfile.specialization.ilike(pattern),
                )
            )
        if specialization:
            stmt = stmt.where(DoctorProfile.specialization == specialization)
        return list(self.db.execute(stmt).scalars().unique().all())
