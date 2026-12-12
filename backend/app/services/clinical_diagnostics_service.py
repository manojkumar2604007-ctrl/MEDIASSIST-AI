from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import Depends, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.audit_log import AuditEventType
from app.models.clinical_diagnostics import (
    ClinicalMediaStatus,
    FundusImage,
    FundusImageType,
    OctRecord,
    OctScanType,
    VisionTest,
    VisionTestStatus,
)
from app.models.consent import ConsentScope
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.medical_record import AffectedEye
from app.models.user import AccountStatus, User, UserRole
from app.repositories.clinical_diagnostics_repository import (
    ClinicalDiagnosticsRepository,
)
from app.schemas.clinical_diagnostics import (
    FundusImageListData,
    FundusImageResponse,
    OctRecordListData,
    OctRecordResponse,
    ScopedConsentedPatientItem,
    ScopedConsentedPatientListData,
    SignedClinicalFileUrlData,
    VisionTestCreateRequest,
    VisionTestListData,
    VisionTestResponse,
    VisionTestUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.consent_service import check_patient_consent
from app.services.storage_service import (
    ALLOWED_FUNDUS_IMAGE_EXTENSIONS,
    ALLOWED_OCT_REPORT_EXTENSIONS,
    ALLOWED_OCT_SCAN_EXTENSIONS,
    MAX_FUNDUS_IMAGE_BYTES,
    MAX_OCT_FILE_BYTES,
    SupabaseStorageService,
    assert_owned_clinical_key,
    build_fundus_image_key,
    build_oct_report_key,
    build_oct_scan_key,
    detect_validated_oct_report_pdf,
    sanitize_original_filename,
    validate_and_inspect_clinical_image,
    validate_filename_extension,
)


def get_fundus_storage_service(
    settings: Settings = Depends(get_settings),
) -> SupabaseStorageService:
    return SupabaseStorageService(
        settings,
        default_bucket=settings.SUPABASE_FUNDUS_BUCKET,
    )


def get_oct_storage_service(
    settings: Settings = Depends(get_settings),
) -> SupabaseStorageService:
    return SupabaseStorageService(
        settings,
        default_bucket=settings.SUPABASE_OCT_BUCKET,
    )


def _to_fundus_response(image: FundusImage) -> FundusImageResponse:
    return FundusImageResponse(
        id=image.id,
        patient_user_id=image.patient_user_id,
        patient_name=image.patient.full_name if image.patient else "Patient",
        uploaded_by_user_id=image.uploaded_by_user_id,
        uploaded_by_name=image.uploaded_by.full_name
        if image.uploaded_by
        else "User",
        uploaded_by_role=image.uploaded_by.role if image.uploaded_by else "unknown",
        encounter_id=image.encounter_id,
        eye_side=AffectedEye(image.eye_side),
        image_type=FundusImageType(image.image_type),
        original_filename=image.original_filename,
        mime_type=image.mime_type,
        file_size=image.file_size,
        image_width=image.image_width,
        image_height=image.image_height,
        captured_at=image.captured_at,
        uploaded_at=image.uploaded_at,
        image_description=image.image_description,
        clinician_notes=image.clinician_notes,
        clinician_notes_by_user_id=image.clinician_notes_by_user_id,
        clinician_notes_author_name=(
            image.clinician_notes_author.full_name
            if image.clinician_notes_author
            else None
        ),
        clinician_notes_updated_at=image.clinician_notes_updated_at,
        record_status=ClinicalMediaStatus(image.record_status),
        created_at=image.created_at,
        updated_at=image.updated_at,
    )


def _to_oct_response(record: OctRecord) -> OctRecordResponse:
    return OctRecordResponse(
        id=record.id,
        patient_user_id=record.patient_user_id,
        patient_name=record.patient.full_name if record.patient else "Patient",
        uploaded_by_user_id=record.uploaded_by_user_id,
        uploaded_by_name=record.uploaded_by.full_name
        if record.uploaded_by
        else "User",
        uploaded_by_role=record.uploaded_by.role if record.uploaded_by else "unknown",
        encounter_id=record.encounter_id,
        eye_side=AffectedEye(record.eye_side),
        scan_type=OctScanType(record.scan_type),
        scan_date=record.scan_date,
        device_manufacturer=record.device_manufacturer,
        device_model=record.device_model,
        original_filename=record.original_filename,
        mime_type=record.mime_type,
        file_size=record.file_size,
        has_report=bool(record.report_storage_key),
        report_original_filename=record.report_original_filename,
        report_mime_type=record.report_mime_type,
        report_file_size=record.report_file_size,
        clinician_observations=record.clinician_observations,
        clinician_observations_by_user_id=record.clinician_observations_by_user_id,
        clinician_observations_author_name=(
            record.clinician_observations_author.full_name
            if record.clinician_observations_author
            else None
        ),
        clinician_observations_updated_at=record.clinician_observations_updated_at,
        record_status=ClinicalMediaStatus(record.record_status),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _to_vision_test_response(test: VisionTest) -> VisionTestResponse:
    return VisionTestResponse(
        id=test.id,
        patient_user_id=test.patient_user_id,
        patient_name=test.patient.full_name if test.patient else "Patient",
        recorded_by_user_id=test.recorded_by_user_id,
        recorded_by_name=test.recorded_by.full_name
        if test.recorded_by
        else "Clinician",
        encounter_id=test.encounter_id,
        test_type=test.test_type,  # type: ignore[arg-type]
        test_date=test.test_date,
        right_eye_result=test.right_eye_result,
        left_eye_result=test.left_eye_result,
        right_eye_corrected_result=test.right_eye_corrected_result,
        left_eye_corrected_result=test.left_eye_corrected_result,
        right_eye_method=test.right_eye_method,
        left_eye_method=test.left_eye_method,
        right_eye_notes=test.right_eye_notes,
        left_eye_notes=test.left_eye_notes,
        test_conditions=test.test_conditions,
        clinician_notes=test.clinician_notes,
        record_status=VisionTestStatus(test.record_status),
        created_at=test.created_at,
        updated_at=test.updated_at,
    )


class ClinicalDiagnosticsService:
    """Consent-enforced business logic for Phase 6 Fundus, OCT, and Vision Test modules."""

    def __init__(
        self,
        db: Session,
        *,
        fundus_storage: Optional[SupabaseStorageService] = None,
        oct_storage: Optional[SupabaseStorageService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = ClinicalDiagnosticsRepository(db)
        self.audit = AuditService(db)
        self.fundus_storage = fundus_storage or SupabaseStorageService(
            self.settings,
            default_bucket=self.settings.SUPABASE_FUNDUS_BUCKET,
        )
        self.oct_storage = oct_storage or SupabaseStorageService(
            self.settings,
            default_bucket=self.settings.SUPABASE_OCT_BUCKET,
        )

    # ------------------------------------------------------------------
    # Shared Consent, Ownership & Verification Guards
    # ------------------------------------------------------------------
    def _record_denied(
        self,
        *,
        actor_user_id: UUID,
        target_user_id: Optional[UUID],
        resource_type: str,
        resource_id: Optional[str],
        reason: str,
        required_scope: Optional[str] = None,
    ) -> None:
        meta: dict[str, str] = {"reason": reason}
        if required_scope:
            meta["required_scope"] = required_scope
        self.audit.record(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            event_type=AuditEventType.CLINICAL_IMAGE_ACCESS_DENIED,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata=meta,
        )
        self.db.commit()

    def _ensure_verified_active_doctor(
        self, doctor_user: User, *, resource_type: str
    ) -> None:
        auth_profile = doctor_user.doctor_auth_profile
        if (
            not doctor_user.is_active
            or doctor_user.account_status != AccountStatus.ACTIVE.value
            or doctor_user.role != UserRole.DOCTOR.value
            or auth_profile is None
            or auth_profile.verification_status
            != DoctorVerificationStatus.VERIFIED.value
        ):
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=None,
                resource_type=resource_type,
                resource_id=None,
                reason="Verified active doctor account is required.",
            )
            raise AppError(
                message="Verified active doctor status is required to access clinical diagnostic records.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="DOCTOR_VERIFICATION_REQUIRED",
            )

    def _require_doctor_scope(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
        required_scope: ConsentScope,
        resource_type: str,
        resource_id: Optional[str] = None,
    ) -> UUID:
        result = check_patient_consent(
            self.db,
            patient_user_id=patient_user_id,
            doctor_user_id=doctor_user.id,
            required_scope=required_scope,
            record_audit_on_denial=True,
        )
        if not result.authorized or result.consent_id is None:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=patient_user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                reason=result.reason,
                required_scope=required_scope.value,
            )
            raise AppError(
                message=result.reason,
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CONSENT_ACCESS_DENIED",
            )
        return result.consent_id

    def _authorize_patient_or_consented_doctor(
        self,
        *,
        current_user: User,
        patient_user_id: UUID,
        required_scope: ConsentScope,
        resource_type: str,
        resource_id: str,
    ) -> None:
        if current_user.role == UserRole.PATIENT.value:
            if patient_user_id != current_user.id:
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason="Patient attempted to access another patient's diagnostic record.",
                )
                raise AppError(
                    message="You can only access your own diagnostic records.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="PATIENT_OWNERSHIP_REQUIRED",
                )
            return

        if current_user.role == UserRole.DOCTOR.value:
            self._require_doctor_scope(
                doctor_user=current_user,
                patient_user_id=patient_user_id,
                required_scope=required_scope,
                resource_type=resource_type,
                resource_id=resource_id,
            )
            return

        self._record_denied(
            actor_user_id=current_user.id,
            target_user_id=patient_user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            reason="Administrators do not have automatic access to patient diagnostic images or tests.",
        )
        raise AppError(
            message="Diagnostic records require direct patient ownership or patient-consented clinician authorization.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CLINICAL_ACCESS_DENIED",
        )

    def _resolve_upload_target_patient(
        self,
        *,
        current_user: User,
        requested_patient_user_id: Optional[UUID],
        required_scope: ConsentScope,
        resource_type: str,
    ) -> UUID:
        if current_user.role == UserRole.PATIENT.value:
            if (
                requested_patient_user_id is not None
                and requested_patient_user_id != current_user.id
            ):
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=requested_patient_user_id,
                    resource_type=resource_type,
                    resource_id=None,
                    reason="Patient attempted to upload record for another patient.",
                )
                raise AppError(
                    message="Patients can only upload records to their own account.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="PATIENT_OWNERSHIP_REQUIRED",
                )
            return current_user.id

        if current_user.role == UserRole.DOCTOR.value:
            if requested_patient_user_id is None:
                raise AppError(
                    message="patient_user_id is required when a clinician uploads a diagnostic record.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="PATIENT_ID_REQUIRED",
                )
            self._require_doctor_scope(
                doctor_user=current_user,
                patient_user_id=requested_patient_user_id,
                required_scope=required_scope,
                resource_type=resource_type,
            )
            return requested_patient_user_id

        self._record_denied(
            actor_user_id=current_user.id,
            target_user_id=requested_patient_user_id,
            resource_type=resource_type,
            resource_id=None,
            reason="Administrators cannot upload clinical diagnostic records.",
        )
        raise AppError(
            message="Administrators are not authorized to upload clinical records.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CLINICAL_ACCESS_DENIED",
        )

    def _validate_encounter_link(
        self,
        *,
        current_user: User,
        patient_user_id: UUID,
        encounter_id: Optional[UUID],
        resource_type: str,
    ) -> None:
        if encounter_id is None:
            return
        encounter = self.repo.get_encounter_by_id(encounter_id)
        if encounter is None or encounter.patient_user_id != patient_user_id:
            raise AppError(
                message="Referenced medical encounter was not found for this patient.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="ENCOUNTER_NOT_FOUND",
            )
        if current_user.role == UserRole.DOCTOR.value:
            # Rule: linking to clinical encounters requires EYE_MEDICAL_RECORDS scope as well
            self._require_doctor_scope(
                doctor_user=current_user,
                patient_user_id=patient_user_id,
                required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
                resource_type=resource_type,
                resource_id=str(encounter_id),
            )

    def list_scoped_patients_for_doctor(
        self,
        *,
        doctor_user: User,
        required_scope: ConsentScope,
        resource_type: str,
        search: Optional[str] = None,
    ) -> ScopedConsentedPatientListData:
        self._ensure_verified_active_doctor(doctor_user, resource_type=resource_type)
        consents = self.repo.list_doctor_consents_for_scope(
            doctor_user_id=doctor_user.id,
            required_scope=required_scope,
        )
        query = search.strip().lower() if search else None
        seen: set[UUID] = set()
        items: list[ScopedConsentedPatientItem] = []

        for consent in consents:
            if consent.patient_user_id in seen:
                continue
            check = check_patient_consent(
                self.db,
                patient_user_id=consent.patient_user_id,
                doctor_user_id=doctor_user.id,
                required_scope=required_scope,
                record_audit_on_denial=False,
            )
            if not check.authorized:
                continue
            patient = consent.patient
            if patient is None:
                continue
            if (
                query
                and query not in patient.full_name.lower()
                and query not in patient.email.lower()
            ):
                continue
            seen.add(patient.id)
            items.append(
                ScopedConsentedPatientItem(
                    patient_user_id=patient.id,
                    patient_name=patient.full_name,
                    patient_email=patient.email,
                    consent_id=consent.id,
                    granted_scopes=list(consent.access_scopes or []),
                    granted_at=consent.granted_at,
                    expires_at=consent.expires_at,
                )
            )
        return ScopedConsentedPatientListData(patients=items, total=len(items))

    # ------------------------------------------------------------------
    # Module A – Fundus Imaging
    # ------------------------------------------------------------------
    async def upload_fundus_image(
        self,
        *,
        current_user: User,
        file: UploadFile,
        eye_side: AffectedEye,
        image_type: FundusImageType,
        patient_user_id: Optional[UUID] = None,
        encounter_id: Optional[UUID] = None,
        captured_at: Optional[datetime] = None,
        image_description: Optional[str] = None,
    ) -> FundusImageResponse:
        target_patient_id = self._resolve_upload_target_patient(
            current_user=current_user,
            requested_patient_user_id=patient_user_id,
            required_scope=ConsentScope.FUNDUS_IMAGES,
            resource_type="fundus_image",
        )
        self._validate_encounter_link(
            current_user=current_user,
            patient_user_id=target_patient_id,
            encounter_id=encounter_id,
            resource_type="fundus_image",
        )

        validate_filename_extension(
            file.filename,
            allowed_extensions=ALLOWED_FUNDUS_IMAGE_EXTENSIONS,
            error_message="Only JPG, JPEG, PNG, and TIFF fundus images are supported.",
            error_code="INVALID_IMAGE_TYPE",
        )
        content = await file.read(MAX_FUNDUS_IMAGE_BYTES + 1)
        ext, mime_type, width, height = validate_and_inspect_clinical_image(
            content,
            max_bytes=MAX_FUNDUS_IMAGE_BYTES,
            context_label="Fundus image",
        )
        safe_filename = sanitize_original_filename(file.filename, ext)
        storage_key = build_fundus_image_key(patient_user_id=target_patient_id, ext=ext)

        self.fundus_storage.upload_object(
            object_key=storage_key,
            content=content,
            mime_type=mime_type,
        )

        description_cleaned = (
            image_description.strip()
            if image_description and image_description.strip()
            else None
        )
        image = FundusImage(
            patient_user_id=target_patient_id,
            uploaded_by_user_id=current_user.id,
            encounter_id=encounter_id,
            eye_side=eye_side.value,
            image_type=image_type.value,
            original_filename=safe_filename,
            storage_key=storage_key,
            mime_type=mime_type,
            file_size=len(content),
            image_width=width,
            image_height=height,
            captured_at=captured_at,
            image_description=description_cleaned,
            record_status=ClinicalMediaStatus.UPLOADED.value,
        )
        try:
            self.repo.create_fundus_image(image)
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=target_patient_id,
                event_type=AuditEventType.FUNDUS_IMAGE_UPLOADED,
                resource_type="fundus_image",
                resource_id=str(image.id),
                metadata={
                    "eye_side": image.eye_side,
                    "image_type": image.image_type,
                    "dimensions": f"{width}x{height}",
                },
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            self.fundus_storage.delete_object(storage_key)
            raise

        created = self.repo.get_fundus_image_by_id(image.id)
        return _to_fundus_response(created or image)

    def list_patient_fundus_images(
        self,
        *,
        patient_user: User,
        eye_side: Optional[AffectedEye] = None,
        include_archived: bool = False,
    ) -> FundusImageListData:
        images = self.repo.list_fundus_images_for_patient(
            patient_user.id,
            eye_side=eye_side.value if eye_side else None,
            include_archived=include_archived,
        )
        return FundusImageListData(
            images=[_to_fundus_response(img) for img in images],
            total=len(images),
        )

    def get_patient_fundus_image_detail(
        self, *, patient_user: User, image_id: UUID
    ) -> FundusImageResponse:
        image = self.repo.get_fundus_image_by_id(image_id)
        if image is None:
            raise AppError(
                message="Fundus image not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="FUNDUS_IMAGE_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=patient_user,
            patient_user_id=image.patient_user_id,
            required_scope=ConsentScope.FUNDUS_IMAGES,
            resource_type="fundus_image",
            resource_id=str(image.id),
        )
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_IMAGE_VIEWED,
            resource_type="fundus_image",
            resource_id=str(image.id),
            metadata={"viewer_role": patient_user.role},
        )
        self.db.commit()
        return _to_fundus_response(image)

    def list_doctor_patient_fundus_images(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
        eye_side: Optional[AffectedEye] = None,
        include_archived: bool = False,
    ) -> FundusImageListData:
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=patient_user_id,
            required_scope=ConsentScope.FUNDUS_IMAGES,
            resource_type="fundus_image",
            resource_id=str(patient_user_id),
        )
        images = self.repo.list_fundus_images_for_patient(
            patient_user_id,
            eye_side=eye_side.value if eye_side else None,
            include_archived=include_archived,
        )
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.FUNDUS_IMAGE_VIEWED,
            resource_type="fundus_image",
            resource_id=str(patient_user_id),
            metadata={"viewer_role": "doctor", "count": len(images)},
        )
        self.db.commit()
        return FundusImageListData(
            images=[_to_fundus_response(img) for img in images],
            total=len(images),
        )

    def get_fundus_signed_url(
        self, *, current_user: User, image_id: UUID
    ) -> SignedClinicalFileUrlData:
        image = self.repo.get_fundus_image_by_id(image_id)
        if image is None:
            raise AppError(
                message="Fundus image not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="FUNDUS_IMAGE_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=current_user,
            patient_user_id=image.patient_user_id,
            required_scope=ConsentScope.FUNDUS_IMAGES,
            resource_type="fundus_image",
            resource_id=str(image.id),
        )
        assert_owned_clinical_key(
            image.storage_key,
            patient_user_id=image.patient_user_id,
            prefix_root="fundus",
        )
        signed_url, expires_in = self.fundus_storage.create_signed_url(
            image.storage_key
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_IMAGE_VIEWED,
            resource_type="fundus_image",
            resource_id=str(image.id),
            metadata={"viewer_role": current_user.role, "access": "signed_url"},
        )
        self.db.commit()
        return SignedClinicalFileUrlData(
            record_id=image.id,
            signed_url=signed_url,
            expires_in_seconds=expires_in,
            mime_type=image.mime_type,
            original_filename=image.original_filename,
        )

    def update_fundus_clinician_notes(
        self,
        *,
        doctor_user: User,
        image_id: UUID,
        clinician_notes: str,
    ) -> FundusImageResponse:
        image = self.repo.get_fundus_image_by_id(image_id)
        if image is None:
            raise AppError(
                message="Fundus image not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="FUNDUS_IMAGE_NOT_FOUND",
            )
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=image.patient_user_id,
            required_scope=ConsentScope.FUNDUS_IMAGES,
            resource_type="fundus_image",
            resource_id=str(image.id),
        )
        if image.record_status == ClinicalMediaStatus.ARCHIVED.value:
            raise AppError(
                message="Archived fundus images cannot be modified.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="ARCHIVED_RECORD_IMMUTABLE",
            )
        image.clinician_notes = clinician_notes
        image.clinician_notes_by_user_id = doctor_user.id
        image.clinician_notes_updated_at = datetime.now(timezone.utc)
        image.record_status = ClinicalMediaStatus.REVIEWED.value
        self.db.commit()
        refreshed = self.repo.get_fundus_image_by_id(image.id)
        return _to_fundus_response(refreshed or image)

    def archive_fundus_image(
        self, *, current_user: User, image_id: UUID
    ) -> FundusImageResponse:
        image = self.repo.get_fundus_image_by_id(image_id)
        if image is None:
            raise AppError(
                message="Fundus image not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="FUNDUS_IMAGE_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=current_user,
            patient_user_id=image.patient_user_id,
            required_scope=ConsentScope.FUNDUS_IMAGES,
            resource_type="fundus_image",
            resource_id=str(image.id),
        )
        image.record_status = ClinicalMediaStatus.ARCHIVED.value
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_IMAGE_ARCHIVED,
            resource_type="fundus_image",
            resource_id=str(image.id),
            metadata={"actor_role": current_user.role},
        )
        self.db.commit()
        refreshed = self.repo.get_fundus_image_by_id(image.id)
        return _to_fundus_response(refreshed or image)

    # ------------------------------------------------------------------
    # Module B – OCT Management
    # ------------------------------------------------------------------
    async def upload_oct_record(
        self,
        *,
        current_user: User,
        scan_file: UploadFile,
        eye_side: AffectedEye,
        scan_type: OctScanType,
        scan_date: date,
        patient_user_id: Optional[UUID] = None,
        encounter_id: Optional[UUID] = None,
        device_manufacturer: Optional[str] = None,
        device_model: Optional[str] = None,
        report_file: Optional[UploadFile] = None,
    ) -> OctRecordResponse:
        target_patient_id = self._resolve_upload_target_patient(
            current_user=current_user,
            requested_patient_user_id=patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
        )
        self._validate_encounter_link(
            current_user=current_user,
            patient_user_id=target_patient_id,
            encounter_id=encounter_id,
            resource_type="oct_record",
        )

        # Validate scan image first
        validate_filename_extension(
            scan_file.filename,
            allowed_extensions=ALLOWED_OCT_SCAN_EXTENSIONS,
            error_message="Only JPG, JPEG, PNG, and TIFF OCT scan images are supported.",
            error_code="INVALID_IMAGE_TYPE",
        )
        scan_content = await scan_file.read(MAX_OCT_FILE_BYTES + 1)
        scan_ext, scan_mime, _w, _h = validate_and_inspect_clinical_image(
            scan_content,
            max_bytes=MAX_OCT_FILE_BYTES,
            context_label="OCT scan image",
        )
        scan_filename = sanitize_original_filename(scan_file.filename, scan_ext)
        scan_key = build_oct_scan_key(patient_user_id=target_patient_id, ext=scan_ext)

        # Validate optional PDF report BEFORE performing any storage uploads
        report_content: Optional[bytes] = None
        report_key: Optional[str] = None
        report_filename: Optional[str] = None
        report_mime: Optional[str] = None
        if report_file is not None and report_file.filename:
            validate_filename_extension(
                report_file.filename,
                allowed_extensions=ALLOWED_OCT_REPORT_EXTENSIONS,
                error_message="Only PDF OCT reports are supported.",
                error_code="INVALID_REPORT_TYPE",
            )
            report_content = await report_file.read(MAX_OCT_FILE_BYTES + 1)
            report_ext, report_mime = detect_validated_oct_report_pdf(
                report_content, max_bytes=MAX_OCT_FILE_BYTES
            )
            report_filename = sanitize_original_filename(
                report_file.filename, report_ext
            )
            report_key = build_oct_report_key(
                patient_user_id=target_patient_id, ext=report_ext
            )

        self.oct_storage.upload_object(
            object_key=scan_key,
            content=scan_content,
            mime_type=scan_mime,
        )
        if report_content is not None and report_key is not None and report_mime is not None:
            try:
                self.oct_storage.upload_object(
                    object_key=report_key,
                    content=report_content,
                    mime_type=report_mime,
                )
            except Exception:
                self.oct_storage.delete_object(scan_key)
                raise

        record = OctRecord(
            patient_user_id=target_patient_id,
            uploaded_by_user_id=current_user.id,
            encounter_id=encounter_id,
            eye_side=eye_side.value,
            scan_type=scan_type.value,
            scan_date=scan_date,
            device_manufacturer=(
                device_manufacturer.strip()
                if device_manufacturer and device_manufacturer.strip()
                else None
            ),
            device_model=(
                device_model.strip() if device_model and device_model.strip() else None
            ),
            original_filename=scan_filename,
            storage_key=scan_key,
            mime_type=scan_mime,
            file_size=len(scan_content),
            report_storage_key=report_key,
            report_original_filename=report_filename,
            report_mime_type=report_mime,
            report_file_size=len(report_content) if report_content is not None else None,
            record_status=ClinicalMediaStatus.UPLOADED.value,
        )
        try:
            self.repo.create_oct_record(record)
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=target_patient_id,
                event_type=AuditEventType.OCT_RECORD_UPLOADED,
                resource_type="oct_record",
                resource_id=str(record.id),
                metadata={
                    "eye_side": record.eye_side,
                    "scan_type": record.scan_type,
                    "has_report": bool(report_key),
                },
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            self.oct_storage.delete_object(scan_key)
            if report_key:
                self.oct_storage.delete_object(report_key)
            raise

        created = self.repo.get_oct_record_by_id(record.id)
        return _to_oct_response(created or record)

    def list_patient_oct_records(
        self,
        *,
        patient_user: User,
        eye_side: Optional[AffectedEye] = None,
        include_archived: bool = False,
    ) -> OctRecordListData:
        records = self.repo.list_oct_records_for_patient(
            patient_user.id,
            eye_side=eye_side.value if eye_side else None,
            include_archived=include_archived,
        )
        return OctRecordListData(
            records=[_to_oct_response(r) for r in records],
            total=len(records),
        )

    def get_patient_oct_record_detail(
        self, *, patient_user: User, record_id: UUID
    ) -> OctRecordResponse:
        record = self.repo.get_oct_record_by_id(record_id)
        if record is None:
            raise AppError(
                message="OCT record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCT_RECORD_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=patient_user,
            patient_user_id=record.patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
            resource_id=str(record.id),
        )
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=record.patient_user_id,
            event_type=AuditEventType.OCT_RECORD_VIEWED,
            resource_type="oct_record",
            resource_id=str(record.id),
            metadata={"viewer_role": patient_user.role},
        )
        self.db.commit()
        return _to_oct_response(record)

    def list_doctor_patient_oct_records(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
        eye_side: Optional[AffectedEye] = None,
        include_archived: bool = False,
    ) -> OctRecordListData:
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
            resource_id=str(patient_user_id),
        )
        records = self.repo.list_oct_records_for_patient(
            patient_user_id,
            eye_side=eye_side.value if eye_side else None,
            include_archived=include_archived,
        )
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.OCT_RECORD_VIEWED,
            resource_type="oct_record",
            resource_id=str(patient_user_id),
            metadata={"viewer_role": "doctor", "count": len(records)},
        )
        self.db.commit()
        return OctRecordListData(
            records=[_to_oct_response(r) for r in records],
            total=len(records),
        )

    def get_oct_scan_signed_url(
        self, *, current_user: User, record_id: UUID
    ) -> SignedClinicalFileUrlData:
        record = self.repo.get_oct_record_by_id(record_id)
        if record is None:
            raise AppError(
                message="OCT record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCT_RECORD_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=current_user,
            patient_user_id=record.patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
            resource_id=str(record.id),
        )
        assert_owned_clinical_key(
            record.storage_key,
            patient_user_id=record.patient_user_id,
            prefix_root="oct-scans",
        )
        signed_url, expires_in = self.oct_storage.create_signed_url(record.storage_key)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=record.patient_user_id,
            event_type=AuditEventType.OCT_RECORD_VIEWED,
            resource_type="oct_record",
            resource_id=str(record.id),
            metadata={"viewer_role": current_user.role, "access": "scan_signed_url"},
        )
        self.db.commit()
        return SignedClinicalFileUrlData(
            record_id=record.id,
            signed_url=signed_url,
            expires_in_seconds=expires_in,
            mime_type=record.mime_type,
            original_filename=record.original_filename,
        )

    def get_oct_report_signed_url(
        self, *, current_user: User, record_id: UUID
    ) -> SignedClinicalFileUrlData:
        record = self.repo.get_oct_record_by_id(record_id)
        if record is None:
            raise AppError(
                message="OCT record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCT_RECORD_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=current_user,
            patient_user_id=record.patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
            resource_id=str(record.id),
        )
        if (
            not record.report_storage_key
            or not record.report_mime_type
            or not record.report_original_filename
        ):
            raise AppError(
                message="No PDF report is attached to this OCT record.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCT_REPORT_NOT_FOUND",
            )
        assert_owned_clinical_key(
            record.report_storage_key,
            patient_user_id=record.patient_user_id,
            prefix_root="oct-reports",
        )
        signed_url, expires_in = self.oct_storage.create_signed_url(
            record.report_storage_key
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=record.patient_user_id,
            event_type=AuditEventType.OCT_REPORT_VIEWED,
            resource_type="oct_record",
            resource_id=str(record.id),
            metadata={"viewer_role": current_user.role, "access": "report_signed_url"},
        )
        self.db.commit()
        return SignedClinicalFileUrlData(
            record_id=record.id,
            signed_url=signed_url,
            expires_in_seconds=expires_in,
            mime_type=record.report_mime_type,
            original_filename=record.report_original_filename,
        )

    def update_oct_observations(
        self,
        *,
        doctor_user: User,
        record_id: UUID,
        clinician_observations: str,
    ) -> OctRecordResponse:
        record = self.repo.get_oct_record_by_id(record_id)
        if record is None:
            raise AppError(
                message="OCT record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCT_RECORD_NOT_FOUND",
            )
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=record.patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
            resource_id=str(record.id),
        )
        if record.record_status == ClinicalMediaStatus.ARCHIVED.value:
            raise AppError(
                message="Archived OCT records cannot be modified.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="ARCHIVED_RECORD_IMMUTABLE",
            )
        record.clinician_observations = clinician_observations
        record.clinician_observations_by_user_id = doctor_user.id
        record.clinician_observations_updated_at = datetime.now(timezone.utc)
        record.record_status = ClinicalMediaStatus.REVIEWED.value
        self.db.commit()
        refreshed = self.repo.get_oct_record_by_id(record.id)
        return _to_oct_response(refreshed or record)

    def archive_oct_record(
        self, *, current_user: User, record_id: UUID
    ) -> OctRecordResponse:
        record = self.repo.get_oct_record_by_id(record_id)
        if record is None:
            raise AppError(
                message="OCT record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCT_RECORD_NOT_FOUND",
            )
        self._authorize_patient_or_consented_doctor(
            current_user=current_user,
            patient_user_id=record.patient_user_id,
            required_scope=ConsentScope.OCT_REPORTS,
            resource_type="oct_record",
            resource_id=str(record.id),
        )
        record.record_status = ClinicalMediaStatus.ARCHIVED.value
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=record.patient_user_id,
            event_type=AuditEventType.OCT_RECORD_ARCHIVED,
            resource_type="oct_record",
            resource_id=str(record.id),
            metadata={"actor_role": current_user.role},
        )
        self.db.commit()
        refreshed = self.repo.get_oct_record_by_id(record.id)
        return _to_oct_response(refreshed or record)

    # ------------------------------------------------------------------
    # Module C – Vision Test Management
    # ------------------------------------------------------------------
    def create_vision_test(
        self,
        *,
        doctor_user: User,
        payload: VisionTestCreateRequest,
    ) -> VisionTestResponse:
        consent_id = self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=payload.patient_user_id,
            required_scope=ConsentScope.VISION_TESTS,
            resource_type="vision_test",
        )
        self._validate_encounter_link(
            current_user=doctor_user,
            patient_user_id=payload.patient_user_id,
            encounter_id=payload.encounter_id,
            resource_type="vision_test",
        )

        vision_test = VisionTest(
            patient_user_id=payload.patient_user_id,
            recorded_by_user_id=doctor_user.id,
            encounter_id=payload.encounter_id,
            test_type=payload.test_type.value,
            test_date=payload.test_date,
            right_eye_result=payload.right_eye_result,
            left_eye_result=payload.left_eye_result,
            right_eye_corrected_result=payload.right_eye_corrected_result,
            left_eye_corrected_result=payload.left_eye_corrected_result,
            right_eye_method=payload.right_eye_method,
            left_eye_method=payload.left_eye_method,
            right_eye_notes=payload.right_eye_notes,
            left_eye_notes=payload.left_eye_notes,
            test_conditions=payload.test_conditions,
            clinician_notes=payload.clinician_notes,
            record_status=VisionTestStatus.DRAFT.value,
        )
        self.repo.create_vision_test(vision_test)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=payload.patient_user_id,
            event_type=AuditEventType.VISION_TEST_CREATED,
            resource_type="vision_test",
            resource_id=str(vision_test.id),
            metadata={
                "test_type": vision_test.test_type,
                "consent_id": str(consent_id),
            },
        )
        self.db.commit()
        created = self.repo.get_vision_test_by_id(vision_test.id)
        return _to_vision_test_response(created or vision_test)

    def list_patient_vision_tests(
        self,
        *,
        patient_user: User,
        chronological_asc: bool = False,
    ) -> VisionTestListData:
        tests = self.repo.list_vision_tests_for_patient(
            patient_user.id,
            chronological_asc=chronological_asc,
        )
        return VisionTestListData(
            tests=[_to_vision_test_response(t) for t in tests],
            total=len(tests),
        )

    def get_patient_vision_test_detail(
        self, *, patient_user: User, test_id: UUID
    ) -> VisionTestResponse:
        test = self.repo.get_vision_test_by_id(test_id)
        if test is None:
            raise AppError(
                message="Vision test record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="VISION_TEST_NOT_FOUND",
            )
        if test.patient_user_id != patient_user.id:
            self._record_denied(
                actor_user_id=patient_user.id,
                target_user_id=test.patient_user_id,
                resource_type="vision_test",
                resource_id=str(test.id),
                reason="Patient attempted to view another patient's vision test.",
            )
            raise AppError(
                message="You can only view your own vision test records.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="PATIENT_OWNERSHIP_REQUIRED",
            )
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=patient_user.id,
            event_type=AuditEventType.VISION_TEST_VIEWED,
            resource_type="vision_test",
            resource_id=str(test.id),
            metadata={"viewer_role": "patient"},
        )
        self.db.commit()
        return _to_vision_test_response(test)

    def list_doctor_patient_vision_tests(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
    ) -> VisionTestListData:
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=patient_user_id,
            required_scope=ConsentScope.VISION_TESTS,
            resource_type="vision_test",
            resource_id=str(patient_user_id),
        )
        tests = self.repo.list_vision_tests_for_patient(patient_user_id)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.VISION_TEST_VIEWED,
            resource_type="vision_test",
            resource_id=str(patient_user_id),
            metadata={"viewer_role": "doctor", "count": len(tests)},
        )
        self.db.commit()
        return VisionTestListData(
            tests=[_to_vision_test_response(t) for t in tests],
            total=len(tests),
        )

    def update_vision_test(
        self,
        *,
        doctor_user: User,
        test_id: UUID,
        payload: VisionTestUpdateRequest,
    ) -> VisionTestResponse:
        test = self.repo.get_vision_test_by_id(test_id)
        if test is None:
            raise AppError(
                message="Vision test record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="VISION_TEST_NOT_FOUND",
            )
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=test.patient_user_id,
            required_scope=ConsentScope.VISION_TESTS,
            resource_type="vision_test",
            resource_id=str(test.id),
        )
        if test.recorded_by_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=test.patient_user_id,
                resource_type="vision_test",
                resource_id=str(test.id),
                reason="Clinician attempted to update another clinician's vision test.",
            )
            raise AppError(
                message="Only the recording clinician can modify this draft vision test.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="AUTHORING_CLINICIAN_REQUIRED",
            )
        if test.record_status != VisionTestStatus.DRAFT.value:
            raise AppError(
                message="Finalized vision test records are preserved and cannot be modified.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="FINALIZED_RECORD_IMMUTABLE",
            )

        updates = payload.model_dump(exclude_unset=True)
        if "test_type" in updates and updates["test_type"] is not None:
            updates["test_type"] = updates["test_type"].value

        for field, value in updates.items():
            setattr(test, field, value)

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=test.patient_user_id,
            event_type=AuditEventType.VISION_TEST_UPDATED,
            resource_type="vision_test",
            resource_id=str(test.id),
            metadata={"updated_fields": sorted(updates.keys())},
        )
        self.db.commit()
        refreshed = self.repo.get_vision_test_by_id(test.id)
        return _to_vision_test_response(refreshed or test)

    def finalize_vision_test(
        self, *, doctor_user: User, test_id: UUID
    ) -> VisionTestResponse:
        test = self.repo.get_vision_test_by_id(test_id)
        if test is None:
            raise AppError(
                message="Vision test record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="VISION_TEST_NOT_FOUND",
            )
        self._require_doctor_scope(
            doctor_user=doctor_user,
            patient_user_id=test.patient_user_id,
            required_scope=ConsentScope.VISION_TESTS,
            resource_type="vision_test",
            resource_id=str(test.id),
        )
        if test.recorded_by_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=test.patient_user_id,
                resource_type="vision_test",
                resource_id=str(test.id),
                reason="Clinician attempted to finalize another clinician's vision test.",
            )
            raise AppError(
                message="Only the recording clinician can finalize this vision test.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="AUTHORING_CLINICIAN_REQUIRED",
            )
        if test.record_status != VisionTestStatus.DRAFT.value:
            raise AppError(
                message="Vision test is already finalized.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="VISION_TEST_ALREADY_FINALIZED",
            )

        test.record_status = VisionTestStatus.FINALIZED.value
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=test.patient_user_id,
            event_type=AuditEventType.VISION_TEST_FINALIZED,
            resource_type="vision_test",
            resource_id=str(test.id),
            metadata={"test_type": test.test_type},
        )
        self.db.commit()
        refreshed = self.repo.get_vision_test_by_id(test.id)
        return _to_vision_test_response(refreshed or test)
