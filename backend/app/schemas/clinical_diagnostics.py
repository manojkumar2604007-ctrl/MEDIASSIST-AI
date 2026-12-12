from datetime import date, datetime, timedelta
import re
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.clinical_diagnostics import (
    ClinicalMediaStatus,
    FundusImageType,
    OctScanType,
    VisionTestStatus,
    VisionTestType,
)
from app.models.medical_record import AffectedEye

VALID_ACUITY_PATTERN = re.compile(r"^[A-Za-z0-9\s./+\-@]+$")
ZERO_DENOMINATOR_PATTERN = re.compile(r"/0+(?:\.0+)?(?:\D|$)")


def _clean_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _validate_clinical_date(value: date, label: str) -> date:
    if value < date(1900, 1, 1):
        raise ValueError(f"{label} cannot be earlier than 1900-01-01.")
    if value > date.today() + timedelta(days=1):
        raise ValueError(f"{label} cannot be in the future.")
    return value


def _validate_visual_acuity_notation(
    value: Optional[str], field_label: str
) -> Optional[str]:
    cleaned = _clean_optional(value)
    if cleaned is None:
        return None
    if not any(ch.isalnum() for ch in cleaned) or not VALID_ACUITY_PATTERN.match(cleaned):
        raise ValueError(
            f"{field_label} contains unsupported characters. Use notations such as 6/6, 20/20, +0.2, N6, CF @ 2m, HM, LP, or NLP."
        )
    if ZERO_DENOMINATOR_PATTERN.search(cleaned):
        raise ValueError(f"{field_label} cannot contain a zero denominator.")
    return cleaned


# ------------------------------------------------------------------
# Fundus Schemas
# ------------------------------------------------------------------
class FundusNotesUpdateRequest(BaseModel):
    clinician_notes: str = Field(..., min_length=2, max_length=4000)

    @field_validator("clinician_notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Clinician notes must be at least 2 characters.")
        return cleaned


class FundusArchiveRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class FundusImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    patient_name: str
    uploaded_by_user_id: UUID
    uploaded_by_name: str
    uploaded_by_role: str
    encounter_id: Optional[UUID] = None
    eye_side: AffectedEye
    image_type: FundusImageType
    original_filename: str
    mime_type: str
    file_size: int
    image_width: int
    image_height: int
    captured_at: Optional[datetime] = None
    uploaded_at: datetime
    image_description: Optional[str] = None
    clinician_notes: Optional[str] = None
    clinician_notes_by_user_id: Optional[UUID] = None
    clinician_notes_author_name: Optional[str] = None
    clinician_notes_updated_at: Optional[datetime] = None
    record_status: ClinicalMediaStatus
    created_at: datetime
    updated_at: datetime


class FundusImageListData(BaseModel):
    images: list[FundusImageResponse]
    total: int


class SignedClinicalFileUrlData(BaseModel):
    record_id: UUID
    signed_url: str
    expires_in_seconds: int
    mime_type: str
    original_filename: str


# ------------------------------------------------------------------
# OCT Schemas
# ------------------------------------------------------------------
class OctObservationsUpdateRequest(BaseModel):
    clinician_observations: str = Field(..., min_length=2, max_length=4000)

    @field_validator("clinician_observations")
    @classmethod
    def clean_observations(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Clinician observations must be at least 2 characters.")
        return cleaned


class OctArchiveRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class OctRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    patient_name: str
    uploaded_by_user_id: UUID
    uploaded_by_name: str
    uploaded_by_role: str
    encounter_id: Optional[UUID] = None
    eye_side: AffectedEye
    scan_type: OctScanType
    scan_date: date
    device_manufacturer: Optional[str] = None
    device_model: Optional[str] = None
    original_filename: str
    mime_type: str
    file_size: int
    has_report: bool
    report_original_filename: Optional[str] = None
    report_mime_type: Optional[str] = None
    report_file_size: Optional[int] = None
    clinician_observations: Optional[str] = None
    clinician_observations_by_user_id: Optional[UUID] = None
    clinician_observations_author_name: Optional[str] = None
    clinician_observations_updated_at: Optional[datetime] = None
    record_status: ClinicalMediaStatus
    created_at: datetime
    updated_at: datetime


class OctRecordListData(BaseModel):
    records: list[OctRecordResponse]
    total: int


# ------------------------------------------------------------------
# Vision Test Schemas
# ------------------------------------------------------------------
class VisionTestCreateRequest(BaseModel):
    patient_user_id: UUID
    encounter_id: Optional[UUID] = None
    test_type: VisionTestType
    test_date: date
    right_eye_result: Optional[str] = Field(default=None, max_length=64)
    left_eye_result: Optional[str] = Field(default=None, max_length=64)
    right_eye_corrected_result: Optional[str] = Field(default=None, max_length=64)
    left_eye_corrected_result: Optional[str] = Field(default=None, max_length=64)
    right_eye_method: Optional[str] = Field(default=None, max_length=100)
    left_eye_method: Optional[str] = Field(default=None, max_length=100)
    right_eye_notes: Optional[str] = Field(default=None, max_length=1000)
    left_eye_notes: Optional[str] = Field(default=None, max_length=1000)
    test_conditions: Optional[str] = Field(default=None, max_length=1000)
    clinician_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("test_date")
    @classmethod
    def validate_test_date(cls, value: date) -> date:
        return _validate_clinical_date(value, "Test date")

    @field_validator("right_eye_result")
    @classmethod
    def clean_right_result(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Right eye result")

    @field_validator("left_eye_result")
    @classmethod
    def clean_left_result(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Left eye result")

    @field_validator("right_eye_corrected_result")
    @classmethod
    def clean_right_corrected(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Right eye corrected result")

    @field_validator("left_eye_corrected_result")
    @classmethod
    def clean_left_corrected(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Left eye corrected result")

    @field_validator(
        "right_eye_method",
        "left_eye_method",
        "right_eye_notes",
        "left_eye_notes",
        "test_conditions",
        "clinician_notes",
    )
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)

    @model_validator(mode="after")
    def require_at_least_one_result(self) -> "VisionTestCreateRequest":
        if all(
            v is None
            for v in (
                self.right_eye_result,
                self.left_eye_result,
                self.right_eye_corrected_result,
                self.left_eye_corrected_result,
            )
        ):
            raise ValueError(
                "Record at least one right-eye or left-eye visual acuity measurement."
            )
        return self


class VisionTestUpdateRequest(BaseModel):
    test_type: Optional[VisionTestType] = None
    test_date: Optional[date] = None
    right_eye_result: Optional[str] = Field(default=None, max_length=64)
    left_eye_result: Optional[str] = Field(default=None, max_length=64)
    right_eye_corrected_result: Optional[str] = Field(default=None, max_length=64)
    left_eye_corrected_result: Optional[str] = Field(default=None, max_length=64)
    right_eye_method: Optional[str] = Field(default=None, max_length=100)
    left_eye_method: Optional[str] = Field(default=None, max_length=100)
    right_eye_notes: Optional[str] = Field(default=None, max_length=1000)
    left_eye_notes: Optional[str] = Field(default=None, max_length=1000)
    test_conditions: Optional[str] = Field(default=None, max_length=1000)
    clinician_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("test_date")
    @classmethod
    def validate_test_date(cls, value: Optional[date]) -> Optional[date]:
        if value is None:
            return None
        return _validate_clinical_date(value, "Test date")

    @field_validator("right_eye_result")
    @classmethod
    def clean_right_result(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Right eye result")

    @field_validator("left_eye_result")
    @classmethod
    def clean_left_result(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Left eye result")

    @field_validator("right_eye_corrected_result")
    @classmethod
    def clean_right_corrected(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Right eye corrected result")

    @field_validator("left_eye_corrected_result")
    @classmethod
    def clean_left_corrected(cls, value: Optional[str]) -> Optional[str]:
        return _validate_visual_acuity_notation(value, "Left eye corrected result")

    @field_validator(
        "right_eye_method",
        "left_eye_method",
        "right_eye_notes",
        "left_eye_notes",
        "test_conditions",
        "clinician_notes",
    )
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class VisionTestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    patient_name: str
    recorded_by_user_id: UUID
    recorded_by_name: str
    encounter_id: Optional[UUID] = None
    test_type: VisionTestType
    test_date: date
    right_eye_result: Optional[str] = None
    left_eye_result: Optional[str] = None
    right_eye_corrected_result: Optional[str] = None
    left_eye_corrected_result: Optional[str] = None
    right_eye_method: Optional[str] = None
    left_eye_method: Optional[str] = None
    right_eye_notes: Optional[str] = None
    left_eye_notes: Optional[str] = None
    test_conditions: Optional[str] = None
    clinician_notes: Optional[str] = None
    record_status: VisionTestStatus
    created_at: datetime
    updated_at: datetime


class VisionTestListData(BaseModel):
    tests: list[VisionTestResponse]
    total: int


class ScopedConsentedPatientItem(BaseModel):
    patient_user_id: UUID
    patient_name: str
    patient_email: str
    consent_id: UUID
    granted_scopes: list[str]
    granted_at: datetime
    expires_at: Optional[datetime] = None


class ScopedConsentedPatientListData(BaseModel):
    patients: list[ScopedConsentedPatientItem]
    total: int
