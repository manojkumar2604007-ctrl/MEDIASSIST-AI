from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.audit_log import AuditEventType
from app.models.consent import ConsentScope, PatientConsent
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.medical_record import (
    AffectedEye,
    ClinicalStatus,
    DiagnosisType,
    EncounterStatus,
    EncounterType,
    EyeDiagnosis,
    EyeExaminationRecord,
    EyeMedicalEncounter,
    EyeMedicalRecordVersion,
    PatientEyeMedicalHistory,
)
from app.models.user import AccountStatus, User, UserRole
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.schemas.medical_record import (
    AuthorizedPatientListData,
    AuthorizedPatientSummary,
    DiagnosisListData,
    DoctorPatientRecordOverviewData,
    EncounterAmendRequest,
    EncounterCreateRequest,
    EncounterDetailResponse,
    EncounterFinalizeRequest,
    EncounterListData,
    EncounterSummaryResponse,
    EncounterUpdateRequest,
    ExaminationListData,
    EyeDiagnosisCreateRequest,
    EyeDiagnosisResponse,
    EyeExaminationCreateRequest,
    EyeExaminationResponse,
    EyeMedicalRecordVersionListData,
    EyeMedicalRecordVersionResponse,
    PatientEyeMedicalHistoryResponse,
    PatientEyeMedicalHistoryUpsertRequest,
    PatientTimelineData,
    PatientTimelineEntryResponse,
)
from app.services.audit_service import AuditService
from app.services.consent_service import check_patient_consent


def _to_history_response(
    history: PatientEyeMedicalHistory,
) -> PatientEyeMedicalHistoryResponse:
    return PatientEyeMedicalHistoryResponse(
        id=history.id,
        patient_user_id=history.patient_user_id,
        patient_name=history.patient.full_name if history.patient else "Patient",
        information_source="PATIENT_REPORTED",
        past_eye_conditions=history.past_eye_conditions,
        previous_eye_surgeries=history.previous_eye_surgeries,
        family_eye_history=history.family_eye_history,
        systemic_medical_conditions=history.systemic_medical_conditions,
        current_medications=history.current_medications,
        known_allergies=history.known_allergies,
        contact_lens_usage=history.contact_lens_usage,
        glasses_usage=history.glasses_usage,
        smoking_history=history.smoking_history,
        additional_notes=history.additional_notes,
        created_at=history.created_at,
        updated_at=history.updated_at,
    )


def _to_examination_response(exam: EyeExaminationRecord) -> EyeExaminationResponse:
    return EyeExaminationResponse(
        id=exam.id,
        encounter_id=exam.encounter_id,
        patient_user_id=exam.patient_user_id,
        doctor_user_id=exam.doctor_user_id,
        doctor_name=exam.doctor.full_name if exam.doctor else "Clinician",
        examination_date=exam.examination_date,
        right_eye_findings=exam.right_eye_findings,
        left_eye_findings=exam.left_eye_findings,
        visual_acuity_right=exam.visual_acuity_right,
        visual_acuity_left=exam.visual_acuity_left,
        intraocular_pressure_right=exam.intraocular_pressure_right,
        intraocular_pressure_left=exam.intraocular_pressure_left,
        anterior_segment_findings=exam.anterior_segment_findings,
        posterior_segment_findings=exam.posterior_segment_findings,
        pupil_findings=exam.pupil_findings,
        eye_movement_findings=exam.eye_movement_findings,
        other_findings=exam.other_findings,
        created_at=exam.created_at,
        updated_at=exam.updated_at,
    )


def _to_diagnosis_response(diag: EyeDiagnosis) -> EyeDiagnosisResponse:
    return EyeDiagnosisResponse(
        id=diag.id,
        encounter_id=diag.encounter_id,
        patient_user_id=diag.patient_user_id,
        doctor_user_id=diag.doctor_user_id,
        doctor_name=diag.doctor.full_name if diag.doctor else "Clinician",
        condition_name=diag.condition_name,
        clinical_description=diag.clinical_description,
        affected_eye=AffectedEye(diag.affected_eye),
        diagnosis_type=DiagnosisType(diag.diagnosis_type),
        clinical_status=ClinicalStatus(diag.clinical_status),
        recorded_at=diag.recorded_at,
        created_at=diag.created_at,
        updated_at=diag.updated_at,
    )


def _to_version_response(
    version: EyeMedicalRecordVersion,
) -> EyeMedicalRecordVersionResponse:
    return EyeMedicalRecordVersionResponse(
        id=version.id,
        encounter_id=version.encounter_id,
        version_number=version.version_number,
        previous_version_id=version.previous_version_id,
        changed_by_user_id=version.changed_by_user_id,
        changed_by_name=version.changed_by.full_name
        if version.changed_by
        else "Clinician",
        change_reason=version.change_reason,
        snapshot_data=version.snapshot_data,
        created_at=version.created_at,
    )


def _to_encounter_summary(encounter: EyeMedicalEncounter) -> EncounterSummaryResponse:
    doctor = encounter.doctor
    doctor_profile = doctor.doctor_profile if doctor else None
    doctor_auth = doctor.doctor_auth_profile if doctor else None
    return EncounterSummaryResponse(
        id=encounter.id,
        patient_user_id=encounter.patient_user_id,
        patient_name=encounter.patient.full_name if encounter.patient else "Patient",
        doctor_user_id=encounter.doctor_user_id,
        doctor_name=doctor.full_name if doctor else "Clinician",
        doctor_specialization=doctor_profile.specialization if doctor_profile else None,
        doctor_verification_status=(
            doctor_auth.verification_status
            if doctor_auth
            else DoctorVerificationStatus.PENDING.value
        ),
        encounter_type=EncounterType(encounter.encounter_type),
        visit_date=encounter.visit_date,
        chief_complaint=encounter.chief_complaint,
        symptoms_duration=encounter.symptoms_duration,
        encounter_status=EncounterStatus(encounter.encounter_status),
        finalized_at=encounter.finalized_at,
        examinations_count=len(encounter.examinations or []),
        diagnoses_count=len(encounter.diagnoses or []),
        versions_count=len(encounter.versions or []),
        created_at=encounter.created_at,
        updated_at=encounter.updated_at,
    )


def _to_encounter_detail(encounter: EyeMedicalEncounter) -> EncounterDetailResponse:
    summary = _to_encounter_summary(encounter)
    return EncounterDetailResponse(
        **summary.model_dump(),
        patient_reported_history=encounter.patient_reported_history,
        clinical_notes=encounter.clinical_notes,
        assessment=encounter.assessment,
        follow_up_recommendation=encounter.follow_up_recommendation,
        examinations=[_to_examination_response(e) for e in (encounter.examinations or [])],
        diagnoses=[_to_diagnosis_response(d) for d in (encounter.diagnoses or [])],
        versions=[_to_version_response(v) for v in (encounter.versions or [])],
    )


def _build_encounter_snapshot(encounter: EyeMedicalEncounter) -> dict[str, Any]:
    return {
        "encounter_id": str(encounter.id),
        "patient_user_id": str(encounter.patient_user_id),
        "doctor_user_id": str(encounter.doctor_user_id),
        "encounter_type": encounter.encounter_type,
        "visit_date": encounter.visit_date.isoformat(),
        "chief_complaint": encounter.chief_complaint,
        "symptoms_duration": encounter.symptoms_duration,
        "patient_reported_history": encounter.patient_reported_history,
        "clinical_notes": encounter.clinical_notes,
        "assessment": encounter.assessment,
        "follow_up_recommendation": encounter.follow_up_recommendation,
        "encounter_status": encounter.encounter_status,
        "finalized_at": encounter.finalized_at.isoformat()
        if encounter.finalized_at
        else None,
        "examinations": [
            {
                "id": str(exam.id),
                "examination_date": exam.examination_date.isoformat(),
                "right_eye_findings": exam.right_eye_findings,
                "left_eye_findings": exam.left_eye_findings,
                "visual_acuity_right": exam.visual_acuity_right,
                "visual_acuity_left": exam.visual_acuity_left,
                "intraocular_pressure_right": exam.intraocular_pressure_right,
                "intraocular_pressure_left": exam.intraocular_pressure_left,
                "anterior_segment_findings": exam.anterior_segment_findings,
                "posterior_segment_findings": exam.posterior_segment_findings,
                "pupil_findings": exam.pupil_findings,
                "eye_movement_findings": exam.eye_movement_findings,
                "other_findings": exam.other_findings,
            }
            for exam in (encounter.examinations or [])
        ],
        "diagnoses": [
            {
                "id": str(diag.id),
                "condition_name": diag.condition_name,
                "clinical_description": diag.clinical_description,
                "affected_eye": diag.affected_eye,
                "diagnosis_type": diag.diagnosis_type,
                "clinical_status": diag.clinical_status,
                "recorded_at": diag.recorded_at.isoformat(),
            }
            for diag in (encounter.diagnoses or [])
        ],
    }


class MedicalRecordService:
    """Consent-enforced business logic for Phase 5 eye medical record management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = MedicalRecordRepository(db)
        self.audit = AuditService(db)

    def _record_access_denied(
        self,
        *,
        actor_user_id: UUID,
        target_user_id: Optional[UUID],
        resource_type: str,
        resource_id: Optional[str],
        reason: str,
    ) -> None:
        self.audit.record(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            event_type=AuditEventType.MEDICAL_RECORD_ACCESS_DENIED,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata={"reason": reason},
        )
        self.db.commit()

    def _ensure_verified_active_doctor(self, doctor_user: User) -> None:
        auth_profile = doctor_user.doctor_auth_profile
        if (
            not doctor_user.is_active
            or doctor_user.account_status != AccountStatus.ACTIVE.value
            or doctor_user.role != UserRole.DOCTOR.value
            or auth_profile is None
            or auth_profile.verification_status != DoctorVerificationStatus.VERIFIED.value
        ):
            self._record_access_denied(
                actor_user_id=doctor_user.id,
                target_user_id=None,
                resource_type="eye_medical_record",
                resource_id=None,
                reason="Verified active doctor account is required.",
            )
            raise AppError(
                message="Verified active doctor status is required to access patient medical records.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="DOCTOR_VERIFICATION_REQUIRED",
            )

    def _require_doctor_consent(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
        resource_type: str,
        resource_id: Optional[str] = None,
    ) -> UUID:
        result = check_patient_consent(
            self.db,
            patient_user_id=patient_user_id,
            doctor_user_id=doctor_user.id,
            required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
            record_audit_on_denial=True,
        )
        if not result.authorized or result.consent_id is None:
            self._record_access_denied(
                actor_user_id=doctor_user.id,
                target_user_id=patient_user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                reason=result.reason,
            )
            raise AppError(
                message=result.reason,
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CONSENT_ACCESS_DENIED",
            )
        return result.consent_id

    def _get_encounter_or_404(self, encounter_id: UUID) -> EyeMedicalEncounter:
        encounter = self.repo.get_encounter_by_id(encounter_id)
        if encounter is None:
            raise AppError(
                message="Medical encounter not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="ENCOUNTER_NOT_FOUND",
            )
        return encounter

    def _authorize_shared_encounter_read(
        self,
        *,
        current_user: User,
        encounter: EyeMedicalEncounter,
        resource_type: str,
    ) -> None:
        if current_user.role == UserRole.PATIENT.value:
            if encounter.patient_user_id != current_user.id:
                self._record_access_denied(
                    actor_user_id=current_user.id,
                    target_user_id=encounter.patient_user_id,
                    resource_type=resource_type,
                    resource_id=str(encounter.id),
                    reason="Patient attempted to access another patient's medical record.",
                )
                raise AppError(
                    message="You can only access your own medical records.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="PATIENT_OWNERSHIP_REQUIRED",
                )
            return

        if current_user.role == UserRole.DOCTOR.value:
            self._require_doctor_consent(
                doctor_user=current_user,
                patient_user_id=encounter.patient_user_id,
                resource_type=resource_type,
                resource_id=str(encounter.id),
            )
            return

        self._record_access_denied(
            actor_user_id=current_user.id,
            target_user_id=encounter.patient_user_id,
            resource_type=resource_type,
            resource_id=str(encounter.id),
            reason="Administrators do not have automatic clinical record access.",
        )
        raise AppError(
            message="Clinical records require direct patient ownership or patient-consented clinician authorization.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CLINICAL_ACCESS_DENIED",
        )

    # ------------------------------------------------------------------
    # Patient Self-Reported Eye Medical History
    # ------------------------------------------------------------------
    def create_patient_history(
        self,
        *,
        patient_user: User,
        payload: PatientEyeMedicalHistoryUpsertRequest,
    ) -> PatientEyeMedicalHistoryResponse:
        existing = self.repo.get_history_by_patient_id(patient_user.id)
        if existing is not None:
            raise AppError(
                message="Eye medical history already exists. Use update instead.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="HISTORY_ALREADY_EXISTS",
            )

        history = PatientEyeMedicalHistory(
            patient_user_id=patient_user.id,
            **payload.model_dump(),
        )
        self.repo.create_history(history)
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=patient_user.id,
            event_type=AuditEventType.PATIENT_HISTORY_CREATED,
            resource_type="patient_eye_medical_history",
            resource_id=str(history.id),
            metadata={"information_source": "PATIENT_REPORTED"},
        )
        self.db.commit()
        created = self.repo.get_history_by_patient_id(patient_user.id)
        return _to_history_response(created or history)

    def get_patient_history(
        self, *, patient_user: User
    ) -> PatientEyeMedicalHistoryResponse:
        history = self.repo.get_history_by_patient_id(patient_user.id)
        if history is None:
            raise AppError(
                message="Eye medical history has not been added yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="HISTORY_NOT_FOUND",
            )
        return _to_history_response(history)

    def update_patient_history(
        self,
        *,
        patient_user: User,
        payload: PatientEyeMedicalHistoryUpsertRequest,
    ) -> PatientEyeMedicalHistoryResponse:
        history = self.repo.get_history_by_patient_id(patient_user.id)
        if history is None:
            raise AppError(
                message="Eye medical history has not been created yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="HISTORY_NOT_FOUND",
            )

        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(history, field, value)

        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=patient_user.id,
            event_type=AuditEventType.PATIENT_HISTORY_UPDATED,
            resource_type="patient_eye_medical_history",
            resource_id=str(history.id),
            metadata={"updated_fields": sorted(updates.keys())},
        )
        self.db.commit()
        self.db.refresh(history)
        return _to_history_response(history)

    # ------------------------------------------------------------------
    # Patient Views: Encounters & Timeline
    # ------------------------------------------------------------------
    def list_patient_encounters(self, *, patient_user: User) -> EncounterListData:
        encounters = self.repo.list_encounters_for_patient(patient_user.id)
        return EncounterListData(
            encounters=[_to_encounter_summary(e) for e in encounters],
            total=len(encounters),
        )

    def get_patient_encounter_detail(
        self, *, patient_user: User, encounter_id: UUID
    ) -> EncounterDetailResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        if encounter.patient_user_id != patient_user.id:
            self._record_access_denied(
                actor_user_id=patient_user.id,
                target_user_id=encounter.patient_user_id,
                resource_type="eye_medical_encounter",
                resource_id=str(encounter.id),
                reason="Patient attempted to view another patient's encounter.",
            )
            raise AppError(
                message="You can only view your own medical encounters.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="PATIENT_OWNERSHIP_REQUIRED",
            )

        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=patient_user.id,
            event_type=AuditEventType.MEDICAL_RECORD_VIEWED,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
            metadata={"viewer_role": "patient"},
        )
        self.db.commit()
        return _to_encounter_detail(encounter)

    def get_patient_timeline(self, *, patient_user: User) -> PatientTimelineData:
        encounters = self.repo.list_encounters_for_patient(patient_user.id)
        entries: list[PatientTimelineEntryResponse] = []
        for encounter in encounters:
            doctor = encounter.doctor
            doctor_profile = doctor.doctor_profile if doctor else None
            doctor_auth = doctor.doctor_auth_profile if doctor else None
            diagnoses_summary = [
                f"{diag.condition_name} ({diag.affected_eye}, {diag.diagnosis_type})"
                for diag in (encounter.diagnoses or [])
            ]
            entries.append(
                PatientTimelineEntryResponse(
                    encounter_id=encounter.id,
                    visit_date=encounter.visit_date,
                    encounter_type=EncounterType(encounter.encounter_type),
                    encounter_status=EncounterStatus(encounter.encounter_status),
                    chief_complaint=encounter.chief_complaint,
                    doctor_user_id=encounter.doctor_user_id,
                    doctor_name=doctor.full_name if doctor else "Clinician",
                    doctor_specialization=doctor_profile.specialization
                    if doctor_profile
                    else None,
                    doctor_verification_status=(
                        doctor_auth.verification_status
                        if doctor_auth
                        else DoctorVerificationStatus.PENDING.value
                    ),
                    diagnoses_summary=diagnoses_summary,
                    examinations_count=len(encounter.examinations or []),
                    versions_count=len(encounter.versions or []),
                    follow_up_recommendation=encounter.follow_up_recommendation,
                    finalized_at=encounter.finalized_at,
                    created_at=encounter.created_at,
                    updated_at=encounter.updated_at,
                )
            )
        return PatientTimelineData(entries=entries, total=len(entries))

    # ------------------------------------------------------------------
    # Doctor Consented Patient Records
    # ------------------------------------------------------------------
    def list_authorized_patients_for_doctor(
        self,
        *,
        doctor_user: User,
        search: Optional[str] = None,
    ) -> AuthorizedPatientListData:
        self._ensure_verified_active_doctor(doctor_user)
        consents = self.repo.list_doctor_active_consents_with_patients(doctor_user.id)

        seen_patients: set[UUID] = set()
        results: list[AuthorizedPatientSummary] = []
        query = search.strip().lower() if search else None

        for consent in consents:
            if consent.patient_user_id in seen_patients:
                continue
            auth_check = check_patient_consent(
                self.db,
                patient_user_id=consent.patient_user_id,
                doctor_user_id=doctor_user.id,
                required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
                record_audit_on_denial=False,
            )
            if not auth_check.authorized:
                continue

            patient = consent.patient
            if patient is None:
                continue
            if query and query not in patient.full_name.lower() and query not in patient.email.lower():
                continue

            seen_patients.add(patient.id)
            encounters_count, last_visit = self.repo.get_patient_encounter_stats(patient.id)
            history = self.repo.get_history_by_patient_id(patient.id)
            results.append(
                AuthorizedPatientSummary(
                    patient_user_id=patient.id,
                    patient_name=patient.full_name,
                    patient_email=patient.email,
                    consent_id=consent.id,
                    granted_scopes=list(consent.access_scopes or []),
                    granted_at=consent.granted_at,
                    expires_at=consent.expires_at,
                    encounters_count=encounters_count,
                    last_visit_date=last_visit,  # type: ignore[arg-type]
                    has_eye_history=history is not None,
                )
            )

        return AuthorizedPatientListData(patients=results, total=len(results))

    def get_doctor_patient_record_overview(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
    ) -> DoctorPatientRecordOverviewData:
        consent_id = self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=patient_user_id,
            resource_type="patient_medical_record",
            resource_id=str(patient_user_id),
        )
        patient = self.repo.get_user_by_id(patient_user_id)
        if patient is None:
            raise AppError(
                message="Patient account not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PATIENT_NOT_FOUND",
            )

        consent_obj = self.db.get(PatientConsent, consent_id)
        history = self.repo.get_history_by_patient_id(patient_user_id)
        encounters = self.repo.list_encounters_for_patient(patient_user_id)

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.MEDICAL_RECORD_VIEWED,
            resource_type="patient_medical_record",
            resource_id=str(patient_user_id),
            metadata={"viewer_role": "doctor", "consent_id": str(consent_id)},
        )
        self.db.commit()

        return DoctorPatientRecordOverviewData(
            patient_user_id=patient.id,
            patient_name=patient.full_name,
            patient_email=patient.email,
            consent_id=consent_id,
            granted_scopes=list(consent_obj.access_scopes or []) if consent_obj else [],
            expires_at=consent_obj.expires_at if consent_obj else None,
            patient_history=_to_history_response(history) if history else None,
            encounters=[_to_encounter_summary(e) for e in encounters],
        )

    # ------------------------------------------------------------------
    # Doctor Encounters: Create, Read, Update Draft, Finalize, Amend
    # ------------------------------------------------------------------
    def create_encounter(
        self,
        *,
        doctor_user: User,
        payload: EncounterCreateRequest,
    ) -> EncounterDetailResponse:
        consent_id = self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=payload.patient_user_id,
            resource_type="eye_medical_encounter",
        )

        encounter = EyeMedicalEncounter(
            patient_user_id=payload.patient_user_id,
            doctor_user_id=doctor_user.id,
            encounter_type=payload.encounter_type.value,
            visit_date=payload.visit_date,
            chief_complaint=payload.chief_complaint,
            symptoms_duration=payload.symptoms_duration,
            patient_reported_history=payload.patient_reported_history,
            clinical_notes=payload.clinical_notes,
            assessment=payload.assessment,
            follow_up_recommendation=payload.follow_up_recommendation,
            encounter_status=EncounterStatus.DRAFT.value,
        )
        self.repo.create_encounter(encounter)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=payload.patient_user_id,
            event_type=AuditEventType.MEDICAL_ENCOUNTER_CREATED,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
            metadata={
                "encounter_type": encounter.encounter_type,
                "encounter_status": encounter.encounter_status,
                "consent_id": str(consent_id),
            },
        )
        self.db.commit()
        created = self._get_encounter_or_404(encounter.id)
        return _to_encounter_detail(created)

    def get_doctor_encounter_detail(
        self, *, doctor_user: User, encounter_id: UUID
    ) -> EncounterDetailResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        consent_id = self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=encounter.patient_user_id,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
        )
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=encounter.patient_user_id,
            event_type=AuditEventType.MEDICAL_RECORD_VIEWED,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
            metadata={"viewer_role": "doctor", "consent_id": str(consent_id)},
        )
        self.db.commit()
        return _to_encounter_detail(encounter)

    def _require_authoring_doctor_for_encounter(
        self,
        *,
        doctor_user: User,
        encounter: EyeMedicalEncounter,
        action_label: str,
    ) -> None:
        if encounter.doctor_user_id != doctor_user.id:
            self._record_access_denied(
                actor_user_id=doctor_user.id,
                target_user_id=encounter.patient_user_id,
                resource_type="eye_medical_encounter",
                resource_id=str(encounter.id),
                reason=f"Doctor attempted to {action_label} another clinician's encounter.",
            )
            raise AppError(
                message=f"Only the authoring clinician can {action_label} this clinical encounter.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="AUTHORING_CLINICIAN_REQUIRED",
            )

    def update_draft_encounter(
        self,
        *,
        doctor_user: User,
        encounter_id: UUID,
        payload: EncounterUpdateRequest,
    ) -> EncounterDetailResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=encounter.patient_user_id,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
        )
        self._require_authoring_doctor_for_encounter(
            doctor_user=doctor_user,
            encounter=encounter,
            action_label="update",
        )

        if encounter.encounter_status != EncounterStatus.DRAFT.value:
            raise AppError(
                message="Finalized encounters cannot be silently overwritten. Use the amendment workflow with a mandatory reason.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="FINALIZED_RECORD_IMMUTABLE",
            )

        updates = payload.model_dump(exclude_unset=True)
        if "encounter_type" in updates and updates["encounter_type"] is not None:
            updates["encounter_type"] = updates["encounter_type"].value

        for field, value in updates.items():
            setattr(encounter, field, value)

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=encounter.patient_user_id,
            event_type=AuditEventType.MEDICAL_ENCOUNTER_UPDATED,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
            metadata={"updated_fields": sorted(updates.keys())},
        )
        self.db.commit()
        updated = self._get_encounter_or_404(encounter.id)
        return _to_encounter_detail(updated)

    def finalize_encounter(
        self,
        *,
        doctor_user: User,
        encounter_id: UUID,
        payload: Optional[EncounterFinalizeRequest] = None,
    ) -> EncounterDetailResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=encounter.patient_user_id,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
        )
        self._require_authoring_doctor_for_encounter(
            doctor_user=doctor_user,
            encounter=encounter,
            action_label="finalize",
        )

        if encounter.encounter_status != EncounterStatus.DRAFT.value:
            raise AppError(
                message="Encounter is already finalized.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="ENCOUNTER_ALREADY_FINALIZED",
            )

        now = datetime.now(timezone.utc)
        encounter.encounter_status = EncounterStatus.FINALIZED.value
        encounter.finalized_at = now

        reason = (
            payload.finalization_note
            if payload and payload.finalization_note
            else "Initial clinical encounter finalization."
        )
        version = EyeMedicalRecordVersion(
            encounter_id=encounter.id,
            version_number=1,
            previous_version_id=None,
            changed_by_user_id=doctor_user.id,
            change_reason=reason,
            snapshot_data=_build_encounter_snapshot(encounter),
        )
        self.repo.create_version(version)

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=encounter.patient_user_id,
            event_type=AuditEventType.MEDICAL_ENCOUNTER_FINALIZED,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
            metadata={"version_number": 1},
        )
        self.db.commit()
        refreshed = self._get_encounter_or_404(encounter.id)
        return _to_encounter_detail(refreshed)

    def amend_encounter(
        self,
        *,
        doctor_user: User,
        encounter_id: UUID,
        payload: EncounterAmendRequest,
    ) -> EncounterDetailResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=encounter.patient_user_id,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
        )
        self._require_authoring_doctor_for_encounter(
            doctor_user=doctor_user,
            encounter=encounter,
            action_label="amend",
        )

        if encounter.encounter_status == EncounterStatus.DRAFT.value:
            raise AppError(
                message="Draft encounters can be updated directly before finalization.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="ENCOUNTER_NOT_FINALIZED",
            )

        latest_version = self.repo.get_latest_version_for_encounter(encounter.id)
        if latest_version is None:
            baseline = EyeMedicalRecordVersion(
                encounter_id=encounter.id,
                version_number=1,
                previous_version_id=None,
                changed_by_user_id=encounter.doctor_user_id,
                change_reason="Baseline finalized snapshot prior to amendment.",
                snapshot_data=_build_encounter_snapshot(encounter),
            )
            self.repo.create_version(baseline)
            latest_version = baseline

        updates = payload.model_dump(exclude={"change_reason"}, exclude_unset=True)
        has_clinical_change = any(value is not None for value in updates.values())
        if not has_clinical_change:
            raise AppError(
                message="Provide at least one clinical field update when submitting an amendment.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="AMENDMENT_EMPTY",
            )

        if "encounter_type" in updates and updates["encounter_type"] is not None:
            updates["encounter_type"] = updates["encounter_type"].value

        for field, value in updates.items():
            if value is not None:
                setattr(encounter, field, value)

        encounter.encounter_status = EncounterStatus.AMENDED.value
        next_version_number = latest_version.version_number + 1

        new_version = EyeMedicalRecordVersion(
            encounter_id=encounter.id,
            version_number=next_version_number,
            previous_version_id=latest_version.id,
            changed_by_user_id=doctor_user.id,
            change_reason=payload.change_reason,
            snapshot_data=_build_encounter_snapshot(encounter),
        )
        self.repo.create_version(new_version)

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=encounter.patient_user_id,
            event_type=AuditEventType.MEDICAL_ENCOUNTER_AMENDED,
            resource_type="eye_medical_encounter",
            resource_id=str(encounter.id),
            metadata={
                "version_number": next_version_number,
                "previous_version_id": str(latest_version.id),
                "has_change_reason": True,
            },
        )
        self.db.commit()
        amended = self._get_encounter_or_404(encounter.id)
        return _to_encounter_detail(amended)

    # ------------------------------------------------------------------
    # Eye Examinations & Diagnoses
    # ------------------------------------------------------------------
    def create_examination(
        self,
        *,
        doctor_user: User,
        encounter_id: UUID,
        payload: EyeExaminationCreateRequest,
    ) -> EyeExaminationResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=encounter.patient_user_id,
            resource_type="eye_examination_record",
            resource_id=str(encounter.id),
        )
        self._require_authoring_doctor_for_encounter(
            doctor_user=doctor_user,
            encounter=encounter,
            action_label="add examination findings to",
        )
        if encounter.encounter_status != EncounterStatus.DRAFT.value:
            raise AppError(
                message="Cannot add new examination records to a finalized encounter. Create a new encounter or follow-up.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="FINALIZED_RECORD_IMMUTABLE",
            )

        exam = EyeExaminationRecord(
            encounter_id=encounter.id,
            patient_user_id=encounter.patient_user_id,
            doctor_user_id=doctor_user.id,
            **payload.model_dump(),
        )
        self.repo.create_examination(exam)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=encounter.patient_user_id,
            event_type=AuditEventType.EYE_EXAMINATION_CREATED,
            resource_type="eye_examination_record",
            resource_id=str(exam.id),
            metadata={"encounter_id": str(encounter.id)},
        )
        self.db.commit()
        self.db.refresh(exam)
        return _to_examination_response(exam)

    def list_encounter_examinations(
        self, *, current_user: User, encounter_id: UUID
    ) -> ExaminationListData:
        encounter = self._get_encounter_or_404(encounter_id)
        self._authorize_shared_encounter_read(
            current_user=current_user,
            encounter=encounter,
            resource_type="eye_examination_record",
        )
        exams = self.repo.list_examinations_for_encounter(encounter.id)
        return ExaminationListData(
            encounter_id=encounter.id,
            examinations=[_to_examination_response(e) for e in exams],
            total=len(exams),
        )

    def create_diagnosis(
        self,
        *,
        doctor_user: User,
        encounter_id: UUID,
        payload: EyeDiagnosisCreateRequest,
    ) -> EyeDiagnosisResponse:
        encounter = self._get_encounter_or_404(encounter_id)
        self._require_doctor_consent(
            doctor_user=doctor_user,
            patient_user_id=encounter.patient_user_id,
            resource_type="eye_diagnosis",
            resource_id=str(encounter.id),
        )
        self._require_authoring_doctor_for_encounter(
            doctor_user=doctor_user,
            encounter=encounter,
            action_label="record diagnoses in",
        )
        if encounter.encounter_status != EncounterStatus.DRAFT.value:
            raise AppError(
                message="Cannot add diagnoses to a finalized encounter. Create a new encounter or follow-up.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="FINALIZED_RECORD_IMMUTABLE",
            )

        diagnosis = EyeDiagnosis(
            encounter_id=encounter.id,
            patient_user_id=encounter.patient_user_id,
            doctor_user_id=doctor_user.id,
            condition_name=payload.condition_name,
            clinical_description=payload.clinical_description,
            affected_eye=payload.affected_eye.value,
            diagnosis_type=payload.diagnosis_type.value,
            clinical_status=payload.clinical_status.value,
        )
        self.repo.create_diagnosis(diagnosis)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=encounter.patient_user_id,
            event_type=AuditEventType.DIAGNOSIS_RECORDED,
            resource_type="eye_diagnosis",
            resource_id=str(diagnosis.id),
            metadata={
                "encounter_id": str(encounter.id),
                "diagnosis_type": diagnosis.diagnosis_type,
                "affected_eye": diagnosis.affected_eye,
            },
        )
        self.db.commit()
        self.db.refresh(diagnosis)
        return _to_diagnosis_response(diagnosis)

    def list_encounter_diagnoses(
        self, *, current_user: User, encounter_id: UUID
    ) -> DiagnosisListData:
        encounter = self._get_encounter_or_404(encounter_id)
        self._authorize_shared_encounter_read(
            current_user=current_user,
            encounter=encounter,
            resource_type="eye_diagnosis",
        )
        diagnoses = self.repo.list_diagnoses_for_encounter(encounter.id)
        return DiagnosisListData(
            encounter_id=encounter.id,
            diagnoses=[_to_diagnosis_response(d) for d in diagnoses],
            total=len(diagnoses),
        )

    def list_encounter_versions(
        self, *, current_user: User, encounter_id: UUID
    ) -> EyeMedicalRecordVersionListData:
        encounter = self._get_encounter_or_404(encounter_id)
        self._authorize_shared_encounter_read(
            current_user=current_user,
            encounter=encounter,
            resource_type="eye_medical_record_version",
        )
        versions = self.repo.list_versions_for_encounter(encounter.id)
        return EyeMedicalRecordVersionListData(
            encounter_id=encounter.id,
            versions=[_to_version_response(v) for v in versions],
            total=len(versions),
        )
