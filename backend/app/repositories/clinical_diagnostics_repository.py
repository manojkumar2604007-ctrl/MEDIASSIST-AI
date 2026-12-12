from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.clinical_diagnostics import FundusImage, OctRecord, VisionTest
from app.models.consent import ConsentScope, ConsentStatus, PatientConsent
from app.models.medical_record import EyeMedicalEncounter


class ClinicalDiagnosticsRepository:
    """Data access layer for Phase 6 fundus images, OCT records, and vision tests."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_encounter_by_id(
        self, encounter_id: UUID
    ) -> Optional[EyeMedicalEncounter]:
        stmt = select(EyeMedicalEncounter).where(
            EyeMedicalEncounter.id == encounter_id
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_doctor_consents_for_scope(
        self,
        *,
        doctor_user_id: UUID,
        required_scope: ConsentScope,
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
            if required_scope.value in (c.access_scopes or [])
        ]

    # ------------------------------------------------------------------
    # Fundus Images
    # ------------------------------------------------------------------
    def create_fundus_image(self, image: FundusImage) -> FundusImage:
        self.db.add(image)
        self.db.flush()
        return image

    def get_fundus_image_by_id(self, image_id: UUID) -> Optional[FundusImage]:
        stmt = (
            select(FundusImage)
            .options(
                joinedload(FundusImage.patient),
                joinedload(FundusImage.uploaded_by),
                joinedload(FundusImage.clinician_notes_author),
            )
            .where(FundusImage.id == image_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_fundus_images_for_patient(
        self,
        patient_user_id: UUID,
        *,
        eye_side: Optional[str] = None,
        include_archived: bool = False,
    ) -> list[FundusImage]:
        stmt = (
            select(FundusImage)
            .options(
                joinedload(FundusImage.patient),
                joinedload(FundusImage.uploaded_by),
                joinedload(FundusImage.clinician_notes_author),
            )
            .where(FundusImage.patient_user_id == patient_user_id)
        )
        if eye_side:
            stmt = stmt.where(FundusImage.eye_side == eye_side)
        if not include_archived:
            stmt = stmt.where(FundusImage.record_status != "ARCHIVED")
        stmt = stmt.order_by(
            FundusImage.uploaded_at.desc(), FundusImage.created_at.desc()
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    # ------------------------------------------------------------------
    # OCT Records
    # ------------------------------------------------------------------
    def create_oct_record(self, record: OctRecord) -> OctRecord:
        self.db.add(record)
        self.db.flush()
        return record

    def get_oct_record_by_id(self, record_id: UUID) -> Optional[OctRecord]:
        stmt = (
            select(OctRecord)
            .options(
                joinedload(OctRecord.patient),
                joinedload(OctRecord.uploaded_by),
                joinedload(OctRecord.clinician_observations_author),
            )
            .where(OctRecord.id == record_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_oct_records_for_patient(
        self,
        patient_user_id: UUID,
        *,
        eye_side: Optional[str] = None,
        include_archived: bool = False,
    ) -> list[OctRecord]:
        stmt = (
            select(OctRecord)
            .options(
                joinedload(OctRecord.patient),
                joinedload(OctRecord.uploaded_by),
                joinedload(OctRecord.clinician_observations_author),
            )
            .where(OctRecord.patient_user_id == patient_user_id)
        )
        if eye_side:
            stmt = stmt.where(OctRecord.eye_side == eye_side)
        if not include_archived:
            stmt = stmt.where(OctRecord.record_status != "ARCHIVED")
        stmt = stmt.order_by(OctRecord.scan_date.desc(), OctRecord.created_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())

    # ------------------------------------------------------------------
    # Vision Tests
    # ------------------------------------------------------------------
    def create_vision_test(self, vision_test: VisionTest) -> VisionTest:
        self.db.add(vision_test)
        self.db.flush()
        return vision_test

    def get_vision_test_by_id(self, test_id: UUID) -> Optional[VisionTest]:
        stmt = (
            select(VisionTest)
            .options(
                joinedload(VisionTest.patient),
                joinedload(VisionTest.recorded_by),
            )
            .where(VisionTest.id == test_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_vision_tests_for_patient(
        self,
        patient_user_id: UUID,
        *,
        test_type: Optional[str] = None,
        chronological_asc: bool = False,
    ) -> list[VisionTest]:
        stmt = (
            select(VisionTest)
            .options(
                joinedload(VisionTest.patient),
                joinedload(VisionTest.recorded_by),
            )
            .where(VisionTest.patient_user_id == patient_user_id)
        )
        if test_type:
            stmt = stmt.where(VisionTest.test_type == test_type)
        if chronological_asc:
            stmt = stmt.order_by(VisionTest.test_date.asc(), VisionTest.created_at.asc())
        else:
            stmt = stmt.order_by(
                VisionTest.test_date.desc(), VisionTest.created_at.desc()
            )
        return list(self.db.execute(stmt).scalars().unique().all())
