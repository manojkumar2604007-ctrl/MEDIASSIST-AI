from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.consent import ConsentScope


class ConsentGrantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doctor_user_id: UUID
    access_scopes: list[ConsentScope] = Field(..., min_length=1)
    purpose: Optional[str] = Field(default=None, max_length=500)
    expires_at: Optional[datetime] = None

    @field_validator("access_scopes")
    @classmethod
    def deduplicate_scopes(cls, value: list[ConsentScope]) -> list[ConsentScope]:
        seen: set[ConsentScope] = set()
        result: list[ConsentScope] = []
        for scope in value:
            if scope not in seen:
                seen.add(scope)
                result.append(scope)
        if not result:
            raise ValueError("At least one valid consent scope is required.")
        return result

    @field_validator("purpose")
    @classmethod
    def clean_purpose(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned if cleaned else None

    @field_validator("expires_at")
    @classmethod
    def validate_future_expiry(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        normalized = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        if normalized <= datetime.now(timezone.utc):
            raise ValueError("Consent expiry date must be in the future.")
        return normalized


class ConsentRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revocation_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("revocation_reason")
    @classmethod
    def clean_reason(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned if cleaned else None


class VerifiedDoctorDirectoryItem(BaseModel):
    doctor_user_id: UUID
    full_name: str
    professional_title: Optional[str] = None
    specialization: Optional[str] = None
    sub_specialization: Optional[str] = None
    qualification: Optional[str] = None
    experience_years: Optional[int] = None
    clinic_name: Optional[str] = None
    consultation_mode: Optional[str] = None
    languages_spoken: Optional[list[str]] = None
    verification_status: str


class VerifiedDoctorDirectoryData(BaseModel):
    doctors: list[VerifiedDoctorDirectoryItem]


class PatientConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    doctor_user_id: UUID
    doctor_name: str
    doctor_specialization: Optional[str] = None
    doctor_clinic_name: Optional[str] = None
    consent_status: str
    access_scopes: list[str]
    purpose: Optional[str] = None
    granted_at: datetime
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PatientConsentListData(BaseModel):
    consents: list[PatientConsentResponse]


class DoctorConsentViewItem(BaseModel):
    consent_id: UUID
    patient_user_id: UUID
    patient_reference: str
    consent_status: str
    access_scopes: list[str]
    purpose: Optional[str] = None
    granted_at: datetime
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None


class DoctorConsentListData(BaseModel):
    consents: list[DoctorConsentViewItem]


class ConsentAuthorizationResult(BaseModel):
    authorized: bool
    reason: str
    consent_id: Optional[UUID] = None
    granted_scopes: list[str] = Field(default_factory=list)
