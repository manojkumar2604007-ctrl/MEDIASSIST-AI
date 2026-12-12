from datetime import datetime, timezone
import logging
from typing import Any, Optional
from uuid import UUID

from fastapi import Depends, status
from sqlalchemy.orm import Session

from app.ai.chunker import build_chunks_for_pages
from app.ai.embeddings import LocalEmbeddingService, embedding_service
from app.ai.gemini_client import GeminiClientService
from app.ai.prompts import (
    INSUFFICIENT_INFO_RESPONSE,
    RetrievedEvidenceChunk,
    build_rag_user_prompt,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.models.audit_log import AuditEventType
from app.models.clinical_diagnostics import ClinicalMediaStatus, VisionTestStatus
from app.models.consent import ConsentScope
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.medical_document import (
    DocumentStatus,
    DocumentType,
    FieldReviewStatus,
    OcrJobStatus,
)
from app.models.medical_record import EncounterStatus
from app.models.rag_ai import (
    AiConversation,
    AiMessage,
    AiMessageRole,
    AiMessageSource,
    AiResponseStatus,
    ConversationStatus,
    MedicalDocumentChunk,
    PatientAiConsent,
    RagIndexingJob,
    RagIndexingStatus,
    RagSourceType,
)
from app.models.user import AccountStatus, User, UserRole
from app.repositories.rag_ai_repository import RagAiRepository
from app.schemas.rag_ai import (
    AiCapabilitiesResponse,
    AiChatExchangeResponse,
    AiConsentResponse,
    AiConversationDetailResponse,
    AiConversationListData,
    AiConversationSummaryResponse,
    AiMessageListData,
    AiMessageResponse,
    AiMessageSourceResponse,
    RagIndexStatusResponse,
    RagIndexingJobResponse,
)
from app.services.audit_service import AuditService
from app.services.consent_service import check_patient_consent

logger = logging.getLogger(__name__)

ai_rate_limiter = SlidingWindowRateLimiter()

DOCUMENT_TYPE_TO_RAG_SOURCE: dict[str, RagSourceType] = {
    DocumentType.OCT_REPORT.value: RagSourceType.OCT_REPORT,
    DocumentType.FUNDUS_REPORT.value: RagSourceType.FUNDUS_REPORT,
    DocumentType.VISUAL_ACUITY_REPORT.value: RagSourceType.VISION_TEST,
}


def get_gemini_client_service(
    settings: Settings = Depends(get_settings),
) -> GeminiClientService:
    return GeminiClientService(settings=settings)


def get_local_embedding_service() -> LocalEmbeddingService:
    return embedding_service


def _to_consent_response(
    consent: Optional[PatientAiConsent], patient_user_id: UUID
) -> AiConsentResponse:
    if consent is None:
        return AiConsentResponse(
            patient_user_id=patient_user_id,
            is_enabled=False,
            policy_version="v1.0",
            enabled_at=None,
            revoked_at=None,
            revocation_reason=None,
            updated_at=None,
        )
    return AiConsentResponse(
        patient_user_id=consent.patient_user_id,
        is_enabled=consent.is_enabled,
        policy_version=consent.policy_version,
        enabled_at=consent.enabled_at,
        revoked_at=consent.revoked_at,
        revocation_reason=consent.revocation_reason,
        updated_at=consent.updated_at,
    )


def _to_indexing_job_response(job: RagIndexingJob) -> RagIndexingJobResponse:
    return RagIndexingJobResponse(
        id=job.id,
        patient_user_id=job.patient_user_id,
        triggered_by_user_id=job.triggered_by_user_id,
        target_scope=job.target_scope,
        target_record_id=job.target_record_id,
        job_status=RagIndexingStatus(job.job_status),
        documents_indexed=job.documents_indexed,
        chunks_created=job.chunks_created,
        error_code=job.error_code,
        error_message=job.error_message,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
    )


def _to_source_response(src: AiMessageSource) -> AiMessageSourceResponse:
    meta = src.chunk.source_metadata if src.chunk and src.chunk.source_metadata else {}
    return AiMessageSourceResponse(
        id=src.id,
        chunk_id=src.chunk_id,
        source_document_id=src.source_document_id,
        source_type=RagSourceType(src.source_type),
        source_title=src.source_title,
        page_number=src.page_number,
        relevance_score=src.relevance_score,
        source_date=str(meta.get("source_date")) if meta.get("source_date") else None,
        created_at=src.created_at,
    )


def _to_message_response(msg: AiMessage) -> AiMessageResponse:
    return AiMessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=AiMessageRole(msg.role),
        message_content=msg.message_content,
        response_status=AiResponseStatus(msg.response_status),
        sources=[_to_source_response(s) for s in (msg.sources or [])],
        created_at=msg.created_at,
    )


def _to_conversation_summary(conv: AiConversation) -> AiConversationSummaryResponse:
    return AiConversationSummaryResponse(
        id=conv.id,
        user_id=conv.user_id,
        patient_user_id=conv.patient_user_id,
        patient_name=conv.patient.full_name if conv.patient else None,
        conversation_title=conv.conversation_title,
        conversation_status=ConversationStatus(conv.conversation_status),
        message_count=len(conv.messages or []),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


class RagAiService:
    """Consent-enforced clinical RAG indexing, pgvector retrieval, and Gemini assistant service."""

    def __init__(
        self,
        db: Session,
        *,
        settings: Optional[Settings] = None,
        gemini_client: Optional[GeminiClientService] = None,
        embedder: Optional[LocalEmbeddingService] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = RagAiRepository(db)
        self.audit = AuditService(db)
        self.gemini = gemini_client or GeminiClientService(settings=self.settings)
        self.embedder = embedder or embedding_service

    # ------------------------------------------------------------------
    # Capabilities & Security Guards
    # ------------------------------------------------------------------
    def get_capabilities(self) -> AiCapabilitiesResponse:
        bind = self.db.get_bind()
        dialect = bind.dialect.name if bind is not None else "unknown"
        pgvector_supported = dialect == "postgresql"
        return AiCapabilitiesResponse(
            gemini_configured=self.settings.gemini_configured,
            gemini_model_configured=bool(self.settings.GEMINI_MODEL.strip()),
            embedding_model_name=self.settings.EMBEDDING_MODEL_NAME,
            embedding_dimension=self.settings.EMBEDDING_DIMENSION,
            database_dialect=dialect,
            pgvector_supported=pgvector_supported,
            message=(
                "Gemini API & local 384-d embeddings ready."
                if self.settings.gemini_configured
                and bool(self.settings.GEMINI_MODEL.strip())
                else "Gemini API credentials or model identifier not configured in backend/.env."
            ),
        )

    def _record_ai_denied(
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
            event_type=AuditEventType.AI_ACCESS_DENIED,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata={"reason": reason},
        )
        self.db.commit()

    def _resolve_authorized_patient_and_sources(
        self,
        *,
        current_user: User,
        requested_patient_user_id: Optional[UUID],
        resource_type: str,
        resource_id: Optional[str] = None,
    ) -> tuple[UUID, list[str]]:
        if current_user.role == UserRole.PATIENT.value:
            if (
                requested_patient_user_id is not None
                and requested_patient_user_id != current_user.id
            ):
                self._record_ai_denied(
                    actor_user_id=current_user.id,
                    target_user_id=requested_patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason="Patient attempted to access another patient's AI RAG data.",
                )
                raise AppError(
                    message="You can only query or index your own authorized eye-care records.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="PATIENT_OWNERSHIP_REQUIRED",
                )
            return current_user.id, [s.value for s in RagSourceType]

        if current_user.role == UserRole.DOCTOR.value:
            auth_profile = current_user.doctor_auth_profile
            if (
                not current_user.is_active
                or current_user.account_status != AccountStatus.ACTIVE.value
                or auth_profile is None
                or auth_profile.verification_status
                != DoctorVerificationStatus.VERIFIED.value
            ):
                self._record_ai_denied(
                    actor_user_id=current_user.id,
                    target_user_id=requested_patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason="Verified active doctor status required for clinical RAG access.",
                )
                raise AppError(
                    message="Verified active doctor account status is required for clinical AI access.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="DOCTOR_VERIFICATION_REQUIRED",
                )

            if requested_patient_user_id is None:
                raise AppError(
                    message="patient_user_id is required when a clinician queries or indexes patient AI records.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="PATIENT_ID_REQUIRED",
                )

            allowed_sources: list[str] = []
            if check_patient_consent(
                self.db,
                patient_user_id=requested_patient_user_id,
                doctor_user_id=current_user.id,
                required_scope=ConsentScope.EYE_MEDICAL_RECORDS,
                record_audit_on_denial=False,
            ).authorized:
                allowed_sources.extend(
                    [
                        RagSourceType.MEDICAL_DOCUMENT.value,
                        RagSourceType.CLINICAL_ENCOUNTER.value,
                        RagSourceType.EYE_EXAMINATION.value,
                        RagSourceType.DIAGNOSIS.value,
                    ]
                )
            if check_patient_consent(
                self.db,
                patient_user_id=requested_patient_user_id,
                doctor_user_id=current_user.id,
                required_scope=ConsentScope.OCT_REPORTS,
                record_audit_on_denial=False,
            ).authorized:
                allowed_sources.append(RagSourceType.OCT_REPORT.value)
            if check_patient_consent(
                self.db,
                patient_user_id=requested_patient_user_id,
                doctor_user_id=current_user.id,
                required_scope=ConsentScope.FUNDUS_IMAGES,
                record_audit_on_denial=False,
            ).authorized:
                allowed_sources.append(RagSourceType.FUNDUS_REPORT.value)
            if check_patient_consent(
                self.db,
                patient_user_id=requested_patient_user_id,
                doctor_user_id=current_user.id,
                required_scope=ConsentScope.VISION_TESTS,
                record_audit_on_denial=False,
            ).authorized:
                allowed_sources.append(RagSourceType.VISION_TEST.value)

            if not allowed_sources:
                self._record_ai_denied(
                    actor_user_id=current_user.id,
                    target_user_id=requested_patient_user_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    reason="No active clinical record consent scopes granted for this doctor.",
                )
                raise AppError(
                    message="Active patient record-sharing consent is required for clinician AI access.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    error_code="CONSENT_ACCESS_DENIED",
                )
            return requested_patient_user_id, allowed_sources

        self._record_ai_denied(
            actor_user_id=current_user.id,
            target_user_id=requested_patient_user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            reason="Administrators do not receive automatic access to clinical RAG data.",
        )
        raise AppError(
            message="Administrators cannot access patient clinical RAG data or conversations.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="CLINICAL_ACCESS_DENIED",
        )

    def _ensure_patient_ai_consent_enabled(
        self,
        *,
        actor_user: User,
        patient_user_id: UUID,
        resource_type: str,
        resource_id: Optional[str] = None,
    ) -> None:
        consent = self.repo.get_ai_consent(patient_user_id)
        if consent is None or not consent.is_enabled:
            self._record_ai_denied(
                actor_user_id=actor_user.id,
                target_user_id=patient_user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                reason="Patient AI processing consent is not enabled.",
            )
            raise AppError(
                message="AI processing permission is not enabled by the patient. Enable AI consent to use the AI Assistant.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="AI_CONSENT_REQUIRED",
            )

    # ------------------------------------------------------------------
    # Patient AI Consent Workflow
    # ------------------------------------------------------------------
    def get_my_ai_consent(self, *, patient_user: User) -> AiConsentResponse:
        consent = self.repo.get_ai_consent(patient_user.id)
        return _to_consent_response(consent, patient_user.id)

    def enable_my_ai_consent(
        self,
        *,
        patient_user: User,
        policy_version: str = "v1.0",
    ) -> AiConsentResponse:
        now = datetime.now(timezone.utc)
        consent = self.repo.get_ai_consent(patient_user.id)
        if consent is None:
            consent = PatientAiConsent(
                patient_user_id=patient_user.id,
                is_enabled=True,
                policy_version=policy_version,
                enabled_at=now,
                revoked_at=None,
                revocation_reason=None,
            )
            self.repo.save_ai_consent(consent)
        else:
            consent.is_enabled = True
            consent.policy_version = policy_version
            consent.enabled_at = now
            consent.revoked_at = None
            consent.revocation_reason = None

        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=patient_user.id,
            event_type=AuditEventType.AI_CONSENT_ENABLED,
            resource_type="patient_ai_consent",
            resource_id=str(patient_user.id),
            metadata={"policy_version": policy_version},
        )
        self.db.commit()
        return _to_consent_response(
            self.repo.get_ai_consent(patient_user.id), patient_user.id
        )

    def revoke_my_ai_consent(
        self,
        *,
        patient_user: User,
        revocation_reason: Optional[str] = None,
    ) -> AiConsentResponse:
        now = datetime.now(timezone.utc)
        consent = self.repo.get_ai_consent(patient_user.id)
        if consent is None:
            consent = PatientAiConsent(
                patient_user_id=patient_user.id,
                is_enabled=False,
                policy_version="v1.0",
                revoked_at=now,
                revocation_reason=revocation_reason,
            )
            self.repo.save_ai_consent(consent)
        else:
            consent.is_enabled = False
            consent.revoked_at = now
            consent.revocation_reason = revocation_reason

        self.audit.record(
            actor_user_id=patient_user.id,
            target_user_id=patient_user.id,
            event_type=AuditEventType.AI_CONSENT_REVOKED,
            resource_type="patient_ai_consent",
            resource_id=str(patient_user.id),
            metadata={"has_reason": bool(revocation_reason)},
        )
        self.db.commit()
        return _to_consent_response(
            self.repo.get_ai_consent(patient_user.id), patient_user.id
        )

    # ------------------------------------------------------------------
    # Document & Clinical Record Indexing
    # ------------------------------------------------------------------
    def _index_single_document_internal(self, doc) -> tuple[bool, int]:
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            rag_type = DOCUMENT_TYPE_TO_RAG_SOURCE.get(
                doc.document_type, RagSourceType.MEDICAL_DOCUMENT
            )
            self.repo.deactivate_chunks_for_source(
                patient_user_id=doc.patient_user_id,
                source_type=rag_type.value,
                source_record_id=str(doc.id),
            )
            return False, 0

        if doc.document_status not in (
            DocumentStatus.PROCESSED.value,
            DocumentStatus.REVIEWED.value,
        ):
            return False, 0

        completed_jobs = [
            j
            for j in (doc.ocr_jobs or [])
            if j.processing_status == OcrJobStatus.COMPLETED.value
        ]
        completed_jobs.sort(key=lambda j: j.created_at, reverse=True)
        latest_job_id = completed_jobs[0].id if completed_jobs else None

        pages_payload: list[tuple[Optional[int], str, dict[str, Any]]] = []
        source_date = doc.uploaded_at.date().isoformat()
        for page in sorted(
            list(doc.extracted_pages or []), key=lambda p: p.page_number
        ):
            if latest_job_id and page.ocr_job_id != latest_job_id:
                continue
            if not page.extracted_text or not page.extracted_text.strip():
                continue
            pages_payload.append(
                (
                    page.page_number,
                    page.extracted_text,
                    {
                        "extraction_method": page.extraction_method,
                        "source_date": source_date,
                        "document_type": doc.document_type,
                        "document_status": doc.document_status,
                        "verification_note": (
                            "Clinician-reviewed document"
                            if doc.document_status == DocumentStatus.REVIEWED.value
                            else "Processed digital document"
                        ),
                    },
                )
            )

        approved_fields = [
            f
            for f in (doc.extracted_fields or [])
            if f.review_status
            in (
                FieldReviewStatus.ACCEPTED.value,
                FieldReviewStatus.CORRECTED.value,
            )
        ]
        if approved_fields:
            lines = ["Clinician-reviewed structured fields:"]
            for f in approved_fields:
                if f.review_status == FieldReviewStatus.CORRECTED.value:
                    lines.append(
                        f"- {f.field_name} (Clinician-Corrected, page {f.source_page}): {f.corrected_value} [Original OCR: {f.extracted_value}]"
                    )
                else:
                    lines.append(
                        f"- {f.field_name} (Clinician-Accepted, page {f.source_page}): {f.extracted_value}"
                    )
            pages_payload.append(
                (
                    None,
                    "\n".join(lines),
                    {
                        "extraction_method": "CLINICIAN_REVIEWED_FIELDS",
                        "source_date": source_date,
                        "document_type": doc.document_type,
                        "verification_note": "Clinician-reviewed extracted fields",
                    },
                )
            )

        if not pages_payload:
            return False, 0

        rag_source_type = DOCUMENT_TYPE_TO_RAG_SOURCE.get(
            doc.document_type, RagSourceType.MEDICAL_DOCUMENT
        )
        source_version = f"doc-{doc.document_status.lower()}-{doc.updated_at.isoformat()}"
        candidates = build_chunks_for_pages(
            pages_payload,
            source_type=rag_source_type.value,
            source_record_id=str(doc.id),
            source_document_id=str(doc.id),
            source_version=source_version,
            source_title=doc.document_title,
            chunk_size=self.settings.RAG_CHUNK_SIZE,
            chunk_overlap=self.settings.RAG_CHUNK_OVERLAP,
        )
        if not candidates:
            return False, 0

        vectors = self.embedder.embed_texts(
            [c.chunk_text for c in candidates], settings=self.settings
        )
        self.repo.deactivate_chunks_for_source(
            patient_user_id=doc.patient_user_id,
            source_type=rag_source_type.value,
            source_record_id=str(doc.id),
        )
        chunk_rows = [
            MedicalDocumentChunk(
                patient_user_id=doc.patient_user_id,
                source_document_id=doc.id,
                source_record_id=str(doc.id),
                source_type=c.source_type,
                source_version=c.source_version,
                chunk_index=c.chunk_index,
                chunk_text=c.chunk_text,
                content_hash=c.content_hash,
                embedding=vec,
                page_number=c.page_number,
                source_title=c.source_title,
                source_metadata=c.source_metadata,
                is_active=True,
            )
            for c, vec in zip(candidates, vectors)
        ]
        self.repo.bulk_add_chunks(chunk_rows)
        return True, len(chunk_rows)

    def _index_chunk_candidates(
        self,
        *,
        patient_user_id: UUID,
        source_type: RagSourceType,
        source_record_id: str,
        source_version: str,
        source_title: str,
        text_sections: list[tuple[Optional[int], str, dict[str, Any]]],
    ) -> int:
        candidates = build_chunks_for_pages(
            text_sections,
            source_type=source_type.value,
            source_record_id=source_record_id,
            source_document_id=None,
            source_version=source_version,
            source_title=source_title,
            chunk_size=self.settings.RAG_CHUNK_SIZE,
            chunk_overlap=self.settings.RAG_CHUNK_OVERLAP,
        )
        if not candidates:
            return 0
        vectors = self.embedder.embed_texts(
            [c.chunk_text for c in candidates], settings=self.settings
        )
        self.repo.deactivate_chunks_for_source(
            patient_user_id=patient_user_id,
            source_type=source_type.value,
            source_record_id=source_record_id,
        )
        rows = [
            MedicalDocumentChunk(
                patient_user_id=patient_user_id,
                source_document_id=None,
                source_record_id=source_record_id,
                source_type=c.source_type,
                source_version=c.source_version,
                chunk_index=c.chunk_index,
                chunk_text=c.chunk_text,
                content_hash=c.content_hash,
                embedding=vec,
                page_number=c.page_number,
                source_title=c.source_title,
                source_metadata=c.source_metadata,
                is_active=True,
            )
            for c, vec in zip(candidates, vectors)
        ]
        self.repo.bulk_add_chunks(rows)
        return len(rows)

    def index_document(
        self, *, current_user: User, document_id: UUID
    ) -> RagIndexingJobResponse:
        doc = self.repo.get_document_for_indexing(document_id)
        if doc is None:
            raise AppError(
                message="Medical document not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="DOCUMENT_NOT_FOUND",
            )
        self._resolve_authorized_patient_and_sources(
            current_user=current_user,
            requested_patient_user_id=doc.patient_user_id,
            resource_type="rag_indexing",
            resource_id=str(doc.id),
        )
        if doc.document_status == DocumentStatus.ARCHIVED.value:
            raise AppError(
                message="Archived documents cannot be indexed.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_ARCHIVED",
            )
        if doc.document_status not in (
            DocumentStatus.PROCESSED.value,
            DocumentStatus.REVIEWED.value,
        ):
            raise AppError(
                message="Only processed or clinician-reviewed documents can be indexed. Unreviewed or failed documents are excluded.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="DOCUMENT_NOT_READY_FOR_INDEXING",
            )

        job = RagIndexingJob(
            patient_user_id=doc.patient_user_id,
            triggered_by_user_id=current_user.id,
            target_scope="SINGLE_DOCUMENT",
            target_record_id=str(doc.id),
            job_status=RagIndexingStatus.PROCESSING.value,
            started_at=datetime.now(timezone.utc),
        )
        self.repo.create_indexing_job(job)
        try:
            indexed, chunks_created = self._index_single_document_internal(doc)
            if not indexed:
                raise AppError(
                    message="Document contains no indexable extracted text.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="EMPTY_DOCUMENT_TEXT",
                )
            job.job_status = RagIndexingStatus.COMPLETED.value
            job.documents_indexed = 1
            job.chunks_created = chunks_created
            job.completed_at = datetime.now(timezone.utc)
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=doc.patient_user_id,
                event_type=AuditEventType.RAG_DOCUMENT_INDEXED,
                resource_type="medical_document_chunk",
                resource_id=str(doc.id),
                metadata={"chunks_created": chunks_created},
            )
            self.db.commit()
        except AppError as exc:
            self.db.rollback()
            self._record_indexing_failure(
                patient_user_id=doc.patient_user_id,
                actor_user_id=current_user.id,
                scope="SINGLE_DOCUMENT",
                target_record_id=str(doc.id),
                error_code=exc.error_code,
                error_message=exc.message,
            )
            raise
        except Exception as exc:
            self.db.rollback()
            self._record_indexing_failure(
                patient_user_id=doc.patient_user_id,
                actor_user_id=current_user.id,
                scope="SINGLE_DOCUMENT",
                target_record_id=str(doc.id),
                error_code="RAG_INDEXING_ERROR",
                error_message=f"Indexing failed ({type(exc).__name__}).",
            )
            raise
        return _to_indexing_job_response(job)

    def _record_indexing_failure(
        self,
        *,
        patient_user_id: UUID,
        actor_user_id: UUID,
        scope: str,
        target_record_id: Optional[str],
        error_code: str,
        error_message: str,
    ) -> None:
        failed_job = RagIndexingJob(
            patient_user_id=patient_user_id,
            triggered_by_user_id=actor_user_id,
            target_scope=scope,
            target_record_id=target_record_id,
            job_status=RagIndexingStatus.FAILED.value,
            error_code=error_code[:64],
            error_message=error_message[:1000],
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        self.repo.create_indexing_job(failed_job)
        self.audit.record(
            actor_user_id=actor_user_id,
            target_user_id=patient_user_id,
            event_type=AuditEventType.RAG_INDEXING_FAILED,
            resource_type="rag_indexing_job",
            resource_id=target_record_id,
            metadata={"error_code": error_code},
        )
        self.db.commit()

    def index_patient_records(
        self,
        *,
        current_user: User,
        patient_user_id: UUID,
        rebuild: bool = False,
    ) -> RagIndexingJobResponse:
        target_patient_id, allowed_sources = (
            self._resolve_authorized_patient_and_sources(
                current_user=current_user,
                requested_patient_user_id=patient_user_id,
                resource_type="rag_indexing",
                resource_id=str(patient_user_id),
            )
        )

        scope_name = "FULL_REBUILD" if rebuild else "PATIENT_RECORDS"
        job = RagIndexingJob(
            patient_user_id=target_patient_id,
            triggered_by_user_id=current_user.id,
            target_scope=scope_name,
            target_record_id=str(target_patient_id),
            job_status=RagIndexingStatus.PROCESSING.value,
            started_at=datetime.now(timezone.utc),
        )
        self.repo.create_indexing_job(job)

        try:
            if rebuild:
                self.repo.deactivate_all_patient_chunks(target_patient_id)

            sources_indexed = 0
            total_chunks = 0

            # 1. Approved/Reviewed Medical Documents
            for doc in self.repo.list_patient_documents_for_indexing(target_patient_id):
                rag_type = DOCUMENT_TYPE_TO_RAG_SOURCE.get(
                    doc.document_type, RagSourceType.MEDICAL_DOCUMENT
                )
                if rag_type.value not in allowed_sources:
                    continue
                ok, c_count = self._index_single_document_internal(doc)
                if ok:
                    sources_indexed += 1
                    total_chunks += c_count

            # 2. Finalized Clinical Encounters, Examinations & Diagnoses
            if RagSourceType.CLINICAL_ENCOUNTER.value in allowed_sources:
                for enc in self.repo.list_patient_encounters_for_indexing(
                    target_patient_id
                ):
                    if enc.encounter_status not in (
                        EncounterStatus.FINALIZED.value,
                        EncounterStatus.AMENDED.value,
                    ):
                        continue
                    version_num = max(1, len(enc.versions or []))
                    version_tag = f"enc-v{version_num}"
                    visit_iso = enc.visit_date.isoformat()
                    doctor_name = enc.doctor.full_name if enc.doctor else "Clinician"
                    enc_text = (
                        f"Clinical Encounter ({enc.encounter_type}, Status: {enc.encounter_status}, Visit Date: {visit_iso}, Clinician: {doctor_name}). "
                        f"Chief Complaint: {enc.chief_complaint}. "
                        f"Clinical Notes: {enc.clinical_notes or 'None'}. "
                        f"Assessment: {enc.assessment or 'None'}. "
                        f"Follow-up Recommendation: {enc.follow_up_recommendation or 'None'}."
                    )
                    total_chunks += self._index_chunk_candidates(
                        patient_user_id=target_patient_id,
                        source_type=RagSourceType.CLINICAL_ENCOUNTER,
                        source_record_id=str(enc.id),
                        source_version=version_tag,
                        source_title=f"{enc.encounter_type} ({visit_iso})",
                        text_sections=[
                            (
                                None,
                                enc_text,
                                {
                                    "source_date": visit_iso,
                                    "verification_note": f"Clinician {enc.encounter_status.lower()} encounter",
                                },
                            )
                        ],
                    )
                    sources_indexed += 1

                    for exam in enc.examinations or []:
                        parts = [
                            f"Eye Examination (Date: {exam.examination_date.isoformat()}, Encounter Visit: {visit_iso})."
                        ]
                        if exam.visual_acuity_right:
                            parts.append(f"Visual Acuity Right (OD): {exam.visual_acuity_right}.")
                        if exam.visual_acuity_left:
                            parts.append(f"Visual Acuity Left (OS): {exam.visual_acuity_left}.")
                        if exam.intraocular_pressure_right is not None:
                            parts.append(f"IOP Right (OD): {exam.intraocular_pressure_right} mmHg.")
                        if exam.intraocular_pressure_left is not None:
                            parts.append(f"IOP Left (OS): {exam.intraocular_pressure_left} mmHg.")
                        if exam.anterior_segment_findings:
                            parts.append(f"Anterior Segment: {exam.anterior_segment_findings}.")
                        if exam.posterior_segment_findings:
                            parts.append(f"Posterior Segment: {exam.posterior_segment_findings}.")
                        if exam.other_findings:
                            parts.append(f"Other Findings: {exam.other_findings}.")
                        total_chunks += self._index_chunk_candidates(
                            patient_user_id=target_patient_id,
                            source_type=RagSourceType.EYE_EXAMINATION,
                            source_record_id=str(exam.id),
                            source_version=version_tag,
                            source_title=f"Eye Examination ({exam.examination_date.isoformat()})",
                            text_sections=[
                                (
                                    None,
                                    " ".join(parts),
                                    {
                                        "source_date": exam.examination_date.isoformat(),
                                        "verification_note": "Finalized clinical eye examination",
                                    },
                                )
                            ],
                        )
                        sources_indexed += 1

                    for diag in enc.diagnoses or []:
                        dx_text = (
                            f"Clinician Diagnosis ({diag.diagnosis_type}, Status: {diag.clinical_status}, Eye: {diag.affected_eye}, Recorded: {diag.recorded_at.date().isoformat()}): "
                            f"{diag.condition_name}. {diag.clinical_description or ''}"
                        ).strip()
                        total_chunks += self._index_chunk_candidates(
                            patient_user_id=target_patient_id,
                            source_type=RagSourceType.DIAGNOSIS,
                            source_record_id=str(diag.id),
                            source_version=version_tag,
                            source_title=f"Diagnosis: {diag.condition_name}",
                            text_sections=[
                                (
                                    None,
                                    dx_text,
                                    {
                                        "source_date": diag.recorded_at.date().isoformat(),
                                        "verification_note": f"Clinician diagnosis ({diag.diagnosis_type})",
                                    },
                                )
                            ],
                        )
                        sources_indexed += 1

            # 3. Finalized Vision Tests
            if RagSourceType.VISION_TEST.value in allowed_sources:
                for vt in self.repo.list_patient_vision_tests_for_indexing(
                    target_patient_id
                ):
                    if vt.record_status not in (
                        VisionTestStatus.FINALIZED.value,
                        VisionTestStatus.AMENDED.value,
                    ):
                        continue
                    vt_parts = [
                        f"Vision Test ({vt.test_type}, Date: {vt.test_date.isoformat()}, Status: {vt.record_status})."
                    ]
                    if vt.right_eye_result:
                        vt_parts.append(f"Right Eye (OD): {vt.right_eye_result}.")
                    if vt.left_eye_result:
                        vt_parts.append(f"Left Eye (OS): {vt.left_eye_result}.")
                    if vt.right_eye_corrected_result:
                        vt_parts.append(f"Corrected OD: {vt.right_eye_corrected_result}.")
                    if vt.left_eye_corrected_result:
                        vt_parts.append(f"Corrected OS: {vt.left_eye_corrected_result}.")
                    if vt.clinician_notes:
                        vt_parts.append(f"Notes: {vt.clinician_notes}.")
                    total_chunks += self._index_chunk_candidates(
                        patient_user_id=target_patient_id,
                        source_type=RagSourceType.VISION_TEST,
                        source_record_id=str(vt.id),
                        source_version=f"vt-{vt.updated_at.isoformat()}",
                        source_title=f"{vt.test_type} ({vt.test_date.isoformat()})",
                        text_sections=[
                            (
                                None,
                                " ".join(vt_parts),
                                {
                                    "source_date": vt.test_date.isoformat(),
                                    "verification_note": "Finalized vision test record",
                                },
                            )
                        ],
                    )
                    sources_indexed += 1

            # 4. Reviewed OCT & Fundus Summaries
            if RagSourceType.OCT_REPORT.value in allowed_sources:
                for oct_rec in self.repo.list_patient_oct_records_for_indexing(
                    target_patient_id
                ):
                    if oct_rec.record_status != ClinicalMediaStatus.REVIEWED.value:
                        continue
                    oct_text = (
                        f"Reviewed OCT Record ({oct_rec.scan_type}, Eye: {oct_rec.eye_side}, Scan Date: {oct_rec.scan_date.isoformat()}). "
                        f"Clinician Observations: {oct_rec.clinician_observations or 'Reviewed without narrative notes'}."
                    )
                    total_chunks += self._index_chunk_candidates(
                        patient_user_id=target_patient_id,
                        source_type=RagSourceType.OCT_REPORT,
                        source_record_id=str(oct_rec.id),
                        source_version=f"oct-{oct_rec.updated_at.isoformat()}",
                        source_title=f"{oct_rec.scan_type} ({oct_rec.scan_date.isoformat()})",
                        text_sections=[
                            (
                                None,
                                oct_text,
                                {
                                    "source_date": oct_rec.scan_date.isoformat(),
                                    "verification_note": "Clinician-reviewed OCT observation",
                                },
                            )
                        ],
                    )
                    sources_indexed += 1

            if RagSourceType.FUNDUS_REPORT.value in allowed_sources:
                for img in self.repo.list_patient_fundus_images_for_indexing(
                    target_patient_id
                ):
                    if img.record_status != ClinicalMediaStatus.REVIEWED.value:
                        continue
                    cap_iso = (
                        img.captured_at.date().isoformat()
                        if img.captured_at
                        else img.uploaded_at.date().isoformat()
                    )
                    fundus_text = (
                        f"Reviewed Fundus Image ({img.image_type}, Eye: {img.eye_side}, Date: {cap_iso}). "
                        f"Clinician Notes: {img.clinician_notes or 'Reviewed without narrative notes'}."
                    )
                    total_chunks += self._index_chunk_candidates(
                        patient_user_id=target_patient_id,
                        source_type=RagSourceType.FUNDUS_REPORT,
                        source_record_id=str(img.id),
                        source_version=f"fundus-{img.updated_at.isoformat()}",
                        source_title=f"{img.image_type} ({cap_iso})",
                        text_sections=[
                            (
                                None,
                                fundus_text,
                                {
                                    "source_date": cap_iso,
                                    "verification_note": "Clinician-reviewed fundus image note",
                                },
                            )
                        ],
                    )
                    sources_indexed += 1

            job.job_status = RagIndexingStatus.COMPLETED.value
            job.documents_indexed = sources_indexed
            job.chunks_created = total_chunks
            job.completed_at = datetime.now(timezone.utc)

            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=target_patient_id,
                event_type=(
                    AuditEventType.RAG_INDEX_REBUILT
                    if rebuild
                    else AuditEventType.RAG_DOCUMENT_INDEXED
                ),
                resource_type="rag_indexing_job",
                resource_id=str(job.id),
                metadata={
                    "sources_indexed": sources_indexed,
                    "chunks_created": total_chunks,
                    "rebuild": rebuild,
                },
            )
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self._record_indexing_failure(
                patient_user_id=target_patient_id,
                actor_user_id=current_user.id,
                scope=scope_name,
                target_record_id=str(target_patient_id),
                error_code="RAG_INDEXING_ERROR",
                error_message=f"Patient record indexing failed ({type(exc).__name__}).",
            )
            raise

        return _to_indexing_job_response(job)

    def get_index_status(
        self, *, current_user: User, patient_user_id: UUID
    ) -> RagIndexStatusResponse:
        target_patient_id, _ = self._resolve_authorized_patient_and_sources(
            current_user=current_user,
            requested_patient_user_id=patient_user_id,
            resource_type="rag_index_status",
            resource_id=str(patient_user_id),
        )
        ai_consent = self.repo.get_ai_consent(target_patient_id)
        sources_count, chunks_count, type_counts = (
            self.repo.get_index_stats_for_patient(target_patient_id)
        )
        recent_jobs = self.repo.list_indexing_jobs_for_patient(target_patient_id)
        return RagIndexStatusResponse(
            patient_user_id=target_patient_id,
            ai_consent_enabled=bool(ai_consent and ai_consent.is_enabled),
            indexed_sources_count=sources_count,
            active_chunks_count=chunks_count,
            source_type_counts=type_counts,
            recent_jobs=[_to_indexing_job_response(j) for j in recent_jobs],
        )

    # ------------------------------------------------------------------
    # Conversations & RAG Chat Pipeline
    # ------------------------------------------------------------------
    def _authorize_conversation_owner_and_context(
        self, *, current_user: User, conversation: AiConversation
    ) -> tuple[UUID, list[str]]:
        if conversation.user_id != current_user.id:
            self._record_ai_denied(
                actor_user_id=current_user.id,
                target_user_id=conversation.patient_user_id,
                resource_type="ai_conversation",
                resource_id=str(conversation.id),
                reason="User attempted to access another user's AI conversation.",
            )
            raise AppError(
                message="You can only access your own AI conversations.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CONVERSATION_OWNERSHIP_REQUIRED",
            )
        return self._resolve_authorized_patient_and_sources(
            current_user=current_user,
            requested_patient_user_id=conversation.patient_user_id,
            resource_type="ai_conversation",
            resource_id=str(conversation.id),
        )

    def create_conversation(
        self,
        *,
        current_user: User,
        patient_user_id: Optional[UUID] = None,
        conversation_title: Optional[str] = None,
    ) -> AiConversationSummaryResponse:
        target_patient_id, _ = self._resolve_authorized_patient_and_sources(
            current_user=current_user,
            requested_patient_user_id=patient_user_id,
            resource_type="ai_conversation",
        )
        title = conversation_title or "Ophthalmology AI Assistant Session"
        conv = AiConversation(
            user_id=current_user.id,
            patient_user_id=target_patient_id,
            conversation_title=title[:255],
            conversation_status=ConversationStatus.ACTIVE.value,
        )
        self.repo.create_conversation(conv)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=target_patient_id,
            event_type=AuditEventType.AI_CONVERSATION_CREATED,
            resource_type="ai_conversation",
            resource_id=str(conv.id),
            metadata={"actor_role": current_user.role},
        )
        self.db.commit()
        created = self.repo.get_conversation_by_id(conv.id)
        return _to_conversation_summary(created or conv)

    def list_conversations(
        self, *, current_user: User, include_archived: bool = False
    ) -> AiConversationListData:
        if current_user.role == UserRole.ADMIN.value:
            raise AppError(
                message="Administrators do not access clinical AI conversations.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CLINICAL_ACCESS_DENIED",
            )
        convs = self.repo.list_conversations_for_user(
            current_user.id, include_archived=include_archived
        )
        return AiConversationListData(
            conversations=[_to_conversation_summary(c) for c in convs],
            total=len(convs),
        )

    def _get_conversation_or_404(self, conversation_id: UUID) -> AiConversation:
        conv = self.repo.get_conversation_by_id(conversation_id)
        if conv is None:
            raise AppError(
                message="AI conversation not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="CONVERSATION_NOT_FOUND",
            )
        return conv

    def get_conversation_detail(
        self, *, current_user: User, conversation_id: UUID
    ) -> AiConversationDetailResponse:
        conv = self._get_conversation_or_404(conversation_id)
        self._authorize_conversation_owner_and_context(
            current_user=current_user, conversation=conv
        )
        summary = _to_conversation_summary(conv)
        return AiConversationDetailResponse(
            **summary.model_dump(),
            messages=[_to_message_response(m) for m in (conv.messages or [])],
        )

    def rename_conversation(
        self, *, current_user: User, conversation_id: UUID, new_title: str
    ) -> AiConversationSummaryResponse:
        conv = self._get_conversation_or_404(conversation_id)
        self._authorize_conversation_owner_and_context(
            current_user=current_user, conversation=conv
        )
        conv.conversation_title = new_title[:255]
        self.db.commit()
        refreshed = self._get_conversation_or_404(conv.id)
        return _to_conversation_summary(refreshed)

    def archive_conversation(
        self, *, current_user: User, conversation_id: UUID
    ) -> AiConversationSummaryResponse:
        conv = self._get_conversation_or_404(conversation_id)
        self._authorize_conversation_owner_and_context(
            current_user=current_user, conversation=conv
        )
        conv.conversation_status = ConversationStatus.ARCHIVED.value
        self.db.commit()
        refreshed = self._get_conversation_or_404(conv.id)
        return _to_conversation_summary(refreshed)

    def list_messages(
        self, *, current_user: User, conversation_id: UUID
    ) -> AiMessageListData:
        conv = self._get_conversation_or_404(conversation_id)
        self._authorize_conversation_owner_and_context(
            current_user=current_user, conversation=conv
        )
        return AiMessageListData(
            conversation_id=conv.id,
            messages=[_to_message_response(m) for m in (conv.messages or [])],
            total=len(conv.messages or []),
        )

    def send_message(
        self,
        *,
        current_user: User,
        conversation_id: UUID,
        question: str,
    ) -> AiChatExchangeResponse:
        conv = self._get_conversation_or_404(conversation_id)
        if conv.conversation_status != ConversationStatus.ACTIVE.value:
            raise AppError(
                message="Archived conversations cannot receive new messages.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONVERSATION_ARCHIVED",
            )

        # Re-check patient ownership or verified doctor + consent scopes on EVERY message
        target_patient_id, allowed_sources = (
            self._authorize_conversation_owner_and_context(
                current_user=current_user, conversation=conv
            )
        )
        # Check explicit patient opt-in AI processing consent on EVERY message
        self._ensure_patient_ai_consent_enabled(
            actor_user=current_user,
            patient_user_id=target_patient_id,
            resource_type="ai_message",
            resource_id=str(conv.id),
        )

        # Sliding-window AI rate limit per user
        rate_key = f"ai:{current_user.id}"
        ai_rate_limiter.check_limit(
            rate_key,
            self.settings.AI_RATE_LIMIT_REQUESTS,
            self.settings.AI_RATE_LIMIT_WINDOW_SECONDS,
        )
        ai_rate_limiter.record_attempt(
            rate_key, self.settings.AI_RATE_LIMIT_WINDOW_SECONDS
        )

        # Persist USER message first
        user_msg = AiMessage(
            conversation_id=conv.id,
            role=AiMessageRole.USER.value,
            message_content=question,
            response_status=AiResponseStatus.COMPLETED.value,
        )
        self.repo.add_message(user_msg)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=target_patient_id,
            event_type=AuditEventType.AI_MESSAGE_SUBMITTED,
            resource_type="ai_conversation",
            resource_id=str(conv.id),
            metadata={"question_length": len(question)},
        )
        self.db.commit()

        # Local embedding + patient-scoped DB similarity search
        query_vec = self.embedder.embed_query(question, settings=self.settings)
        retrieved = self.repo.search_similar_chunks(
            patient_user_id=target_patient_id,
            query_embedding=query_vec,
            allowed_source_types=allowed_sources,
            top_k=self.settings.RAG_TOP_K,
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=target_patient_id,
            event_type=AuditEventType.RAG_SEARCH_EXECUTED,
            resource_type="medical_document_chunk",
            resource_id=str(conv.id),
            metadata={
                "retrieved_count": len(retrieved),
                "allowed_source_types": allowed_sources,
            },
        )
        self.db.commit()

        # If no authorized relevant chunks exist, answer safely without hallucinating
        if not retrieved:
            assistant_msg = AiMessage(
                conversation_id=conv.id,
                role=AiMessageRole.ASSISTANT.value,
                message_content=INSUFFICIENT_INFO_RESPONSE,
                response_status=AiResponseStatus.COMPLETED.value,
            )
            self.repo.add_message(assistant_msg)
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=target_patient_id,
                event_type=AuditEventType.AI_RESPONSE_GENERATED,
                resource_type="ai_message",
                resource_id=str(assistant_msg.id),
                metadata={"sources_attached": 0},
            )
            self.db.commit()
            return AiChatExchangeResponse(
                conversation_id=conv.id,
                user_message=_to_message_response(user_msg),
                assistant_message=_to_message_response(assistant_msg),
                retrieved_chunks_count=0,
            )

        evidence_items = [
            RetrievedEvidenceChunk(
                chunk_id=str(chunk.id),
                source_document_id=(
                    str(chunk.source_document_id)
                    if chunk.source_document_id
                    else None
                ),
                source_type=chunk.source_type,
                source_title=chunk.source_title,
                page_number=chunk.page_number,
                relevance_score=score,
                chunk_text=chunk.chunk_text,
                source_date=(
                    str(chunk.source_metadata.get("source_date"))
                    if chunk.source_metadata
                    and chunk.source_metadata.get("source_date")
                    else None
                ),
                verification_note=(
                    str(chunk.source_metadata.get("verification_note"))
                    if chunk.source_metadata
                    and chunk.source_metadata.get("verification_note")
                    else None
                ),
            )
            for chunk, score in retrieved
        ]

        recent_turns = [
            (m.role, m.message_content)
            for m in (conv.messages or [])
            if m.id != user_msg.id
            and m.response_status == AiResponseStatus.COMPLETED.value
        ]
        prompt = build_rag_user_prompt(
            question=question,
            evidence_chunks=evidence_items,
            recent_history=recent_turns,
        )

        try:
            answer_text = self.gemini.generate_grounded_response(user_prompt=prompt)
        except AppError as exc:
            failed_msg = AiMessage(
                conversation_id=conv.id,
                role=AiMessageRole.ASSISTANT.value,
                message_content=exc.message,
                response_status=AiResponseStatus.FAILED.value,
            )
            self.repo.add_message(failed_msg)
            self.audit.record(
                actor_user_id=current_user.id,
                target_user_id=target_patient_id,
                event_type=AuditEventType.AI_RESPONSE_FAILED,
                resource_type="ai_message",
                resource_id=str(failed_msg.id),
                metadata={"error_code": exc.error_code},
            )
            self.db.commit()
            raise

        assistant_msg = AiMessage(
            conversation_id=conv.id,
            role=AiMessageRole.ASSISTANT.value,
            message_content=answer_text,
            response_status=AiResponseStatus.COMPLETED.value,
        )
        self.repo.add_message(assistant_msg)

        source_rows = [
            AiMessageSource(
                message_id=assistant_msg.id,
                chunk_id=chunk.id,
                source_document_id=chunk.source_document_id,
                source_type=chunk.source_type,
                source_title=chunk.source_title,
                page_number=chunk.page_number,
                relevance_score=score,
            )
            for chunk, score in retrieved
        ]
        self.repo.add_message_sources(source_rows)
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=target_patient_id,
            event_type=AuditEventType.AI_RESPONSE_GENERATED,
            resource_type="ai_message",
            resource_id=str(assistant_msg.id),
            metadata={"sources_attached": len(source_rows)},
        )
        self.db.commit()

        # Reload conversation messages to ensure nested source chunk metadata loads cleanly
        refreshed = self._get_conversation_or_404(conv.id)
        by_id = {m.id: m for m in refreshed.messages}
        return AiChatExchangeResponse(
            conversation_id=conv.id,
            user_message=_to_message_response(by_id[user_msg.id]),
            assistant_message=_to_message_response(by_id[assistant_msg.id]),
            retrieved_chunks_count=len(source_rows),
        )
