from datetime import datetime
from enum import StrEnum
from typing import Any, Optional
import uuid

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AuditEventType(StrEnum):
    DOCTOR_APPLICATION_SUBMITTED = "doctor_application_submitted"
    VERIFICATION_REVIEW_STARTED = "verification_review_started"
    VERIFICATION_APPROVED = "verification_approved"
    VERIFICATION_REJECTED = "verification_rejected"
    VERIFICATION_RESUBMISSION_REQUESTED = "verification_resubmission_requested"
    VERIFICATION_DOCUMENT_UPLOADED = "verification_document_uploaded"
    CONSENT_GRANTED = "consent_granted"
    CONSENT_REVOKED = "consent_revoked"
    CONSENT_EXPIRED = "consent_expired"
    UNAUTHORIZED_CONSENT_ACCESS_ATTEMPT = "unauthorized_consent_access_attempt"
    PATIENT_HISTORY_CREATED = "patient_history_created"
    PATIENT_HISTORY_UPDATED = "patient_history_updated"
    MEDICAL_ENCOUNTER_CREATED = "medical_encounter_created"
    MEDICAL_ENCOUNTER_UPDATED = "medical_encounter_updated"
    MEDICAL_ENCOUNTER_FINALIZED = "medical_encounter_finalized"
    MEDICAL_ENCOUNTER_AMENDED = "medical_encounter_amended"
    EYE_EXAMINATION_CREATED = "eye_examination_created"
    DIAGNOSIS_RECORDED = "diagnosis_recorded"
    MEDICAL_RECORD_VIEWED = "medical_record_viewed"
    MEDICAL_RECORD_ACCESS_DENIED = "medical_record_access_denied"
    FUNDUS_IMAGE_UPLOADED = "fundus_image_uploaded"
    FUNDUS_IMAGE_VIEWED = "fundus_image_viewed"
    FUNDUS_IMAGE_ARCHIVED = "fundus_image_archived"
    OCT_RECORD_UPLOADED = "oct_record_uploaded"
    OCT_RECORD_VIEWED = "oct_record_viewed"
    OCT_REPORT_VIEWED = "oct_report_viewed"
    OCT_RECORD_ARCHIVED = "oct_record_archived"
    VISION_TEST_CREATED = "vision_test_created"
    VISION_TEST_UPDATED = "vision_test_updated"
    VISION_TEST_FINALIZED = "vision_test_finalized"
    VISION_TEST_VIEWED = "vision_test_viewed"
    CLINICAL_IMAGE_ACCESS_DENIED = "clinical_image_access_denied"
    MEDICAL_DOCUMENT_UPLOADED = "medical_document_uploaded"
    MEDICAL_DOCUMENT_VIEWED = "medical_document_viewed"
    MEDICAL_DOCUMENT_DOWNLOADED = "medical_document_downloaded"
    OCR_PROCESSING_STARTED = "ocr_processing_started"
    OCR_PROCESSING_COMPLETED = "ocr_processing_completed"
    OCR_PROCESSING_FAILED = "ocr_processing_failed"
    OCR_PROCESSING_RETRIED = "ocr_processing_retried"
    OCR_FIELD_ACCEPTED = "ocr_field_accepted"
    OCR_FIELD_CORRECTED = "ocr_field_corrected"
    OCR_FIELD_REJECTED = "ocr_field_rejected"
    DOCUMENT_REVIEW_COMPLETED = "document_review_completed"
    MEDICAL_DOCUMENT_ARCHIVED = "medical_document_archived"
    MEDICAL_DOCUMENT_ACCESS_DENIED = "medical_document_access_denied"
    AI_CONSENT_ENABLED = "ai_consent_enabled"
    AI_CONSENT_REVOKED = "ai_consent_revoked"
    AI_CONVERSATION_CREATED = "ai_conversation_created"
    AI_MESSAGE_SUBMITTED = "ai_message_submitted"
    AI_RESPONSE_GENERATED = "ai_response_generated"
    AI_RESPONSE_FAILED = "ai_response_failed"
    RAG_SEARCH_EXECUTED = "rag_search_executed"
    RAG_DOCUMENT_INDEXED = "rag_document_indexed"
    RAG_INDEXING_FAILED = "rag_indexing_failed"
    RAG_INDEX_REBUILT = "rag_index_rebuilt"
    AI_ACCESS_DENIED = "ai_access_denied"
    FUNDUS_AI_ANALYSIS_REQUESTED = "fundus_ai_analysis_requested"
    FUNDUS_AI_ANALYSIS_STARTED = "fundus_ai_analysis_started"
    FUNDUS_AI_ANALYSIS_COMPLETED = "fundus_ai_analysis_completed"
    FUNDUS_AI_ANALYSIS_FAILED = "fundus_ai_analysis_failed"
    FUNDUS_AI_RESULT_VIEWED = "fundus_ai_result_viewed"
    FUNDUS_AI_REVIEW_COMPLETED = "fundus_ai_review_completed"
    DOCTOR_AVAILABILITY_CREATED = "doctor_availability_created"
    DOCTOR_AVAILABILITY_UPDATED = "doctor_availability_updated"
    DOCTOR_AVAILABILITY_DELETED = "doctor_availability_deleted"
    APPOINTMENT_CREATED = "appointment_created"
    APPOINTMENT_CONFIRMED = "appointment_confirmed"
    APPOINTMENT_REJECTED = "appointment_rejected"
    APPOINTMENT_CANCELLED = "appointment_cancelled"
    APPOINTMENT_RESCHEDULE_REQUESTED = "appointment_reschedule_requested"
    APPOINTMENT_RESCHEDULE_APPROVED = "appointment_reschedule_approved"
    APPOINTMENT_RESCHEDULE_REJECTED = "appointment_reschedule_rejected"
    CONSULTATION_STARTED = "consultation_started"
    CONSULTATION_UPDATED = "consultation_updated"
    CONSULTATION_COMPLETED = "consultation_completed"
    APPOINTMENT_ACCESS_DENIED = "appointment_access_denied"


class AuditLog(Base):
    """Append-only audit trail for verification and consent security events."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_event_created", "event_type", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    target_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(
        "metadata",
        JSON,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        server_default=func.now(),
    )

    actor = relationship("User", foreign_keys=[actor_user_id])
    target = relationship("User", foreign_keys=[target_user_id])
