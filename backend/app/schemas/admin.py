from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from app.schemas.doctor import DoctorProfileResponse
from app.schemas.patient import PatientProfileResponse


class AdminUserSummary(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    account_status: str
    is_active: bool
    profile_exists: bool
    profile_completion_percentage: int
    verification_status: Optional[str] = None
    specialization: Optional[str] = None
    created_at: datetime
    last_login_at: Optional[datetime] = None


class AdminUserListData(BaseModel):
    total: int
    users: list[AdminUserSummary]


class AdminUserDetailData(BaseModel):
    user: AdminUserSummary
    patient_profile: Optional[PatientProfileResponse] = None
    doctor_profile: Optional[DoctorProfileResponse] = None
