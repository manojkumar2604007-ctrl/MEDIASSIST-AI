from datetime import datetime, timedelta, timezone
import logging
import time
from typing import Optional
from uuid import UUID

from fastapi import BackgroundTasks, Depends, UploadFile, status
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.audit_log import AuditEventType
from app.models.consent import ConsentScope
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.medical_document import (
    DocumentExtractedField,
    DocumentExtractedText,
    DocumentOcrJob,
    DocumentStatus,
    DocumentType,
    ExtractionMethod,
    FieldReviewStatus,
    MedicalDocument,
    OcrJobStatus,
)
from app.models.user import AccountStatus, User, UserRole
from app.repositories.medical_document_repository import MedicalDocumentRepository
from app.schemas.clinical_diagnostics import (
    ScopedConsentedPatientItem,
    ScopedConsentedPatientListData,
)
from app.schemas.medical_document import (
    DocumentDownloadUrlData,
    DocumentExtractedFieldListData,
    DocumentExtractedFieldResponse,
    DocumentExtractedPageResponse,
    DocumentExtractedTextListData,
    DocumentMetadataUpdateRequest,
    DocumentOcrCapabilityData,
    DocumentOcrJobResponse,
    MedicalDocumentDetailResponse,
    MedicalDocumentListData,
    MedicalDocumentResponse,
)
from app.services.audit_service import AuditService
from app.services.consent_service import check_patient_consent
from app.services.ocr_engine import (
    OcrEngineError,
    check_tesseract_status,
    extract_document_pages,
)
from app.services.storage_service import (
    ALLOWED_MEDICAL_DOCUMENT_EXTENSIONS,
    MAX_MEDICAL_DOCUMENT_BYTES,
    SupabaseStorageService,
    assert_owned_clinical_key,
    build_medical_document_key,
    sanitize_original_filename,
    validate_filename_extension,
    validate_medical_document_payload,
)
from app.services.structured_extractor import extract_structured_fields_from_text

logger = logging.getLogger(__name__)

DOCUMENT_TYPE_SCOPE_MAP: dict[DocumentType, ConsentScope] = {
    DocumentType.OCT_REPORT: ConsentScope.OCT_REPORTS,
    DocumentType.FUNDUS_REPORT: ConsentScope.FUNDUS_IMAGES,
    DocumentType.VISUAL_ACUITY_REPORT: ConsentScope.VISION_TESTS,
    DocumentType.EYE_EXAMINATION_REPORT: ConsentScope.EYE_MEDICAL_RECORDS,
    DocumentType.PRESCRIPTION_DOCUMENT: ConsentScope.EYE_MEDICAL_RECORDS,
    DocumentType.DISCHARGE_SUMMARY: ConsentScope.EYE_MEDICAL_RECORDS,
    DocumentType.MEDICAL_HISTORY_DOCUMENT: ConsentScope.EYE_MEDICAL_RECORDS,
    DocumentType.LAB_REPORT: ConsentScope.EYE_MEDICAL_RECORDS,
    DocumentType.OTHER: ConsentScope.EYE_MEDICAL_RECORDS,
}


def get_medical_document_storage_service(
    settings: Settings = Depends(get_settings),
) -> SupabaseStorageService:
    return SupabaseStorageService(
        settings,
        default_bucket=settings.SUPABASE_MEDICAL_DOCUMENTS_BUCKET,
    )


def resolve_required_scope_for_document_type(
    document_type: DocumentType | str,
) -> ConsentScope:
    parsed = (
        document_type
        if isinstance(document_type, DocumentType)
        else DocumentType(document_type)
    )
    return DOCUMENT_TYPE_SCOPE_MAP[parsed]


def _to_job_response(job: DocumentOcrJob) -> DocumentOcrJobResponse:
    return DocumentOcrJobResponse(
        id=job.id,
        document_id=job.document_id,
        processing_status=OcrJobStatus(job.processing_status),
        processing_engine=job.processing_engine,
        processing_started_at=job.processing_started_at,
        processing_completed_at=job.processing_completed_at,
        processing_duration_ms=job.processing_duration_ms,
        retry_count=job.retry_count,
        error_code=job.error_code,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


def _to_page_response(page: DocumentExtractedText) -> DocumentExtractedPageResponse:
    return DocumentExtractedPageResponse(
        id=page.id,
        document_id=page.document_id,
        ocr_job_id=page.ocr_job_id,
        page_number=page.page_number,
        extracted_text=page.extracted_text,
        extraction_method=ExtractionMethod(page.extraction_method),
        confidence_score=page.confidence_score,
        language=page.language,
        created_at=page.created_at,
    )


def _to_field_response(
    field: DocumentExtractedField,
) -> DocumentExtractedFieldResponse:
    return DocumentExtractedFieldResponse(
        id=field.id,
        document_id=field.document_id,
        field_name=field.field_name,
        extracted_value=field.extracted_value,
        source_page=field.source_page,
        extraction_method=ExtractionMethod(field.extraction_method),
        confidence_score=field.confidence_score,
        review_status=FieldReviewStatus(field.review_status),
        reviewed_by_user_id=field.reviewed_by_user_id,
        reviewed_by_name=(
            field.reviewed_by.full_name if field.reviewed_by else None
        ),
        reviewed_at=field.reviewed_at,
        corrected_value=field.corrected_value,
        created_at=field.created_at,
        updated_at=field.updated_at,
    )


def _to_document_response(doc: MedicalDocument) -> MedicalDocumentResponse:
    jobs = sorted(
        list(doc.ocr_jobs or []),
        key=lambda j: j.created_at,
        reverse=True,
    )
    fields = list(doc.extracted_fields or [])
    pending_count = sum(
        1 for f in fields if f.review_status == FieldReviewStatus.PENDING.value
    )
    return MedicalDocumentResponse(
        id=doc.id,
        patient_user_id=doc.patient_user_id,
        patient_name=doc.patient.full_name if doc.patient else "Patient",
        uploaded_by_user_id=doc.uploaded_by_user_id,
        uploaded_by_name=doc.uploaded_by.full_name if doc.uploaded_by else "User",
        uploaded_by_role=doc.uploaded_by.role if doc.uploaded_by else "unknown",
        encounter_id=doc.encounter_id,
        document_type=DocumentType(doc.document_type),
        document_title=doc.document_title,
        description=doc.description,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        file_size=doc.file_size,
        page_count=doc.page_count,
        document_status=DocumentStatus(doc.document_status),
        review_notes=doc.review_notes,
        reviewed_by_user_id=doc.reviewed_by_user_id,
        reviewed_by_name=doc.reviewed_by.full_name if doc.reviewed_by else None,
        reviewed_at=doc.reviewed_at,
        uploaded_at=doc.uploaded_at,
        updated_at=doc.updated_at,
        archived_at=doc.archived_at,
        latest_ocr_job=_to_job_response(jobs[0]) if jobs else None,
        extracted_fields_count=len(fields),
        pending_fields_count=pending_count,
    )


def run_ocr_job_background(
    *,
    job_id: UUID,
    session_factory: sessionmaker[Session],
    storage: SupabaseStorageService,
    settings: Settings,
    language: str,
) -> None:
    """Execute a queued database-backed OCR job in a dedicated session."""
    db = session_factory()
    try:
        MedicalDocumentService(
            db, storage=storage, settings=settings
        ).execute_ocr_job(job_id=job_id, language=language)
    except Exception:
        logger.exception("Unhandled error in background OCR job %s", job_id)
    finally:
        db.close()


class MedicalDocumentService:
    """Consent-enforced medical document upload, storage, OCR processing, and clinician review service."""

    def __init__(
        self,
        db: Session,
        *,
        storage: Optional[SupabaseStorageService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = MedicalDocumentRepository(db)
        self.audit = AuditService(db)
        self.storage = storage or SupabaseStorageService(
            self.settings,
            default_bucket=self.settings.SUPABASE_MEDICAL_DOCUMENTS_BUCKET,
        )

    # ------------------------------------------------------------------
    # Authorization Helpers
    # ------------------------------------------------------------------
    def _record_denied(
        self,
        *,
        actor_user_id: UUID,
        target_user_id: Optional[UUID],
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
            event_type=AuditEventType.MEDICAL_DOCUMENT_ACCESS_DENIED,
            resource_type="medical_document",
            resource_id=resource_id,
            metadata=meta,
        )
        self.db.commit()

    def _ensure_verified_active_doctor(self, doctor_user: User) -> None:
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
                resource_id=None,
                reason="Verified active doctor account is required.",
            )
            raise AppError(
                message="Verified active doctor status is required to access clinical documents.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="DOCTOR_VERIFICATION_REQUIRED",
            )

    def _require_doctor_consent(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
        required_scope: ConsentScope,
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

    def _get_document_or_404(self, document_id: UUID) -> MedicalDocument:
        doc = self.repo.get_document_by_id(document_id)
        if doc is None:
            raise AppError(
                message="Medical document not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="DOCUMENT_NOT_FOUND",
            )
        return doc

    def _authorize_document_access(
        self,
        *,
        current_user: User,
        doc: MedicalDocument,
        require_doctor_role: bool = False,
    ) -> None:
        if require_doctor_role and current_user.role != UserRole.DOCTOR.value:
            self._record_denied(
                actor_user_id=current_user.id,
                target_user_id=doc.patient_user_id,
                resource_id=str(doc.id),
                reason="Clinician authorization required for document review action.",
            )
            raise AppError(
                message="Only authorized verified clinicians can review extracted document fields.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CLINICIAN_REVIEW_REQUIRED",
            )

        if current_user.role == UserRole.PATIENT.value:
            if doc.patient_user_id != current_user.id:
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=doc.patient_user_id,
                    resource_id=str(doc.id),
                    reason="Patient attempted to access another patient's medical document.",
                )
                raise AppError(
                    message="You can only access your own medical documents.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="PATIENT_OWNERSHIP_REQUIRED",
                )
            return

        if current_user.role == UserRole.DOCTOR.value:
            required_scope = resolve_required_scope_for_document_type(doc.document_type)
            self._require_doctor_consent(
                doctor_user=current_user,
                patient_user_id=doc.patient_user_id,
                required_scope=required_scope,
                resource_id=str(doc.id),
            )
            return

        self._record_denied(
            actor_user_id=current_user.id,
            target_user_id=doc.patient_user_id,
            resource_id=str(doc.id),
            reason="Administrators do not receive automatic access to clinical documents.",
        )
        raise AppError(
            message="Administrators are not permitted to access patient clinical documents.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CLINICAL_ACCESS_DENIED",
        )

    def _resolve_upload_patient(
        self,
        *,
        current_user: User,
        requested_patient_user_id: Optional[UUID],
        required_scope: ConsentScope,
    ) -> UUID:
        if current_user.role == UserRole.PATIENT.value:
            if (
                requested_patient_user_id is not None
                and requested_patient_user_id != current_user.id
            ):
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=requested_patient_user_id,
                    resource_id=None,
                    reason="Patient attempted to upload document to another patient account.",
                )
                raise AppError(
                    message="Patients can only upload medical documents to their own account.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="PATIENT_OWNERSHIP_REQUIRED",
                )
            return current_user.id

        if current_user.role == UserRole.DOCTOR.value:
            if requested_patient_user_id is None:
                raise AppError(
                    message="patient_user_id is required when a clinician uploads a patient document.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="PATIENT_ID_REQUIRED",
                )
            self._require_doctor_consent(
                doctor_user=current_user,
                patient_user_id=requested_patient_user_id,
                required_scope=required_scope,
            )
            return requested_patient_user_id

        self._record_denied(
            actor_user_id=current_user.id,
            target_user_id=requested_patient_user_id,
            resource_id=None,
            reason="Administrators cannot upload clinical documents.",
        )
        raise AppError(
            message="Administrators cannot upload clinical documents.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CLINICAL_ACCESS_DENIED",
        )

    # ------------------------------------------------------------------
    # Capabilities
    # ------------------------------------------------------------------
    def get_ocr_capabilities(self) -> DocumentOcrCapabilityData:
        status_info = check_tesseract_status(self.settings)
        return DocumentOcrCapabilityData(
            tesseract_available=status_info.available,
            tesseract_version=status_info.version,
            installed_languages=status_info.languages,
            digital_pdf_extraction_available=True,
            message=(
                f"Tesseract OCR v{status_info.version} ready ({', '.join(status_info.languages) or 'default'})."
                if status_info.available
                else (
                    status_info.error_message
                    or "Tesseract OCR unavailable; digital PDF text extraction remains available."
                )
            ),
        )

    # ------------------------------------------------------------------
    # Upload, Metadata, Download, Archive
    # ------------------------------------------------------------------
    async def upload_document(
        self,
        *,
        current_user: User,
        file: UploadFile,
        document_type: DocumentType,
        document_title: Optional[str] = None,
        description: Optional[str] = None,
        patient_user_id: Optional[UUID] = None,
        encounter_id: Optional[UUID] = None,
    ) -> MedicalDocumentDetailResponse:
        required_scope = resolve_required_scope_for_document_type(document_type)
        target_patient_id = self._resolve_upload_patient(
            current_user=current_user,
            requested_patient_user_id=patient_user_id,
            required_scope=required_scope,
        )

        if encounter_id is not None:
            encounter = self.repo.get_encounter_by_id(encounter_id)
            if encounter is None or encounter.patient_user_id != target_patient_id:
                raise AppError(
                    message="Referenced medical encounter was not found for this patient.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    error_code="ENCOUNTER_NOT_FOUND",
                )
            if current_user.role == UserRole.DOCTOR.value:
                self._require_doctor_consent(
                    doctor_user=current_user,
                    patient_user_id=target_patient_id,
                    required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
                    resource_id=str(encounter_id),
                )

        validate_filename_extension(
            file.filename,
            allowed_extensions=ALLOWED_MEDICAL_DOCUMENT_EXTENSIONS,
            error_message="Only PDF, JPG, JPEG, PNG, and TIFF medical documents are supported.",
            error_code="INVALID_DOCUMENT_TYPE",
        )
        content = await file.read(MAX_MEDICAL_DOCUMENT_BYTES + 1)
        ext, mime_type, page_count = validate_medical_document_payload(content)
        safe_filename = sanitize_original_filename(file.filename, ext)
        title = (
            document_title.strip()
            if document_title and document_title.strip()
            else safe_filename
        )[:255]
        desc_clean = (
            description.strip() if description and description.strip() else None
        )
        storage_key = build_medical_document_key(
            patient_user_id=target_patient_id, ext=ext
        )

        self.storage.upload_object(
            object_key=storage_key,
            content=content,
            mime_type=mime_type,
        )

        doc = MedicalDocument(
            patient_user_id=target_patient_id,
            uploaded_by_user_id=current_user.id,
            encounter_id=encounter_id,
            document_type=document_type.value,
            document_title=title,
            description=desc_clean,
            original_filename=safe_filename,
            storage_key=storage_key,
            mime_type=mime_type,
            file_size=len(content),
            page_count=page_count,
            document_status=DocumentStatus.UPLOADED.value,
        )
        try:
            self.repo.create_document(doc)
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=target_patient_id,
                event_type=AuditEventType.MEDICAL_DOCUMENT_UPLOADED,
                resource_type="medical_document",
                resource_id=str(doc.id),
                metadata={
                    "document_type": doc.document_type,
                    "mime_type": doc.mime_type,
                    "page_count": doc.page_count,
                },
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            self.storage.delete_object(storage_key)
            raise

        return self._build_detail_response(self._get_document_or_404(doc.id))

    def _build_detail_response(
        self, doc: MedicalDocument
    ) -> MedicalDocumentDetailResponse:
        summary = _to_document_response(doc)
        jobs = sorted(
            list(doc.ocr_jobs or []),
            key=lambda j: j.created_at,
            reverse=True,
        )
        pages = self.repo.list_extracted_pages_for_document(doc.id)
        fields = self.repo.list_extracted_fields_for_document(doc.id)
        return MedicalDocumentDetailResponse(
            **summary.model_dump(),
            ocr_jobs=[_to_job_response(j) for j in jobs],
            extracted_pages=[_to_page_response(p) for p in pages],
            extracted_fields=[_to_field_response(f) for f in fields],
        )

    def list_patient_documents(
        self,
        *,
        patient_user: User,
        document_type: Optional[DocumentType] = None,
        document_status: Optional[DocumentStatus] = None,
        include_archived: bool = False,
    ) -> MedicalDocumentListData:
        docs = self.repo.list_documents_for_patient(
            patient_user.id,
            document_type=document_type.value if document_type else None,
            document_status=document_status.value if document_status else None,
            include_archived=include_archived,
        )
        return MedicalDocumentListData(
            documents=[_to_document_response(d) for d in docs],
            total=len(docs),
        )

    def get_patient_document_detail(
        self, *, patient_user: User, document_id: UUID
    ) -> MedicalDocumentDetailResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=patient_user, doc=doc)
        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.MEDICAL_DOCUMENT_VIEWED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"viewer_role": "patient", "document_type": doc.document_type},
        )
        self.db.commit()
        return self._build_detail_response(doc)

    def list_authorized_patients_for_doctor(
        self, *, doctor_user: User, search: Optional[str] = None
    ) -> ScopedConsentedPatientListData:
        self._ensure_verified_active_doctor(doctor_user)
        consents = self.repo.list_doctor_active_document_consents(doctor_user.id)
        query = search.strip().lower() if search else None
        seen: set[UUID] = set()
        items: list[ScopedConsentedPatientItem] = []

        for consent in consents:
            if consent.patient_user_id in seen:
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

            # Ensure at least one document scope passes full live check_patient_consent validation
            scopes = list(consent.access_scopes or [])
            valid_scopes: list[str] = []
            for scope_name in (
                ConsentScope.EYE_MEDICAL_RECORDS,
                ConsentScope.OCT_REPORTS,
                ConsentScope.FUNDUS_IMAGES,
                ConsentScope.VISION_TESTS,
            ):
                if scope_name.value in scopes:
                    chk = check_patient_consent(
                        self.db,
                        patient_user_id=consent.patient_user_id,
                        doctor_user_id=doctor_user.id,
                        required_scope=scope_name,
                        record_audit_on_denial=False,
                    )
                    if chk.authorized:
                        valid_scopes.append(scope_name.value)
            if not valid_scopes:
                continue

            seen.add(patient.id)
            items.append(
                ScopedConsentedPatientItem(
                    patient_user_id=patient.id,
                    patient_name=patient.full_name,
                    patient_email=patient.email,
                    consent_id=consent.id,
                    granted_scopes=valid_scopes,
                    granted_at=consent.granted_at,
                    expires_at=consent.expires_at,
                )
            )

        return ScopedConsentedPatientListData(patients=items, total=len(items))

    def list_doctor_patient_documents(
        self,
        *,
        doctor_user: User,
        patient_user_id: UUID,
        document_type: Optional[DocumentType] = None,
        document_status: Optional[DocumentStatus] = None,
        include_archived: bool = False,
    ) -> MedicalDocumentListData:
        self._ensure_verified_active_doctor(doctor_user)

        if document_type is not None:
            self._require_doctor_consent(
                doctor_user=doctor_user,
                patient_user_id=patient_user_id,
                required_scope=resolve_required_scope_for_document_type(
                    document_type
                ),
                resource_id=str(patient_user_id),
            )
            allowed_scopes = {
                resolve_required_scope_for_document_type(document_type)
            }
        else:
            allowed_scopes = set()
            for scope_candidate in (
                ConsentScope.EYE_MEDICAL_RECORDS,
                ConsentScope.OCT_REPORTS,
                ConsentScope.FUNDUS_IMAGES,
                ConsentScope.VISION_TESTS,
            ):
                chk = check_patient_consent(
                    self.db,
                    patient_user_id=patient_user_id,
                    doctor_user_id=doctor_user.id,
                    required_scope=scope_candidate,
                    record_audit_on_denial=False,
                )
                if chk.authorized:
                    allowed_scopes.add(scope_candidate)
            if not allowed_scopes:
                self._record_denied(
                    actor_user_id=doctor_user.id,
                    target_user_id=patient_user_id,
                    resource_id=str(patient_user_id),
                    reason="No active clinical document consent scope exists for this doctor.",
                )
                raise AppError(
                    message="Active patient consent is required to view patient documents.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="CONSENT_ACCESS_DENIED",
                )

        docs = self.repo.list_documents_for_patient(
            patient_user_id,
            document_type=document_type.value if document_type else None,
            document_status=document_status.value if document_status else None,
            include_archived=include_archived,
        )
        permitted_docs = [
            d
            for d in docs
            if resolve_required_scope_for_document_type(d.document_type)
            in allowed_scopes
        ]
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.MEDICAL_DOCUMENT_VIEWED,
            resource_type="medical_document",
            resource_id=str(patient_user_id),
            metadata={"viewer_role": "doctor", "count": len(permitted_docs)},
        )
        self.db.commit()
        return MedicalDocumentListData(
            documents=[_to_document_response(d) for d in permitted_docs],
            total=len(permitted_docs),
        )

    def get_doctor_document_detail(
        self, *, doctor_user: User, document_id: UUID
    ) -> MedicalDocumentDetailResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=doctor_user, doc=doc)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.MEDICAL_DOCUMENT_VIEWED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"viewer_role": "doctor", "document_type": doc.document_type},
        )
        self.db.commit()
        return self._build_detail_response(doc)

    def get_download_signed_url(
        self, *, current_user: User, document_id: UUID
    ) -> DocumentDownloadUrlData:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Archived documents cannot be downloaded from active views.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )
        assert_owned_clinical_key(
            doc.storage_key,
            patient_user_id=doc.patient_user_id,
            prefix_root="medical-documents",
        )
        signed_url, expires_in = self.storage.create_signed_url(doc.storage_key)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.MEDICAL_DOCUMENT_DOWNLOADED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"actor_role": current_user.role},
        )
        self.db.commit()
        return DocumentDownloadUrlData(
            document_id=doc.id,
            signed_url=signed_url,
            expires_in_seconds=expires_in,
            mime_type=doc.mime_type,
            original_filename=doc.original_filename,
        )

    def update_metadata(
        self,
        *,
        current_user: User,
        document_id: UUID,
        payload: DocumentMetadataUpdateRequest,
    ) -> MedicalDocumentResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Archived documents cannot be edited.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )
        updates = payload.model_dump(exclude_unset=True)
        for key, value in updates.items():
            if key == "document_title" and value is not None:
                doc.document_title = value
            elif key == "description":
                doc.description = value
        self.db.commit()
        return _to_document_response(self._get_document_or_404(doc.id))

    def archive_document(
        self, *, current_user: User, document_id: UUID
    ) -> MedicalDocumentResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        doc.document_status = DocumentStatus.ARCHIVED.value
        doc.archived_at = datetime.now(timezone.utc)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.MEDICAL_DOCUMENT_ARCHIVED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"actor_role": current_user.role},
        )
        self.db.commit()
        return _to_document_response(self._get_document_or_404(doc.id))

    # ------------------------------------------------------------------
    # OCR Job Creation, Stale Recovery, Retry & Background Processing
    # ------------------------------------------------------------------
    def _recover_stale_job_if_needed(self, job: Optional[DocumentOcrJob]) -> None:
        if (
            job is None
            or job.processing_status != OcrJobStatus.PROCESSING.value
            or job.processing_started_at is None
        ):
            return
        started = job.processing_started_at
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        cutoff = datetime.now(timezone.utc) - timedelta(
            minutes=self.settings.OCR_STALE_JOB_MINUTES
        )
        if started < cutoff:
            job.processing_status = OcrJobStatus.FAILED.value
            job.processing_completed_at = datetime.now(timezone.utc)
            job.error_code = "STALE_JOB_RECOVERED"
            job.error_message = (
                "Previous OCR job exceeded processing window and was safely recovered."
            )
            if job.document is not None:
                job.document.document_status = DocumentStatus.PROCESSING_FAILED.value
            self.db.commit()

    def trigger_ocr_processing(
        self,
        *,
        current_user: User,
        document_id: UUID,
        background_tasks: Optional[BackgroundTasks] = None,
        reprocess: bool = False,
        language: Optional[str] = None,
    ) -> DocumentOcrJobResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Archived documents cannot be processed.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )

        latest = self.repo.get_latest_job_for_document(doc.id)
        self._recover_stale_job_if_needed(latest)

        if latest is not None:
            if latest.processing_status in (
                OcrJobStatus.QUEUED.value,
                OcrJobStatus.PROCESSING.value,
            ):
                raise AppError(
                    message="An OCR processing job is already active for this document.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="OCR_JOB_ALREADY_ACTIVE",
                )
            if (
                latest.processing_status == OcrJobStatus.COMPLETED.value
                and not reprocess
            ):
                raise AppError(
                    message="Document processing has already completed. Pass reprocess=true to run again.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="OCR_ALREADY_COMPLETED",
                )

        if (
            self.repo.count_active_processing_jobs()
            >= self.settings.OCR_MAX_CONCURRENT_JOBS
        ):
            raise AppError(
                message="OCR worker capacity is temporarily busy. Please retry shortly.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                error_code="OCR_CAPACITY_BUSY",
            )

        target_lang = language or self.settings.OCR_DEFAULT_LANGUAGE
        job = DocumentOcrJob(
            document_id=doc.id,
            processing_status=OcrJobStatus.QUEUED.value,
            processing_engine=(
                "PyMuPDF / Tesseract OCR"
                if doc.mime_type == "application/pdf"
                else "Tesseract OCR"
            ),
            retry_count=latest.retry_count if latest else 0,
        )
        self.repo.create_ocr_job(job)
        doc.document_status = DocumentStatus.PROCESSING.value
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.OCR_PROCESSING_STARTED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"job_id": str(job.id), "reprocess": reprocess},
        )
        self.db.commit()

        if background_tasks is not None:
            bind = self.db.get_bind()
            session_factory = sessionmaker(autocommit=False, autoflush=False, bind=bind)
            background_tasks.add_task(
                run_ocr_job_background,
                job_id=job.id,
                session_factory=session_factory,
                storage=self.storage,
                settings=self.settings,
                language=target_lang,
            )
            return _to_job_response(job)

        return self.execute_ocr_job(job_id=job.id, language=target_lang)

    def retry_ocr_processing(
        self,
        *,
        current_user: User,
        document_id: UUID,
        background_tasks: Optional[BackgroundTasks] = None,
    ) -> DocumentOcrJobResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Archived documents cannot be retried.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )

        latest = self.repo.get_latest_job_for_document(doc.id)
        self._recover_stale_job_if_needed(latest)
        if latest is None or latest.processing_status != OcrJobStatus.FAILED.value:
            raise AppError(
                message="Only failed OCR jobs can be retried.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="OCR_RETRY_NOT_APPLICABLE",
            )

        if latest.retry_count >= self.settings.OCR_MAX_RETRIES:
            raise AppError(
                message=f"Maximum OCR retry limit ({self.settings.OCR_MAX_RETRIES}) reached for this document.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="OCR_RETRY_LIMIT_EXCEEDED",
            )

        next_retry = latest.retry_count + 1
        job = DocumentOcrJob(
            document_id=doc.id,
            processing_status=OcrJobStatus.QUEUED.value,
            processing_engine=latest.processing_engine,
            retry_count=next_retry,
        )
        self.repo.create_ocr_job(job)
        doc.document_status = DocumentStatus.PROCESSING.value
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.OCR_PROCESSING_RETRIED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"job_id": str(job.id), "retry_count": next_retry},
        )
        self.db.commit()

        if background_tasks is not None:
            bind = self.db.get_bind()
            session_factory = sessionmaker(autocommit=False, autoflush=False, bind=bind)
            background_tasks.add_task(
                run_ocr_job_background,
                job_id=job.id,
                session_factory=session_factory,
                storage=self.storage,
                settings=self.settings,
                language=self.settings.OCR_DEFAULT_LANGUAGE,
            )
            return _to_job_response(job)

        return self.execute_ocr_job(
            job_id=job.id, language=self.settings.OCR_DEFAULT_LANGUAGE
        )

    def execute_ocr_job(
        self,
        *,
        job_id: UUID,
        language: Optional[str] = None,
    ) -> DocumentOcrJobResponse:
        job = self.repo.get_ocr_job_by_id(job_id)
        if job is None or job.document is None:
            raise AppError(
                message="OCR processing job not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCR_JOB_NOT_FOUND",
            )

        doc = job.document
        started_monotonic = time.monotonic()
        job.processing_status = OcrJobStatus.PROCESSING.value
        job.processing_started_at = datetime.now(timezone.utc)
        doc.document_status = DocumentStatus.PROCESSING.value
        self.db.commit()

        target_lang = language or self.settings.OCR_DEFAULT_LANGUAGE
        try:
            assert_owned_clinical_key(
                doc.storage_key,
                patient_user_id=doc.patient_user_id,
                prefix_root="medical-documents",
            )
            content = self.storage.download_object(doc.storage_key)
            result = extract_document_pages(
                content,
                mime_type=doc.mime_type,
                settings=self.settings,
                language=target_lang,
            )

            self.repo.delete_pending_unreviewed_fields(doc.id)
            candidate_total = 0
            for page_item in result.pages:
                self.repo.add_extracted_page(
                    DocumentExtractedText(
                        document_id=doc.id,
                        ocr_job_id=job.id,
                        page_number=page_item.page_number,
                        extracted_text=page_item.extracted_text,
                        extraction_method=page_item.extraction_method.value,
                        confidence_score=page_item.confidence_score,
                        language=page_item.language,
                    )
                )
                candidates = extract_structured_fields_from_text(
                    page_item.extracted_text,
                    source_page=page_item.page_number,
                    extraction_method=page_item.extraction_method,
                    confidence_score=page_item.confidence_score,
                )
                for candidate in candidates:
                    candidate_total += 1
                    self.repo.add_extracted_field(
                        DocumentExtractedField(
                            document_id=doc.id,
                            field_name=candidate.field_name,
                            extracted_value=candidate.extracted_value,
                            source_page=candidate.source_page,
                            extraction_method=candidate.extraction_method.value,
                            confidence_score=candidate.confidence_score,
                            review_status=FieldReviewStatus.PENDING.value,
                        )
                    )

            duration_ms = int((time.monotonic() - started_monotonic) * 1000)
            job.processing_status = OcrJobStatus.COMPLETED.value
            job.processing_engine = result.processing_engine
            job.processing_completed_at = datetime.now(timezone.utc)
            job.processing_duration_ms = duration_ms
            job.error_code = None
            job.error_message = None

            doc.page_count = len(result.pages)
            doc.document_status = (
                DocumentStatus.REVIEW_REQUIRED.value
                if candidate_total > 0
                else DocumentStatus.PROCESSED.value
            )

            self.audit.record(
                actor_user_id=doc.uploaded_by_user_id,
                target_user_id=doc.patient_user_id,
                event_type=AuditEventType.OCR_PROCESSING_COMPLETED,
                resource_type="medical_document",
                resource_id=str(doc.id),
                metadata={
                    "job_id": str(job.id),
                    "pages_processed": len(result.pages),
                    "candidate_fields": candidate_total,
                    "method": result.overall_method.value,
                    "duration_ms": duration_ms,
                },
            )
            self.db.commit()
        except OcrEngineError as exc:
            self.db.rollback()
            self._mark_job_failed(
                job_id=job.id,
                error_code=exc.error_code,
                error_message=exc.message,
                duration_ms=int((time.monotonic() - started_monotonic) * 1000),
            )
        except AppError as exc:
            self.db.rollback()
            self._mark_job_failed(
                job_id=job.id,
                error_code=exc.error_code,
                error_message=exc.message,
                duration_ms=int((time.monotonic() - started_monotonic) * 1000),
            )
        except Exception as exc:
            self.db.rollback()
            self._mark_job_failed(
                job_id=job.id,
                error_code="OCR_PROCESSING_ERROR",
                error_message=f"Processing stopped safely ({type(exc).__name__}).",
                duration_ms=int((time.monotonic() - started_monotonic) * 1000),
            )

        refreshed = self.repo.get_ocr_job_by_id(job_id)
        assert refreshed is not None
        return _to_job_response(refreshed)

    def _mark_job_failed(
        self,
        *,
        job_id: UUID,
        error_code: str,
        error_message: str,
        duration_ms: int,
    ) -> None:
        job = self.repo.get_ocr_job_by_id(job_id)
        if job is None or job.document is None:
            return
        doc = job.document
        job.processing_status = OcrJobStatus.FAILED.value
        job.processing_completed_at = datetime.now(timezone.utc)
        job.processing_duration_ms = duration_ms
        job.error_code = error_code[:64]
        job.error_message = error_message[:1000]
        doc.document_status = DocumentStatus.PROCESSING_FAILED.value
        self.audit.record(
            actor_user_id=doc.uploaded_by_user_id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.OCR_PROCESSING_FAILED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"job_id": str(job.id), "error_code": job.error_code},
        )
        self.db.commit()

    def get_processing_status(
        self, *, current_user: User, document_id: UUID
    ) -> DocumentOcrJobResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        latest = self.repo.get_latest_job_for_document(doc.id)
        self._recover_stale_job_if_needed(latest)
        if latest is None:
            raise AppError(
                message="No OCR processing job has been started for this document yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="OCR_JOB_NOT_FOUND",
            )
        return _to_job_response(latest)

    def get_extracted_text(
        self, *, current_user: User, document_id: UUID
    ) -> DocumentExtractedTextListData:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        pages = self.repo.list_extracted_pages_for_document(doc.id)
        return DocumentExtractedTextListData(
            document_id=doc.id,
            pages=[_to_page_response(p) for p in pages],
            total=len(pages),
        )

    def get_extracted_fields(
        self, *, current_user: User, document_id: UUID
    ) -> DocumentExtractedFieldListData:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(current_user=current_user, doc=doc)
        fields = self.repo.list_extracted_fields_for_document(doc.id)
        return DocumentExtractedFieldListData(
            document_id=doc.id,
            fields=[_to_field_response(f) for f in fields],
            total=len(fields),
        )

    # ------------------------------------------------------------------
    # Clinician Review Workflow
    # ------------------------------------------------------------------
    def review_field(
        self,
        *,
        doctor_user: User,
        document_id: UUID,
        field_id: UUID,
        action: FieldReviewStatus,
        corrected_value: Optional[str] = None,
    ) -> DocumentExtractedFieldResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(
            current_user=doctor_user, doc=doc, require_doctor_role=True
        )
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Cannot review fields on an archived document.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )

        field = self.repo.get_extracted_field_by_id(doc.id, field_id)
        if field is None:
            raise AppError(
                message="Extracted document field not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="EXTRACTED_FIELD_NOT_FOUND",
            )

        # Preserve original extracted_value; store correction separately
        field.review_status = action.value
        field.reviewed_by_user_id = doctor_user.id
        field.reviewed_at = datetime.now(timezone.utc)
        if action == FieldReviewStatus.CORRECTED:
            field.corrected_value = corrected_value
            event_type = AuditEventType.OCR_FIELD_CORRECTED
        elif action == FieldReviewStatus.ACCEPTED:
            event_type = AuditEventType.OCR_FIELD_ACCEPTED
        else:
            event_type = AuditEventType.OCR_FIELD_REJECTED

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doc.patient_user_id,
            event_type=event_type,
            resource_type="document_extracted_field",
            resource_id=str(field.id),
            metadata={
                "document_id": str(doc.id),
                "field_name": field.field_name,
                "review_status": field.review_status,
            },
        )
        self.db.commit()
        refreshed = self.repo.get_extracted_field_by_id(doc.id, field.id)
        assert refreshed is not None
        return _to_field_response(refreshed)

    def complete_document_review(
        self,
        *,
        doctor_user: User,
        document_id: UUID,
        review_notes: Optional[str] = None,
    ) -> MedicalDocumentDetailResponse:
        doc = self._get_document_or_404(document_id)
        self._authorize_document_access(
            current_user=doctor_user, doc=doc, require_doctor_role=True
        )
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Archived documents cannot be marked reviewed.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )

        doc.document_status = DocumentStatus.REVIEWED.value
        doc.reviewed_by_user_id = doctor_user.id
        doc.reviewed_at = datetime.now(timezone.utc)
        if review_notes is not None:
            doc.review_notes = review_notes

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doc.patient_user_id,
            event_type=AuditEventType.DOCUMENT_REVIEW_COMPLETED,
            resource_type="medical_document",
            resource_id=str(doc.id),
            metadata={"document_type": doc.document_type},
        )
        self.db.commit()
        return self._build_detail_response(self._get_document_or_404(doc.id))
