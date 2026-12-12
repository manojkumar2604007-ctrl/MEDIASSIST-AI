from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import Depends, status
from sqlalchemy.orm import Session

from app.ai.fundus.inference import FundusAiInferenceRunner
from app.ai.fundus.model_adapter import FundusModelAdapter
from app.ai.fundus.model_loader import get_fundus_model_adapter
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.models.audit_log import AuditEventType
from app.models.clinical_diagnostics import ClinicalMediaStatus, FundusImage
from app.models.consent import ConsentScope
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.fundus_ai import (
    FUNDUS_AI_LABEL_NOTICE,
    FUNDUS_AI_MEDICAL_DISCLAIMER,
    FundusAiAnalysis,
    FundusAiPrediction,
    FundusAiProcessingStatus,
    FundusAiReview,
    FundusAiReviewStatus,
)
from app.models.user import AccountStatus, User, UserRole
from app.repositories.fundus_ai_repository import FundusAiRepository
from app.schemas.fundus_ai import (
    FundusAiAnalysisListData,
    FundusAiAnalysisResponse,
    FundusAiCapabilitiesResponse,
    FundusAiPredictionResponse,
    FundusAiReviewCreateRequest,
    FundusAiReviewResponse,
)
from app.services.audit_service import AuditService
from app.services.clinical_diagnostics_service import get_fundus_storage_service
from app.services.consent_service import check_patient_consent
from app.services.storage_service import MAX_FUNDUS_IMAGE_BYTES, SupabaseStorageService


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_analysis_response(analysis: FundusAiAnalysis) -> FundusAiAnalysisResponse:
    predictions_sorted = sorted(
        analysis.predictions,
        key=lambda p: (
            (p.prediction_metadata or {}).get("rank_order", 999),
            -(p.prediction_score if p.prediction_score is not None else -1.0),
        ),
    )
    reviews_sorted = sorted(
        analysis.reviews,
        key=lambda r: r.reviewed_at or r.created_at,
        reverse=True,
    )

    primary_pred = predictions_sorted[0] if predictions_sorted else None
    latest_review = reviews_sorted[0] if reviews_sorted else None
    image = analysis.fundus_image

    return FundusAiAnalysisResponse(
        id=analysis.id,
        fundus_image_id=analysis.fundus_image_id,
        patient_user_id=analysis.patient_user_id,
        patient_name=analysis.patient.full_name if analysis.patient else "Patient",
        requested_by_user_id=analysis.requested_by_user_id,
        requested_by_name=analysis.requested_by.full_name
        if analysis.requested_by
        else "User",
        requested_by_role=analysis.requested_by.role
        if analysis.requested_by
        else "unknown",
        eye_side=image.eye_side if image else "NOT_SPECIFIED",
        image_type=image.image_type if image else "OTHER",
        original_filename=image.original_filename if image else "fundus_image",
        image_width=image.image_width if image else 0,
        image_height=image.image_height if image else 0,
        image_uploaded_at=image.uploaded_at if image else analysis.created_at,
        model_name=analysis.model_name,
        model_version=analysis.model_version,
        model_task=analysis.model_task,
        processing_status=FundusAiProcessingStatus(analysis.processing_status),
        preprocessing_version=analysis.preprocessing_version,
        device_used=analysis.device_used,
        inference_duration_ms=analysis.inference_duration_ms,
        label_notice=FUNDUS_AI_LABEL_NOTICE,
        disclaimer_text=analysis.disclaimer_text,
        primary_prediction_label=primary_pred.prediction_label
        if primary_pred
        else None,
        primary_prediction_score=primary_pred.prediction_score
        if primary_pred
        else None,
        predictions=[
            FundusAiPredictionResponse(
                id=p.id,
                analysis_id=p.analysis_id,
                prediction_label=p.prediction_label,
                prediction_score=p.prediction_score,
                prediction_metadata=p.prediction_metadata,
                classification_notice=FUNDUS_AI_LABEL_NOTICE,
                created_at=p.created_at,
            )
            for p in predictions_sorted
        ],
        reviews=[
            FundusAiReviewResponse(
                id=r.id,
                analysis_id=r.analysis_id,
                reviewer_user_id=r.reviewer_user_id,
                reviewer_name=r.reviewer.full_name if r.reviewer else "Clinician",
                review_status=FundusAiReviewStatus(r.review_status),
                reviewer_notes=r.reviewer_notes,
                reviewed_at=r.reviewed_at,
                created_at=r.created_at,
            )
            for r in reviews_sorted
        ],
        current_review_status=(
            FundusAiReviewStatus(latest_review.review_status)
            if latest_review
            else FundusAiReviewStatus.PENDING
        ),
        latest_reviewer_notes=latest_review.reviewer_notes if latest_review else None,
        latest_reviewed_at=latest_review.reviewed_at if latest_review else None,
        started_at=analysis.started_at,
        completed_at=analysis.completed_at,
        error_code=analysis.error_code,
        error_message=analysis.error_message,
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
    )


def get_fundus_ai_adapter_dep(
    settings: Settings = Depends(get_settings),
) -> FundusModelAdapter:
    return get_fundus_model_adapter(settings)


class FundusAiService:
    """Consent-enforced local fundus AI analysis and clinician review service."""

    def __init__(
        self,
        db: Session,
        *,
        fundus_storage: Optional[SupabaseStorageService] = None,
        model_adapter: Optional[FundusModelAdapter] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = FundusAiRepository(db)
        self.audit = AuditService(db)
        self.fundus_storage = fundus_storage or SupabaseStorageService(
            self.settings,
            default_bucket=self.settings.SUPABASE_FUNDUS_BUCKET,
        )
        self.model_adapter = model_adapter or get_fundus_model_adapter(self.settings)

    # ------------------------------------------------------------------
    # Capabilities & Model Card Metadata
    # ------------------------------------------------------------------
    def get_capabilities(self) -> FundusAiCapabilitiesResponse:
        desc = self.model_adapter.descriptor
        status_info = self.model_adapter.check_status()
        return FundusAiCapabilitiesResponse(
            model_available=bool(status_info.get("model_available", False)),
            model_loaded=bool(status_info.get("model_loaded", False)),
            weights_cached=bool(status_info.get("weights_cached", False)),
            local_files_only=bool(status_info.get("local_files_only", False)),
            model_name=desc.model_name,
            model_version=desc.model_version,
            model_task=desc.model_task,
            architecture=desc.architecture,
            license_name=desc.license_name,
            dataset_source=desc.dataset_source,
            output_classes=list(desc.output_classes),
            preprocessing_version=desc.preprocessing_version,
            input_size=desc.input_size,
            weight_size_mb=desc.weight_size_mb,
            estimated_ram_mb=desc.estimated_ram_mb,
            cpu_supported=desc.cpu_supported,
            configured_device=str(status_info.get("configured_device", "auto")),
            resolved_device=str(status_info.get("resolved_device", "cpu")),
            cuda_available=bool(status_info.get("cuda_available", False)),
            execution_mode="LOCAL_BACKEND_INFERENCE",
            published_metrics_note=desc.published_metrics_note,
            limitations=list(desc.limitations),
            label_notice=FUNDUS_AI_LABEL_NOTICE,
            disclaimer=desc.disclaimer,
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
    ) -> None:
        self.audit.record(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            event_type=AuditEventType.CLINICAL_IMAGE_ACCESS_DENIED,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata={
                "reason": reason,
                "required_scope": ConsentScope.FUNDUS_IMAGES.value,
            },
        )
        self.db.commit()

    def _ensure_verified_active_doctor(
        self,
        doctor_user: User,
        *,
        resource_type: str,
        resource_id: Optional[str] = None,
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
                resource_id=resource_id,
                reason="Verified active doctor account is required.",
            )
            raise AppError(
                message="Verified active doctor status is required for fundus AI clinical workflows.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="DOCTOR_VERIFICATION_REQUIRED",
            )

    def _ensure_patient_active(
        self,
        *,
        actor_user: User,
        patient: Optional[User],
        resource_type: str,
        resource_id: Optional[str],
    ) -> None:
        if (
            patient is None
            or not patient.is_active
            or patient.account_status != AccountStatus.ACTIVE.value
        ):
            self._record_denied(
                actor_user_id=actor_user.id,
                target_user_id=patient.id if patient else None,
                resource_type=resource_type,
                resource_id=resource_id,
                reason="Target patient account is inactive or suspended.",
            )
            raise AppError(
                message="Target patient account is not active.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="ACCOUNT_INACTIVE",
            )

    def _authorize_patient_access(
        self,
        *,
        current_user: User,
        patient_user_id: UUID,
        resource_type: str,
        resource_id: Optional[str],
        require_doctor: bool = False,
    ) -> None:
        if current_user.role == UserRole.ADMIN.value:
            self._record_denied(
                actor_user_id=current_user.id,
                target_user_id=patient_user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                reason="Administrators do not receive clinical fundus image AI access.",
            )
            raise AppError(
                message="Administrators do not have access to clinical fundus images or AI predictions.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CLINICAL_ACCESS_DENIED",
            )

        if current_user.role == UserRole.PATIENT.value:
            if require_doctor:
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason="Clinician role is required to submit a prediction review.",
                )
                raise AppError(
                    message="Only verified clinicians may submit clinical AI reviews.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="CLINICIAN_ROLE_REQUIRED",
                )
            if current_user.id != patient_user_id:
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason="Patients cannot access another patient's fundus AI records.",
                )
                raise AppError(
                    message="You are not authorized to access another patient's fundus AI analysis.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="FUNDUS_AI_ACCESS_DENIED",
                )
            self._ensure_patient_active(
                actor_user=current_user,
                patient=current_user,
                resource_type=resource_type,
                resource_id=resource_id,
            )
            return

        if current_user.role == UserRole.DOCTOR.value:
            self._ensure_verified_active_doctor(
                current_user,
                resource_type=resource_type,
                resource_id=resource_id,
            )
            patient = self.db.get(User, patient_user_id)
            self._ensure_patient_active(
                actor_user=current_user,
                patient=patient,
                resource_type=resource_type,
                resource_id=resource_id,
            )
            consent_check = check_patient_consent(
                self.db,
                patient_user_id=patient_user_id,
                doctor_user_id=current_user.id,
                required_scope=ConsentScope.FUNDUS_IMAGES,
                record_audit_on_denial=True,
            )
            if not consent_check.authorized:
                self._record_denied(
                    actor_user_id=current_user.id,
                    target_user_id=patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason=consent_check.reason,
                )
                raise AppError(
                    message=consent_check.reason,
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="CONSENT_REQUIRED",
                )
            return

        raise AppError(
            message="Role is not authorized for fundus AI operations.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
        )

    def _get_image_or_404(self, image_id: UUID) -> FundusImage:
        image = self.repo.get_fundus_image_by_id(image_id)
        if image is None:
            raise AppError(
                message="Fundus image record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="FUNDUS_IMAGE_NOT_FOUND",
            )
        return image

    def _get_analysis_or_404(self, analysis_id: UUID) -> FundusAiAnalysis:
        analysis = self.repo.get_analysis_by_id(analysis_id)
        if analysis is None:
            raise AppError(
                message="Fundus AI analysis record not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="FUNDUS_AI_ANALYSIS_NOT_FOUND",
            )
        return analysis

    # ------------------------------------------------------------------
    # Analyze Fundus Image
    # ------------------------------------------------------------------
    def analyze_fundus_image(
        self,
        *,
        current_user: User,
        image_id: UUID,
    ) -> FundusAiAnalysisResponse:
        image = self._get_image_or_404(image_id)
        self._authorize_patient_access(
            current_user=current_user,
            patient_user_id=image.patient_user_id,
            resource_type="fundus_ai_analysis",
            resource_id=str(image.id),
        )

        if image.record_status == ClinicalMediaStatus.ARCHIVED.value:
            raise AppError(
                message="Archived fundus images cannot be analyzed.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="FUNDUS_IMAGE_ARCHIVED",
            )

        desc = self.model_adapter.descriptor
        now = _utc_now()
        analysis = FundusAiAnalysis(
            fundus_image_id=image.id,
            patient_user_id=image.patient_user_id,
            requested_by_user_id=current_user.id,
            model_name=desc.model_name,
            model_version=desc.model_version,
            model_task=desc.model_task,
            processing_status=FundusAiProcessingStatus.PROCESSING.value,
            preprocessing_version=self.settings.FUNDUS_AI_PREPROCESSING_VERSION,
            disclaimer_text=FUNDUS_AI_MEDICAL_DISCLAIMER,
            started_at=now,
        )
        self.repo.create_analysis(analysis)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_ANALYSIS_REQUESTED,
            resource_type="fundus_ai_analysis",
            resource_id=str(analysis.id),
            metadata={
                "fundus_image_id": str(image.id),
                "model_name": desc.model_name,
                "model_version": desc.model_version,
            },
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_ANALYSIS_STARTED,
            resource_type="fundus_ai_analysis",
            resource_id=str(analysis.id),
            metadata={
                "fundus_image_id": str(image.id),
                "preprocessing_version": self.settings.FUNDUS_AI_PREPROCESSING_VERSION,
            },
        )
        self.db.commit()

        try:
            image_bytes = self.fundus_storage.download_object(
                image.storage_key,
                bucket=self.settings.SUPABASE_FUNDUS_BUCKET,
            )
            runner = FundusAiInferenceRunner(
                self.model_adapter,
                input_size=self.settings.FUNDUS_AI_INPUT_SIZE,
                preprocessing_version=self.settings.FUNDUS_AI_PREPROCESSING_VERSION,
                max_bytes=MAX_FUNDUS_IMAGE_BYTES,
                max_pixels=self.settings.FUNDUS_AI_MAX_IMAGE_PIXELS,
            )
            output = runner.run_from_bytes(
                image_bytes,
                expected_mime_type=image.mime_type,
            )
        except AppError as exc:
            analysis.processing_status = FundusAiProcessingStatus.FAILED.value
            analysis.completed_at = _utc_now()
            analysis.error_code = exc.error_code
            analysis.error_message = exc.message
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=image.patient_user_id,
                event_type=AuditEventType.FUNDUS_AI_ANALYSIS_FAILED,
                resource_type="fundus_ai_analysis",
                resource_id=str(analysis.id),
                metadata={
                    "fundus_image_id": str(image.id),
                    "error_code": exc.error_code,
                },
            )
            self.db.commit()
            raise
        except Exception as exc:
            analysis.processing_status = FundusAiProcessingStatus.FAILED.value
            analysis.completed_at = _utc_now()
            analysis.error_code = "FUNDUS_AI_INFERENCE_FAILED"
            analysis.error_message = "Fundus AI analysis failed unexpectedly."
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=image.patient_user_id,
                event_type=AuditEventType.FUNDUS_AI_ANALYSIS_FAILED,
                resource_type="fundus_ai_analysis",
                resource_id=str(analysis.id),
                metadata={
                    "fundus_image_id": str(image.id),
                    "error_code": "FUNDUS_AI_INFERENCE_FAILED",
                },
            )
            self.db.commit()
            raise AppError(
                message="Fundus AI analysis failed during image processing.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="FUNDUS_AI_INFERENCE_FAILED",
            ) from exc

        for item in output.predictions:
            meta = dict(item.metadata)
            meta["is_mocked"] = output.is_mocked
            self.repo.add_prediction(
                FundusAiPrediction(
                    analysis_id=analysis.id,
                    prediction_label=item.label,
                    prediction_score=item.score,
                    prediction_metadata=meta,
                )
            )

        analysis.processing_status = FundusAiProcessingStatus.COMPLETED.value
        analysis.model_name = output.model_name
        analysis.model_version = output.model_version
        analysis.model_task = output.model_task
        analysis.preprocessing_version = output.preprocessing_version
        analysis.device_used = output.device_used
        analysis.inference_duration_ms = output.inference_duration_ms
        analysis.completed_at = _utc_now()
        analysis.error_code = None
        analysis.error_message = None

        primary_label = (
            output.predictions[0].label if output.predictions else None
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_ANALYSIS_COMPLETED,
            resource_type="fundus_ai_analysis",
            resource_id=str(analysis.id),
            metadata={
                "fundus_image_id": str(image.id),
                "model_name": output.model_name,
                "model_version": output.model_version,
                "primary_label": primary_label,
                "inference_duration_ms": output.inference_duration_ms,
                "is_mocked": output.is_mocked,
            },
        )
        self.db.commit()

        loaded = self._get_analysis_or_404(analysis.id)
        return _to_analysis_response(loaded)

    # ------------------------------------------------------------------
    # Read Analyses & History
    # ------------------------------------------------------------------
    def list_image_analyses(
        self,
        *,
        current_user: User,
        image_id: UUID,
    ) -> FundusAiAnalysisListData:
        image = self._get_image_or_404(image_id)
        self._authorize_patient_access(
            current_user=current_user,
            patient_user_id=image.patient_user_id,
            resource_type="fundus_ai_analysis",
            resource_id=str(image.id),
        )
        analyses = self.repo.list_analyses_for_image(image.id)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=image.patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_RESULT_VIEWED,
            resource_type="fundus_image",
            resource_id=str(image.id),
            metadata={"count": len(analyses)},
        )
        self.db.commit()
        return FundusAiAnalysisListData(
            analyses=[_to_analysis_response(a) for a in analyses],
            total=len(analyses),
        )

    def get_analysis_detail(
        self,
        *,
        current_user: User,
        analysis_id: UUID,
    ) -> FundusAiAnalysisResponse:
        analysis = self._get_analysis_or_404(analysis_id)
        self._authorize_patient_access(
            current_user=current_user,
            patient_user_id=analysis.patient_user_id,
            resource_type="fundus_ai_analysis",
            resource_id=str(analysis.id),
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=analysis.patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_RESULT_VIEWED,
            resource_type="fundus_ai_analysis",
            resource_id=str(analysis.id),
        )
        self.db.commit()
        return _to_analysis_response(analysis)

    def get_patient_history(
        self,
        *,
        current_user: User,
        patient_user_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> FundusAiAnalysisListData:
        self._authorize_patient_access(
            current_user=current_user,
            patient_user_id=patient_user_id,
            resource_type="fundus_ai_history",
            resource_id=str(patient_user_id),
        )
        analyses = self.repo.list_analyses_for_patient(
            patient_user_id, limit=limit, offset=offset
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_RESULT_VIEWED,
            resource_type="fundus_ai_history",
            resource_id=str(patient_user_id),
            metadata={"count": len(analyses)},
        )
        self.db.commit()
        return FundusAiAnalysisListData(
            analyses=[_to_analysis_response(a) for a in analyses],
            total=len(analyses),
        )

    # ------------------------------------------------------------------
    # Clinician Review
    # ------------------------------------------------------------------
    def submit_clinician_review(
        self,
        *,
        current_user: User,
        analysis_id: UUID,
        payload: FundusAiReviewCreateRequest,
    ) -> FundusAiAnalysisResponse:
        analysis = self._get_analysis_or_404(analysis_id)
        self._authorize_patient_access(
            current_user=current_user,
            patient_user_id=analysis.patient_user_id,
            resource_type="fundus_ai_review",
            resource_id=str(analysis.id),
            require_doctor=True,
        )

        if analysis.processing_status != FundusAiProcessingStatus.COMPLETED.value:
            raise AppError(
                message="Only completed fundus AI analyses can be clinically reviewed.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="FUNDUS_AI_ANALYSIS_NOT_COMPLETED",
            )

        review = FundusAiReview(
            analysis_id=analysis.id,
            reviewer_user_id=current_user.id,
            review_status=payload.review_status.value,
            reviewer_notes=payload.reviewer_notes,
            reviewed_at=_utc_now(),
        )
        self.repo.add_review(review)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=analysis.patient_user_id,
            event_type=AuditEventType.FUNDUS_AI_REVIEW_COMPLETED,
            resource_type="fundus_ai_review",
            resource_id=str(analysis.id),
            metadata={"review_status": payload.review_status.value},
        )
        self.db.commit()

        loaded = self._get_analysis_or_404(analysis.id)
        return _to_analysis_response(loaded)
