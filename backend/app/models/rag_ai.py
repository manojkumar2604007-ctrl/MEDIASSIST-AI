from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Optional
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EmbeddingVector(TypeDecorator):
    """Dialect-aware 384-d vector type: pgvector Vector(384) on Postgres, JSON on SQLite tests."""

    impl = JSON
    cache_ok = True

    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions
        super().__init__()

    def load_dialect_impl(self, dialect):  # type: ignore[override]
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dimensions))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):  # type: ignore[override]
        if value is None:
            return None
        return [float(x) for x in value]

    def process_result_value(self, value, dialect):  # type: ignore[override]
        if value is None:
            return None
        return [float(x) for x in value]


class RagSourceType(StrEnum):
    MEDICAL_DOCUMENT = "MEDICAL_DOCUMENT"
    CLINICAL_ENCOUNTER = "CLINICAL_ENCOUNTER"
    EYE_EXAMINATION = "EYE_EXAMINATION"
    DIAGNOSIS = "DIAGNOSIS"
    VISION_TEST = "VISION_TEST"
    OCT_REPORT = "OCT_REPORT"
    FUNDUS_REPORT = "FUNDUS_REPORT"


class ConversationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class AiMessageRole(StrEnum):
    USER = "USER"
    ASSISTANT = "ASSISTANT"


class AiResponseStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


class RagIndexingStatus(StrEnum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class PatientAiConsent(Base):
    """Patient-controlled explicit opt-in consent for external Gemini AI processing."""

    __tablename__ = "patient_ai_consents"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    patient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    policy_version: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="v1.0",
        server_default="v1.0",
    )
    enabled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revocation_reason: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    patient = relationship("User", foreign_keys=[patient_user_id])


class MedicalDocumentChunk(Base):
    """Patient-scoped embedded text chunk for pgvector similarity search."""

    __tablename__ = "medical_document_chunks"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('MEDICAL_DOCUMENT', 'CLINICAL_ENCOUNTER', 'EYE_EXAMINATION', 'DIAGNOSIS', 'VISION_TEST', 'OCT_REPORT', 'FUNDUS_REPORT')",
            name="ck_medical_document_chunks_source_type_valid",
        ),
        CheckConstraint(
            "chunk_index >= 0",
            name="ck_medical_document_chunks_index_nonneg",
        ),
        Index(
            "ix_medical_document_chunks_patient_type_active",
            "patient_user_id",
            "source_type",
            "is_active",
        ),
        Index(
            "ix_medical_document_chunks_source_lookup",
            "source_type",
            "source_record_id",
            "is_active",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    patient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medical_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    source_record_id: Mapped[str] = mapped_column(
        String(64),
        index=True,
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    source_version: Mapped[str] = mapped_column(String(64), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        EmbeddingVector(384),
        nullable=False,
    )
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON().with_variant(postgresql.JSONB(), "postgresql"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        index=True,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    patient = relationship("User", foreign_keys=[patient_user_id])
    source_document = relationship(
        "MedicalDocument", foreign_keys=[source_document_id]
    )


class RagIndexingJob(Base):
    """Lightweight DB-backed indexing job log tracking indexed docs, chunks, and errors."""

    __tablename__ = "rag_indexing_jobs"
    __table_args__ = (
        CheckConstraint(
            "job_status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_rag_indexing_jobs_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    patient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    triggered_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    target_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    target_record_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    job_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=RagIndexingStatus.QUEUED.value,
        server_default=RagIndexingStatus.QUEUED.value,
    )
    documents_indexed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    chunks_created: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
        nullable=False,
    )


class AiConversation(Base):
    """Patient- or consented-doctor-scoped AI assistant conversation."""

    __tablename__ = "ai_conversations"
    __table_args__ = (
        CheckConstraint(
            "conversation_status IN ('ACTIVE', 'ARCHIVED')",
            name="ck_ai_conversations_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    patient_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    conversation_title: Mapped[str] = mapped_column(String(255), nullable=False)
    conversation_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=ConversationStatus.ACTIVE.value,
        server_default=ConversationStatus.ACTIVE.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    user = relationship("User", foreign_keys=[user_id])
    patient = relationship("User", foreign_keys=[patient_user_id])
    messages = relationship(
        "AiMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="AiMessage.created_at.asc()",
    )


class AiMessage(Base):
    """Message history item within an AI conversation."""

    __tablename__ = "ai_messages"
    __table_args__ = (
        CheckConstraint(
            "role IN ('USER', 'ASSISTANT')",
            name="ck_ai_messages_role_valid",
        ),
        CheckConstraint(
            "response_status IN ('COMPLETED', 'FAILED', 'BLOCKED')",
            name="ck_ai_messages_response_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    message_content: Mapped[str] = mapped_column(Text, nullable=False)
    response_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=AiResponseStatus.COMPLETED.value,
        server_default=AiResponseStatus.COMPLETED.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    conversation = relationship("AiConversation", back_populates="messages")
    sources = relationship(
        "AiMessageSource",
        back_populates="message",
        cascade="all, delete-orphan",
        order_by="AiMessageSource.relevance_score.desc()",
    )


class AiMessageSource(Base):
    """Traceable retrieved chunk citation attached to an assistant message."""

    __tablename__ = "ai_message_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_messages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medical_document_chunks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medical_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_title: Mapped[str] = mapped_column(String(255), nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    message = relationship("AiMessage", back_populates="sources")
    chunk = relationship("MedicalDocumentChunk", foreign_keys=[chunk_id])
