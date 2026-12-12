from typing import Optional
from uuid import UUID

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.doctor_profile import DoctorProfile
from app.models.user import User, UserRole
from app.repositories.doctor_repository import DoctorRepository
from app.schemas.doctor import DoctorProfileResponse, DoctorProfileUpsertRequest
from app.schemas.patient import ProfileCompletionSummary
from app.services.profile_service import (
    ProfileImageService,
    calculate_doctor_completion,
)
from app.services.storage_service import SupabaseStorageService


def build_doctor_response(
    user: User,
    profile: DoctorProfile,
    *,
    image_service: Optional[ProfileImageService] = None,
) -> DoctorProfileResponse:
    completion = calculate_doctor_completion(user, profile)
    verification_status = (
        user.doctor_auth_profile.verification_status
        if user.doctor_auth_profile is not None
        else DoctorVerificationStatus.PENDING.value
    )
    signed_url = (
        image_service.resolve_signed_url_safe(user, profile.profile_image_key)
        if image_service is not None
        else None
    )
    return DoctorProfileResponse(
        id=profile.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        account_status=user.account_status,
        verification_status=verification_status,
        professional_title=profile.professional_title,
        specialization=profile.specialization,
        sub_specialization=profile.sub_specialization,
        qualification=profile.qualification,
        experience_years=profile.experience_years,
        medical_registration_number=profile.medical_registration_number,
        clinic_name=profile.clinic_name,
        clinic_address=profile.clinic_address,
        phone_number=profile.phone_number,
        consultation_fee=profile.consultation_fee,
        consultation_mode=profile.consultation_mode,
        has_profile_image=bool(profile.profile_image_key),
        profile_image_url=signed_url,
        professional_bio=profile.professional_bio,
        languages_spoken=profile.languages_spoken,
        profile_completion_percentage=profile.profile_completion_percentage,
        completion=completion,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


class DoctorService:
    """Business logic for ophthalmologist and optometrist profile management."""

    def __init__(
        self,
        db: Session,
        storage: Optional[SupabaseStorageService] = None,
    ) -> None:
        self.db = db
        self.repo = DoctorRepository(db)
        self.image_service = ProfileImageService(db, storage=storage)

    def _apply_fields(
        self,
        user: User,
        profile: DoctorProfile,
        payload: DoctorProfileUpsertRequest,
        *,
        partial: bool,
    ) -> None:
        data = payload.model_dump(exclude_unset=partial)
        if "full_name" in data and data["full_name"] is not None:
            user.full_name = data.pop("full_name")
        else:
            data.pop("full_name", None)

        for field_name, value in data.items():
            if field_name == "consultation_mode" and value is not None:
                setattr(profile, field_name, value.value if hasattr(value, "value") else str(value))
            else:
                setattr(profile, field_name, value)

        completion = calculate_doctor_completion(user, profile)
        profile.profile_completion_percentage = completion.completion_percentage

    def get_my_profile(self, user: User) -> DoctorProfileResponse:
        profile = self.repo.get_by_user_id(user.id)
        if profile is None:
            raise AppError(
                message="Doctor profile has not been created yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PROFILE_NOT_FOUND",
            )
        return build_doctor_response(user, profile, image_service=self.image_service)

    def create_my_profile(
        self,
        user: User,
        payload: DoctorProfileUpsertRequest,
    ) -> DoctorProfileResponse:
        if self.repo.get_by_user_id(user.id) is not None:
            raise AppError(
                message="Doctor profile already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="PROFILE_ALREADY_EXISTS",
            )

        profile = DoctorProfile(user_id=user.id)
        self._apply_fields(user, profile, payload, partial=False)
        try:
            self.repo.create(profile)
            self.db.commit()
            self.db.refresh(profile)
            self.db.refresh(user)
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="Doctor profile already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="PROFILE_ALREADY_EXISTS",
            ) from exc

        return build_doctor_response(user, profile, image_service=self.image_service)

    def update_my_profile(
        self,
        user: User,
        payload: DoctorProfileUpsertRequest,
    ) -> DoctorProfileResponse:
        profile = self.repo.get_by_user_id(user.id)
        if profile is None:
            raise AppError(
                message="Doctor profile has not been created yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PROFILE_NOT_FOUND",
            )

        self._apply_fields(user, profile, payload, partial=True)
        self.db.commit()
        self.db.refresh(profile)
        self.db.refresh(user)
        return build_doctor_response(user, profile, image_service=self.image_service)

    def get_my_completion(self, user: User) -> ProfileCompletionSummary:
        profile = self.repo.get_by_user_id(user.id)
        summary = calculate_doctor_completion(user, profile)
        if profile is not None and profile.profile_completion_percentage != summary.completion_percentage:
            profile.profile_completion_percentage = summary.completion_percentage
            self.db.commit()
        return summary

    def get_doctor_profile_authorized(
        self,
        *,
        requester: User,
        doctor_identifier: UUID,
    ) -> DoctorProfileResponse:
        if requester.role not in {UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            raise AppError(
                message="You do not have permission to view this doctor profile.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )

        profile = self.repo.get_by_id_or_user_id(doctor_identifier)
        if profile is None:
            if requester.role == UserRole.DOCTOR.value and requester.id != doctor_identifier:
                raise AppError(
                    message="You do not have permission to view another doctor's profile.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="FORBIDDEN",
                )
            raise AppError(
                message="Doctor profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PROFILE_NOT_FOUND",
            )

        if requester.role == UserRole.DOCTOR.value and profile.user_id != requester.id:
            raise AppError(
                message="You do not have permission to view another doctor's profile.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )

        return build_doctor_response(profile.user, profile, image_service=self.image_service)
