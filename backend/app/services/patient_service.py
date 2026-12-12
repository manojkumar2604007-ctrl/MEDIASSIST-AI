from typing import Optional
from uuid import UUID

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.patient_profile import PatientProfile
from app.models.user import User, UserRole
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient import (
    PatientProfileResponse,
    PatientProfileUpsertRequest,
    ProfileCompletionSummary,
)
from app.services.profile_service import (
    ProfileImageService,
    calculate_patient_completion,
)
from app.services.storage_service import SupabaseStorageService


def build_patient_response(
    user: User,
    profile: PatientProfile,
    *,
    image_service: Optional[ProfileImageService] = None,
) -> PatientProfileResponse:
    completion = calculate_patient_completion(user, profile)
    signed_url = (
        image_service.resolve_signed_url_safe(user, profile.profile_image_key)
        if image_service is not None
        else None
    )
    return PatientProfileResponse(
        id=profile.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        account_status=user.account_status,
        date_of_birth=profile.date_of_birth,
        gender=profile.gender,
        phone_number=profile.phone_number,
        alternate_phone=profile.alternate_phone,
        address_line_1=profile.address_line_1,
        address_line_2=profile.address_line_2,
        city=profile.city,
        state=profile.state,
        postal_code=profile.postal_code,
        country=profile.country,
        has_profile_image=bool(profile.profile_image_key),
        profile_image_url=signed_url,
        emergency_contact_name=profile.emergency_contact_name,
        emergency_contact_phone=profile.emergency_contact_phone,
        preferred_language=profile.preferred_language,
        profile_completion_percentage=profile.profile_completion_percentage,
        completion=completion,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


class PatientService:
    """Business logic for patient profile management and authorization."""

    def __init__(
        self,
        db: Session,
        storage: Optional[SupabaseStorageService] = None,
    ) -> None:
        self.db = db
        self.repo = PatientRepository(db)
        self.image_service = ProfileImageService(db, storage=storage)

    def _apply_fields(
        self,
        user: User,
        profile: PatientProfile,
        payload: PatientProfileUpsertRequest,
        *,
        partial: bool,
    ) -> None:
        data = payload.model_dump(exclude_unset=partial)
        if "full_name" in data and data["full_name"] is not None:
            user.full_name = data.pop("full_name")
        else:
            data.pop("full_name", None)

        for field_name, value in data.items():
            if field_name == "gender" and value is not None:
                setattr(profile, field_name, value.value if hasattr(value, "value") else str(value))
            else:
                setattr(profile, field_name, value)

        completion = calculate_patient_completion(user, profile)
        profile.profile_completion_percentage = completion.completion_percentage

    def get_my_profile(self, user: User) -> PatientProfileResponse:
        profile = self.repo.get_by_user_id(user.id)
        if profile is None:
            raise AppError(
                message="Patient profile has not been created yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PROFILE_NOT_FOUND",
            )
        return build_patient_response(user, profile, image_service=self.image_service)

    def create_my_profile(
        self,
        user: User,
        payload: PatientProfileUpsertRequest,
    ) -> PatientProfileResponse:
        if self.repo.get_by_user_id(user.id) is not None:
            raise AppError(
                message="Patient profile already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="PROFILE_ALREADY_EXISTS",
            )

        profile = PatientProfile(user_id=user.id)
        self._apply_fields(user, profile, payload, partial=False)
        try:
            self.repo.create(profile)
            self.db.commit()
            self.db.refresh(profile)
            self.db.refresh(user)
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="Patient profile already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="PROFILE_ALREADY_EXISTS",
            ) from exc

        return build_patient_response(user, profile, image_service=self.image_service)

    def update_my_profile(
        self,
        user: User,
        payload: PatientProfileUpsertRequest,
    ) -> PatientProfileResponse:
        profile = self.repo.get_by_user_id(user.id)
        if profile is None:
            raise AppError(
                message="Patient profile has not been created yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PROFILE_NOT_FOUND",
            )

        self._apply_fields(user, profile, payload, partial=True)
        self.db.commit()
        self.db.refresh(profile)
        self.db.refresh(user)
        return build_patient_response(user, profile, image_service=self.image_service)

    def get_my_completion(self, user: User) -> ProfileCompletionSummary:
        profile = self.repo.get_by_user_id(user.id)
        summary = calculate_patient_completion(user, profile)
        if profile is not None and profile.profile_completion_percentage != summary.completion_percentage:
            profile.profile_completion_percentage = summary.completion_percentage
            self.db.commit()
        return summary

    def get_patient_profile_authorized(
        self,
        *,
        requester: User,
        patient_identifier: UUID,
    ) -> PatientProfileResponse:
        if requester.role not in {UserRole.PATIENT.value, UserRole.ADMIN.value}:
            raise AppError(
                message="You do not have permission to view this patient profile.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )

        profile = self.repo.get_by_id_or_user_id(patient_identifier)
        if profile is None:
            if requester.role == UserRole.PATIENT.value and requester.id != patient_identifier:
                raise AppError(
                    message="You do not have permission to view another patient's profile.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="FORBIDDEN",
                )
            raise AppError(
                message="Patient profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="PROFILE_NOT_FOUND",
            )

        if requester.role == UserRole.PATIENT.value and profile.user_id != requester.id:
            raise AppError(
                message="You do not have permission to view another patient's profile.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )

        return build_patient_response(profile.user, profile, image_service=self.image_service)
