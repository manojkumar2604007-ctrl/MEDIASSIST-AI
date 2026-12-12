from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import Depends, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.audit_log import AuditEventType
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.user import User, UserRole
from app.models.verification import (
    DoctorVerificationApplication,
    DoctorVerificationDocument,
    VerificationDocumentStatus,
    VerificationDocumentType,
)
from app.repositories.verification_repository import VerificationRepository
from app.schemas.verification import (
    AdminApproveRequest,
    AdminDecisionReasonRequest,
    AdminVerificationApplicationSummary,
    AdminVerificationDetailData,
    AdminVerificationDoctorProfileSummary,
    AdminVerificationListData,
    DoctorVerificationHistoryData,
    DoctorVerificationMeData,
    VerificationApplicationResponse,
    VerificationDocumentResponse,
    VerificationDocumentSignedUrlResponse,
    VerificationSubmitRequest,
)
from app.services.audit_service import AuditService
from app.services.storage_service import (
    ALLOWED_VERIFICATION_DOC_EXTENSIONS,
    MAX_VERIFICATION_DOC_BYTES,
    SupabaseStorageService,
    assert_owned_verification_key,
    build_verification_document_key,
    detect_validated_verification_document_format,
    sanitize_original_filename,
    validate_filename_extension,
)


def get_verification_storage_service(
    settings: Settings = Depends(get_settings),
) -> SupabaseStorageService:
    return SupabaseStorageService(
        settings,
        default_bucket=settings.SUPABASE_VERIFICATION_BUCKET,
    )


class VerificationService:
    """Doctor verification workflow, private document handling, and admin review service."""

    def __init__(
        self,
        db: Session,
        storage: Optional[SupabaseStorageService] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = VerificationRepository(db)
        self.audit = AuditService(db)
        self.storage = storage or get_verification_storage_service(self.settings)

    def _sign_document_safe(
        self,
        doc: DoctorVerificationDocument,
        *,
        include_signed_url: bool,
    ) -> tuple[Optional[str], Optional[int]]:
        if not include_signed_url or not self.storage.is_configured:
            return None, None
        try:
            assert_owned_verification_key(doc.storage_key, doctor_user_id=doc.doctor_user_id)
            return self.storage.create_signed_url(
                doc.storage_key,
                bucket=self.settings.SUPABASE_VERIFICATION_BUCKET,
            )
        except AppError:
            return None, None

    def _to_document_response(
        self,
        doc: DoctorVerificationDocument,
        *,
        include_signed_url: bool = True,
    ) -> VerificationDocumentResponse:
        signed_url, expires_in = self._sign_document_safe(
            doc,
            include_signed_url=include_signed_url,
        )
        return VerificationDocumentResponse(
            id=doc.id,
            application_id=doc.application_id,
            doctor_user_id=doc.doctor_user_id,
            document_type=doc.document_type,
            original_filename=doc.original_filename,
            mime_type=doc.mime_type,
            file_size=doc.file_size,
            uploaded_at=doc.uploaded_at,
            document_status=doc.document_status,
            signed_url=signed_url,
            signed_url_expires_in=expires_in,
        )

    def _to_application_response(
        self,
        app_obj: DoctorVerificationApplication,
        *,
        include_signed_urls: bool = True,
    ) -> VerificationApplicationResponse:
        docs = [
            self._to_document_response(doc, include_signed_url=include_signed_urls)
            for doc in (app_obj.documents or [])
        ]
        return VerificationApplicationResponse(
            id=app_obj.id,
            doctor_user_id=app_obj.doctor_user_id,
            application_status=app_obj.application_status,
            is_submitted=app_obj.is_submitted,
            submitted_at=app_obj.submitted_at,
            reviewed_at=app_obj.reviewed_at,
            reviewed_by=app_obj.reviewed_by,
            rejection_reason=app_obj.rejection_reason,
            admin_notes=app_obj.admin_notes,
            resubmission_requested_at=app_obj.resubmission_requested_at,
            created_at=app_obj.created_at,
            updated_at=app_obj.updated_at,
            documents=docs,
        )

    async def upload_document(
        self,
        *,
        doctor_user: User,
        document_type: VerificationDocumentType,
        upload: UploadFile,
    ) -> VerificationDocumentResponse:
        validate_filename_extension(
            upload.filename,
            allowed_extensions=ALLOWED_VERIFICATION_DOC_EXTENSIONS,
            error_message="Only PDF, JPG, JPEG, and PNG verification documents are allowed.",
            error_code="INVALID_DOCUMENT_TYPE",
        )
        content = await upload.read(MAX_VERIFICATION_DOC_BYTES + 1)
        ext, mime_type = detect_validated_verification_document_format(content)
        safe_filename = sanitize_original_filename(upload.filename, ext)

        latest = self.repo.get_latest_application_for_doctor(doctor_user.id)
        if latest is not None and latest.application_status in {
            DoctorVerificationStatus.UNDER_REVIEW.value,
            DoctorVerificationStatus.VERIFIED.value,
        }:
            raise AppError(
                message="Documents cannot be modified while an application is under review or verified.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="APPLICATION_LOCKED",
            )

        if latest is None or latest.application_status == DoctorVerificationStatus.REJECTED.value:
            latest = DoctorVerificationApplication(
                id=uuid4(),
                doctor_user_id=doctor_user.id,
                application_status=DoctorVerificationStatus.PENDING.value,
                is_submitted=False,
            )
            self.repo.create_application(latest)
            self.repo.sync_doctor_auth_status(
                doctor_user.id,
                DoctorVerificationStatus.PENDING,
            )

        object_key = build_verification_document_key(
            doctor_user_id=doctor_user.id,
            application_id=latest.id,
            ext=ext,
        )
        self.storage.upload_object(
            object_key=object_key,
            content=content,
            mime_type=mime_type,
            bucket=self.settings.SUPABASE_VERIFICATION_BUCKET,
        )

        # Mark earlier uploaded docs of the same type as replaced when resubmitting
        if latest.application_status == DoctorVerificationStatus.RESUBMISSION_REQUIRED.value:
            for existing_doc in latest.documents or []:
                if (
                    existing_doc.document_type == document_type.value
                    and existing_doc.document_status != VerificationDocumentStatus.REPLACED.value
                ):
                    existing_doc.document_status = VerificationDocumentStatus.REPLACED.value

        doc = DoctorVerificationDocument(
            id=uuid4(),
            application_id=latest.id,
            doctor_user_id=doctor_user.id,
            document_type=document_type.value,
            original_filename=safe_filename,
            storage_key=object_key,
            mime_type=mime_type,
            file_size=len(content),
            document_status=VerificationDocumentStatus.UPLOADED.value,
        )
        self.repo.create_document(doc)

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.VERIFICATION_DOCUMENT_UPLOADED,
            resource_type="doctor_verification_document",
            resource_id=str(doc.id),
            metadata={
                "application_id": str(latest.id),
                "document_type": document_type.value,
                "mime_type": mime_type,
                "file_size": len(content),
            },
        )
        self.db.commit()
        self.db.refresh(doc)
        return self._to_document_response(doc, include_signed_url=True)

    def submit_application(
        self,
        *,
        doctor_user: User,
        payload: Optional[VerificationSubmitRequest] = None,
    ) -> VerificationApplicationResponse:
        now = datetime.now(timezone.utc)
        latest = self.repo.get_latest_application_for_doctor(doctor_user.id)

        if latest is not None:
            if latest.application_status == DoctorVerificationStatus.VERIFIED.value:
                raise AppError(
                    message="Your doctor account is already verified.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="ALREADY_VERIFIED",
                )
            if latest.application_status == DoctorVerificationStatus.UNDER_REVIEW.value:
                raise AppError(
                    message="Your verification application is currently under administrator review.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="APPLICATION_UNDER_REVIEW",
                )
            if (
                latest.application_status == DoctorVerificationStatus.PENDING.value
                and latest.is_submitted
            ):
                raise AppError(
                    message="A verification application is already pending review.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="DUPLICATE_ACTIVE_APPLICATION",
                )

        if latest is not None and latest.application_status in {
            DoctorVerificationStatus.PENDING.value,
            DoctorVerificationStatus.RESUBMISSION_REQUIRED.value,
        }:
            if (
                latest.application_status == DoctorVerificationStatus.RESUBMISSION_REQUIRED.value
                and not latest.documents
            ):
                raise AppError(
                    message="Upload at least one verification document before resubmitting.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="DOCUMENTS_REQUIRED",
                )
            previous_status = latest.application_status
            latest.application_status = DoctorVerificationStatus.PENDING.value
            latest.is_submitted = True
            latest.submitted_at = now
            application = latest
            is_resubmission = previous_status == DoctorVerificationStatus.RESUBMISSION_REQUIRED.value
        else:
            application = DoctorVerificationApplication(
                id=uuid4(),
                doctor_user_id=doctor_user.id,
                application_status=DoctorVerificationStatus.PENDING.value,
                is_submitted=True,
                submitted_at=now,
            )
            self.repo.create_application(application)
            is_resubmission = False

        self.repo.sync_doctor_auth_status(
            doctor_user.id,
            DoctorVerificationStatus.PENDING,
        )
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.DOCTOR_APPLICATION_SUBMITTED,
            resource_type="doctor_verification_application",
            resource_id=str(application.id),
            metadata={
                "is_resubmission": is_resubmission,
                "document_count": len(application.documents or []),
                "has_notes": bool(payload and payload.notes),
            },
        )
        self.db.commit()
        refreshed = self.repo.get_application_by_id(application.id)
        assert refreshed is not None
        return self._to_application_response(refreshed)

    def get_doctor_current_status(self, doctor_user: User) -> DoctorVerificationMeData:
        latest = self.repo.get_latest_application_for_doctor(doctor_user.id)
        verification_status = (
            doctor_user.doctor_auth_profile.verification_status
            if doctor_user.doctor_auth_profile is not None
            else DoctorVerificationStatus.PENDING.value
        )
        return DoctorVerificationMeData(
            verification_status=verification_status,
            current_application=(
                self._to_application_response(latest) if latest is not None else None
            ),
            storage_configured=self.storage.is_configured,
        )

    def list_doctor_documents(
        self,
        doctor_user: User,
    ) -> list[VerificationDocumentResponse]:
        latest = self.repo.get_latest_application_for_doctor(doctor_user.id)
        if latest is None:
            return []
        return [
            self._to_document_response(doc, include_signed_url=True)
            for doc in (latest.documents or [])
        ]

    def get_doctor_history(self, doctor_user: User) -> DoctorVerificationHistoryData:
        apps = self.repo.list_applications_for_doctor(doctor_user.id)
        return DoctorVerificationHistoryData(
            applications=[
                self._to_application_response(app_obj, include_signed_urls=False)
                for app_obj in apps
            ]
        )

    def get_document_signed_url(
        self,
        *,
        requester: User,
        document_id: UUID,
        application_id: Optional[UUID] = None,
    ) -> VerificationDocumentSignedUrlResponse:
        doc = self.repo.get_document_by_id(document_id)
        if doc is None:
            raise AppError(
                message="Verification document not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="DOCUMENT_NOT_FOUND",
            )
        if application_id is not None and doc.application_id != application_id:
            raise AppError(
                message="Verification document does not belong to the specified application.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="DOCUMENT_NOT_FOUND",
            )

        if requester.role == UserRole.DOCTOR.value:
            if doc.doctor_user_id != requester.id:
                raise AppError(
                    message="You do not have permission to access another doctor's verification document.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="FORBIDDEN",
                )
        elif requester.role != UserRole.ADMIN.value:
            raise AppError(
                message="You do not have permission to access verification documents.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="FORBIDDEN",
            )

        assert_owned_verification_key(doc.storage_key, doctor_user_id=doc.doctor_user_id)
        signed_url, expires_in = self.storage.create_signed_url(
            doc.storage_key,
            bucket=self.settings.SUPABASE_VERIFICATION_BUCKET,
        )
        return VerificationDocumentSignedUrlResponse(
            document_id=doc.id,
            signed_url=signed_url,
            expires_in=expires_in,
        )

    # Admin Operations
    def list_applications_for_admin(
        self,
        *,
        status_filter: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AdminVerificationListData:
        apps, total = self.repo.list_applications_admin(
            status_filter=status_filter,
            search=search,
            limit=limit,
            offset=offset,
        )
        summaries: list[AdminVerificationApplicationSummary] = []
        for app_obj in apps:
            doc_user = app_obj.doctor
            prof = doc_user.doctor_profile if doc_user is not None else None
            summaries.append(
                AdminVerificationApplicationSummary(
                    application_id=app_obj.id,
                    doctor_user_id=app_obj.doctor_user_id,
                    doctor_name=doc_user.full_name if doc_user is not None else "Unknown",
                    doctor_email=doc_user.email if doc_user is not None else "",
                    specialization=prof.specialization if prof is not None else None,
                    qualification=prof.qualification if prof is not None else None,
                    medical_registration_number=(
                        prof.medical_registration_number if prof is not None else None
                    ),
                    experience_years=prof.experience_years if prof is not None else None,
                    application_status=app_obj.application_status,
                    submitted_at=app_obj.submitted_at,
                    reviewed_at=app_obj.reviewed_at,
                    document_count=len(app_obj.documents or []),
                )
            )
        return AdminVerificationListData(total=total, applications=summaries)

    def get_application_detail_for_admin(
        self,
        application_id: UUID,
    ) -> AdminVerificationDetailData:
        app_obj = self.repo.get_application_by_id(application_id)
        if app_obj is None:
            raise AppError(
                message="Verification application not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="APPLICATION_NOT_FOUND",
            )
        doc_user = app_obj.doctor
        prof = doc_user.doctor_profile if doc_user is not None else None
        auth_prof = doc_user.doctor_auth_profile if doc_user is not None else None
        history_apps = self.repo.list_applications_for_doctor(app_obj.doctor_user_id)

        profile_summary = (
            AdminVerificationDoctorProfileSummary(
                professional_title=prof.professional_title,
                specialization=prof.specialization,
                sub_specialization=prof.sub_specialization,
                qualification=prof.qualification,
                experience_years=prof.experience_years,
                medical_registration_number=prof.medical_registration_number,
                clinic_name=prof.clinic_name,
                clinic_address=prof.clinic_address,
                phone_number=prof.phone_number,
                consultation_mode=prof.consultation_mode,
                profile_completion_percentage=prof.profile_completion_percentage,
            )
            if prof is not None
            else None
        )

        return AdminVerificationDetailData(
            application=self._to_application_response(app_obj, include_signed_urls=True),
            doctor_user_id=app_obj.doctor_user_id,
            doctor_name=doc_user.full_name if doc_user is not None else "Unknown",
            doctor_email=doc_user.email if doc_user is not None else "",
            account_status=doc_user.account_status if doc_user is not None else "active",
            verification_status=(
                auth_prof.verification_status
                if auth_prof is not None
                else app_obj.application_status
            ),
            doctor_profile=profile_summary,
            history=[
                self._to_application_response(item, include_signed_urls=False)
                for item in history_apps
            ],
            storage_configured=self.storage.is_configured,
        )

    def _require_admin_target_application(
        self,
        *,
        application_id: UUID,
        admin_user: User,
    ) -> DoctorVerificationApplication:
        app_obj = self.repo.get_application_by_id(application_id)
        if app_obj is None:
            raise AppError(
                message="Verification application not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="APPLICATION_NOT_FOUND",
            )
        if app_obj.doctor_user_id == admin_user.id:
            raise AppError(
                message="Administrators cannot review their own verification application.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="SELF_REVIEW_FORBIDDEN",
            )
        return app_obj

    def start_review(
        self,
        *,
        application_id: UUID,
        admin_user: User,
    ) -> VerificationApplicationResponse:
        app_obj = self._require_admin_target_application(
            application_id=application_id,
            admin_user=admin_user,
        )
        if app_obj.application_status != DoctorVerificationStatus.PENDING.value:
            raise AppError(
                message="Only pending applications can enter review.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPLICATION_TRANSITION",
            )

        now = datetime.now(timezone.utc)
        app_obj.application_status = DoctorVerificationStatus.UNDER_REVIEW.value
        app_obj.reviewed_by = admin_user.id
        app_obj.reviewed_at = now
        for doc in app_obj.documents or []:
            if doc.document_status == VerificationDocumentStatus.UPLOADED.value:
                doc.document_status = VerificationDocumentStatus.UNDER_REVIEW.value

        self.repo.sync_doctor_auth_status(
            app_obj.doctor_user_id,
            DoctorVerificationStatus.UNDER_REVIEW,
        )
        self.audit.record(
            actor_user_id=admin_user.id,
            target_user_id=app_obj.doctor_user_id,
            event_type=AuditEventType.VERIFICATION_REVIEW_STARTED,
            resource_type="doctor_verification_application",
            resource_id=str(app_obj.id),
        )
        self.db.commit()
        refreshed = self.repo.get_application_by_id(app_obj.id)
        assert refreshed is not None
        return self._to_application_response(refreshed)

    def approve_application(
        self,
        *,
        application_id: UUID,
        admin_user: User,
        payload: Optional[AdminApproveRequest] = None,
    ) -> VerificationApplicationResponse:
        app_obj = self._require_admin_target_application(
            application_id=application_id,
            admin_user=admin_user,
        )
        if app_obj.application_status not in {
            DoctorVerificationStatus.PENDING.value,
            DoctorVerificationStatus.UNDER_REVIEW.value,
        }:
            raise AppError(
                message="Only pending or under-review applications can be approved.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPLICATION_TRANSITION",
            )

        now = datetime.now(timezone.utc)
        app_obj.application_status = DoctorVerificationStatus.VERIFIED.value
        app_obj.reviewed_by = admin_user.id
        app_obj.reviewed_at = now
        app_obj.rejection_reason = None
        if payload and payload.admin_notes is not None:
            app_obj.admin_notes = payload.admin_notes

        for doc in app_obj.documents or []:
            if doc.document_status != VerificationDocumentStatus.REPLACED.value:
                doc.document_status = VerificationDocumentStatus.ACCEPTED.value

        self.repo.sync_doctor_auth_status(
            app_obj.doctor_user_id,
            DoctorVerificationStatus.VERIFIED,
        )
        self.audit.record(
            actor_user_id=admin_user.id,
            target_user_id=app_obj.doctor_user_id,
            event_type=AuditEventType.VERIFICATION_APPROVED,
            resource_type="doctor_verification_application",
            resource_id=str(app_obj.id),
        )
        self.db.commit()
        refreshed = self.repo.get_application_by_id(app_obj.id)
        assert refreshed is not None
        return self._to_application_response(refreshed)

    def reject_application(
        self,
        *,
        application_id: UUID,
        admin_user: User,
        payload: AdminDecisionReasonRequest,
    ) -> VerificationApplicationResponse:
        app_obj = self._require_admin_target_application(
            application_id=application_id,
            admin_user=admin_user,
        )
        if app_obj.application_status not in {
            DoctorVerificationStatus.PENDING.value,
            DoctorVerificationStatus.UNDER_REVIEW.value,
        }:
            raise AppError(
                message="Only pending or under-review applications can be rejected.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPLICATION_TRANSITION",
            )

        now = datetime.now(timezone.utc)
        app_obj.application_status = DoctorVerificationStatus.REJECTED.value
        app_obj.reviewed_by = admin_user.id
        app_obj.reviewed_at = now
        app_obj.rejection_reason = payload.reason
        if payload.admin_notes is not None:
            app_obj.admin_notes = payload.admin_notes

        for doc in app_obj.documents or []:
            if doc.document_status != VerificationDocumentStatus.REPLACED.value:
                doc.document_status = VerificationDocumentStatus.REJECTED.value

        self.repo.sync_doctor_auth_status(
            app_obj.doctor_user_id,
            DoctorVerificationStatus.REJECTED,
        )
        self.audit.record(
            actor_user_id=admin_user.id,
            target_user_id=app_obj.doctor_user_id,
            event_type=AuditEventType.VERIFICATION_REJECTED,
            resource_type="doctor_verification_application",
            resource_id=str(app_obj.id),
            metadata={"reason": payload.reason},
        )
        self.db.commit()
        refreshed = self.repo.get_application_by_id(app_obj.id)
        assert refreshed is not None
        return self._to_application_response(refreshed)

    def request_resubmission(
        self,
        *,
        application_id: UUID,
        admin_user: User,
        payload: AdminDecisionReasonRequest,
    ) -> VerificationApplicationResponse:
        app_obj = self._require_admin_target_application(
            application_id=application_id,
            admin_user=admin_user,
        )
        if app_obj.application_status not in {
            DoctorVerificationStatus.PENDING.value,
            DoctorVerificationStatus.UNDER_REVIEW.value,
        }:
            raise AppError(
                message="Resubmission can only be requested for pending or under-review applications.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPLICATION_TRANSITION",
            )

        now = datetime.now(timezone.utc)
        app_obj.application_status = DoctorVerificationStatus.RESUBMISSION_REQUIRED.value
        app_obj.reviewed_by = admin_user.id
        app_obj.reviewed_at = now
        app_obj.resubmission_requested_at = now
        app_obj.rejection_reason = payload.reason
        if payload.admin_notes is not None:
            app_obj.admin_notes = payload.admin_notes

        self.repo.sync_doctor_auth_status(
            app_obj.doctor_user_id,
            DoctorVerificationStatus.RESUBMISSION_REQUIRED,
        )
        self.audit.record(
            actor_user_id=admin_user.id,
            target_user_id=app_obj.doctor_user_id,
            event_type=AuditEventType.VERIFICATION_RESUBMISSION_REQUESTED,
            resource_type="doctor_verification_application",
            resource_id=str(app_obj.id),
            metadata={"reason": payload.reason},
        )
        self.db.commit()
        refreshed = self.repo.get_application_by_id(app_obj.id)
        assert refreshed is not None
        return self._to_application_response(refreshed)
