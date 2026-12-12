from datetime import date, datetime, time
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.appointment import (
    ALLOWED_SLOT_DURATIONS,
    AppointmentStatus,
    AppointmentType,
    AvailabilityExceptionType,
    ConsultationStatus,
    NotificationType,
    RescheduleRequestStatus,
)


def _clean_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def _clean_required(value: str, *, field_label: str, min_len: int = 3) -> str:
    cleaned = " ".join(value.split())
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} must be at least {min_len} characters.")
    return cleaned


class DoctorAvailabilityCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekday: int = Field(..., ge=0, le=6)
    start_time: time
    end_time: time
    slot_duration_minutes: int = Field(default=30)
    is_active: bool = True

    @field_validator("slot_duration_minutes")
    @classmethod
    def validate_slot_duration(cls, value: int) -> int:
        if value not in ALLOWED_SLOT_DURATIONS:
            raise ValueError("Slot duration must be 15, 20, 30, 45, or 60 minutes.")
        return value

    @model_validator(mode="after")
    def validate_time_order(self) -> "DoctorAvailabilityCreateRequest":
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time.")
        return self


class DoctorAvailabilityUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    slot_duration_minutes: Optional[int] = None
    is_active: Optional[bool] = None

    @field_validator("slot_duration_minutes")
    @classmethod
    def validate_slot_duration(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and value not in ALLOWED_SLOT_DURATIONS:
            raise ValueError("Slot duration must be 15, 20, 30, 45, or 60 minutes.")
        return value


class DoctorAvailabilityExceptionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exception_date: date
    exception_type: AvailabilityExceptionType
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_exception_times(self) -> "DoctorAvailabilityExceptionCreateRequest":
        if self.exception_type != AvailabilityExceptionType.UNAVAILABLE_ALL_DAY:
            if self.start_time is None or self.end_time is None:
                raise ValueError(
                    "Start time and end time are required for period exceptions."
                )
            if self.end_time <= self.start_time:
                raise ValueError("End time must be after start time.")
        return self


class DoctorAvailabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doctor_user_id: UUID
    weekday: int
    start_time: time
    end_time: time
    slot_duration_minutes: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DoctorAvailabilityExceptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doctor_user_id: UUID
    exception_date: date
    exception_type: AvailabilityExceptionType
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DoctorScheduleData(BaseModel):
    doctor_user_id: UUID
    app_timezone: str
    availabilities: list[DoctorAvailabilityResponse]
    exceptions: list[DoctorAvailabilityExceptionResponse]


class AvailableSlotItem(BaseModel):
    start_datetime: datetime
    end_datetime: datetime
    local_date: date
    local_start_time: str
    local_end_time: str
    duration_minutes: int
    timezone: str


class DoctorSlotsResponse(BaseModel):
    doctor_user_id: UUID
    doctor_name: str
    specialization: Optional[str] = None
    app_timezone: str
    slots: list[AvailableSlotItem]
    total: int


class AppointmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doctor_user_id: UUID
    start_datetime: datetime
    appointment_type: AppointmentType
    appointment_reason: str = Field(..., min_length=3, max_length=500)
    patient_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("appointment_reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return _clean_required(value, field_label="Appointment reason", min_len=3)

    @field_validator("patient_notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class AppointmentRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rejection_reason: str = Field(..., min_length=3, max_length=1000)

    @field_validator("rejection_reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return _clean_required(value, field_label="Rejection reason", min_len=3)


class AppointmentCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cancellation_reason: str = Field(..., min_length=3, max_length=1000)

    @field_validator("cancellation_reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return _clean_required(value, field_label="Cancellation reason", min_len=3)


class RescheduleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposed_start_datetime: datetime
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return _clean_required(value, field_label="Reschedule reason", min_len=3)


class RescheduleReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("decision_notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class AppointmentRescheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    appointment_id: UUID
    requested_by_user_id: UUID
    requested_by_name: str
    requested_by_role: str
    proposed_start_datetime: datetime
    proposed_end_datetime: datetime
    local_proposed_date: date
    local_proposed_start_time: str
    local_proposed_end_time: str
    reason: str
    request_status: RescheduleRequestStatus
    reviewed_by_user_id: Optional[UUID] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class ConsultationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consultation_notes: Optional[str] = Field(default=None, max_length=5000)
    consultation_summary: Optional[str] = Field(default=None, max_length=5000)
    patient_instructions: Optional[str] = Field(default=None, max_length=3000)
    follow_up_recommended: Optional[bool] = None

    @field_validator("consultation_notes", "consultation_summary", "patient_instructions")
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class ConsultationCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consultation_summary: str = Field(..., min_length=5, max_length=5000)
    patient_instructions: Optional[str] = Field(default=None, max_length=3000)
    consultation_notes: Optional[str] = Field(default=None, max_length=5000)
    follow_up_recommended: bool = False

    @field_validator("consultation_summary")
    @classmethod
    def clean_summary(cls, value: str) -> str:
        return _clean_required(value, field_label="Consultation summary", min_len=5)

    @field_validator("patient_instructions", "consultation_notes")
    @classmethod
    def clean_opt(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class ConsultationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    appointment_id: UUID
    patient_user_id: UUID
    patient_name: str
    doctor_user_id: UUID
    doctor_name: str
    consultation_started_at: datetime
    consultation_completed_at: Optional[datetime] = None
    consultation_status: ConsultationStatus
    consultation_notes: Optional[str] = None
    consultation_summary: Optional[str] = None
    patient_instructions: Optional[str] = None
    follow_up_recommended: bool
    created_at: datetime
    updated_at: datetime


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    patient_name: str
    doctor_user_id: UUID
    doctor_name: str
    doctor_specialization: Optional[str] = None
    clinic_name: Optional[str] = None
    appointment_date: date
    start_datetime: datetime
    end_datetime: datetime
    local_start_time: str
    local_end_time: str
    app_timezone: str
    appointment_type: AppointmentType
    appointment_reason: str
    patient_notes: Optional[str] = None
    status: AppointmentStatus
    rejection_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    requested_at: datetime
    confirmed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    has_pending_reschedule: bool = False
    consultation_status: Optional[ConsultationStatus] = None
    reschedule_requests: list[AppointmentRescheduleResponse] = Field(default_factory=list)
    consultation: Optional[ConsultationResponse] = None


class AppointmentListData(BaseModel):
    app_timezone: str
    appointments: list[AppointmentResponse]
    total: int


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    notification_type: NotificationType
    title: str
    message: str
    related_appointment_id: Optional[UUID] = None
    is_read: bool
    created_at: datetime
    read_at: Optional[datetime] = None


class NotificationListData(BaseModel):
    notifications: list[NotificationResponse]
    total: int
    unread_count: int


class UnreadNotificationCountData(BaseModel):
    unread_count: int


class AdminDoctorAppointmentStat(BaseModel):
    doctor_user_id: UUID
    doctor_name: str
    specialization: Optional[str] = None
    total_appointments: int
    pending_count: int
    confirmed_count: int
    completed_count: int
    cancelled_count: int


class AdminAppointmentOverviewData(BaseModel):
    app_timezone: str
    today_date: date
    total_appointments: int
    pending_count: int
    confirmed_count: int
    completed_count: int
    cancelled_count: int
    rejected_count: int
    reschedule_requested_count: int
    no_show_count: int
    today_appointments_count: int
    doctor_statistics: list[AdminDoctorAppointmentStat]
