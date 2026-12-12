from datetime import date, datetime
import re
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.patient_profile import GenderOption

PHONE_PATTERN = re.compile(r"^\+?[0-9\s\-().]{7,20}$")


def _clean_optional_str(value: Optional[str], *, max_length: int) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"Value must not exceed {max_length} characters.")
    return cleaned


def _validate_optional_phone(value: Optional[str]) -> Optional[str]:
    cleaned = _clean_optional_str(value, max_length=32)
    if cleaned is None:
        return None
    if not PHONE_PATTERN.match(cleaned):
        raise ValueError("Enter a valid phone number (7 to 20 digits/characters).")
    return cleaned


class ProfileCompletionSummary(BaseModel):
    completion_percentage: int = Field(ge=0, le=100)
    completed_fields: list[str]
    missing_fields: list[str]


class PatientProfileUpsertRequest(BaseModel):
    """Create or update payload for patient profiles (email and ownership cannot be overridden)."""

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    date_of_birth: Optional[date] = None
    gender: Optional[GenderOption] = None
    phone_number: Optional[str] = Field(default=None, max_length=32)
    alternate_phone: Optional[str] = Field(default=None, max_length=32)
    address_line_1: Optional[str] = Field(default=None, max_length=255)
    address_line_2: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=30)
    country: Optional[str] = Field(default=None, max_length=100)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=150)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=32)
    preferred_language: Optional[str] = Field(default=None, max_length=64)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("date_of_birth")
    @classmethod
    def validate_dob(cls, value: Optional[date]) -> Optional[date]:
        if value is None:
            return None
        today = date.today()
        if value > today:
            raise ValueError("Date of birth cannot be in the future.")
        if (today.year - value.year) > 130:
            raise ValueError("Date of birth is outside a valid age range.")
        return value

    @field_validator("phone_number", "alternate_phone", "emergency_contact_phone")
    @classmethod
    def validate_phones(cls, value: Optional[str]) -> Optional[str]:
        return _validate_optional_phone(value)

    @field_validator(
        "address_line_1",
        "address_line_2",
        "city",
        "state",
        "postal_code",
        "country",
        "emergency_contact_name",
        "preferred_language",
    )
    @classmethod
    def clean_text_fields(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_str(value, max_length=255)


class PatientProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    email: str
    full_name: str
    role: str
    account_status: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    phone_number: Optional[str] = None
    alternate_phone: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    has_profile_image: bool = False
    profile_image_url: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    preferred_language: Optional[str] = None
    profile_completion_percentage: int
    completion: ProfileCompletionSummary
    created_at: datetime
    updated_at: datetime
