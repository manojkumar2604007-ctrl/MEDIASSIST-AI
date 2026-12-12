from datetime import datetime
from enum import StrEnum
from typing import Any, Optional
import uuid

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

FUNDUS_AI_LABEL_NOTICE = "AI MODEL PREDICTION – NOT A CONFIRMED DIAGNOSIS"
FUNDUS_AI_MEDICAL_DISCLAIMER = (
    "AI-generated fundus analysis is an unverified model prediction intended for "
    "clinician support and educational use. It is not a confirmed diagnosis and must "
    "not be used as a substitute for professional ophthalmological assessment."
)


class FundusAiProcessingStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class FundusAiReviewStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    REQUIRES_FURTHER_REVIEW = "REQUIRES_FURTHER_REVIEW"


class FundusAiAnalysis(Base):
    """Persisted local AI fundus image analysis execution and immutable metadata."""

    __tablename__ = "fundus_ai_analyses"
    __table_args__ = (
        CheckConstraint(
            "processing_status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_fundus_ai_analyses_status_valid",
        ),
        Index(
            "ix_fundus_ai_analyses_image_created",
            "fundus_image_id",
            "created_at",
        ),
        Index(
            "ix_fundus_ai_analyses_patient_created",
            "patient_user_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    fundus_image_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fundus_images.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    patient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    model_task: Mapped[str] = mapped_column(String(128), nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=FundusAiProcessingStatus.PENDING.value,
    )
    preprocessing_version: Mapped[str] = mapped_column(String(64), nullable=False)
    device_used: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    inference_duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    disclaimer_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default=FUNDUS_AI_MEDICAL_DISCLAIMER,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    fundus_image = relationship("FundusImage", foreign_keys=[fundus_image_id])
    patient = relationship("User", foreign_keys=[patient_user_id])
    requested_by = relationship("User", foreign_keys=[requested_by_user_id])
    predictions = relationship(
        "FundusAiPrediction",
        back_populates="analysis",
        cascade="all, delete-orphan",
        order_by="FundusAiPrediction.prediction_score.desc()",
    )
    reviews = relationship(
        "FundusAiReview",
        back_populates="analysis",
        cascade="all, delete-orphan",
        order_by="FundusAiReview.created_at.desc()",
    )


class FundusAiPrediction(Base):
    """Immutable raw class prediction emitted by a fundus AI model run."""

    __tablename__ = "fundus_ai_predictions"
    __table_args__ = (
        CheckConstraint(
            "prediction_score IS NULL OR (prediction_score >= 0.0 AND prediction_score <= 1.0)",
            name="ck_fundus_ai_predictions_score_range",
        ),
        Index(
            "ix_fundus_ai_predictions_analysis_created",
            "analysis_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fundus_ai_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    prediction_label: Mapped[str] = mapped_column(String(128), nullable=False)
    prediction_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prediction_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    analysis = relationship("FundusAiAnalysis", back_populates="predictions")


class FundusAiReview(Base):
    """Clinician review history for an AI fundus prediction without mutating original predictions."""

    __tablename__ = "fundus_ai_reviews"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'REQUIRES_FURTHER_REVIEW')",
            name="ck_fundus_ai_reviews_status_valid",
        ),
        Index(
            "ix_fundus_ai_reviews_analysis_reviewed",
            "analysis_id",
            "reviewed_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fundus_ai_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    review_status: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    analysis = relationship("FundusAiAnalysis", back_populates="reviews")
    reviewer = relationship("User", foreign_keys=[reviewer_user_id])
