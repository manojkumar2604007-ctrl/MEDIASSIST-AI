from datetime import date, datetime, timezone
from enum import StrEnum
from typing import Optional
import uuid

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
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


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FundusImageType(StrEnum):
    COLOR_FUNDUS = "COLOR_FUNDUS"
    RED_FREE_FUNDUS = "RED_FREE_FUNDUS"
    STEREO_FUNDUS = "STEREO_FUNDUS"
    OTHER = "OTHER"


class ClinicalMediaStatus(StrEnum):
    UPLOADED = "UPLOADED"
    REVIEWED = "REVIEWED"
    ARCHIVED = "ARCHIVED"


class OctScanType(StrEnum):
    OCT_RNFL = "OCT_RNFL"
    OCT_MACULA = "OCT_MACULA"
    OCT_OPTIC_DISC = "OCT_OPTIC_DISC"
    OCT_ANGIOGRAPHY = "OCT_ANGIOGRAPHY"
    OTHER = "OTHER"


class VisionTestType(StrEnum):
    DISTANCE_VISUAL_ACUITY = "DISTANCE_VISUAL_ACUITY"
    NEAR_VISUAL_ACUITY = "NEAR_VISUAL_ACUITY"
    CORRECTED_VISUAL_ACUITY = "CORRECTED_VISUAL_ACUITY"
    UNCORRECTED_VISUAL_ACUITY = "UNCORRECTED_VISUAL_ACUITY"
    OTHER = "OTHER"


class VisionTestStatus(StrEnum):
    DRAFT = "DRAFT"
    FINALIZED = "FINALIZED"
    AMENDED = "AMENDED"


class FundusImage(Base):
    """Retinal / fundus imaging record stored privately in Supabase Storage with DB metadata."""

    __tablename__ = "fundus_images"
    __table_args__ = (
        CheckConstraint(
            "eye_side IN ('RIGHT', 'LEFT', 'BOTH', 'NOT_SPECIFIED')",
            name="ck_fundus_images_eye_side_valid",
        ),
        CheckConstraint(
            "image_type IN ('COLOR_FUNDUS', 'RED_FREE_FUNDUS', 'STEREO_FUNDUS', 'OTHER')",
            name="ck_fundus_images_type_valid",
        ),
        CheckConstraint(
            "record_status IN ('UPLOADED', 'REVIEWED', 'ARCHIVED')",
            name="ck_fundus_images_status_valid",
        ),
        CheckConstraint(
            "file_size > 0 AND file_size <= 10485760",
            name="ck_fundus_images_file_size_range",
        ),
        CheckConstraint(
            "image_width > 0 AND image_height > 0",
            name="ck_fundus_images_dimensions_positive",
        ),
        Index(
            "ix_fundus_images_patient_uploaded",
            "patient_user_id",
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
    eye_side: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    image_type: Mapped[str] = mapped_column(String(40), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    image_width: Mapped[int] = mapped_column(Integer, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, nullable=False)
    captured_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    image_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinician_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinician_notes_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    clinician_notes_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    record_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=ClinicalMediaStatus.UPLOADED.value,
        server_default=ClinicalMediaStatus.UPLOADED.value,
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
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_user_id])
    clinician_notes_author = relationship(
        "User", foreign_keys=[clinician_notes_by_user_id]
    )
    encounter = relationship("EyeMedicalEncounter", foreign_keys=[encounter_id])


class OctRecord(Base):
    """Optical Coherence Tomography scan image and optional PDF report metadata."""

    __tablename__ = "oct_records"
    __table_args__ = (
        CheckConstraint(
            "eye_side IN ('RIGHT', 'LEFT', 'BOTH', 'NOT_SPECIFIED')",
            name="ck_oct_records_eye_side_valid",
        ),
        CheckConstraint(
            "scan_type IN ('OCT_RNFL', 'OCT_MACULA', 'OCT_OPTIC_DISC', 'OCT_ANGIOGRAPHY', 'OTHER')",
            name="ck_oct_records_scan_type_valid",
        ),
        CheckConstraint(
            "record_status IN ('UPLOADED', 'REVIEWED', 'ARCHIVED')",
            name="ck_oct_records_status_valid",
        ),
        CheckConstraint(
            "file_size > 0 AND file_size <= 10485760",
            name="ck_oct_records_file_size_range",
        ),
        CheckConstraint(
            "report_file_size IS NULL OR (report_file_size > 0 AND report_file_size <= 10485760)",
            name="ck_oct_records_report_file_size_range",
        ),
        Index(
            "ix_oct_records_patient_scan_date",
            "patient_user_id",
            "scan_date",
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
    eye_side: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    scan_type: Mapped[str] = mapped_column(String(40), nullable=False)
    scan_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    device_manufacturer: Mapped[Optional[str]] = mapped_column(
        String(150), nullable=True
    )
    device_model: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    report_storage_key: Mapped[Optional[str]] = mapped_column(
        String(512), unique=True, nullable=True
    )
    report_original_filename: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )
    report_mime_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    report_file_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    clinician_observations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinician_observations_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    clinician_observations_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    record_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=ClinicalMediaStatus.UPLOADED.value,
        server_default=ClinicalMediaStatus.UPLOADED.value,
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
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_user_id])
    clinician_observations_author = relationship(
        "User", foreign_keys=[clinician_observations_by_user_id]
    )
    encounter = relationship("EyeMedicalEncounter", foreign_keys=[encounter_id])


class VisionTest(Base):
    """Structured clinician-recorded visual acuity & vision test measurement record."""

    __tablename__ = "vision_tests"
    __table_args__ = (
        CheckConstraint(
            "test_type IN ('DISTANCE_VISUAL_ACUITY', 'NEAR_VISUAL_ACUITY', 'CORRECTED_VISUAL_ACUITY', 'UNCORRECTED_VISUAL_ACUITY', 'OTHER')",
            name="ck_vision_tests_type_valid",
        ),
        CheckConstraint(
            "record_status IN ('DRAFT', 'FINALIZED', 'AMENDED')",
            name="ck_vision_tests_status_valid",
        ),
        Index(
            "ix_vision_tests_patient_test_date",
            "patient_user_id",
            "test_date",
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
    recorded_by_user_id: Mapped[uuid.UUID] = mapped_column(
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
    test_type: Mapped[str] = mapped_column(String(50), nullable=False)
    test_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    right_eye_result: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    left_eye_result: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    right_eye_corrected_result: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    left_eye_corrected_result: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    right_eye_method: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    left_eye_method: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    right_eye_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    left_eye_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    test_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinician_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    record_status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default=VisionTestStatus.DRAFT.value,
        server_default=VisionTestStatus.DRAFT.value,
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
    recorded_by = relationship("User", foreign_keys=[recorded_by_user_id])
    encounter = relationship("EyeMedicalEncounter", foreign_keys=[encounter_id])
