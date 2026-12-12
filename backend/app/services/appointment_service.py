from contextlib import contextmanager
from datetime import date, datetime, time, timedelta, timezone
from threading import Lock
from typing import Iterator, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.models.appointment import (
    Appointment,
    AppointmentRescheduleRequest,
    AppointmentStatus,
    AvailabilityExceptionType,
    Consultation,
    ConsultationStatus,
    DoctorAvailability,
    DoctorAvailabilityException,
    NotificationType,
    RescheduleRequestStatus,
)
from app.models.audit_log import AuditEventType
from app.models.doctor_auth_profile import DoctorVerificationStatus
from app.models.user import AccountStatus, User, UserRole
from app.repositories.appointment_repository import AppointmentRepository
from app.schemas.appointment import (
    AdminAppointmentOverviewData,
    AdminDoctorAppointmentStat,
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentListData,
    AppointmentRejectRequest,
    AppointmentRescheduleResponse,
    AppointmentResponse,
    AvailableSlotItem,
    ConsultationCompleteRequest,
    ConsultationResponse,
    ConsultationUpdateRequest,
    DoctorAvailabilityCreateRequest,
    DoctorAvailabilityExceptionCreateRequest,
    DoctorAvailabilityExceptionResponse,
    DoctorAvailabilityResponse,
    DoctorAvailabilityUpdateRequest,
    DoctorScheduleData,
    DoctorSlotsResponse,
    RescheduleCreateRequest,
    RescheduleReviewRequest,
)
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService

appointment_booking_rate_limiter = SlidingWindowRateLimiter()
_doctor_locks_guard = Lock()
_doctor_locks: dict[UUID, Lock] = {}


@contextmanager
def _doctor_booking_lock(
    doctor_user_id: UUID,
    *,
    db: Session,
    is_postgres: bool,
) -> Iterator[None]:
    """Serialize booking, confirm, and reschedule writes per doctor across threads/connections."""
    with _doctor_locks_guard:
        lock = _doctor_locks.setdefault(doctor_user_id, Lock())
    with lock:
        if is_postgres:
            db.execute(
                select(User.id).where(User.id == doctor_user_id).with_for_update()
            ).scalar_one_or_none()
        yield


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize both naive SQLite timestamps and aware timestamps to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_app_tz(settings: Settings) -> ZoneInfo:
    try:
        return ZoneInfo(settings.APP_TIMEZONE)
    except Exception:
        return ZoneInfo("Asia/Kolkata")


def _to_local_parts(dt_utc: datetime, tz: ZoneInfo) -> tuple[date, str]:
    local_dt = _ensure_utc(dt_utc).astimezone(tz)
    return local_dt.date(), local_dt.strftime("%H:%M")


def _times_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    return start_a < end_b and end_a > start_b


def _to_availability_response(item: DoctorAvailability) -> DoctorAvailabilityResponse:
    return DoctorAvailabilityResponse(
        id=item.id,
        doctor_user_id=item.doctor_user_id,
        weekday=item.weekday,
        start_time=item.start_time,
        end_time=item.end_time,
        slot_duration_minutes=item.slot_duration_minutes,
        is_active=item.is_active,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _to_exception_response(
    item: DoctorAvailabilityException,
) -> DoctorAvailabilityExceptionResponse:
    return DoctorAvailabilityExceptionResponse(
        id=item.id,
        doctor_user_id=item.doctor_user_id,
        exception_date=item.exception_date,
        exception_type=AvailabilityExceptionType(item.exception_type),
        start_time=item.start_time,
        end_time=item.end_time,
        reason=item.reason,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _to_reschedule_response(
    req: AppointmentRescheduleRequest, tz: ZoneInfo
) -> AppointmentRescheduleResponse:
    prop_start = _ensure_utc(req.proposed_start_datetime)
    prop_end = _ensure_utc(req.proposed_end_datetime)
    local_date, local_start = _to_local_parts(prop_start, tz)
    _, local_end = _to_local_parts(prop_end, tz)
    return AppointmentRescheduleResponse(
        id=req.id,
        appointment_id=req.appointment_id,
        requested_by_user_id=req.requested_by_user_id,
        requested_by_name=req.requested_by.full_name
        if req.requested_by
        else "Participant",
        requested_by_role=req.requested_by.role if req.requested_by else "unknown",
        proposed_start_datetime=prop_start,
        proposed_end_datetime=prop_end,
        local_proposed_date=local_date,
        local_proposed_start_time=local_start,
        local_proposed_end_time=local_end,
        reason=req.reason,
        request_status=RescheduleRequestStatus(req.request_status),
        reviewed_by_user_id=req.reviewed_by_user_id,
        reviewed_at=_ensure_utc(req.reviewed_at) if req.reviewed_at else None,
        created_at=req.created_at,
    )


def _to_consultation_response(
    consult: Consultation, *, include_private_notes: bool
) -> ConsultationResponse:
    return ConsultationResponse(
        id=consult.id,
        appointment_id=consult.appointment_id,
        patient_user_id=consult.patient_user_id,
        patient_name=consult.patient.full_name if consult.patient else "Patient",
        doctor_user_id=consult.doctor_user_id,
        doctor_name=consult.doctor.full_name if consult.doctor else "Doctor",
        consultation_started_at=_ensure_utc(consult.consultation_started_at),
        consultation_completed_at=(
            _ensure_utc(consult.consultation_completed_at)
            if consult.consultation_completed_at
            else None
        ),
        consultation_status=ConsultationStatus(consult.consultation_status),
        consultation_notes=consult.consultation_notes
        if include_private_notes
        else None,
        consultation_summary=consult.consultation_summary,
        patient_instructions=consult.patient_instructions,
        follow_up_recommended=consult.follow_up_recommended,
        created_at=consult.created_at,
        updated_at=consult.updated_at,
    )


def _to_appointment_response(
    appt: Appointment,
    *,
    tz: ZoneInfo,
    tz_name: str,
    include_private_notes: bool,
) -> AppointmentResponse:
    start_utc = _ensure_utc(appt.start_datetime)
    end_utc = _ensure_utc(appt.end_datetime)
    local_date, local_start = _to_local_parts(start_utc, tz)
    _, local_end = _to_local_parts(end_utc, tz)
    doc_profile = appt.doctor.doctor_profile if appt.doctor else None

    reschedule_items = [
        _to_reschedule_response(r, tz)
        for r in sorted(
            appt.reschedule_requests,
            key=lambda x: (
                x.request_status == RescheduleRequestStatus.PENDING.value,
                x.created_at,
            ),
            reverse=True,
        )
    ]
    has_pending = any(
        r.request_status == RescheduleRequestStatus.PENDING
        for r in reschedule_items
    )

    consult_resp = (
        _to_consultation_response(
            appt.consultation, include_private_notes=include_private_notes
        )
        if appt.consultation is not None
        else None
    )

    return AppointmentResponse(
        id=appt.id,
        patient_user_id=appt.patient_user_id,
        patient_name=appt.patient.full_name if appt.patient else "Patient",
        doctor_user_id=appt.doctor_user_id,
        doctor_name=appt.doctor.full_name if appt.doctor else "Doctor",
        doctor_specialization=doc_profile.specialization if doc_profile else None,
        clinic_name=doc_profile.clinic_name if doc_profile else None,
        appointment_date=local_date,
        start_datetime=start_utc,
        end_datetime=end_utc,
        local_start_time=local_start,
        local_end_time=local_end,
        app_timezone=tz_name,
        appointment_type=appt.appointment_type,  # type: ignore[arg-type]
        appointment_reason=appt.appointment_reason,
        patient_notes=appt.patient_notes,
        status=AppointmentStatus(appt.status),
        rejection_reason=appt.rejection_reason,
        cancellation_reason=appt.cancellation_reason,
        requested_at=_ensure_utc(appt.requested_at),
        confirmed_at=_ensure_utc(appt.confirmed_at) if appt.confirmed_at else None,
        cancelled_at=_ensure_utc(appt.cancelled_at) if appt.cancelled_at else None,
        completed_at=_ensure_utc(appt.completed_at) if appt.completed_at else None,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
        has_pending_reschedule=has_pending,
        consultation_status=consult_resp.consultation_status if consult_resp else None,
        reschedule_requests=reschedule_items,
        consultation=consult_resp,
    )


class AppointmentService:
    """Authoritative Phase 10 scheduling, booking, rescheduling, and consultation service."""

    def __init__(
        self,
        db: Session,
        *,
        settings: Optional[Settings] = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = AppointmentRepository(db)
        self.audit = AuditService(db)
        self.notifications = NotificationService(db)
        self.tz = _get_app_tz(self.settings)

    # ------------------------------------------------------------------
    # Guards
    # ------------------------------------------------------------------
    def _record_denied(
        self,
        *,
        actor_user_id: UUID,
        target_user_id: Optional[UUID],
        resource_type: str,
        resource_id: Optional[str],
        reason: str,
    ) -> None:
        self.audit.record(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            event_type=AuditEventType.APPOINTMENT_ACCESS_DENIED,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata={"reason": reason},
        )
        self.db.commit()

    def _ensure_verified_active_doctor(
        self, doctor_user: Optional[User], *, actor_for_audit: User, resource_id: Optional[str] = None
    ) -> User:
        if (
            doctor_user is None
            or not doctor_user.is_active
            or doctor_user.account_status != AccountStatus.ACTIVE.value
            or doctor_user.role != UserRole.DOCTOR.value
            or doctor_user.doctor_auth_profile is None
            or doctor_user.doctor_auth_profile.verification_status
            != DoctorVerificationStatus.VERIFIED.value
        ):
            self._record_denied(
                actor_user_id=actor_for_audit.id,
                target_user_id=doctor_user.id if doctor_user else None,
                resource_type="doctor_appointment",
                resource_id=resource_id,
                reason="Verified active doctor account is required.",
            )
            raise AppError(
                message="Only verified active ophthalmologists/optometrists can participate in appointments.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="DOCTOR_VERIFICATION_REQUIRED",
            )
        return doctor_user

    def _get_appointment_or_404(self, appointment_id: UUID) -> Appointment:
        appt = self.repo.get_appointment_by_id(appointment_id)
        if appt is None:
            raise AppError(
                message="Appointment not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="APPOINTMENT_NOT_FOUND",
            )
        return appt

    def _authorize_participant(
        self,
        *,
        current_user: User,
        appt: Appointment,
        resource_type: str = "appointment",
    ) -> None:
        if current_user.role == UserRole.ADMIN.value:
            self._record_denied(
                actor_user_id=current_user.id,
                target_user_id=appt.patient_user_id,
                resource_type=resource_type,
                resource_id=str(appt.id),
                reason="Administrators cannot access private appointment consultation details.",
            )
            raise AppError(
                message="Administrators use operational metrics rather than private clinical appointment details.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="CLINICAL_ACCESS_DENIED",
            )
        if current_user.id not in {appt.patient_user_id, appt.doctor_user_id}:
            self._record_denied(
                actor_user_id=current_user.id,
                target_user_id=appt.patient_user_id,
                resource_type=resource_type,
                resource_id=str(appt.id),
                reason="User is not a participant in this appointment.",
            )
            raise AppError(
                message="You are not authorized to access this appointment.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )

    # ------------------------------------------------------------------
    # Doctor Availability Management
    # ------------------------------------------------------------------
    def _ensure_no_schedule_overlap(
        self,
        *,
        doctor_user_id: UUID,
        weekday: int,
        start_time_val: time,
        end_time_val: time,
        exclude_id: Optional[UUID] = None,
    ) -> None:
        existing = self.repo.list_doctor_availabilities(
            doctor_user_id, active_only=True
        )
        for item in existing:
            if exclude_id is not None and item.id == exclude_id:
                continue
            if item.weekday == weekday and _times_overlap(
                start_time_val, end_time_val, item.start_time, item.end_time
            ):
                raise AppError(
                    message="Availability period overlaps with an existing active schedule window on this weekday.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="AVAILABILITY_OVERLAP",
                )

    def create_availability(
        self, *, doctor_user: User, payload: DoctorAvailabilityCreateRequest
    ) -> DoctorAvailabilityResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        if payload.is_active:
            self._ensure_no_schedule_overlap(
                doctor_user_id=doctor_user.id,
                weekday=payload.weekday,
                start_time_val=payload.start_time,
                end_time_val=payload.end_time,
            )

        item = DoctorAvailability(
            doctor_user_id=doctor_user.id,
            weekday=payload.weekday,
            start_time=payload.start_time,
            end_time=payload.end_time,
            slot_duration_minutes=payload.slot_duration_minutes,
            is_active=payload.is_active,
        )
        self.repo.create_availability(item)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.DOCTOR_AVAILABILITY_CREATED,
            resource_type="doctor_availability",
            resource_id=str(item.id),
            metadata={"weekday": payload.weekday},
        )
        self.db.commit()
        self.db.refresh(item)
        return _to_availability_response(item)

    def get_my_schedule(self, *, doctor_user: User) -> DoctorScheduleData:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        avails = self.repo.list_doctor_availabilities(doctor_user.id)
        exceptions = self.repo.list_doctor_exceptions(doctor_user.id)
        return DoctorScheduleData(
            doctor_user_id=doctor_user.id,
            app_timezone=self.settings.APP_TIMEZONE,
            availabilities=[_to_availability_response(a) for a in avails],
            exceptions=[_to_exception_response(e) for e in exceptions],
        )

    def update_availability(
        self,
        *,
        doctor_user: User,
        availability_id: UUID,
        payload: DoctorAvailabilityUpdateRequest,
    ) -> DoctorAvailabilityResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        item = self.repo.get_availability_by_id(availability_id)
        if item is None:
            raise AppError(
                message="Availability schedule entry not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="AVAILABILITY_NOT_FOUND",
            )
        if item.doctor_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=item.doctor_user_id,
                resource_type="doctor_availability",
                resource_id=str(item.id),
                reason="Cannot modify another doctor's availability schedule.",
            )
            raise AppError(
                message="You can only modify your own availability schedule.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )

        new_weekday = payload.weekday if payload.weekday is not None else item.weekday
        new_start = payload.start_time if payload.start_time is not None else item.start_time
        new_end = payload.end_time if payload.end_time is not None else item.end_time
        new_active = payload.is_active if payload.is_active is not None else item.is_active

        if new_end <= new_start:
            raise AppError(
                message="End time must be after start time.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_TIME_RANGE",
            )
        if new_active:
            self._ensure_no_schedule_overlap(
                doctor_user_id=doctor_user.id,
                weekday=new_weekday,
                start_time_val=new_start,
                end_time_val=new_end,
                exclude_id=item.id,
            )

        item.weekday = new_weekday
        item.start_time = new_start
        item.end_time = new_end
        if payload.slot_duration_minutes is not None:
            item.slot_duration_minutes = payload.slot_duration_minutes
        item.is_active = new_active

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.DOCTOR_AVAILABILITY_UPDATED,
            resource_type="doctor_availability",
            resource_id=str(item.id),
        )
        self.db.commit()
        self.db.refresh(item)
        return _to_availability_response(item)

    def delete_availability(
        self, *, doctor_user: User, availability_id: UUID
    ) -> None:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        item = self.repo.get_availability_by_id(availability_id)
        if item is None:
            raise AppError(
                message="Availability schedule entry not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="AVAILABILITY_NOT_FOUND",
            )
        if item.doctor_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=item.doctor_user_id,
                resource_type="doctor_availability",
                resource_id=str(item.id),
                reason="Cannot delete another doctor's availability schedule.",
            )
            raise AppError(
                message="You can only delete your own availability schedule.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        self.repo.delete_availability(item)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.DOCTOR_AVAILABILITY_DELETED,
            resource_type="doctor_availability",
            resource_id=str(availability_id),
        )
        self.db.commit()

    def create_exception(
        self, *, doctor_user: User, payload: DoctorAvailabilityExceptionCreateRequest
    ) -> DoctorAvailabilityExceptionResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        existing = self.repo.list_doctor_exceptions(
            doctor_user.id,
            start_date=payload.exception_date,
            end_date=payload.exception_date,
        )
        for ex in existing:
            if (
                ex.exception_type == AvailabilityExceptionType.UNAVAILABLE_ALL_DAY.value
                and payload.exception_type == AvailabilityExceptionType.UNAVAILABLE_ALL_DAY
            ):
                raise AppError(
                    message="All-day unavailability is already set for this date.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="DUPLICATE_EXCEPTION",
                )
            if (
                ex.exception_type == payload.exception_type.value
                and ex.start_time is not None
                and ex.end_time is not None
                and payload.start_time is not None
                and payload.end_time is not None
                and _times_overlap(
                    payload.start_time, payload.end_time, ex.start_time, ex.end_time
                )
            ):
                raise AppError(
                    message="Overlapping schedule exception already exists on this date.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="EXCEPTION_OVERLAP",
                )

        item = DoctorAvailabilityException(
            doctor_user_id=doctor_user.id,
            exception_date=payload.exception_date,
            exception_type=payload.exception_type.value,
            start_time=None
            if payload.exception_type == AvailabilityExceptionType.UNAVAILABLE_ALL_DAY
            else payload.start_time,
            end_time=None
            if payload.exception_type == AvailabilityExceptionType.UNAVAILABLE_ALL_DAY
            else payload.end_time,
            reason=payload.reason,
        )
        self.repo.create_exception(item)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.DOCTOR_AVAILABILITY_UPDATED,
            resource_type="doctor_availability_exception",
            resource_id=str(item.id),
            metadata={"exception_date": payload.exception_date.isoformat()},
        )
        self.db.commit()
        self.db.refresh(item)
        return _to_exception_response(item)

    def delete_exception(self, *, doctor_user: User, exception_id: UUID) -> None:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        item = self.repo.get_exception_by_id(exception_id)
        if item is None:
            raise AppError(
                message="Schedule exception not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="EXCEPTION_NOT_FOUND",
            )
        if item.doctor_user_id != doctor_user.id:
            raise AppError(
                message="You can only remove your own schedule exceptions.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        self.repo.delete_exception(item)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=doctor_user.id,
            event_type=AuditEventType.DOCTOR_AVAILABILITY_DELETED,
            resource_type="doctor_availability_exception",
            resource_id=str(exception_id),
        )
        self.db.commit()

    # ------------------------------------------------------------------
    # Slot Generation (Backend Source of Truth)
    # ------------------------------------------------------------------
    def _generate_slots_for_doctor_range(
        self,
        *,
        doctor_user_id: UUID,
        start_date_local: date,
        end_date_local: date,
        exclude_appointment_id: Optional[UUID] = None,
    ) -> list[AvailableSlotItem]:
        avails = self.repo.list_doctor_availabilities(doctor_user_id, active_only=True)
        exceptions = self.repo.list_doctor_exceptions(
            doctor_user_id, start_date=start_date_local, end_date=end_date_local
        )

        # Fetch all active bookings overlapping range in UTC
        range_start_utc = datetime.combine(
            start_date_local, time.min, tzinfo=self.tz
        ).astimezone(timezone.utc)
        range_end_utc = datetime.combine(
            end_date_local + timedelta(days=1), time.min, tzinfo=self.tz
        ).astimezone(timezone.utc)
        active_appts = self.repo.find_doctor_active_overlapping_appointments(
            doctor_user_id=doctor_user_id,
            window_start=range_start_utc,
            window_end=range_end_utc,
            exclude_appointment_id=exclude_appointment_id,
        )

        now_utc = _utc_now()
        slots: list[AvailableSlotItem] = []
        seen_starts: set[datetime] = set()

        cur_day = start_date_local
        while cur_day <= end_date_local:
            day_exceptions = [e for e in exceptions if e.exception_date == cur_day]
            all_day_blocked = any(
                e.exception_type == AvailabilityExceptionType.UNAVAILABLE_ALL_DAY.value
                for e in day_exceptions
            )
            blocked_periods = [
                (e.start_time, e.end_time)
                for e in day_exceptions
                if e.exception_type == AvailabilityExceptionType.UNAVAILABLE_PERIOD.value
                and e.start_time is not None
                and e.end_time is not None
            ]
            extra_periods = [
                (
                    e.start_time,
                    e.end_time,
                    self.settings.DEFAULT_APPOINTMENT_DURATION_MINUTES,
                )
                for e in day_exceptions
                if e.exception_type == AvailabilityExceptionType.EXTRA_AVAILABLE_PERIOD.value
                and e.start_time is not None
                and e.end_time is not None
            ]

            candidate_windows: list[tuple[time, time, int]] = []
            if not all_day_blocked:
                weekday_idx = cur_day.weekday()
                for avail in avails:
                    if avail.weekday == weekday_idx:
                        candidate_windows.append(
                            (avail.start_time, avail.end_time, avail.slot_duration_minutes)
                        )
            candidate_windows.extend(extra_periods)

            for win_start, win_end, duration_min in sorted(
                candidate_windows, key=lambda w: w[0]
            ):
                local_cursor = datetime.combine(cur_day, win_start, tzinfo=self.tz)
                local_limit = datetime.combine(cur_day, win_end, tzinfo=self.tz)
                step = timedelta(minutes=duration_min)

                while local_cursor + step <= local_limit:
                    slot_local_end = local_cursor + step
                    slot_start_time = local_cursor.time()
                    slot_end_time = slot_local_end.time()

                    # Respect break / UNAVAILABLE_PERIOD overrides
                    overlaps_break = any(
                        _times_overlap(slot_start_time, slot_end_time, b_start, b_end)
                        for b_start, b_end in blocked_periods
                    )
                    if not overlaps_break:
                        slot_start_utc = local_cursor.astimezone(timezone.utc)
                        slot_end_utc = slot_local_end.astimezone(timezone.utc)

                        if (
                            slot_start_utc > now_utc
                            and slot_start_utc not in seen_starts
                        ):
                            booked = any(
                                _ensure_utc(a.start_datetime) < slot_end_utc
                                and _ensure_utc(a.end_datetime) > slot_start_utc
                                for a in active_appts
                            )
                            if not booked:
                                seen_starts.add(slot_start_utc)
                                slots.append(
                                    AvailableSlotItem(
                                        start_datetime=slot_start_utc,
                                        end_datetime=slot_end_utc,
                                        local_date=cur_day,
                                        local_start_time=slot_start_time.strftime("%H:%M"),
                                        local_end_time=slot_end_time.strftime("%H:%M"),
                                        duration_minutes=duration_min,
                                        timezone=self.settings.APP_TIMEZONE,
                                    )
                                )
                    local_cursor = slot_local_end

            cur_day += timedelta(days=1)

        slots.sort(key=lambda s: s.start_datetime)
        return slots

    def get_doctor_available_slots(
        self,
        *,
        requester: User,
        doctor_user_id: UUID,
        start_date_local: Optional[date] = None,
        end_date_local: Optional[date] = None,
    ) -> DoctorSlotsResponse:
        doctor = self.db.get(User, doctor_user_id)
        self._ensure_verified_active_doctor(
            doctor, actor_for_audit=requester, resource_id=str(doctor_user_id)
        )
        assert doctor is not None

        today_local = _utc_now().astimezone(self.tz).date()
        resolved_start = start_date_local or today_local
        resolved_end = end_date_local or (resolved_start + timedelta(days=14))
        if resolved_end < resolved_start:
            raise AppError(
                message="End date must be on or after start date.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_DATE_RANGE",
            )
        if (resolved_end - resolved_start).days > 31:
            raise AppError(
                message="Slot lookup window cannot exceed 31 days.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="DATE_RANGE_TOO_LARGE",
            )

        slots = self._generate_slots_for_doctor_range(
            doctor_user_id=doctor.id,
            start_date_local=resolved_start,
            end_date_local=resolved_end,
        )
        profile = doctor.doctor_profile
        return DoctorSlotsResponse(
            doctor_user_id=doctor.id,
            doctor_name=doctor.full_name,
            specialization=profile.specialization if profile else None,
            app_timezone=self.settings.APP_TIMEZONE,
            slots=slots,
            total=len(slots),
        )

    def _validate_slot_match(
        self,
        *,
        doctor_user_id: UUID,
        requested_start_utc: datetime,
        exclude_appointment_id: Optional[UUID] = None,
    ) -> AvailableSlotItem:
        if requested_start_utc <= _utc_now():
            raise AppError(
                message="Cannot book or move an appointment to a past time slot.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="PAST_SLOT_NOT_ALLOWED",
            )
        local_date = requested_start_utc.astimezone(self.tz).date()
        candidates = self._generate_slots_for_doctor_range(
            doctor_user_id=doctor_user_id,
            start_date_local=local_date,
            end_date_local=local_date,
            exclude_appointment_id=exclude_appointment_id,
        )
        for slot in candidates:
            if abs((slot.start_datetime - requested_start_utc).total_seconds()) < 1:
                return slot
        raise AppError(
            message="Selected time slot is unavailable or outside the doctor's verified schedule.",
            status_code=status.HTTP_409_CONFLICT,
            error_code="SLOT_UNAVAILABLE",
        )

    # ------------------------------------------------------------------
    # Appointment Booking
    # ------------------------------------------------------------------
    def book_appointment(
        self, *, patient_user: User, payload: AppointmentCreateRequest
    ) -> AppointmentResponse:
        rate_key = f"appt_book:{patient_user.id}"
        appointment_booking_rate_limiter.check_limit(
            rate_key,
            self.settings.APPOINTMENT_BOOKING_RATE_LIMIT_REQUESTS,
            self.settings.APPOINTMENT_BOOKING_RATE_LIMIT_WINDOW_SECONDS,
        )
        appointment_booking_rate_limiter.record_attempt(
            rate_key, self.settings.APPOINTMENT_BOOKING_RATE_LIMIT_WINDOW_SECONDS
        )

        doctor = self.db.get(User, payload.doctor_user_id)
        self._ensure_verified_active_doctor(
            doctor, actor_for_audit=patient_user, resource_id=str(payload.doctor_user_id)
        )
        assert doctor is not None

        start_utc = _ensure_utc(payload.start_datetime)

        appt = None
        try:
            with _doctor_booking_lock(
                doctor.id, db=self.db, is_postgres=self.repo.is_postgres
            ):
                matched_slot = self._validate_slot_match(
                    doctor_user_id=doctor.id,
                    requested_start_utc=start_utc,
                )

                # Acquire lock on overlapping doctor slots (row lock on PostgreSQL)
                overlapping_doc = self.repo.find_doctor_active_overlapping_appointments(
                    doctor_user_id=doctor.id,
                    window_start=matched_slot.start_datetime,
                    window_end=matched_slot.end_datetime,
                    for_update=True,
                )
                if overlapping_doc:
                    raise AppError(
                        message="This appointment slot has already been reserved.",
                        status_code=status.HTTP_409_CONFLICT,
                        error_code="SLOT_ALREADY_RESERVED",
                    )

                overlapping_patient = self.repo.find_patient_active_overlapping_with_doctor(
                    patient_user_id=patient_user.id,
                    doctor_user_id=doctor.id,
                    window_start=matched_slot.start_datetime,
                    window_end=matched_slot.end_datetime,
                )
                if overlapping_patient:
                    raise AppError(
                        message="You already have an active appointment request overlapping this slot.",
                        status_code=status.HTTP_409_CONFLICT,
                        error_code="DUPLICATE_BOOKING",
                    )

                appt = Appointment(
                    patient_user_id=patient_user.id,
                    doctor_user_id=doctor.id,
                    appointment_date=matched_slot.local_date,
                    start_datetime=matched_slot.start_datetime,
                    end_datetime=matched_slot.end_datetime,
                    appointment_type=payload.appointment_type.value,
                    appointment_reason=payload.appointment_reason,
                    patient_notes=payload.patient_notes,
                    status=AppointmentStatus.PENDING.value,
                    requested_at=_utc_now(),
                )
                self.repo.create_appointment(appt)
                self.notifications.notify(
                    user_id=doctor.id,
                    notification_type=NotificationType.APPOINTMENT_REQUESTED,
                    title="New Appointment Request",
                    message=(
                        f"{patient_user.full_name} requested an appointment on "
                        f"{matched_slot.local_date.isoformat()} at "
                        f"{matched_slot.local_start_time} ({self.settings.APP_TIMEZONE})."
                    ),
                    related_appointment_id=appt.id,
                )
                self.audit.record(
                    actor_user_id=patient_user.id,
                    target_user_id=doctor.id,
                    event_type=AuditEventType.APPOINTMENT_CREATED,
                    resource_type="appointment",
                    resource_id=str(appt.id),
                    metadata={
                        "appointment_date": matched_slot.local_date.isoformat(),
                        "appointment_type": payload.appointment_type.value,
                    },
                )
                self.db.commit()
        except AppError:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="This appointment slot was reserved by another request. Please pick another slot.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="SLOT_ALREADY_RESERVED",
            ) from exc

        loaded = self._get_appointment_or_404(appt.id)
        return _to_appointment_response(
            loaded,
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=False,
        )

    # ------------------------------------------------------------------
    # Appointment Listing & Detail
    # ------------------------------------------------------------------
    def list_patient_appointments(
        self,
        *,
        patient_user: User,
        status_filter: Optional[AppointmentStatus] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AppointmentListData:
        items = self.repo.list_appointments_for_patient(
            patient_user.id,
            status_filter=status_filter.value if status_filter else None,
            limit=limit,
            offset=offset,
        )
        return AppointmentListData(
            app_timezone=self.settings.APP_TIMEZONE,
            appointments=[
                _to_appointment_response(
                    a,
                    tz=self.tz,
                    tz_name=self.settings.APP_TIMEZONE,
                    include_private_notes=False,
                )
                for a in items
            ],
            total=len(items),
        )

    def list_doctor_appointments(
        self,
        *,
        doctor_user: User,
        status_filter: Optional[AppointmentStatus] = None,
        appointment_date: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AppointmentListData:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        items = self.repo.list_appointments_for_doctor(
            doctor_user.id,
            status_filter=status_filter.value if status_filter else None,
            appointment_date=appointment_date,
            limit=limit,
            offset=offset,
        )
        return AppointmentListData(
            app_timezone=self.settings.APP_TIMEZONE,
            appointments=[
                _to_appointment_response(
                    a,
                    tz=self.tz,
                    tz_name=self.settings.APP_TIMEZONE,
                    include_private_notes=True,
                )
                for a in items
            ],
            total=len(items),
        )

    def get_appointment_detail(
        self, *, current_user: User, appointment_id: UUID
    ) -> AppointmentResponse:
        appt = self._get_appointment_or_404(appointment_id)
        self._authorize_participant(current_user=current_user, appt=appt)
        return _to_appointment_response(
            appt,
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=(current_user.id == appt.doctor_user_id),
        )

    # ------------------------------------------------------------------
    # Confirm, Reject, Complete, No-Show, Reminder
    # ------------------------------------------------------------------
    def confirm_appointment(
        self, *, doctor_user: User, appointment_id: UUID
    ) -> AppointmentResponse:
        self._ensure_verified_active_doctor(
            doctor_user, actor_for_audit=doctor_user, resource_id=str(appointment_id)
        )
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=appt.patient_user_id,
                resource_type="appointment",
                resource_id=str(appt.id),
                reason="Only the assigned doctor can confirm this appointment.",
            )
            raise AppError(
                message="You are not authorized to confirm another doctor's appointment.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        if appt.status != AppointmentStatus.PENDING.value:
            raise AppError(
                message="Only pending appointments can be confirmed.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPOINTMENT_STATUS",
            )

        start_utc = _ensure_utc(appt.start_datetime)
        end_utc = _ensure_utc(appt.end_datetime)
        try:
            with _doctor_booking_lock(
                doctor_user.id, db=self.db, is_postgres=self.repo.is_postgres
            ):
                self.db.refresh(appt)
                if appt.status != AppointmentStatus.PENDING.value:
                    raise AppError(
                        message="Only pending appointments can be confirmed.",
                        status_code=status.HTTP_409_CONFLICT,
                        error_code="INVALID_APPOINTMENT_STATUS",
                    )
                self._validate_slot_match(
                    doctor_user_id=doctor_user.id,
                    requested_start_utc=start_utc,
                    exclude_appointment_id=appt.id,
                )
                conflicts = self.repo.find_doctor_active_overlapping_appointments(
                    doctor_user_id=doctor_user.id,
                    window_start=start_utc,
                    window_end=end_utc,
                    exclude_appointment_id=appt.id,
                    for_update=True,
                )
                if conflicts:
                    raise AppError(
                        message="Cannot confirm because another active booking overlaps this slot.",
                        status_code=status.HTTP_409_CONFLICT,
                        error_code="SLOT_CONFLICT",
                    )

                appt.status = AppointmentStatus.CONFIRMED.value
                appt.confirmed_at = _utc_now()
                self.notifications.notify(
                    user_id=appt.patient_user_id,
                    notification_type=NotificationType.APPOINTMENT_CONFIRMED,
                    title="Appointment Confirmed",
                    message=(
                        f"Dr. {doctor_user.full_name} confirmed your appointment for "
                        f"{appt.appointment_date.isoformat()} at "
                        f"{_to_local_parts(start_utc, self.tz)[1]} ({self.settings.APP_TIMEZONE})."
                    ),
                    related_appointment_id=appt.id,
                )
                self.audit.record(
                    actor_user_id=doctor_user.id,
                    target_user_id=appt.patient_user_id,
                    event_type=AuditEventType.APPOINTMENT_CONFIRMED,
                    resource_type="appointment",
                    resource_id=str(appt.id),
                )
                self.db.commit()
        except AppError:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="Cannot confirm because this slot conflicts with another reservation.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="SLOT_CONFLICT",
            ) from exc
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=True,
        )

    def reject_appointment(
        self,
        *,
        doctor_user: User,
        appointment_id: UUID,
        payload: AppointmentRejectRequest,
    ) -> AppointmentResponse:
        self._ensure_verified_active_doctor(
            doctor_user, actor_for_audit=doctor_user, resource_id=str(appointment_id)
        )
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=appt.patient_user_id,
                resource_type="appointment",
                resource_id=str(appt.id),
                reason="Only the assigned doctor can reject this appointment.",
            )
            raise AppError(
                message="You are not authorized to reject another doctor's appointment.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        if appt.status != AppointmentStatus.PENDING.value:
            raise AppError(
                message="Only pending appointments can be rejected.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPOINTMENT_STATUS",
            )

        appt.status = AppointmentStatus.REJECTED.value
        appt.rejection_reason = payload.rejection_reason
        self.notifications.notify(
            user_id=appt.patient_user_id,
            notification_type=NotificationType.APPOINTMENT_REJECTED,
            title="Appointment Request Declined",
            message=(
                f"Your appointment request for {appt.appointment_date.isoformat()} was declined: "
                f"{payload.rejection_reason}"
            ),
            related_appointment_id=appt.id,
        )
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=appt.patient_user_id,
            event_type=AuditEventType.APPOINTMENT_REJECTED,
            resource_type="appointment",
            resource_id=str(appt.id),
        )
        self.db.commit()
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=True,
        )

    def mark_appointment_completed(
        self, *, doctor_user: User, appointment_id: UUID
    ) -> AppointmentResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            raise AppError(
                message="Only the assigned doctor can mark an appointment completed.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        if appt.status not in {
            AppointmentStatus.CONFIRMED.value,
            AppointmentStatus.RESCHEDULE_REQUESTED.value,
        }:
            raise AppError(
                message="Only confirmed appointments can be marked completed.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPOINTMENT_STATUS",
            )
        appt.status = AppointmentStatus.COMPLETED.value
        appt.completed_at = _utc_now()
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=appt.patient_user_id,
            event_type=AuditEventType.CONSULTATION_COMPLETED,
            resource_type="appointment",
            resource_id=str(appt.id),
        )
        self.db.commit()
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=True,
        )

    def mark_appointment_no_show(
        self, *, doctor_user: User, appointment_id: UUID
    ) -> AppointmentResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            raise AppError(
                message="Only the assigned doctor can mark no-show.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        if appt.status != AppointmentStatus.CONFIRMED.value:
            raise AppError(
                message="Only confirmed appointments can be marked as no-show.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPOINTMENT_STATUS",
            )
        appt.status = AppointmentStatus.NO_SHOW.value
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=appt.patient_user_id,
            event_type=AuditEventType.APPOINTMENT_CANCELLED,
            resource_type="appointment",
            resource_id=str(appt.id),
            metadata={"outcome": "NO_SHOW"},
        )
        self.db.commit()
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=True,
        )

    def send_appointment_reminder(
        self, *, current_user: User, appointment_id: UUID
    ) -> AppointmentResponse:
        appt = self._get_appointment_or_404(appointment_id)
        if current_user.id != appt.doctor_user_id and current_user.role != UserRole.ADMIN.value:
            raise AppError(
                message="Only the assigned doctor or administrator can trigger an operational reminder.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        if appt.status != AppointmentStatus.CONFIRMED.value:
            raise AppError(
                message="Reminders can only be sent for confirmed appointments.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPOINTMENT_STATUS",
            )
        start_utc = _ensure_utc(appt.start_datetime)
        self.notifications.notify(
            user_id=appt.patient_user_id,
            notification_type=NotificationType.APPOINTMENT_REMINDER,
            title="Upcoming Eye Care Appointment Reminder",
            message=(
                f"Reminder: Your eye-care appointment is scheduled on "
                f"{appt.appointment_date.isoformat()} at "
                f"{_to_local_parts(start_utc, self.tz)[1]} ({self.settings.APP_TIMEZONE})."
            ),
            related_appointment_id=appt.id,
        )
        self.db.commit()
        return _to_appointment_response(
            appt,
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=(current_user.id == appt.doctor_user_id),
        )

    # ------------------------------------------------------------------
    # Cancellation Workflow
    # ------------------------------------------------------------------
    def cancel_appointment(
        self,
        *,
        current_user: User,
        appointment_id: UUID,
        payload: AppointmentCancelRequest,
    ) -> AppointmentResponse:
        appt = self._get_appointment_or_404(appointment_id)
        self._authorize_participant(current_user=current_user, appt=appt)

        if appt.status in {
            AppointmentStatus.COMPLETED.value,
            AppointmentStatus.NO_SHOW.value,
            AppointmentStatus.REJECTED.value,
            AppointmentStatus.CANCELLED.value,
        }:
            raise AppError(
                message=f"Appointments in status {appt.status} cannot be cancelled.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CANCELLATION_NOT_ALLOWED",
            )

        min_notice_hours = self.settings.APPOINTMENT_CANCELLATION_MIN_NOTICE_HOURS
        if min_notice_hours > 0 and current_user.role == UserRole.PATIENT.value:
            cutoff = _ensure_utc(appt.start_datetime) - timedelta(hours=min_notice_hours)
            if _utc_now() > cutoff:
                raise AppError(
                    message=f"Patient cancellation requires at least {min_notice_hours} hours notice.",
                    status_code=status.HTTP_409_CONFLICT,
                    error_code="CANCELLATION_WINDOW_EXPIRED",
                )

        now = _utc_now()
        appt.status = AppointmentStatus.CANCELLED.value
        appt.cancellation_reason = payload.cancellation_reason
        appt.cancelled_at = now

        # Cancel any pending reschedule requests on this appointment
        for req in appt.reschedule_requests:
            if req.request_status == RescheduleRequestStatus.PENDING.value:
                req.request_status = RescheduleRequestStatus.CANCELLED.value

        other_user_id = (
            appt.doctor_user_id
            if current_user.id == appt.patient_user_id
            else appt.patient_user_id
        )
        self.notifications.notify(
            user_id=other_user_id,
            notification_type=NotificationType.APPOINTMENT_CANCELLED,
            title="Appointment Cancelled",
            message=(
                f"{current_user.full_name} cancelled the appointment on "
                f"{appt.appointment_date.isoformat()}: {payload.cancellation_reason}"
            ),
            related_appointment_id=appt.id,
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=other_user_id,
            event_type=AuditEventType.APPOINTMENT_CANCELLED,
            resource_type="appointment",
            resource_id=str(appt.id),
        )
        self.db.commit()
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=(current_user.id == appt.doctor_user_id),
        )

    # ------------------------------------------------------------------
    # Rescheduling Workflow
    # ------------------------------------------------------------------
    def request_reschedule(
        self,
        *,
        current_user: User,
        appointment_id: UUID,
        payload: RescheduleCreateRequest,
    ) -> AppointmentResponse:
        appt = self._get_appointment_or_404(appointment_id)
        self._authorize_participant(current_user=current_user, appt=appt)
        if appt.status not in {
            AppointmentStatus.PENDING.value,
            AppointmentStatus.CONFIRMED.value,
        }:
            raise AppError(
                message=f"Rescheduling cannot be requested when appointment status is {appt.status}.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="RESCHEDULE_NOT_ALLOWED",
            )
        if any(
            r.request_status == RescheduleRequestStatus.PENDING.value
            for r in appt.reschedule_requests
        ):
            raise AppError(
                message="An unresolved reschedule request already exists for this appointment.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="PENDING_RESCHEDULE_EXISTS",
            )

        proposed_start_utc = _ensure_utc(payload.proposed_start_datetime)
        matched_slot = self._validate_slot_match(
            doctor_user_id=appt.doctor_user_id,
            requested_start_utc=proposed_start_utc,
            exclude_appointment_id=appt.id,
        )
        # Prevent conflicting pending reschedule requests targeting the same slot
        pending_conflicts = self.repo.find_pending_reschedule_conflicts_for_doctor(
            doctor_user_id=appt.doctor_user_id,
            window_start=matched_slot.start_datetime,
            window_end=matched_slot.end_datetime,
        )
        if pending_conflicts:
            raise AppError(
                message="Another pending reschedule request already targets this proposed slot.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="SLOT_CONFLICT",
            )

        req = AppointmentRescheduleRequest(
            appointment_id=appt.id,
            requested_by_user_id=current_user.id,
            proposed_start_datetime=matched_slot.start_datetime,
            proposed_end_datetime=matched_slot.end_datetime,
            reason=payload.reason,
            request_status=RescheduleRequestStatus.PENDING.value,
        )
        self.repo.create_reschedule_request(req)
        appt.status = AppointmentStatus.RESCHEDULE_REQUESTED.value

        other_user_id = (
            appt.doctor_user_id
            if current_user.id == appt.patient_user_id
            else appt.patient_user_id
        )
        self.notifications.notify(
            user_id=other_user_id,
            notification_type=NotificationType.RESCHEDULE_REQUESTED,
            title="Appointment Reschedule Requested",
            message=(
                f"{current_user.full_name} requested to reschedule the appointment to "
                f"{matched_slot.local_date.isoformat()} at {matched_slot.local_start_time} "
                f"({self.settings.APP_TIMEZONE})."
            ),
            related_appointment_id=appt.id,
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=other_user_id,
            event_type=AuditEventType.APPOINTMENT_RESCHEDULE_REQUESTED,
            resource_type="appointment_reschedule_request",
            resource_id=str(req.id),
            metadata={"appointment_id": str(appt.id)},
        )
        self.db.commit()
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=(current_user.id == appt.doctor_user_id),
        )

    def list_reschedule_requests(
        self, *, current_user: User, appointment_id: UUID
    ) -> list[AppointmentRescheduleResponse]:
        appt = self._get_appointment_or_404(appointment_id)
        self._authorize_participant(current_user=current_user, appt=appt)
        reqs = self.repo.list_reschedule_requests_for_appointment(appt.id)
        return [_to_reschedule_response(r, self.tz) for r in reqs]

    def _get_reschedule_for_review(
        self, *, current_user: User, request_id: UUID
    ) -> tuple[AppointmentRescheduleRequest, Appointment]:
        req = self.repo.get_reschedule_request_by_id(request_id)
        if req is None:
            raise AppError(
                message="Reschedule request not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="RESCHEDULE_REQUEST_NOT_FOUND",
            )
        appt = self._get_appointment_or_404(req.appointment_id)
        self._authorize_participant(
            current_user=current_user,
            appt=appt,
            resource_type="appointment_reschedule_request",
        )
        if req.request_status != RescheduleRequestStatus.PENDING.value:
            raise AppError(
                message="This reschedule request has already been resolved.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="RESCHEDULE_ALREADY_RESOLVED",
            )
        if req.requested_by_user_id == current_user.id:
            raise AppError(
                message="A reschedule request must be reviewed by the other appointment participant.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="SELF_REVIEW_NOT_ALLOWED",
            )
        return req, appt

    def approve_reschedule(
        self,
        *,
        current_user: User,
        request_id: UUID,
        _payload: Optional[RescheduleReviewRequest] = None,
    ) -> AppointmentResponse:
        req, appt = self._get_reschedule_for_review(
            current_user=current_user, request_id=request_id
        )
        if current_user.role == UserRole.DOCTOR.value:
            self._ensure_verified_active_doctor(
                current_user, actor_for_audit=current_user, resource_id=str(appt.id)
            )

        proposed_start = _ensure_utc(req.proposed_start_datetime)
        now = _utc_now()
        try:
            with _doctor_booking_lock(
                appt.doctor_user_id, db=self.db, is_postgres=self.repo.is_postgres
            ):
                self.db.refresh(req)
                if req.request_status != RescheduleRequestStatus.PENDING.value:
                    raise AppError(
                        message="This reschedule request has already been resolved.",
                        status_code=status.HTTP_409_CONFLICT,
                        error_code="RESCHEDULE_ALREADY_RESOLVED",
                    )
                matched_slot = self._validate_slot_match(
                    doctor_user_id=appt.doctor_user_id,
                    requested_start_utc=proposed_start,
                    exclude_appointment_id=appt.id,
                )
                conflicts = self.repo.find_doctor_active_overlapping_appointments(
                    doctor_user_id=appt.doctor_user_id,
                    window_start=matched_slot.start_datetime,
                    window_end=matched_slot.end_datetime,
                    exclude_appointment_id=appt.id,
                    for_update=True,
                )
                if conflicts:
                    raise AppError(
                        message="Cannot approve reschedule because the proposed slot is now occupied.",
                        status_code=status.HTTP_409_CONFLICT,
                        error_code="SLOT_CONFLICT",
                    )

                appt.appointment_date = matched_slot.local_date
                appt.start_datetime = matched_slot.start_datetime
                appt.end_datetime = matched_slot.end_datetime
                if current_user.role == UserRole.DOCTOR.value or appt.confirmed_at is not None:
                    appt.status = AppointmentStatus.CONFIRMED.value
                    appt.confirmed_at = appt.confirmed_at or now
                else:
                    appt.status = AppointmentStatus.PENDING.value

                req.request_status = RescheduleRequestStatus.APPROVED.value
                req.reviewed_by_user_id = current_user.id
                req.reviewed_at = now

                self.notifications.notify(
                    user_id=req.requested_by_user_id,
                    notification_type=NotificationType.RESCHEDULE_APPROVED,
                    title="Appointment Reschedule Approved",
                    message=(
                        f"{current_user.full_name} approved your reschedule request to "
                        f"{matched_slot.local_date.isoformat()} at {matched_slot.local_start_time} "
                        f"({self.settings.APP_TIMEZONE})."
                    ),
                    related_appointment_id=appt.id,
                )
                self.audit.record(
                    actor_user_id=current_user.id,
                    target_user_id=req.requested_by_user_id,
                    event_type=AuditEventType.APPOINTMENT_RESCHEDULE_APPROVED,
                    resource_type="appointment_reschedule_request",
                    resource_id=str(req.id),
                    metadata={"appointment_id": str(appt.id)},
                )
                self.db.commit()
        except AppError:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise AppError(
                message="Proposed reschedule slot conflicted with another booking.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="SLOT_ALREADY_RESERVED",
            ) from exc

        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=(current_user.id == appt.doctor_user_id),
        )

    def reject_reschedule(
        self,
        *,
        current_user: User,
        request_id: UUID,
        _payload: Optional[RescheduleReviewRequest] = None,
    ) -> AppointmentResponse:
        req, appt = self._get_reschedule_for_review(
            current_user=current_user, request_id=request_id
        )
        now = _utc_now()
        req.request_status = RescheduleRequestStatus.REJECTED.value
        req.reviewed_by_user_id = current_user.id
        req.reviewed_at = now
        # Restore original appointment status while preserving original date & time
        appt.status = (
            AppointmentStatus.CONFIRMED.value
            if appt.confirmed_at is not None
            else AppointmentStatus.PENDING.value
        )

        self.notifications.notify(
            user_id=req.requested_by_user_id,
            notification_type=NotificationType.RESCHEDULE_REJECTED,
            title="Appointment Reschedule Declined",
            message=(
                f"{current_user.full_name} declined the reschedule request; original schedule "
                f"({appt.appointment_date.isoformat()}) remains preserved."
            ),
            related_appointment_id=appt.id,
        )
        self.audit.record(
            actor_user_id=current_user.id,
            target_user_id=req.requested_by_user_id,
            event_type=AuditEventType.APPOINTMENT_RESCHEDULE_REJECTED,
            resource_type="appointment_reschedule_request",
            resource_id=str(req.id),
            metadata={"appointment_id": str(appt.id)},
        )
        self.db.commit()
        return _to_appointment_response(
            self._get_appointment_or_404(appt.id),
            tz=self.tz,
            tz_name=self.settings.APP_TIMEZONE,
            include_private_notes=(current_user.id == appt.doctor_user_id),
        )

    # ------------------------------------------------------------------
    # Consultation Management
    # ------------------------------------------------------------------
    def start_consultation(
        self, *, doctor_user: User, appointment_id: UUID
    ) -> ConsultationResponse:
        self._ensure_verified_active_doctor(
            doctor_user, actor_for_audit=doctor_user, resource_id=str(appointment_id)
        )
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=appt.patient_user_id,
                resource_type="consultation",
                resource_id=str(appt.id),
                reason="Only assigned doctor can start consultation.",
            )
            raise AppError(
                message="Only the assigned doctor can start a consultation for this appointment.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        if appt.status not in {
            AppointmentStatus.CONFIRMED.value,
            AppointmentStatus.COMPLETED.value,
        }:
            raise AppError(
                message="Appointment must be confirmed before starting a consultation.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="INVALID_APPOINTMENT_STATUS",
            )

        existing = self.repo.get_consultation_by_appointment_id(appt.id)
        if existing is not None:
            return _to_consultation_response(existing, include_private_notes=True)

        consult = Consultation(
            appointment_id=appt.id,
            patient_user_id=appt.patient_user_id,
            doctor_user_id=doctor_user.id,
            consultation_started_at=_utc_now(),
            consultation_status=ConsultationStatus.IN_PROGRESS.value,
        )
        self.repo.create_consultation(consult)
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=appt.patient_user_id,
            event_type=AuditEventType.CONSULTATION_STARTED,
            resource_type="consultation",
            resource_id=str(consult.id),
            metadata={"appointment_id": str(appt.id)},
        )
        self.db.commit()
        loaded = self.repo.get_consultation_by_appointment_id(appt.id)
        return _to_consultation_response(loaded or consult, include_private_notes=True)

    def get_consultation(
        self, *, current_user: User, appointment_id: UUID
    ) -> ConsultationResponse:
        appt = self._get_appointment_or_404(appointment_id)
        self._authorize_participant(
            current_user=current_user, appt=appt, resource_type="consultation"
        )
        consult = self.repo.get_consultation_by_appointment_id(appt.id)
        if consult is None:
            raise AppError(
                message="No consultation record exists for this appointment yet.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="CONSULTATION_NOT_FOUND",
            )
        is_assigned_doctor = current_user.id == appt.doctor_user_id
        return _to_consultation_response(
            consult, include_private_notes=is_assigned_doctor
        )

    def update_consultation(
        self,
        *,
        doctor_user: User,
        appointment_id: UUID,
        payload: ConsultationUpdateRequest,
    ) -> ConsultationResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            self._record_denied(
                actor_user_id=doctor_user.id,
                target_user_id=appt.patient_user_id,
                resource_type="consultation",
                resource_id=str(appt.id),
                reason="Unauthorized doctor attempted to modify consultation notes.",
            )
            raise AppError(
                message="Only the assigned doctor can modify consultation notes.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        consult = self.repo.get_consultation_by_appointment_id(appt.id)
        if consult is None:
            raise AppError(
                message="Start the consultation before adding notes.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="CONSULTATION_NOT_FOUND",
            )
        if consult.consultation_status == ConsultationStatus.CANCELLED.value:
            raise AppError(
                message="Cancelled consultations cannot be updated.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONSULTATION_CANCELLED",
            )

        if payload.consultation_notes is not None:
            consult.consultation_notes = payload.consultation_notes
        if payload.consultation_summary is not None:
            consult.consultation_summary = payload.consultation_summary
        if payload.patient_instructions is not None:
            consult.patient_instructions = payload.patient_instructions
        if payload.follow_up_recommended is not None:
            consult.follow_up_recommended = payload.follow_up_recommended

        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=appt.patient_user_id,
            event_type=AuditEventType.CONSULTATION_UPDATED,
            resource_type="consultation",
            resource_id=str(consult.id),
            metadata={"appointment_id": str(appt.id)},
        )
        self.db.commit()
        loaded = self.repo.get_consultation_by_appointment_id(appt.id)
        return _to_consultation_response(loaded or consult, include_private_notes=True)

    def complete_consultation(
        self,
        *,
        doctor_user: User,
        appointment_id: UUID,
        payload: ConsultationCompleteRequest,
    ) -> ConsultationResponse:
        self._ensure_verified_active_doctor(doctor_user, actor_for_audit=doctor_user)
        appt = self._get_appointment_or_404(appointment_id)
        if appt.doctor_user_id != doctor_user.id:
            raise AppError(
                message="Only the assigned doctor can complete this consultation.",
                status_code=status.HTTP_403_FORBIDDEN,
                error_code="APPOINTMENT_ACCESS_DENIED",
            )
        consult = self.repo.get_consultation_by_appointment_id(appt.id)
        if consult is None:
            raise AppError(
                message="Start the consultation before completing it.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="CONSULTATION_NOT_FOUND",
            )

        now = _utc_now()
        consult.consultation_summary = payload.consultation_summary
        if payload.patient_instructions is not None:
            consult.patient_instructions = payload.patient_instructions
        if payload.consultation_notes is not None:
            consult.consultation_notes = payload.consultation_notes
        consult.follow_up_recommended = payload.follow_up_recommended
        consult.consultation_status = ConsultationStatus.COMPLETED.value
        consult.consultation_completed_at = now

        if appt.status in {
            AppointmentStatus.CONFIRMED.value,
            AppointmentStatus.RESCHEDULE_REQUESTED.value,
        }:
            appt.status = AppointmentStatus.COMPLETED.value
            appt.completed_at = now

        self.notifications.notify(
            user_id=appt.patient_user_id,
            notification_type=NotificationType.CONSULTATION_COMPLETED,
            title="Consultation Summary Available",
            message=(
                f"Dr. {doctor_user.full_name} completed your consultation for "
                f"{appt.appointment_date.isoformat()} and shared post-visit instructions."
            ),
            related_appointment_id=appt.id,
        )
        self.audit.record(
            actor_user_id=doctor_user.id,
            target_user_id=appt.patient_user_id,
            event_type=AuditEventType.CONSULTATION_COMPLETED,
            resource_type="consultation",
            resource_id=str(consult.id),
            metadata={"appointment_id": str(appt.id)},
        )
        self.db.commit()
        loaded = self.repo.get_consultation_by_appointment_id(appt.id)
        return _to_consultation_response(loaded or consult, include_private_notes=True)

    # ------------------------------------------------------------------
    # Admin Operational Overview (Aggregated Counts Only)
    # ------------------------------------------------------------------
    def get_admin_operational_overview(self) -> AdminAppointmentOverviewData:
        rows = self.repo.list_all_appointments_summary_rows()
        today_local = _utc_now().astimezone(self.tz).date()

        counts = {
            AppointmentStatus.PENDING.value: 0,
            AppointmentStatus.CONFIRMED.value: 0,
            AppointmentStatus.COMPLETED.value: 0,
            AppointmentStatus.CANCELLED.value: 0,
            AppointmentStatus.REJECTED.value: 0,
            AppointmentStatus.RESCHEDULE_REQUESTED.value: 0,
            AppointmentStatus.NO_SHOW.value: 0,
        }
        today_count = 0
        per_doctor: dict[UUID, dict[str, object]] = {}

        for row in rows:
            if row.status in counts:
                counts[row.status] += 1
            if row.appointment_date == today_local:
                today_count += 1

            doc_id = row.doctor_user_id
            if doc_id not in per_doctor:
                profile = row.doctor.doctor_profile if row.doctor else None
                per_doctor[doc_id] = {
                    "doctor_user_id": doc_id,
                    "doctor_name": row.doctor.full_name if row.doctor else "Doctor",
                    "specialization": profile.specialization if profile else None,
                    "total_appointments": 0,
                    "pending_count": 0,
                    "confirmed_count": 0,
                    "completed_count": 0,
                    "cancelled_count": 0,
                }
            bucket = per_doctor[doc_id]
            bucket["total_appointments"] = int(bucket["total_appointments"]) + 1
            if row.status == AppointmentStatus.PENDING.value:
                bucket["pending_count"] = int(bucket["pending_count"]) + 1
            elif row.status == AppointmentStatus.CONFIRMED.value:
                bucket["confirmed_count"] = int(bucket["confirmed_count"]) + 1
            elif row.status == AppointmentStatus.COMPLETED.value:
                bucket["completed_count"] = int(bucket["completed_count"]) + 1
            elif row.status == AppointmentStatus.CANCELLED.value:
                bucket["cancelled_count"] = int(bucket["cancelled_count"]) + 1

        doctor_stats = [
            AdminDoctorAppointmentStat(**stats)  # type: ignore[arg-type]
            for stats in sorted(
                per_doctor.values(),
                key=lambda s: int(s["total_appointments"]),
                reverse=True,
            )
        ]

        return AdminAppointmentOverviewData(
            app_timezone=self.settings.APP_TIMEZONE,
            today_date=today_local,
            total_appointments=len(rows),
            pending_count=counts[AppointmentStatus.PENDING.value],
            confirmed_count=counts[AppointmentStatus.CONFIRMED.value],
            completed_count=counts[AppointmentStatus.COMPLETED.value],
            cancelled_count=counts[AppointmentStatus.CANCELLED.value],
            rejected_count=counts[AppointmentStatus.REJECTED.value],
            reschedule_requested_count=counts[
                AppointmentStatus.RESCHEDULE_REQUESTED.value
            ],
            no_show_count=counts[AppointmentStatus.NO_SHOW.value],
            today_appointments_count=today_count,
            doctor_statistics=doctor_stats,
        )
