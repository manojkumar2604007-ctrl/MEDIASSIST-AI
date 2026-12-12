from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.security import normalize_email, validate_password_policy


class RegisterRequest(BaseModel):
    """Public registration payload (role is assigned strictly by endpoint)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=128)
    confirm_password: str = Field(..., min_length=10, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: EmailStr) -> str:
        return normalize_email(str(value))

    @field_validator("password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        validate_password_policy(value)
        return value

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm_password must match.")
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: EmailStr) -> str:
        return normalize_email(str(value))


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)
    confirm_new_password: str = Field(..., min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password_policy(cls, value: str) -> str:
        validate_password_policy(value)
        return value

    @model_validator(mode="after")
    def verify_new_passwords(self) -> "ChangePasswordRequest":
        if self.new_password != self.confirm_new_password:
            raise ValueError("New password and confirmation must match.")
        if self.new_password == self.current_password:
            raise ValueError("New password must be different from your current password.")
        return self


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: str
    account_status: str
    is_active: bool
    verification_status: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None


class PatientRegisterData(BaseModel):
    user: UserPublic


class DoctorRegisterData(BaseModel):
    user: UserPublic
    verification_status: str


class AuthTokenData(BaseModel):
    user: UserPublic
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    csrf_token: str


class CsrfTokenData(BaseModel):
    csrf_token: str


class SessionItem(BaseModel):
    id: UUID
    family_id: UUID
    created_at: datetime
    last_used_at: Optional[datetime] = None
    expires_at: datetime
    is_current: bool = False


class SessionListData(BaseModel):
    sessions: list[SessionItem]


class RoleAccessTestData(BaseModel):
    user_id: UUID
    email: str
    role: str
    account_status: str
    verification_status: Optional[str] = None
    access_scope: str
