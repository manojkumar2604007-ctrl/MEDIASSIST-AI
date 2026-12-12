from datetime import date, datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.appointment import (
    Appointment,
    AppointmentRescheduleRequest,
    AppointmentStatus,
    Consultation,
    DoctorAvailability,
    DoctorAvailabilityException,
    Notification,
    RescheduleRequestStatus,
)
from app.models.user import User

ACTIVE_SLOT_STATUSES = (
    AppointmentStatus.PENDING.value,
    AppointmentStatus.CONFIRMED.value,
    AppointmentStatus.RESCHEDULE_REQUESTED.value,
)


class AppointmentRepository:
    """Data access layer for availability, appointments, rescheduling, consultations, and notifications."""

    def __init__(self, db: Session) -> None:
        self.db = db

    @property
    def is_postgres(self) -> bool:
        return bool(self.db.bind and self.db.bind.dialect.name == "postgresql")

    # ------------------------------------------------------------------
    # Availability & Exceptions
    # ------------------------------------------------------------------
    def list_doctor_availabilities(
        self, doctor_user_id: UUID, *, active_only: bool = False
    ) -> list[DoctorAvailability]:
        stmt = select(DoctorAvailability).where(
            DoctorAvailability.doctor_user_id == doctor_user_id
        )
        if active_only:
            stmt = stmt.where(DoctorAvailability.is_active.is_(True))
        stmt = stmt.order_by(
            DoctorAvailability.weekday.asc(),
            DoctorAvailability.start_time.asc(),
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_availability_by_id(self, availability_id: UUID) -> Optional[DoctorAvailability]:
        return self.db.get(DoctorAvailability, availability_id)

    def create_availability(self, item: DoctorAvailability) -> DoctorAvailability:
        self.db.add(item)
        self.db.flush()
        return item

    def delete_availability(self, item: DoctorAvailability) -> None:
        self.db.delete(item)
        self.db.flush()

    def list_doctor_exceptions(
        self,
        doctor_user_id: UUID,
        *,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> list[DoctorAvailabilityException]:
        stmt = select(DoctorAvailabilityException).where(
            DoctorAvailabilityException.doctor_user_id == doctor_user_id
        )
        if start_date is not None:
            stmt = stmt.where(DoctorAvailabilityException.exception_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(DoctorAvailabilityException.exception_date <= end_date)
        stmt = stmt.order_by(
            DoctorAvailabilityException.exception_date.asc(),
            DoctorAvailabilityException.start_time.asc(),
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_exception_by_id(
        self, exception_id: UUID
    ) -> Optional[DoctorAvailabilityException]:
        return self.db.get(DoctorAvailabilityException, exception_id)

    def create_exception(
        self, item: DoctorAvailabilityException
    ) -> DoctorAvailabilityException:
        self.db.add(item)
        self.db.flush()
        return item

    def delete_exception(self, item: DoctorAvailabilityException) -> None:
        self.db.delete(item)
        self.db.flush()

    # ------------------------------------------------------------------
    # Appointments & Conflict Locking
    # ------------------------------------------------------------------
    def _appointment_query(self):
        return select(Appointment).options(
            joinedload(Appointment.patient),
            joinedload(Appointment.doctor).joinedload(User.doctor_profile),
            selectinload(Appointment.reschedule_requests).joinedload(
                AppointmentRescheduleRequest.requested_by
            ),
            joinedload(Appointment.consultation).joinedload(Consultation.patient),
            joinedload(Appointment.consultation).joinedload(Consultation.doctor),
        )

    def get_appointment_by_id(self, appointment_id: UUID) -> Optional[Appointment]:
        stmt = self._appointment_query().where(Appointment.id == appointment_id)
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def create_appointment(self, appt: Appointment) -> Appointment:
        self.db.add(appt)
        self.db.flush()
        return appt

    def find_doctor_active_overlapping_appointments(
        self,
        *,
        doctor_user_id: UUID,
        window_start: datetime,
        window_end: datetime,
        exclude_appointment_id: Optional[UUID] = None,
        for_update: bool = False,
    ) -> list[Appointment]:
        stmt = select(Appointment).where(
            Appointment.doctor_user_id == doctor_user_id,
            Appointment.status.in_(ACTIVE_SLOT_STATUSES),
            Appointment.start_datetime < window_end,
            Appointment.end_datetime > window_start,
        )
        if exclude_appointment_id is not None:
            stmt = stmt.where(Appointment.id != exclude_appointment_id)
        if for_update and self.is_postgres:
            stmt = stmt.with_for_update()
        return list(self.db.execute(stmt).scalars().all())

    def find_patient_active_overlapping_with_doctor(
        self,
        *,
        patient_user_id: UUID,
        doctor_user_id: UUID,
        window_start: datetime,
        window_end: datetime,
        exclude_appointment_id: Optional[UUID] = None,
    ) -> list[Appointment]:
        stmt = select(Appointment).where(
            Appointment.patient_user_id == patient_user_id,
            Appointment.doctor_user_id == doctor_user_id,
            Appointment.status.in_(ACTIVE_SLOT_STATUSES),
            Appointment.start_datetime < window_end,
            Appointment.end_datetime > window_start,
        )
        if exclude_appointment_id is not None:
            stmt = stmt.where(Appointment.id != exclude_appointment_id)
        return list(self.db.execute(stmt).scalars().all())

    def find_pending_reschedule_conflicts_for_doctor(
        self,
        *,
        doctor_user_id: UUID,
        window_start: datetime,
        window_end: datetime,
        exclude_request_id: Optional[UUID] = None,
    ) -> list[AppointmentRescheduleRequest]:
        stmt = (
            select(AppointmentRescheduleRequest)
            .join(
                Appointment,
                AppointmentRescheduleRequest.appointment_id == Appointment.id,
            )
            .where(
                Appointment.doctor_user_id == doctor_user_id,
                AppointmentRescheduleRequest.request_status
                == RescheduleRequestStatus.PENDING.value,
                AppointmentRescheduleRequest.proposed_start_datetime < window_end,
                AppointmentRescheduleRequest.proposed_end_datetime > window_start,
            )
        )
        if exclude_request_id is not None:
            stmt = stmt.where(AppointmentRescheduleRequest.id != exclude_request_id)
        return list(self.db.execute(stmt).scalars().all())

    def list_appointments_for_patient(
        self,
        patient_user_id: UUID,
        *,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Appointment]:
        stmt = self._appointment_query().where(
            Appointment.patient_user_id == patient_user_id
        )
        if status_filter:
            stmt = stmt.where(Appointment.status == status_filter)
        stmt = stmt.order_by(Appointment.start_datetime.desc()).limit(limit).offset(offset)
        return list(self.db.execute(stmt).unique().scalars().all())

    def list_appointments_for_doctor(
        self,
        doctor_user_id: UUID,
        *,
        status_filter: Optional[str] = None,
        appointment_date: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Appointment]:
        stmt = self._appointment_query().where(
            Appointment.doctor_user_id == doctor_user_id
        )
        if status_filter:
            stmt = stmt.where(Appointment.status == status_filter)
        if appointment_date is not None:
            stmt = stmt.where(Appointment.appointment_date == appointment_date)
        stmt = stmt.order_by(Appointment.start_datetime.asc()).limit(limit).offset(offset)
        return list(self.db.execute(stmt).unique().scalars().all())

    # ------------------------------------------------------------------
    # Reschedule Requests & Consultations
    # ------------------------------------------------------------------
    def create_reschedule_request(
        self, req: AppointmentRescheduleRequest
    ) -> AppointmentRescheduleRequest:
        self.db.add(req)
        self.db.flush()
        return req

    def get_reschedule_request_by_id(
        self, request_id: UUID
    ) -> Optional[AppointmentRescheduleRequest]:
        stmt = (
            select(AppointmentRescheduleRequest)
            .options(
                joinedload(AppointmentRescheduleRequest.appointment),
                joinedload(AppointmentRescheduleRequest.requested_by),
            )
            .where(AppointmentRescheduleRequest.id == request_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def list_reschedule_requests_for_appointment(
        self, appointment_id: UUID
    ) -> list[AppointmentRescheduleRequest]:
        stmt = (
            select(AppointmentRescheduleRequest)
            .options(joinedload(AppointmentRescheduleRequest.requested_by))
            .where(AppointmentRescheduleRequest.appointment_id == appointment_id)
            .order_by(AppointmentRescheduleRequest.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def create_consultation(self, consultation: Consultation) -> Consultation:
        self.db.add(consultation)
        self.db.flush()
        return consultation

    def get_consultation_by_appointment_id(
        self, appointment_id: UUID
    ) -> Optional[Consultation]:
        stmt = (
            select(Consultation)
            .options(
                joinedload(Consultation.patient),
                joinedload(Consultation.doctor),
            )
            .where(Consultation.appointment_id == appointment_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    def create_notification(self, notif: Notification) -> Notification:
        self.db.add(notif)
        self.db.flush()
        return notif

    def list_notifications_for_user(
        self,
        user_id: UUID,
        *,
        unread_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Notification]:
        stmt = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        stmt = stmt.order_by(Notification.created_at.desc()).limit(limit).offset(offset)
        return list(self.db.execute(stmt).scalars().all())

    def count_unread_notifications(self, user_id: UUID) -> int:
        stmt = (
            select(func.count(Notification.id))
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        )
        return int(self.db.execute(stmt).scalar_one() or 0)

    def get_notification_by_id(self, notification_id: UUID) -> Optional[Notification]:
        return self.db.get(Notification, notification_id)

    # ------------------------------------------------------------------
    # Admin Aggregated Statistics (no private notes)
    # ------------------------------------------------------------------
    def list_all_appointments_summary_rows(self) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .options(joinedload(Appointment.doctor).joinedload(User.doctor_profile))
            .order_by(Appointment.appointment_date.desc())
        )
        return list(self.db.execute(stmt).unique().scalars().all())
