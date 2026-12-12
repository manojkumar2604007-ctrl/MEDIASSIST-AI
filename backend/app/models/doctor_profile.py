from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Optional
import uuid

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ConsultationMode(StrEnum):
    IN_PERSON = "in_person"
    TELECONSULTATION = "teleconsultation"
    HYBRID = "hybrid"


DOCTOR_SPECIALIZATIONS = (
    "General Ophthalmology",
    "Retina Specialist",
    "Cataract Specialist",
    "Glaucoma Specialist",
    "Cornea Specialist",
    "Pediatric Ophthalmology",
    "Neuro-Ophthalmology",
    "Optometry",
)


class DoctorProfile(Base):
    """Ophthalmologist and optometrist professional profile linked 1:1 to users."""

    __tablename__ = "doctor_profiles"
    __table_args__ = (
        CheckConstraint(
            "experience_years IS NULL OR (experience_years >= 0 AND experience_years <= 80)",
            name="ck_doctor_profiles_experience_range",
        ),
        CheckConstraint(
            "consultation_fee IS NULL OR consultation_fee >= 0",
            name="ck_doctor_profiles_fee_non_negative",
        ),
        CheckConstraint(
            "consultation_mode IS NULL OR consultation_mode IN ('in_person', 'teleconsultation', 'hybrid')",
            name="ck_doctor_profiles_consultation_mode_valid",
        ),
        CheckConstraint(
            "profile_completion_percentage >= 0 AND profile_completion_percentage <= 100",
            name="ck_doctor_profiles_completion_range",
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
        unique=True,
        index=True,
        nullable=False,
    )
    professional_title: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    specialization: Mapped[Optional[str]] = mapped_column(
        String(100),
        index=True,
        nullable=True,
    )
    sub_specialization: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    qualification: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    experience_years: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    medical_registration_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    clinic_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    clinic_address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    consultation_fee: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )
    consultation_mode: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    profile_image_key: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    professional_bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    languages_spoken: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    profile_completion_percentage: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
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

    user = relationship("User", back_populates="doctor_profile")
