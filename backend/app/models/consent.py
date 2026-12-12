from datetime import datetime
from enum import StrEnum
from typing import Optional
import uuid

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ConsentScope(StrEnum):
    EYE_MEDICAL_RECORDS = "EYE_MEDICAL_RECORDS"
    FUNDUS_IMAGES = "FUNDUS_IMAGES"
    OCT_REPORTS = "OCT_REPORTS"
    VISION_TESTS = "VISION_TESTS"
    PRESCRIPTIONS = "PRESCRIPTIONS"


class ConsentStatus(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"


class PatientConsent(Base):
    """Explicit patient-to-doctor consent grant with granular scopes and expiration."""

    __tablename__ = "patient_consents"
    __table_args__ = (
        CheckConstraint(
            "consent_status IN ('active', 'revoked', 'expired')",
            name="ck_patient_consents_status_valid",
        ),
        Index(
            "ix_patient_consents_patient_doctor_status",
            "patient_user_id",
            "doctor_user_id",
            "consent_status",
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
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    consent_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=ConsentStatus.ACTIVE.value,
        server_default=ConsentStatus.ACTIVE.value,
    )
    access_scopes: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    purpose: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revocation_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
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

    patient = relationship("User", foreign_keys=[patient_user_id])
    doctor = relationship("User", foreign_keys=[doctor_user_id])
