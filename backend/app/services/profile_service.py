from typing import Optional

from fastapi import Depends, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.doctor_profile import DoctorProfile
from app.models.patient_profile import PatientProfile
from app.models.user import User, UserRole
from app.repositories.doctor_repository import DoctorRepository
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient import ProfileCompletionSummary
from app.schemas.profile import ProfileImageResponse
from app.services.storage_service import (
    MAX_PROFILE_IMAGE_BYTES,
    SupabaseStorageService,
    assert_owned_storage_key,
    build_profile_image_key,
    detect_validated_image_format,
    validate_filename_extension,
)


def _has_value(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def calculate_patient_completion(
    user: User,
    profile: Optional[PatientProfile],
) -> ProfileCompletionSummary:
    checks: list[tuple[str, bool]] = [
        ("full_name", _has_value(user.full_name)),
        ("email", _has_value(user.email)),
        ("date_of_birth", _has_value(profile.date_of_birth if profile else None)),
        ("gender", _has_value(profile.gender if profile else None)),
        ("phone_number", _has_value(profile.phone_number if profile else None)),
        ("address", _has_value(profile.address_line_1 if profile else None)),
        ("city", _has_value(profile.city if profile else None)),
        ("state", _has_value(profile.state if profile else None)),
        ("country", _has_value(profile.country if profile else None)),
        ("profile_picture", _has_value(profile.profile_image_key if profile else None)),
    ]
    completed = [label for label, ok in checks if ok]
    missing = [label for label, ok in checks if not ok]
    percentage = round((len(completed) / len(checks)) * 100)
    return ProfileCompletionSummary(
        completion_percentage=percentage,
        completed_fields=completed,
        missing_fields=missing,
    )


def calculate_doctor_completion(
    user: User,
    profile: Optional[DoctorProfile],
) -> ProfileCompletionSummary:
    checks: list[tuple[str, bool]] = [
        ("full_name", _has_value(user.full_name)),
        ("email", _has_value(user.email)),
        ("professional_title", _has_value(profile.professional_title if profile else None)),
        ("specialization", _has_value(profile.specialization if profile else None)),
        ("qualification", _has_value(profile.qualification if profile else None)),
        ("experience", _has_value(profile.experience_years if profile else None)),
        (
            "registration_number",
            _has_value(profile.medical_registration_number if profile else None),
        ),
        ("clinic_name", _has_value(profile.clinic_name if profile else None)),
        ("phone_number", _has_value(profile.phone_number if profile else None)),
        ("professional_bio", _has_value(profile.professional_bio if profile else None)),
        ("profile_picture", _has_value(profile.profile_image_key if profile else None)),
    ]
    completed = [label for label, ok in checks if ok]
    missing = [label for label, ok in checks if not ok]
    percentage = round((len(completed) / len(checks)) * 100)
    return ProfileCompletionSummary(
        completion_percentage=percentage,
        completed_fields=completed,
        missing_fields=missing,
    )


def get_storage_service(settings: Settings = Depends(get_settings)) -> SupabaseStorageService:
    return SupabaseStorageService(settings)


class ProfileImageService:
    """Coordinates profile image validation, private storage, and completion updates."""

    def __init__(
        self,
        db: Session,
        storage: Optional[SupabaseStorageService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.storage = storage or get_storage_service(self.settings)
        self.patient_repo = PatientRepository(db)
        self.doctor_repo = DoctorRepository(db)

    def _get_or_create_profile(self, user: User) -> PatientProfile | DoctorProfile:
        if user.role == UserRole.PATIENT.value:
            profile = self.patient_repo.get_by_user_id(user.id)
            if profile is None:
                profile = PatientProfile(user_id=user.id)
                self.patient_repo.create(profile)
            return profile

        if user.role == UserRole.DOCTOR.value:
            profile = self.doctor_repo.get_by_user_id(user.id)
            if profile is None:
                profile = DoctorProfile(user_id=user.id)
                self.doctor_repo.create(profile)
            return profile

        raise AppError(
            message="Profile pictures are supported only for patient and doctor accounts.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="PROFILE_ROLE_UNSUPPORTED",
        )

    def _get_existing_profile(self, user: User) -> Optional[PatientProfile | DoctorProfile]:
        if user.role == UserRole.PATIENT.value:
            return self.patient_repo.get_by_user_id(user.id)
        if user.role == UserRole.DOCTOR.value:
            return self.doctor_repo.get_by_user_id(user.id)
        raise AppError(
            message="Profile pictures are supported only for patient and doctor accounts.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="PROFILE_ROLE_UNSUPPORTED",
        )

    def _recalculate_completion(
        self,
        user: User,
        profile: PatientProfile | DoctorProfile,
    ) -> ProfileCompletionSummary:
        if isinstance(profile, PatientProfile):
            summary = calculate_patient_completion(user, profile)
        else:
            summary = calculate_doctor_completion(user, profile)
        profile.profile_completion_percentage = summary.completion_percentage
        return summary

    def resolve_signed_url_safe(
        self,
        user: User,
        object_key: Optional[str],
    ) -> Optional[str]:
        if not object_key or not self.storage.is_configured:
            return None
        try:
            assert_owned_storage_key(object_key, user_id=user.id, role=user.role)
            signed_url, _ = self.storage.create_signed_url(object_key)
            return signed_url
        except AppError:
            return None

    async def upload_image(self, user: User, upload: UploadFile) -> ProfileImageResponse:
        validate_filename_extension(upload.filename)
        content = await upload.read(MAX_PROFILE_IMAGE_BYTES + 1)
        ext, mime_type = detect_validated_image_format(content)

        profile = self._get_or_create_profile(user)
        old_key = profile.profile_image_key
        new_key = build_profile_image_key(role=user.role, user_id=user.id, ext=ext)

        self.storage.upload_profile_image(
            object_key=new_key,
            content=content,
            mime_type=mime_type,
        )
        profile.profile_image_key = new_key
        completion = self._recalculate_completion(user, profile)
        self.db.commit()

        if old_key and old_key != new_key:
            try:
                assert_owned_storage_key(old_key, user_id=user.id, role=user.role)
                self.storage.delete_object(old_key)
            except AppError:
                pass

        signed_url, expires_in = self.storage.create_signed_url(new_key)
        return ProfileImageResponse(
            has_image=True,
            signed_url=signed_url,
            expires_in=expires_in,
            storage_configured=True,
            completion=completion,
        )

    def get_image_info(self, user: User) -> ProfileImageResponse:
        profile = self._get_existing_profile(user)
        if profile is None or not profile.profile_image_key:
            return ProfileImageResponse(
                has_image=False,
                signed_url=None,
                expires_in=None,
                storage_configured=self.storage.is_configured,
                completion=(
                    calculate_patient_completion(user, profile)
                    if user.role == UserRole.PATIENT.value
                    else calculate_doctor_completion(user, profile)
                ),
            )

        assert_owned_storage_key(profile.profile_image_key, user_id=user.id, role=user.role)
        if not self.storage.is_configured:
            return ProfileImageResponse(
                has_image=True,
                signed_url=None,
                expires_in=None,
                storage_configured=False,
                completion=self._recalculate_completion(user, profile),
            )

        signed_url, expires_in = self.storage.create_signed_url(profile.profile_image_key)
        return ProfileImageResponse(
            has_image=True,
            signed_url=signed_url,
            expires_in=expires_in,
            storage_configured=True,
            completion=self._recalculate_completion(user, profile),
        )

    def delete_image(self, user: User) -> ProfileImageResponse:
        profile = self._get_existing_profile(user)
        if profile is None or not profile.profile_image_key:
            return ProfileImageResponse(
                has_image=False,
                signed_url=None,
                expires_in=None,
                storage_configured=self.storage.is_configured,
                completion=(
                    calculate_patient_completion(user, profile)
                    if user.role == UserRole.PATIENT.value
                    else calculate_doctor_completion(user, profile)
                ),
            )

        old_key = assert_owned_storage_key(
            profile.profile_image_key,
            user_id=user.id,
            role=user.role,
        )
        self.storage.delete_object(old_key)
        profile.profile_image_key = None
        completion = self._recalculate_completion(user, profile)
        self.db.commit()

        return ProfileImageResponse(
            has_image=False,
            signed_url=None,
            expires_in=None,
            storage_configured=self.storage.is_configured,
            completion=completion,
        )
