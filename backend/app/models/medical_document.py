from datetime import datetime, timezone
from enum import StrEnum
from typing import Optional
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DocumentType(StrEnum):
    EYE_EXAMINATION_REPORT = "EYE_EXAMINATION_REPORT"
    OCT_REPORT = "OCT_REPORT"
    FUNDUS_REPORT = "FUNDUS_REPORT"
    VISUAL_ACUITY_REPORT = "VISUAL_ACUITY_REPORT"
    PRESCRIPTION_DOCUMENT = "PRESCRIPTION_DOCUMENT"
    DISCHARGE_SUMMARY = "DISCHARGE_SUMMARY"
    MEDICAL_HISTORY_DOCUMENT = "MEDICAL_HISTORY_DOCUMENT"
    LAB_REPORT = "LAB_REPORT"
    OTHER = "OTHER"


class DocumentStatus(StrEnum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    REVIEWED = "REVIEWED"
    PROCESSING_FAILED = "PROCESSING_FAILED"
    ARCHIVED = "ARCHIVED"


class OcrJobStatus(StrEnum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ExtractionMethod(StrEnum):
    PDF_TEXT_EXTRACTION = "PDF_TEXT_EXTRACTION"
    TESSERACT_OCR = "TESSERACT_OCR"
    MIXED = "MIXED"


class FieldReviewStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    CORRECTED = "CORRECTED"
    REJECTED = "REJECTED"


class MedicalDocument(Base):
    """Private medical document metadata and processing lifecycle state."""

    __tablename__ = "medical_documents"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('EYE_EXAMINATION_REPORT', 'OCT_REPORT', 'FUNDUS_REPORT', 'VISUAL_ACUITY_REPORT', 'PRESCRIPTION_DOCUMENT', 'DISCHARGE_SUMMARY', 'MEDICAL_HISTORY_DOCUMENT', 'LAB_REPORT', 'OTHER')",
            name="ck_medical_documents_type_valid",
        ),
        CheckConstraint(
            "document_status IN ('UPLOADED', 'PROCESSING', 'PROCESSED', 'REVIEW_REQUIRED', 'REVIEWED', 'PROCESSING_FAILED', 'ARCHIVED')",
            name="ck_medical_documents_status_valid",
        ),
        CheckConstraint(
            "file_size > 0 AND file_size <= 15728640",
            name="ck_medical_documents_file_size_range",
        ),
        CheckConstraint(
            "page_count IS NULL OR (page_count > 0 AND page_count <= 20)",
            name="ck_medical_documents_page_count_range",
        ),
        Index(
            "ix_medical_documents_patient_status_uploaded",
            "patient_user_id",
            "document_status",
            "uploaded_at",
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
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    encounter_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("eye_medical_encounters.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    document_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    document_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    document_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=DocumentStatus.UPLOADED.value,
        server_default=DocumentStatus.UPLOADED.value,
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    uploaded_at: Mapped[datetime] = mapped_column(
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
    archived_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    patient = relationship("User", foreign_keys=[patient_user_id])
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_user_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_user_id])
    encounter = relationship("EyeMedicalEncounter", foreign_keys=[encounter_id])
    ocr_jobs = relationship(
        "DocumentOcrJob",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentOcrJob.created_at.desc()",
    )
    extracted_pages = relationship(
        "DocumentExtractedText",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentExtractedText.page_number.asc()",
    )
    extracted_fields = relationship(
        "DocumentExtractedField",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentExtractedField.source_page.asc(), DocumentExtractedField.created_at.asc()",
    )


class DocumentOcrJob(Base):
    """Database-persisted OCR / text extraction job tracking retries and errors."""

    __tablename__ = "document_ocr_jobs"
    __table_args__ = (
        CheckConstraint(
            "processing_status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="ck_document_ocr_jobs_status_valid",
        ),
        Index(
            "ix_document_ocr_jobs_doc_status",
            "document_id",
            "processing_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medical_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    processing_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=OcrJobStatus.QUEUED.value,
        server_default=OcrJobStatus.QUEUED.value,
    )
    processing_engine: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="AUTO",
        server_default="AUTO",
    )
    processing_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    processing_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    processing_duration_ms: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    retry_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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

    document = relationship("MedicalDocument", back_populates="ocr_jobs")
    extracted_pages = relationship(
        "DocumentExtractedText",
        back_populates="ocr_job",
        cascade="all, delete-orphan",
    )


class DocumentExtractedText(Base):
    """Page-level extracted text preserved for each OCR or digital PDF job."""

    __tablename__ = "document_extracted_text"
    __table_args__ = (
        CheckConstraint(
            "extraction_method IN ('PDF_TEXT_EXTRACTION', 'TESSERACT_OCR', 'MIXED')",
            name="ck_document_extracted_text_method_valid",
        ),
        CheckConstraint(
            "page_number >= 1",
            name="ck_document_extracted_text_page_positive",
        ),
        UniqueConstraint(
            "document_id",
            "ocr_job_id",
            "page_number",
            name="uq_doc_extracted_text_doc_job_page",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medical_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    ocr_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_ocr_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    language: Mapped[str] = mapped_column(
        String(32), nullable=False, default="eng", server_default="eng"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    document = relationship("MedicalDocument", back_populates="extracted_pages")
    ocr_job = relationship("DocumentOcrJob", back_populates="extracted_pages")


class DocumentExtractedField(Base):
    """Deterministic unverified candidate fields extracted from text, subject to clinician review."""

    __tablename__ = "document_extracted_fields"
    __table_args__ = (
        CheckConstraint(
            "extraction_method IN ('PDF_TEXT_EXTRACTION', 'TESSERACT_OCR', 'MIXED')",
            name="ck_document_extracted_fields_method_valid",
        ),
        CheckConstraint(
            "review_status IN ('PENDING', 'ACCEPTED', 'CORRECTED', 'REJECTED')",
            name="ck_document_extracted_fields_review_status_valid",
        ),
        CheckConstraint(
            "source_page >= 1",
            name="ck_document_extracted_fields_page_positive",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medical_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    field_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    extracted_value: Mapped[str] = mapped_column(Text, nullable=False)
    source_page: Mapped[int] = mapped_column(Integer, nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=FieldReviewStatus.PENDING.value,
        server_default=FieldReviewStatus.PENDING.value,
    )
    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    corrected_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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

    document = relationship("MedicalDocument", back_populates="extracted_fields")
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_user_id])
