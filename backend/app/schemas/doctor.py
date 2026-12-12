from datetime import datetime
from decimal import Decimal
import re
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.doctor_profile import DOCTOR_SPECIALIZATIONS, ConsultationMode
from app.schemas.patient import ProfileCompletionSummary, _clean_optional_str, _validate_optional_phone

REG_NUMBER_PATTERN = re.compile(r"^[A-Za-z0-9\-/ ]{4,40}$")
_SPECIALIZATION_MAP = {item.lower(): item for item in DOCTOR_SPECIALIZATIONS}


class DoctorProfileUpsertRequest(BaseModel):
    """Create or update payload for doctor profiles (verification_status and role cannot be changed)."""

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    professional_title: Optional[str] = Field(default=None, max_length=80)
    specialization: Optional[str] = Field(default=None, max_length=100)
    sub_specialization: Optional[str] = Field(default=None, max_length=120)
    qualification: Optional[str] = Field(default=None, max_length=200)
    experience_years: Optional[int] = Field(default=None, ge=0, le=80)
    medical_registration_number: Optional[str] = Field(default=None, max_length=100)
    clinic_name: Optional[str] = Field(default=None, max_length=200)
    clinic_address: Optional[str] = Field(default=None, max_length=500)
    phone_number: Optional[str] = Field(default=None, max_length=32)
    consultation_fee: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100000"))
    consultation_mode: Optional[ConsultationMode] = None
    professional_bio: Optional[str] = Field(default=None, max_length=2000)
    languages_spoken: Optional[list[str]] = None

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("specialization")
    @classmethod
    def validate_specialization(cls, value: Optional[str]) -> Optional[str]:
        cleaned = _clean_optional_str(value, max_length=100)
        if cleaned is None:
            return None
        canonical = _SPECIALIZATION_MAP.get(cleaned.lower())
        if canonical is None:
            allowed = ", ".join(DOCTOR_SPECIALIZATIONS)
            raise ValueError(f"Specialization must be one of: {allowed}.")
        return canonical

    @field_validator("medical_registration_number")
    @classmethod
    def validate_registration_number(cls, value: Optional[str]) -> Optional[str]:
        cleaned = _clean_optional_str(value, max_length=100)
        if cleaned is None:
            return None
        if not REG_NUMBER_PATTERN.match(cleaned):
            raise ValueError(
                "Medical registration number must be 4-40 alphanumeric characters (spaces, '-' and '/' allowed)."
            )
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        return _validate_optional_phone(value)

    @field_validator("consultation_fee")
    @classmethod
    def normalize_fee(cls, value: Optional[Decimal]) -> Optional[Decimal]:
        if value is None:
            return None
        return value.quantize(Decimal("0.01"))

    @field_validator("languages_spoken")
    @classmethod
    def clean_languages(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return None
        seen: set[str] = set()
        cleaned_list: list[str] = []
        for item in value:
            cleaned = " ".join(str(item).split())
            if not cleaned:
                continue
            if len(cleaned) < 2 or len(cleaned) > 40:
                raise ValueError("Each language entry must be 2 to 40 characters.")
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                cleaned_list.append(cleaned)
        if len(cleaned_list) > 15:
            raise ValueError("At most 15 languages may be specified.")
        return cleaned_list

    @field_validator(
        "professional_title",
        "sub_specialization",
        "qualification",
        "clinic_name",
        "clinic_address",
        "professional_bio",
    )
    @classmethod
    def clean_text_fields(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class DoctorProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    email: str
    full_name: str
    role: str
    account_status: str
    verification_status: str
    professional_title: Optional[str] = None
    specialization: Optional[str] = None
    sub_specialization: Optional[str] = None
    qualification: Optional[str] = None
    experience_years: Optional[int] = None
    medical_registration_number: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    phone_number: Optional[str] = None
    consultation_fee: Optional[Decimal] = None
    consultation_mode: Optional[str] = None
    has_profile_image: bool = False
    profile_image_url: Optional[str] = None
    professional_bio: Optional[str] = None
    languages_spoken: Optional[list[str]] = None
    profile_completion_percentage: int
    completion: ProfileCompletionSummary
    created_at: datetime
    updated_at: datetime
