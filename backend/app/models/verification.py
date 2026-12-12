from datetime import datetime, timezone
from enum import StrEnum
from typing import Optional
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class VerificationDocumentType(StrEnum):
    MEDICAL_REGISTRATION_CERTIFICATE = "medical_registration_certificate"
    MEDICAL_QUALIFICATION_CERTIFICATE = "medical_qualification_certificate"
    IDENTITY_VERIFICATION = "identity_verification"
    SUPPORTING_DOCUMENT = "supporting_document"


class VerificationDocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    UNDER_REVIEW = "under_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    REPLACED = "replaced"


class DoctorVerificationApplication(Base):
    """Historical and active doctor verification applications."""

    __tablename__ = "doctor_verification_applications"
    __table_args__ = (
        CheckConstraint(
            "application_status IN ('pending', 'under_review', 'verified', 'rejected', 'resubmission_required')",
            name="ck_doctor_verification_applications_status_valid",
        ),
        Index(
            "ix_doctor_verification_applications_doctor_status",
            "doctor_user_id",
            "application_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    application_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="pending",
        server_default="pending",
    )
    is_submitted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resubmission_requested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    doctor = relationship("User", foreign_keys=[doctor_user_id])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    documents = relationship(
        "DoctorVerificationDocument",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="DoctorVerificationDocument.uploaded_at.desc()",
    )


class DoctorVerificationDocument(Base):
    """Metadata for private doctor verification documents stored in Supabase Storage."""

    __tablename__ = "doctor_verification_documents"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('medical_registration_certificate', 'medical_qualification_certificate', 'identity_verification', 'supporting_document')",
            name="ck_doctor_verification_documents_type_valid",
        ),
        CheckConstraint(
            "document_status IN ('uploaded', 'under_review', 'accepted', 'rejected', 'replaced')",
            name="ck_doctor_verification_documents_status_valid",
        ),
        CheckConstraint(
            "file_size > 0 AND file_size <= 5242880",
            name="ck_doctor_verification_documents_size_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("doctor_verification_applications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    document_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VerificationDocumentStatus.UPLOADED.value,
        server_default=VerificationDocumentStatus.UPLOADED.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    application = relationship("DoctorVerificationApplication", back_populates="documents")
    doctor = relationship("User", foreign_keys=[doctor_user_id])
