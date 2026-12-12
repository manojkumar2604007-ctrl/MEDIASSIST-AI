from datetime import date, datetime, time
from enum import StrEnum
from typing import Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

ALLOWED_SLOT_DURATIONS = (15, 20, 30, 45, 60)


class AvailabilityExceptionType(StrEnum):
    UNAVAILABLE_ALL_DAY = "UNAVAILABLE_ALL_DAY"
    UNAVAILABLE_PERIOD = "UNAVAILABLE_PERIOD"
    EXTRA_AVAILABLE_PERIOD = "EXTRA_AVAILABLE_PERIOD"


class AppointmentType(StrEnum):
    INITIAL_CONSULTATION = "INITIAL_CONSULTATION"
    FOLLOW_UP = "FOLLOW_UP"
    EYE_EXAMINATION = "EYE_EXAMINATION"
    REPORT_REVIEW = "REPORT_REVIEW"
    OTHER = "OTHER"


class AppointmentStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    RESCHEDULE_REQUESTED = "RESCHEDULE_REQUESTED"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"


class RescheduleRequestStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class ConsultationStatus(StrEnum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class NotificationType(StrEnum):
    APPOINTMENT_REQUESTED = "APPOINTMENT_REQUESTED"
    APPOINTMENT_CONFIRMED = "APPOINTMENT_CONFIRMED"
    APPOINTMENT_REJECTED = "APPOINTMENT_REJECTED"
    APPOINTMENT_CANCELLED = "APPOINTMENT_CANCELLED"
    RESCHEDULE_REQUESTED = "RESCHEDULE_REQUESTED"
    RESCHEDULE_APPROVED = "RESCHEDULE_APPROVED"
    RESCHEDULE_REJECTED = "RESCHEDULE_REJECTED"
    CONSULTATION_COMPLETED = "CONSULTATION_COMPLETED"
    APPOINTMENT_REMINDER = "APPOINTMENT_REMINDER"


class DoctorAvailability(Base):
    """Recurring weekly availability schedule windows configured by verified doctors."""

    __tablename__ = "doctor_availability"
    __table_args__ = (
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_doctor_availability_weekday"),
        CheckConstraint("end_time > start_time", name="ck_doctor_availability_time_range"),
        CheckConstraint(
            "slot_duration_minutes IN (15, 20, 30, 45, 60)",
            name="ck_doctor_availability_slot_duration",
        ),
        Index(
            "ix_doctor_availability_doctor_weekday_active",
            "doctor_user_id",
            "weekday",
            "is_active",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    doctor = relationship("User", foreign_keys=[doctor_user_id])


class DoctorAvailabilityException(Base):
    """Date-specific overrides: all-day unavailability, break periods, or extra temporary hours."""

    __tablename__ = "doctor_availability_exceptions"
    __table_args__ = (
        CheckConstraint(
            "exception_type IN ('UNAVAILABLE_ALL_DAY', 'UNAVAILABLE_PERIOD', 'EXTRA_AVAILABLE_PERIOD')",
            name="ck_doctor_availability_exceptions_type",
        ),
        CheckConstraint(
            "(exception_type = 'UNAVAILABLE_ALL_DAY') OR (start_time IS NOT NULL AND end_time IS NOT NULL AND end_time > start_time)",
            name="ck_doctor_availability_exceptions_period",
        ),
        Index(
            "ix_doctor_availability_exceptions_doctor_date",
            "doctor_user_id",
            "exception_date",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doctor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    exception_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    exception_type: Mapped[str] = mapped_column(String(40), nullable=False)
    start_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    end_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    doctor = relationship("User", foreign_keys=[doctor_user_id])


class Appointment(Base):
    """Patient-doctor eye-care appointment with transactional slot reservation."""

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            "end_datetime > start_datetime",
            name="ck_appointments_time_order",
        ),
        CheckConstraint(
            "appointment_type IN ('INITIAL_CONSULTATION', 'FOLLOW_UP', 'EYE_EXAMINATION', 'REPORT_REVIEW', 'OTHER')",
            name="ck_appointments_type_valid",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'REJECTED', 'CANCELLED', 'RESCHEDULE_REQUESTED', 'COMPLETED', 'NO_SHOW')",
            name="ck_appointments_status_valid",
        ),
        Index(
            "ix_appointments_doctor_start",
            "doctor_user_id",
            "start_datetime",
        ),
        Index(
            "ix_appointments_patient_start",
            "patient_user_id",
            "start_datetime",
        ),
        Index(
            "uq_appointments_doctor_active_slot",
            "doctor_user_id",
            "start_datetime",
            unique=True,
            postgresql_where=text("status IN ('PENDING', 'CONFIRMED', 'RESCHEDULE_REQUESTED')"),
            sqlite_where=text("status IN ('PENDING', 'CONFIRMED', 'RESCHEDULE_REQUESTED')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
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
    appointment_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    start_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(40), nullable=False)
    appointment_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    patient_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default=AppointmentStatus.PENDING.value
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    patient = relationship("User", foreign_keys=[patient_user_id])
    doctor = relationship("User", foreign_keys=[doctor_user_id])
    reschedule_requests = relationship(
        "AppointmentRescheduleRequest",
        back_populates="appointment",
        cascade="all, delete-orphan",
        order_by="AppointmentRescheduleRequest.created_at.desc()",
    )
    consultation = relationship(
        "Consultation",
        back_populates="appointment",
        cascade="all, delete-orphan",
        uselist=False,
    )


class AppointmentRescheduleRequest(Base):
    """Request-based appointment rescheduling history preserving original schedule until approved."""

    __tablename__ = "appointment_reschedule_requests"
    __table_args__ = (
        CheckConstraint(
            "proposed_end_datetime > proposed_start_datetime",
            name="ck_reschedule_requests_time_order",
        ),
        CheckConstraint(
            "request_status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="ck_reschedule_requests_status_valid",
        ),
        Index(
            "ix_reschedule_requests_appointment_status",
            "appointment_id",
            "request_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("appointments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    proposed_start_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    proposed_end_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    request_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default=RescheduleRequestStatus.PENDING.value
    )
    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    appointment = relationship("Appointment", back_populates="reschedule_requests")
    requested_by = relationship("User", foreign_keys=[requested_by_user_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_user_id])


class Consultation(Base):
    """Lightweight appointment consultation summary and clinician notes."""

    __tablename__ = "consultations"
    __table_args__ = (
        CheckConstraint(
            "consultation_status IN ('IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_consultations_status_valid",
        ),
        Index("ix_consultations_doctor_created", "doctor_user_id", "created_at"),
        Index("ix_consultations_patient_created", "patient_user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("appointments.id", ondelete="CASCADE"),
        unique=True,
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
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    consultation_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    consultation_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consultation_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default=ConsultationStatus.IN_PROGRESS.value
    )
    consultation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consultation_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    patient_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    follow_up_recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    appointment = relationship("Appointment", back_populates="consultation")
    patient = relationship("User", foreign_keys=[patient_user_id])
    doctor = relationship("User", foreign_keys=[doctor_user_id])


class Notification(Base):
    """Database-backed in-app notifications scoped strictly to recipient user."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "notification_type IN ('APPOINTMENT_REQUESTED', 'APPOINTMENT_CONFIRMED', 'APPOINTMENT_REJECTED', 'APPOINTMENT_CANCELLED', 'RESCHEDULE_REQUESTED', 'RESCHEDULE_APPROVED', 'RESCHEDULE_REJECTED', 'CONSULTATION_COMPLETED', 'APPOINTMENT_REMINDER')",
            name="ck_notifications_type_valid",
        ),
        Index("ix_notifications_user_read_created", "user_id", "is_read", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    notification_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User", foreign_keys=[user_id])
    related_appointment = relationship("Appointment", foreign_keys=[related_appointment_id])
