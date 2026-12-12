from typing import Optional
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.user import User, UserRole
from app.repositories.admin_repository import AdminRepository
from app.schemas.admin import AdminUserDetailData, AdminUserListData, AdminUserSummary
from app.services.doctor_service import build_doctor_response
from app.services.patient_service import build_patient_response
from app.services.profile_service import (
    ProfileImageService,
    calculate_doctor_completion,
    calculate_patient_completion,
)


def _to_admin_user_summary(user: User) -> AdminUserSummary:
    profile_exists = False
    completion_pct = 0
    verification_status: Optional[str] = None
    specialization: Optional[str] = None

    if user.role == UserRole.PATIENT.value:
        profile_exists = user.patient_profile is not None
        if user.patient_profile is not None:
            completion_pct = user.patient_profile.profile_completion_percentage
        else:
            completion_pct = calculate_patient_completion(user, None).completion_percentage
    elif user.role == UserRole.DOCTOR.value:
        profile_exists = user.doctor_profile is not None
        verification_status = (
            user.doctor_auth_profile.verification_status
            if user.doctor_auth_profile is not None
            else DoctorVerificationStatus.PENDING.value
        )
        if user.doctor_profile is not None:
            completion_pct = user.doctor_profile.profile_completion_percentage
            specialization = user.doctor_profile.specialization
        else:
            completion_pct = calculate_doctor_completion(user, None).completion_percentage
    elif user.role == UserRole.ADMIN.value:
        profile_exists = True
        completion_pct = 100

    return AdminUserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        account_status=user.account_status,
        is_active=user.is_active,
        profile_exists=profile_exists,
        profile_completion_percentage=completion_pct,
        verification_status=verification_status,
        specialization=specialization,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


class AdminService:
    """Administrative user and profile summary service (Phase 3)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AdminRepository(db)
        self.image_service = ProfileImageService(db)

    def list_users(
        self,
        *,
        search: Optional[str] = None,
        role: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AdminUserListData:
        users, total = self.repo.list_users(
            search=search,
            role=role,
            limit=limit,
            offset=offset,
        )
        return AdminUserListData(
            total=total,
            users=[_to_admin_user_summary(u) for u in users],
        )

    def get_user_detail(self, user_id: UUID) -> AdminUserDetailData:
        user = self.repo.get_user_detail(user_id)
        if user is None:
            raise AppError(
                message="User account not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="USER_NOT_FOUND",
            )

        patient_profile = (
            build_patient_response(user, user.patient_profile, image_service=self.image_service)
            if user.patient_profile is not None
            else None
        )
        doctor_profile = (
            build_doctor_response(user, user.doctor_profile, image_service=self.image_service)
            if user.doctor_profile is not None
            else None
        )
        return AdminUserDetailData(
            user=_to_admin_user_summary(user),
            patient_profile=patient_profile,
            doctor_profile=doctor_profile,
        )
