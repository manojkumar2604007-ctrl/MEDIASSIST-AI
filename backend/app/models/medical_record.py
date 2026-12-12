from datetime import date, datetime, timezone
from enum import StrEnum
from typing import Any, Optional
import uuid

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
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


class EncounterType(StrEnum):
    INITIAL_CONSULTATION = "INITIAL_CONSULTATION"
    FOLLOW_UP = "FOLLOW_UP"
    ROUTINE_EYE_EXAMINATION = "ROUTINE_EYE_EXAMINATION"
    EMERGENCY_CONSULTATION = "EMERGENCY_CONSULTATION"
    OTHER = "OTHER"


class EncounterStatus(StrEnum):
    DRAFT = "DRAFT"
    FINALIZED = "FINALIZED"
    AMENDED = "AMENDED"


class AffectedEye(StrEnum):
    RIGHT = "RIGHT"
    LEFT = "LEFT"
    BOTH = "BOTH"
    NOT_SPECIFIED = "NOT_SPECIFIED"


class DiagnosisType(StrEnum):
    CONFIRMED = "CONFIRMED"
    SUSPECTED = "SUSPECTED"
    DIFFERENTIAL = "DIFFERENTIAL"


class ClinicalStatus(StrEnum):
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
    UNDER_OBSERVATION = "UNDER_OBSERVATION"


class PatientEyeMedicalHistory(Base):
    """Patient self-reported baseline eye medical history (distinct from clinician findings)."""

    __tablename__ = "patient_eye_medical_histories"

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
    past_eye_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    previous_eye_surgeries: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    family_eye_history: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    systemic_medical_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    current_medications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    known_allergies: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contact_lens_usage: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    glasses_usage: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    smoking_history: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    additional_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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


class EyeMedicalEncounter(Base):
    """Clinician-authored ophthalmology consultation or examination encounter."""

    __tablename__ = "eye_medical_encounters"
    __table_args__ = (
        CheckConstraint(
            "encounter_type IN ('INITIAL_CONSULTATION', 'FOLLOW_UP', 'ROUTINE_EYE_EXAMINATION', 'EMERGENCY_CONSULTATION', 'OTHER')",
            name="ck_eye_medical_encounters_type_valid",
        ),
        CheckConstraint(
            "encounter_status IN ('DRAFT', 'FINALIZED', 'AMENDED')",
            name="ck_eye_medical_encounters_status_valid",
        ),
        Index(
            "ix_eye_medical_encounters_patient_visit",
            "patient_user_id",
            "visit_date",
        ),
        Index(
            "ix_eye_medical_encounters_doctor_patient",
            "doctor_user_id",
            "patient_user_id",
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
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    encounter_type: Mapped[str] = mapped_column(String(50), nullable=False)
    visit_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    chief_complaint: Mapped[str] = mapped_column(Text, nullable=False)
    symptoms_duration: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    patient_reported_history: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinical_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assessment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    follow_up_recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encounter_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=EncounterStatus.DRAFT.value,
        server_default=EncounterStatus.DRAFT.value,
    )
    finalized_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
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
    doctor = relationship("User", foreign_keys=[doctor_user_id])
    examinations = relationship(
        "EyeExaminationRecord",
        back_populates="encounter",
        cascade="all, delete-orphan",
        order_by="EyeExaminationRecord.examination_date.desc(), EyeExaminationRecord.created_at.desc()",
    )
    diagnoses = relationship(
        "EyeDiagnosis",
        back_populates="encounter",
        cascade="all, delete-orphan",
        order_by="EyeDiagnosis.recorded_at.desc(), EyeDiagnosis.created_at.desc()",
    )
    versions = relationship(
        "EyeMedicalRecordVersion",
        back_populates="encounter",
        cascade="all, delete-orphan",
        order_by="EyeMedicalRecordVersion.version_number.desc()",
    )


class EyeExaminationRecord(Base):
    """Structured eye examination findings with nullable measurements (no invented defaults)."""

    __tablename__ = "eye_examination_records"
    __table_args__ = (
        CheckConstraint(
            "intraocular_pressure_right IS NULL OR (intraocular_pressure_right >= 0 AND intraocular_pressure_right <= 100)",
            name="ck_eye_examination_records_iop_right_range",
        ),
        CheckConstraint(
            "intraocular_pressure_left IS NULL OR (intraocular_pressure_left >= 0 AND intraocular_pressure_left <= 100)",
            name="ck_eye_examination_records_iop_left_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    encounter_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("eye_medical_encounters.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    patient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    examination_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    right_eye_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    left_eye_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    visual_acuity_right: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    visual_acuity_left: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    intraocular_pressure_right: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    intraocular_pressure_left: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    anterior_segment_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    posterior_segment_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pupil_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eye_movement_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    other_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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

    encounter = relationship("EyeMedicalEncounter", back_populates="examinations")
    patient = relationship("User", foreign_keys=[patient_user_id])
    doctor = relationship("User", foreign_keys=[doctor_user_id])


class EyeDiagnosis(Base):
    """Clinician-recorded eye diagnosis or suspected condition for an encounter."""

    __tablename__ = "eye_diagnoses"
    __table_args__ = (
        CheckConstraint(
            "affected_eye IN ('RIGHT', 'LEFT', 'BOTH', 'NOT_SPECIFIED')",
            name="ck_eye_diagnoses_affected_eye_valid",
        ),
        CheckConstraint(
            "diagnosis_type IN ('CONFIRMED', 'SUSPECTED', 'DIFFERENTIAL')",
            name="ck_eye_diagnoses_type_valid",
        ),
        CheckConstraint(
            "clinical_status IN ('ACTIVE', 'RESOLVED', 'UNDER_OBSERVATION')",
            name="ck_eye_diagnoses_clinical_status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    encounter_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("eye_medical_encounters.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    patient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    condition_name: Mapped[str] = mapped_column(String(255), nullable=False)
    clinical_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    affected_eye: Mapped[str] = mapped_column(String(32), nullable=False)
    diagnosis_type: Mapped[str] = mapped_column(String(32), nullable=False)
    clinical_status: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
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

    encounter = relationship("EyeMedicalEncounter", back_populates="diagnoses")
    patient = relationship("User", foreign_keys=[patient_user_id])
    doctor = relationship("User", foreign_keys=[doctor_user_id])


class EyeMedicalRecordVersion(Base):
    """Immutable snapshot of finalized and amended clinical encounters."""

    __tablename__ = "eye_medical_record_versions"
    __table_args__ = (
        UniqueConstraint(
            "encounter_id",
            "version_number",
            name="uq_eye_medical_record_versions_encounter_version",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    encounter_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("eye_medical_encounters.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("eye_medical_record_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )

    encounter = relationship("EyeMedicalEncounter", back_populates="versions")
    changed_by = relationship("User", foreign_keys=[changed_by_user_id])
    previous_version = relationship("EyeMedicalRecordVersion", remote_side=[id])
