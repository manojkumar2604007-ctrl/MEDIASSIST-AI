from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.consent import ConsentScope, ConsentStatus, PatientConsent
from app.models.medical_record import (
    EyeDiagnosis,
    EyeExaminationRecord,
    EyeMedicalEncounter,
    EyeMedicalRecordVersion,
    PatientEyeMedicalHistory,
)
from app.models.user import User


class MedicalRecordRepository:
    """Data access layer for Phase 5 eye medical histories, encounters, exams, diagnoses, and versions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_user_by_id(self, user_id: UUID) -> Optional[User]:
        stmt = (
            select(User)
            .options(
                joinedload(User.doctor_auth_profile),
                joinedload(User.doctor_profile),
            )
            .where(User.id == user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    # Patient history
    def get_history_by_patient_id(
        self, patient_user_id: UUID
    ) -> Optional[PatientEyeMedicalHistory]:
        stmt = (
            select(PatientEyeMedicalHistory)
            .options(joinedload(PatientEyeMedicalHistory.patient))
            .where(PatientEyeMedicalHistory.patient_user_id == patient_user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_history(
        self, history: PatientEyeMedicalHistory
    ) -> PatientEyeMedicalHistory:
        self.db.add(history)
        self.db.flush()
        return history

    # Encounters
    def create_encounter(
        self, encounter: EyeMedicalEncounter
    ) -> EyeMedicalEncounter:
        self.db.add(encounter)
        self.db.flush()
        return encounter

    def get_encounter_by_id(
        self, encounter_id: UUID
    ) -> Optional[EyeMedicalEncounter]:
        stmt = (
            select(EyeMedicalEncounter)
            .options(
                joinedload(EyeMedicalEncounter.patient),
                joinedload(EyeMedicalEncounter.doctor).joinedload(User.doctor_profile),
                joinedload(EyeMedicalEncounter.doctor).joinedload(
                    User.doctor_auth_profile
                ),
                joinedload(EyeMedicalEncounter.examinations).joinedload(
                    EyeExaminationRecord.doctor
                ),
                joinedload(EyeMedicalEncounter.diagnoses).joinedload(
                    EyeDiagnosis.doctor
                ),
                joinedload(EyeMedicalEncounter.versions).joinedload(
                    EyeMedicalRecordVersion.changed_by
                ),
            )
            .where(EyeMedicalEncounter.id == encounter_id)
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def list_encounters_for_patient(
        self, patient_user_id: UUID
    ) -> list[EyeMedicalEncounter]:
        stmt = (
            select(EyeMedicalEncounter)
            .options(
                joinedload(EyeMedicalEncounter.patient),
                joinedload(EyeMedicalEncounter.doctor).joinedload(User.doctor_profile),
                joinedload(EyeMedicalEncounter.doctor).joinedload(
                    User.doctor_auth_profile
                ),
                joinedload(EyeMedicalEncounter.examinations),
                joinedload(EyeMedicalEncounter.diagnoses),
                joinedload(EyeMedicalEncounter.versions),
            )
            .where(EyeMedicalEncounter.patient_user_id == patient_user_id)
            .order_by(
                EyeMedicalEncounter.visit_date.desc(),
                EyeMedicalEncounter.created_at.desc(),
            )
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    # Examinations
    def create_examination(
        self, examination: EyeExaminationRecord
    ) -> EyeExaminationRecord:
        self.db.add(examination)
        self.db.flush()
        return examination

    def list_examinations_for_encounter(
        self, encounter_id: UUID
    ) -> list[EyeExaminationRecord]:
        stmt = (
            select(EyeExaminationRecord)
            .options(joinedload(EyeExaminationRecord.doctor))
            .where(EyeExaminationRecord.encounter_id == encounter_id)
            .order_by(
                EyeExaminationRecord.examination_date.desc(),
                EyeExaminationRecord.created_at.desc(),
            )
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    # Diagnoses
    def create_diagnosis(self, diagnosis: EyeDiagnosis) -> EyeDiagnosis:
        self.db.add(diagnosis)
        self.db.flush()
        return diagnosis

    def list_diagnoses_for_encounter(
        self, encounter_id: UUID
    ) -> list[EyeDiagnosis]:
        stmt = (
            select(EyeDiagnosis)
            .options(joinedload(EyeDiagnosis.doctor))
            .where(EyeDiagnosis.encounter_id == encounter_id)
            .order_by(
                EyeDiagnosis.recorded_at.desc(),
                EyeDiagnosis.created_at.desc(),
            )
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    # Versions
    def create_version(
        self, version: EyeMedicalRecordVersion
    ) -> EyeMedicalRecordVersion:
        self.db.add(version)
        self.db.flush()
        return version

    def get_latest_version_for_encounter(
        self, encounter_id: UUID
    ) -> Optional[EyeMedicalRecordVersion]:
        stmt = (
            select(EyeMedicalRecordVersion)
            .where(EyeMedicalRecordVersion.encounter_id == encounter_id)
            .order_by(EyeMedicalRecordVersion.version_number.desc())
            .limit(1)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_versions_for_encounter(
        self, encounter_id: UUID
    ) -> list[EyeMedicalRecordVersion]:
        stmt = (
            select(EyeMedicalRecordVersion)
            .options(joinedload(EyeMedicalRecordVersion.changed_by))
            .where(EyeMedicalRecordVersion.encounter_id == encounter_id)
            .order_by(EyeMedicalRecordVersion.version_number.desc())
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    # Authorized patients helper for doctors
    def list_doctor_active_consents_with_patients(
        self, doctor_user_id: UUID
    ) -> list[PatientConsent]:
        stmt = (
            select(PatientConsent)
            .options(joinedload(PatientConsent.patient))
            .where(
                PatientConsent.doctor_user_id == doctor_user_id,
                PatientConsent.consent_status == ConsentStatus.ACTIVE.value,
                PatientConsent.revoked_at.is_(None),
            )
            .order_by(PatientConsent.granted_at.desc())
        )
        consents = list(self.db.execute(stmt).scalars().unique().all())
        return [
            c
            for c in consents
            if ConsentScope.EYE_MEDICAL_RECORDS.value in (c.access_scopes or [])
        ]

    def get_patient_encounter_stats(
        self, patient_user_id: UUID
    ) -> tuple[int, Optional[object]]:
        stmt = select(
            func.count(EyeMedicalEncounter.id),
            func.max(EyeMedicalEncounter.visit_date),
        ).where(EyeMedicalEncounter.patient_user_id == patient_user_id)
        row = self.db.execute(stmt).one()
        return int(row[0] or 0), row[1]
