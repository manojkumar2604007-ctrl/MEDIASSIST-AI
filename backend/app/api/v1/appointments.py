from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    require_admin,
    require_doctor,
    require_patient,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.appointment import AppointmentStatus
from app.models.user import User
from app.schemas.appointment import (
    AdminAppointmentOverviewData,
    AppointmentCancelRequest,
    AppointmentCreateRequest,
    AppointmentListData,
    AppointmentRejectRequest,
    AppointmentRescheduleResponse,
    AppointmentResponse,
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
from app.schemas.system import ApiResponse
from app.services.appointment_service import AppointmentService

router = APIRouter(prefix="/appointments", tags=["Appointments & Consultations"])


# ------------------------------------------------------------------
# Doctor Availability & Slot Endpoints
# ------------------------------------------------------------------
@router.post(
    "/availability",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[DoctorAvailabilityResponse],
    summary="Configure a recurring weekly working schedule slot for the verified doctor",
)
def create_doctor_availability(
    payload: DoctorAvailabilityCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DoctorAvailabilityResponse]:
    data = AppointmentService(db, settings=settings).create_availability(
        doctor_user=current_user, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Doctor availability window created.",
        data=data,
    )


@router.get(
    "/availability/me",
    response_model=ApiResponse[DoctorScheduleData],
    summary="List authenticated doctor's recurring schedules and date exceptions",
)
def get_my_doctor_schedule(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DoctorScheduleData]:
    data = AppointmentService(db, settings=settings).get_my_schedule(
        doctor_user=current_user
    )
    return ApiResponse(
        success=True,
        message="Doctor schedule retrieved.",
        data=data,
    )


@router.patch(
    "/availability/{availability_id}",
    response_model=ApiResponse[DoctorAvailabilityResponse],
    summary="Update an existing recurring schedule entry",
)
def update_doctor_availability(
    availability_id: UUID,
    payload: DoctorAvailabilityUpdateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DoctorAvailabilityResponse]:
    data = AppointmentService(db, settings=settings).update_availability(
        doctor_user=current_user,
        availability_id=availability_id,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Doctor availability updated.",
        data=data,
    )


@router.delete(
    "/availability/{availability_id}",
    response_model=ApiResponse[None],
    summary="Remove a recurring schedule entry",
)
def delete_doctor_availability(
    availability_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    AppointmentService(db, settings=settings).delete_availability(
        doctor_user=current_user, availability_id=availability_id
    )
    return ApiResponse(
        success=True,
        message="Doctor availability removed.",
        data=None,
    )


@router.post(
    "/availability/exceptions",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[DoctorAvailabilityExceptionResponse],
    summary="Add an unavailable date, break period, or temporary extra schedule window",
)
def create_availability_exception(
    payload: DoctorAvailabilityExceptionCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DoctorAvailabilityExceptionResponse]:
    data = AppointmentService(db, settings=settings).create_exception(
        doctor_user=current_user, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Schedule exception saved.",
        data=data,
    )


@router.delete(
    "/availability/exceptions/{exception_id}",
    response_model=ApiResponse[None],
    summary="Delete a doctor availability exception",
)
def delete_availability_exception(
    exception_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    AppointmentService(db, settings=settings).delete_exception(
        doctor_user=current_user, exception_id=exception_id
    )
    return ApiResponse(
        success=True,
        message="Schedule exception removed.",
        data=None,
    )


@router.get(
    "/doctors/{doctor_user_id}/slots",
    response_model=ApiResponse[DoctorSlotsResponse],
    summary="Compute available appointment slots for a verified doctor (UTC + local timezone)",
)
def get_doctor_slots(
    doctor_user_id: UUID,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DoctorSlotsResponse]:
    data = AppointmentService(db, settings=settings).get_doctor_available_slots(
        requester=current_user,
        doctor_user_id=doctor_user_id,
        start_date_local=start_date,
        end_date_local=end_date,
    )
    return ApiResponse(
        success=True,
        message="Available appointment slots generated.",
        data=data,
    )


# ------------------------------------------------------------------
# Admin Operational Overview
# ------------------------------------------------------------------
@router.get(
    "/admin/overview",
    response_model=ApiResponse[AdminAppointmentOverviewData],
    summary="Aggregated appointment statistics for platform administrators (no private notes)",
)
def get_admin_appointment_overview(
    _admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AdminAppointmentOverviewData]:
    data = AppointmentService(db, settings=settings).get_admin_operational_overview()
    return ApiResponse(
        success=True,
        message="Operational appointment statistics retrieved.",
        data=data,
    )


# ------------------------------------------------------------------
# Patient & Doctor Listing Endpoints
# ------------------------------------------------------------------
@router.get(
    "/patient/me",
    response_model=ApiResponse[AppointmentListData],
    summary="List appointments belonging to the authenticated patient",
)
def list_my_patient_appointments(
    status_filter: Optional[AppointmentStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentListData]:
    data = AppointmentService(db, settings=settings).list_patient_appointments(
        patient_user=current_user,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Patient appointments retrieved.",
        data=data,
    )


@router.get(
    "/doctor/me",
    response_model=ApiResponse[AppointmentListData],
    summary="List appointments assigned to the verified doctor",
)
def list_my_doctor_appointments(
    status_filter: Optional[AppointmentStatus] = Query(default=None, alias="status"),
    appointment_date: Optional[date] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentListData]:
    data = AppointmentService(db, settings=settings).list_doctor_appointments(
        doctor_user=current_user,
        status_filter=status_filter,
        appointment_date=appointment_date,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Doctor appointments retrieved.",
        data=data,
    )


@router.get(
    "/doctor/me/pending",
    response_model=ApiResponse[AppointmentListData],
    summary="List pending appointment requests awaiting doctor review",
)
def list_my_doctor_pending_appointments(
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentListData]:
    data = AppointmentService(db, settings=settings).list_doctor_appointments(
        doctor_user=current_user,
        status_filter=AppointmentStatus.PENDING,
    )
    return ApiResponse(
        success=True,
        message="Pending appointment requests retrieved.",
        data=data,
    )


# ------------------------------------------------------------------
# Reschedule Review Endpoints (static prefix before /{appointment_id})
# ------------------------------------------------------------------
@router.post(
    "/reschedule-requests/{request_id}/approve",
    response_model=ApiResponse[AppointmentResponse],
    summary="Approve a pending reschedule request and update appointment slot",
)
def approve_reschedule_request(
    request_id: UUID,
    payload: Optional[RescheduleReviewRequest] = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).approve_reschedule(
        current_user=current_user,
        request_id=request_id,
        _payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Reschedule request approved.",
        data=data,
    )


@router.post(
    "/reschedule-requests/{request_id}/reject",
    response_model=ApiResponse[AppointmentResponse],
    summary="Decline a pending reschedule request while keeping original schedule",
)
def reject_reschedule_request(
    request_id: UUID,
    payload: Optional[RescheduleReviewRequest] = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).reject_reschedule(
        current_user=current_user,
        request_id=request_id,
        _payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Reschedule request declined.",
        data=data,
    )


# ------------------------------------------------------------------
# Patient Booking & Appointment Lifecycle
# ------------------------------------------------------------------
@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AppointmentResponse],
    summary="Book an appointment slot with a verified ophthalmologist",
)
def book_appointment(
    payload: AppointmentCreateRequest,
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).book_appointment(
        patient_user=current_user, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Appointment request submitted.",
        data=data,
    )


@router.get(
    "/{appointment_id}",
    response_model=ApiResponse[AppointmentResponse],
    summary="Get full appointment details for an authorized participant",
)
def get_appointment_detail(
    appointment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).get_appointment_detail(
        current_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Appointment details retrieved.",
        data=data,
    )


@router.post(
    "/{appointment_id}/confirm",
    response_model=ApiResponse[AppointmentResponse],
    summary="Confirm a pending appointment request",
)
def confirm_appointment(
    appointment_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).confirm_appointment(
        doctor_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Appointment confirmed.",
        data=data,
    )


@router.post(
    "/{appointment_id}/reject",
    response_model=ApiResponse[AppointmentResponse],
    summary="Reject a pending appointment request with a required reason",
)
def reject_appointment(
    appointment_id: UUID,
    payload: AppointmentRejectRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).reject_appointment(
        doctor_user=current_user, appointment_id=appointment_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Appointment request declined.",
        data=data,
    )


@router.post(
    "/{appointment_id}/cancel",
    response_model=ApiResponse[AppointmentResponse],
    summary="Cancel an eligible appointment with a required reason",
)
def cancel_appointment(
    appointment_id: UUID,
    payload: AppointmentCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).cancel_appointment(
        current_user=current_user, appointment_id=appointment_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Appointment cancelled.",
        data=data,
    )


@router.post(
    "/{appointment_id}/complete",
    response_model=ApiResponse[AppointmentResponse],
    summary="Mark a confirmed appointment as completed",
)
def complete_appointment(
    appointment_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).mark_appointment_completed(
        doctor_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Appointment marked completed.",
        data=data,
    )


@router.post(
    "/{appointment_id}/no-show",
    response_model=ApiResponse[AppointmentResponse],
    summary="Mark a confirmed appointment as patient no-show",
)
def mark_no_show(
    appointment_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).mark_appointment_no_show(
        doctor_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Appointment marked as no-show.",
        data=data,
    )


@router.post(
    "/{appointment_id}/remind",
    response_model=ApiResponse[AppointmentResponse],
    summary="Issue a persistent in-app reminder notification for a confirmed appointment",
)
def send_appointment_reminder(
    appointment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).send_appointment_reminder(
        current_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Appointment reminder notification sent.",
        data=data,
    )


@router.post(
    "/{appointment_id}/reschedule",
    response_model=ApiResponse[AppointmentResponse],
    summary="Request rescheduling an appointment to another available slot",
)
def request_reschedule(
    appointment_id: UUID,
    payload: RescheduleCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AppointmentResponse]:
    data = AppointmentService(db, settings=settings).request_reschedule(
        current_user=current_user, appointment_id=appointment_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Reschedule request submitted.",
        data=data,
    )


@router.get(
    "/{appointment_id}/reschedule-requests",
    response_model=ApiResponse[list[AppointmentRescheduleResponse]],
    summary="List rescheduling request history for an appointment",
)
def list_appointment_reschedule_requests(
    appointment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[list[AppointmentRescheduleResponse]]:
    data = AppointmentService(db, settings=settings).list_reschedule_requests(
        current_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Reschedule requests retrieved.",
        data=data,
    )


# ------------------------------------------------------------------
# Consultation Endpoints
# ------------------------------------------------------------------
@router.post(
    "/{appointment_id}/consultation/start",
    response_model=ApiResponse[ConsultationResponse],
    summary="Start a consultation session for a confirmed appointment",
)
def start_consultation(
    appointment_id: UUID,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ConsultationResponse]:
    data = AppointmentService(db, settings=settings).start_consultation(
        doctor_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Consultation started.",
        data=data,
    )


@router.get(
    "/{appointment_id}/consultation",
    response_model=ApiResponse[ConsultationResponse],
    summary="Get consultation summary (patient) or full notes (assigned doctor)",
)
def get_consultation(
    appointment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ConsultationResponse]:
    data = AppointmentService(db, settings=settings).get_consultation(
        current_user=current_user, appointment_id=appointment_id
    )
    return ApiResponse(
        success=True,
        message="Consultation retrieved.",
        data=data,
    )


@router.patch(
    "/{appointment_id}/consultation",
    response_model=ApiResponse[ConsultationResponse],
    summary="Update clinician consultation notes, summary, or instructions",
)
def update_consultation(
    appointment_id: UUID,
    payload: ConsultationUpdateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ConsultationResponse]:
    data = AppointmentService(db, settings=settings).update_consultation(
        doctor_user=current_user, appointment_id=appointment_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Consultation updated.",
        data=data,
    )


@router.post(
    "/{appointment_id}/consultation/complete",
    response_model=ApiResponse[ConsultationResponse],
    summary="Complete consultation and share summary/instructions with patient",
)
def complete_consultation(
    appointment_id: UUID,
    payload: ConsultationCompleteRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ConsultationResponse]:
    data = AppointmentService(db, settings=settings).complete_consultation(
        doctor_user=current_user, appointment_id=appointment_id, payload=payload
    )
    return ApiResponse(
        success=True,
        message="Consultation completed.",
        data=data,
    )
