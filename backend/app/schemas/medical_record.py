from datetime import date, datetime, timedelta
import re
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.medical_record import (
    AffectedEye,
    ClinicalStatus,
    DiagnosisType,
    EncounterStatus,
    EncounterType,
)

VISUAL_ACUITY_PATTERN = re.compile(r"^[A-Za-z0-9\s./+\-@]+$")


def _normalize_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _validate_clinical_date(value: date, field_label: str) -> date:
    if value < date(1900, 1, 1):
        raise ValueError(f"{field_label} cannot be earlier than 1900-01-01.")
    if value > date.today() + timedelta(days=1):
        raise ValueError(f"{field_label} cannot be in the future.")
    return value


class PatientEyeMedicalHistoryUpsertRequest(BaseModel):
    """Patient self-reported baseline eye medical history payload."""

    past_eye_conditions: Optional[str] = Field(default=None, max_length=2000)
    previous_eye_surgeries: Optional[str] = Field(default=None, max_length=2000)
    family_eye_history: Optional[str] = Field(default=None, max_length=2000)
    systemic_medical_conditions: Optional[str] = Field(default=None, max_length=2000)
    current_medications: Optional[str] = Field(default=None, max_length=2000)
    known_allergies: Optional[str] = Field(default=None, max_length=2000)
    contact_lens_usage: Optional[str] = Field(default=None, max_length=255)
    glasses_usage: Optional[str] = Field(default=None, max_length=255)
    smoking_history: Optional[str] = Field(default=None, max_length=255)
    additional_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator(
        "past_eye_conditions",
        "previous_eye_surgeries",
        "family_eye_history",
        "systemic_medical_conditions",
        "current_medications",
        "known_allergies",
        "contact_lens_usage",
        "glasses_usage",
        "smoking_history",
        "additional_notes",
    )
    @classmethod
    def clean_optional_text(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class PatientEyeMedicalHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    patient_name: str
    information_source: str = "PATIENT_REPORTED"
    past_eye_conditions: Optional[str] = None
    previous_eye_surgeries: Optional[str] = None
    family_eye_history: Optional[str] = None
    systemic_medical_conditions: Optional[str] = None
    current_medications: Optional[str] = None
    known_allergies: Optional[str] = None
    contact_lens_usage: Optional[str] = None
    glasses_usage: Optional[str] = None
    smoking_history: Optional[str] = None
    additional_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EyeExaminationCreateRequest(BaseModel):
    examination_date: date
    right_eye_findings: Optional[str] = Field(default=None, max_length=2000)
    left_eye_findings: Optional[str] = Field(default=None, max_length=2000)
    visual_acuity_right: Optional[str] = Field(default=None, max_length=64)
    visual_acuity_left: Optional[str] = Field(default=None, max_length=64)
    intraocular_pressure_right: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    intraocular_pressure_left: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    anterior_segment_findings: Optional[str] = Field(default=None, max_length=2000)
    posterior_segment_findings: Optional[str] = Field(default=None, max_length=2000)
    pupil_findings: Optional[str] = Field(default=None, max_length=1500)
    eye_movement_findings: Optional[str] = Field(default=None, max_length=1500)
    other_findings: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("examination_date")
    @classmethod
    def validate_examination_date(cls, value: date) -> date:
        return _validate_clinical_date(value, "Examination date")

    @field_validator("visual_acuity_right", "visual_acuity_left")
    @classmethod
    def validate_visual_acuity(cls, value: Optional[str]) -> Optional[str]:
        cleaned = _normalize_optional_text(value)
        if cleaned is None:
            return None
        if not VISUAL_ACUITY_PATTERN.match(cleaned):
            raise ValueError(
                "Visual acuity contains unsupported characters. Use formats such as 20/20, 6/6, or CF @ 2m."
            )
        return cleaned

    @field_validator(
        "right_eye_findings",
        "left_eye_findings",
        "anterior_segment_findings",
        "posterior_segment_findings",
        "pupil_findings",
        "eye_movement_findings",
        "other_findings",
    )
    @classmethod
    def clean_findings(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)

    @model_validator(mode="after")
    def ensure_any_measurement_or_finding(self) -> "EyeExaminationCreateRequest":
        values = [
            self.right_eye_findings,
            self.left_eye_findings,
            self.visual_acuity_right,
            self.visual_acuity_left,
            self.intraocular_pressure_right,
            self.intraocular_pressure_left,
            self.anterior_segment_findings,
            self.posterior_segment_findings,
            self.pupil_findings,
            self.eye_movement_findings,
            self.other_findings,
        ]
        if all(item is None for item in values):
            raise ValueError(
                "Provide at least one clinical examination finding or measurement."
            )
        return self


class EyeExaminationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_id: UUID
    patient_user_id: UUID
    doctor_user_id: UUID
    doctor_name: str
    examination_date: date
    right_eye_findings: Optional[str] = None
    left_eye_findings: Optional[str] = None
    visual_acuity_right: Optional[str] = None
    visual_acuity_left: Optional[str] = None
    intraocular_pressure_right: Optional[float] = None
    intraocular_pressure_left: Optional[float] = None
    anterior_segment_findings: Optional[str] = None
    posterior_segment_findings: Optional[str] = None
    pupil_findings: Optional[str] = None
    eye_movement_findings: Optional[str] = None
    other_findings: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EyeDiagnosisCreateRequest(BaseModel):
    condition_name: str = Field(..., min_length=2, max_length=255)
    clinical_description: Optional[str] = Field(default=None, max_length=2000)
    affected_eye: AffectedEye
    diagnosis_type: DiagnosisType
    clinical_status: ClinicalStatus

    @field_validator("condition_name")
    @classmethod
    def clean_condition_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Condition name must be at least 2 characters.")
        return cleaned

    @field_validator("clinical_description")
    @classmethod
    def clean_description(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class EyeDiagnosisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_id: UUID
    patient_user_id: UUID
    doctor_user_id: UUID
    doctor_name: str
    condition_name: str
    clinical_description: Optional[str] = None
    affected_eye: AffectedEye
    diagnosis_type: DiagnosisType
    clinical_status: ClinicalStatus
    recorded_at: datetime
    created_at: datetime
    updated_at: datetime


class EyeMedicalRecordVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_id: UUID
    version_number: int
    previous_version_id: Optional[UUID] = None
    changed_by_user_id: UUID
    changed_by_name: str
    change_reason: str
    snapshot_data: dict[str, Any]
    created_at: datetime


class EyeMedicalRecordVersionListData(BaseModel):
    encounter_id: UUID
    versions: list[EyeMedicalRecordVersionResponse]
    total: int


class EncounterCreateRequest(BaseModel):
    patient_user_id: UUID
    encounter_type: EncounterType
    visit_date: date
    chief_complaint: str = Field(..., min_length=2, max_length=2000)
    symptoms_duration: Optional[str] = Field(default=None, max_length=255)
    patient_reported_history: Optional[str] = Field(default=None, max_length=3000)
    clinical_notes: Optional[str] = Field(default=None, max_length=4000)
    assessment: Optional[str] = Field(default=None, max_length=3000)
    follow_up_recommendation: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("visit_date")
    @classmethod
    def validate_visit_date(cls, value: date) -> date:
        return _validate_clinical_date(value, "Visit date")

    @field_validator("chief_complaint")
    @classmethod
    def clean_chief_complaint(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Chief complaint must be at least 2 characters.")
        return cleaned

    @field_validator(
        "symptoms_duration",
        "patient_reported_history",
        "clinical_notes",
        "assessment",
        "follow_up_recommendation",
    )
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class EncounterUpdateRequest(BaseModel):
    encounter_type: Optional[EncounterType] = None
    visit_date: Optional[date] = None
    chief_complaint: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    symptoms_duration: Optional[str] = Field(default=None, max_length=255)
    patient_reported_history: Optional[str] = Field(default=None, max_length=3000)
    clinical_notes: Optional[str] = Field(default=None, max_length=4000)
    assessment: Optional[str] = Field(default=None, max_length=3000)
    follow_up_recommendation: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("visit_date")
    @classmethod
    def validate_visit_date(cls, value: Optional[date]) -> Optional[date]:
        if value is None:
            return None
        return _validate_clinical_date(value, "Visit date")

    @field_validator("chief_complaint")
    @classmethod
    def clean_chief_complaint(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Chief complaint must be at least 2 characters.")
        return cleaned

    @field_validator(
        "symptoms_duration",
        "patient_reported_history",
        "clinical_notes",
        "assessment",
        "follow_up_recommendation",
    )
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class EncounterFinalizeRequest(BaseModel):
    finalization_note: Optional[str] = Field(default=None, max_length=500)

    @field_validator("finalization_note")
    @classmethod
    def clean_note(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class EncounterAmendRequest(BaseModel):
    change_reason: str = Field(..., min_length=5, max_length=1000)
    encounter_type: Optional[EncounterType] = None
    visit_date: Optional[date] = None
    chief_complaint: Optional[str] = Field(default=None, min_length=2, max_length=2000)
    symptoms_duration: Optional[str] = Field(default=None, max_length=255)
    patient_reported_history: Optional[str] = Field(default=None, max_length=3000)
    clinical_notes: Optional[str] = Field(default=None, max_length=4000)
    assessment: Optional[str] = Field(default=None, max_length=3000)
    follow_up_recommendation: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("change_reason")
    @classmethod
    def clean_change_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Amendment reason must be at least 5 characters.")
        return cleaned

    @field_validator("visit_date")
    @classmethod
    def validate_visit_date(cls, value: Optional[date]) -> Optional[date]:
        if value is None:
            return None
        return _validate_clinical_date(value, "Visit date")

    @field_validator("chief_complaint")
    @classmethod
    def clean_chief_complaint(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Chief complaint must be at least 2 characters.")
        return cleaned

    @field_validator(
        "symptoms_duration",
        "patient_reported_history",
        "clinical_notes",
        "assessment",
        "follow_up_recommendation",
    )
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class EncounterSummaryResponse(BaseModel):
    id: UUID
    patient_user_id: UUID
    patient_name: str
    doctor_user_id: UUID
    doctor_name: str
    doctor_specialization: Optional[str] = None
    doctor_verification_status: str
    encounter_type: EncounterType
    visit_date: date
    chief_complaint: str
    symptoms_duration: Optional[str] = None
    encounter_status: EncounterStatus
    finalized_at: Optional[datetime] = None
    examinations_count: int = 0
    diagnoses_count: int = 0
    versions_count: int = 0
    created_at: datetime
    updated_at: datetime


class EncounterDetailResponse(EncounterSummaryResponse):
    patient_reported_history: Optional[str] = None
    clinical_notes: Optional[str] = None
    assessment: Optional[str] = None
    follow_up_recommendation: Optional[str] = None
    examinations: list[EyeExaminationResponse] = Field(default_factory=list)
    diagnoses: list[EyeDiagnosisResponse] = Field(default_factory=list)
    versions: list[EyeMedicalRecordVersionResponse] = Field(default_factory=list)


class EncounterListData(BaseModel):
    encounters: list[EncounterSummaryResponse]
    total: int


class PatientTimelineEntryResponse(BaseModel):
    encounter_id: UUID
    visit_date: date
    encounter_type: EncounterType
    encounter_status: EncounterStatus
    chief_complaint: str
    doctor_user_id: UUID
    doctor_name: str
    doctor_specialization: Optional[str] = None
    doctor_verification_status: str
    diagnoses_summary: list[str] = Field(default_factory=list)
    examinations_count: int = 0
    versions_count: int = 0
    follow_up_recommendation: Optional[str] = None
    finalized_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class PatientTimelineData(BaseModel):
    entries: list[PatientTimelineEntryResponse]
    total: int


class AuthorizedPatientSummary(BaseModel):
    patient_user_id: UUID
    patient_name: str
    patient_email: str
    consent_id: UUID
    granted_scopes: list[str]
    granted_at: datetime
    expires_at: Optional[datetime] = None
    encounters_count: int = 0
    last_visit_date: Optional[date] = None
    has_eye_history: bool = False


class AuthorizedPatientListData(BaseModel):
    patients: list[AuthorizedPatientSummary]
    total: int


class DoctorPatientRecordOverviewData(BaseModel):
    patient_user_id: UUID
    patient_name: str
    patient_email: str
    consent_id: UUID
    granted_scopes: list[str]
    expires_at: Optional[datetime] = None
    patient_history: Optional[PatientEyeMedicalHistoryResponse] = None
    encounters: list[EncounterSummaryResponse] = Field(default_factory=list)


class ExaminationListData(BaseModel):
    encounter_id: UUID
    examinations: list[EyeExaminationResponse]
    total: int


class DiagnosisListData(BaseModel):
    encounter_id: UUID
    diagnoses: list[EyeDiagnosisResponse]
    total: int
