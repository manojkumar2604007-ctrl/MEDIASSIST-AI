from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.verification import VerificationDocumentType


class VerificationSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: Optional[str] = Field(default=None, max_length=1000)


class AdminDecisionReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=1000)
    admin_notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 5:
            raise ValueError("Reason must be at least 5 characters long.")
        return cleaned

    @field_validator("admin_notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class AdminApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("admin_notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class VerificationDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    doctor_user_id: UUID
    document_type: VerificationDocumentType | str
    original_filename: str
    mime_type: str
    file_size: int
    uploaded_at: datetime
    document_status: str
    signed_url: Optional[str] = None
    signed_url_expires_in: Optional[int] = None


class VerificationDocumentSignedUrlResponse(BaseModel):
    document_id: UUID
    signed_url: str
    expires_in: int


class VerificationApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doctor_user_id: UUID
    application_status: str
    is_submitted: bool
    submitted_at: datetime
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[UUID] = None
    rejection_reason: Optional[str] = None
    admin_notes: Optional[str] = None
    resubmission_requested_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    documents: list[VerificationDocumentResponse] = Field(default_factory=list)


class DoctorVerificationMeData(BaseModel):
    verification_status: str
    current_application: Optional[VerificationApplicationResponse] = None
    storage_configured: bool


class DoctorVerificationHistoryData(BaseModel):
    applications: list[VerificationApplicationResponse]


class AdminVerificationApplicationSummary(BaseModel):
    application_id: UUID
    doctor_user_id: UUID
    doctor_name: str
    doctor_email: str
    specialization: Optional[str] = None
    qualification: Optional[str] = None
    medical_registration_number: Optional[str] = None
    experience_years: Optional[int] = None
    application_status: str
    submitted_at: datetime
    reviewed_at: Optional[datetime] = None
    document_count: int


class AdminVerificationListData(BaseModel):
    total: int
    applications: list[AdminVerificationApplicationSummary]


class AdminVerificationDoctorProfileSummary(BaseModel):
    professional_title: Optional[str] = None
    specialization: Optional[str] = None
    sub_specialization: Optional[str] = None
    qualification: Optional[str] = None
    experience_years: Optional[int] = None
    medical_registration_number: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    phone_number: Optional[str] = None
    consultation_mode: Optional[str] = None
    profile_completion_percentage: int = 0


class AdminVerificationDetailData(BaseModel):
    application: VerificationApplicationResponse
    doctor_user_id: UUID
    doctor_name: str
    doctor_email: str
    account_status: str
    verification_status: str
    doctor_profile: Optional[AdminVerificationDoctorProfileSummary] = None
    history: list[VerificationApplicationResponse]
    storage_configured: bool
