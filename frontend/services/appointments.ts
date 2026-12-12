import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  AdminAppointmentOverviewData,
  AppointmentListData,
  AppointmentRecord,
  AppointmentRescheduleRequest,
  AppointmentStatus,
  AppointmentType,
  AvailabilityExceptionType,
  ConsultationRecord,
  DoctorAvailability,
  DoctorAvailabilityException,
  DoctorScheduleData,
  DoctorSlotsResponse,
  NotificationListData,
  NotificationItem,
  UnreadNotificationCountData,
} from "@/types/appointment";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function createDoctorAvailability(
  authorizedRequest: AuthorizedRequestFn,
  payload: {
    weekday: number;
    start_time: string;
    end_time: string;
    slot_duration_minutes: number;
    is_active?: boolean;
  }
): Promise<ApiResult<DoctorAvailability>> {
  return authorizedRequest<DoctorAvailability>("/appointments/availability", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getMyDoctorSchedule(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<DoctorScheduleData>> {
  return authorizedRequest<DoctorScheduleData>("/appointments/availability/me", {
    method: "GET",
  });
}

export async function deleteDoctorAvailability(
  authorizedRequest: AuthorizedRequestFn,
  availabilityId: string
): Promise<ApiResult<null>> {
  return authorizedRequest<null>(
    `/appointments/availability/${availabilityId}`,
    { method: "DELETE" }
  );
}

export async function createDoctorAvailabilityException(
  authorizedRequest: AuthorizedRequestFn,
  payload: {
    exception_date: string;
    exception_type: AvailabilityExceptionType;
    start_time?: string;
    end_time?: string;
    reason?: string;
  }
): Promise<ApiResult<DoctorAvailabilityException>> {
  return authorizedRequest<DoctorAvailabilityException>(
    "/appointments/availability/exceptions",
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function deleteDoctorAvailabilityException(
  authorizedRequest: AuthorizedRequestFn,
  exceptionId: string
): Promise<ApiResult<null>> {
  return authorizedRequest<null>(
    `/appointments/availability/exceptions/${exceptionId}`,
    { method: "DELETE" }
  );
}

export async function getDoctorAvailableSlots(
  authorizedRequest: AuthorizedRequestFn,
  doctorUserId: string,
  params: { startDate?: string; endDate?: string } = {}
): Promise<ApiResult<DoctorSlotsResponse>> {
  const query = new URLSearchParams();
  if (params.startDate) query.set("start_date", params.startDate);
  if (params.endDate) query.set("end_date", params.endDate);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<DoctorSlotsResponse>(
    `/appointments/doctors/${doctorUserId}/slots${suffix}`,
    { method: "GET" }
  );
}

export async function bookAppointment(
  authorizedRequest: AuthorizedRequestFn,
  payload: {
    doctor_user_id: string;
    start_datetime: string;
    appointment_type: AppointmentType;
    appointment_reason: string;
    patient_notes?: string;
  }
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>("/appointments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listMyPatientAppointments(
  authorizedRequest: AuthorizedRequestFn,
  status?: AppointmentStatus | ""
): Promise<ApiResult<AppointmentListData>> {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : "";
  return authorizedRequest<AppointmentListData>(
    `/appointments/patient/me${suffix}`,
    { method: "GET" }
  );
}

export async function listMyDoctorAppointments(
  authorizedRequest: AuthorizedRequestFn,
  params: { status?: AppointmentStatus | ""; appointmentDate?: string } = {}
): Promise<ApiResult<AppointmentListData>> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.appointmentDate) query.set("appointment_date", params.appointmentDate);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<AppointmentListData>(
    `/appointments/doctor/me${suffix}`,
    { method: "GET" }
  );
}

export async function confirmAppointment(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/confirm`,
    { method: "POST" }
  );
}

export async function rejectAppointment(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string,
  rejectionReason: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/reject`,
    {
      method: "POST",
      body: JSON.stringify({ rejection_reason: rejectionReason }),
    }
  );
}

export async function cancelAppointment(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string,
  cancellationReason: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/cancel`,
    {
      method: "POST",
      body: JSON.stringify({ cancellation_reason: cancellationReason }),
    }
  );
}

export async function completeAppointment(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/complete`,
    { method: "POST" }
  );
}

export async function markAppointmentNoShow(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/no-show`,
    { method: "POST" }
  );
}

export async function sendAppointmentReminder(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/remind`,
    { method: "POST" }
  );
}

export async function requestAppointmentReschedule(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string,
  payload: { proposed_start_datetime: string; reason: string }
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/${appointmentId}/reschedule`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function approveRescheduleRequest(
  authorizedRequest: AuthorizedRequestFn,
  requestId: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/reschedule-requests/${requestId}/approve`,
    { method: "POST" }
  );
}

export async function rejectRescheduleRequest(
  authorizedRequest: AuthorizedRequestFn,
  requestId: string
): Promise<ApiResult<AppointmentRecord>> {
  return authorizedRequest<AppointmentRecord>(
    `/appointments/reschedule-requests/${requestId}/reject`,
    { method: "POST" }
  );
}

export async function listAppointmentRescheduleRequests(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string
): Promise<ApiResult<AppointmentRescheduleRequest[]>> {
  return authorizedRequest<AppointmentRescheduleRequest[]>(
    `/appointments/${appointmentId}/reschedule-requests`,
    { method: "GET" }
  );
}

export async function startConsultation(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string
): Promise<ApiResult<ConsultationRecord>> {
  return authorizedRequest<ConsultationRecord>(
    `/appointments/${appointmentId}/consultation/start`,
    { method: "POST" }
  );
}

export async function updateConsultation(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string,
  payload: {
    consultation_notes?: string;
    consultation_summary?: string;
    patient_instructions?: string;
    follow_up_recommended?: boolean;
  }
): Promise<ApiResult<ConsultationRecord>> {
  return authorizedRequest<ConsultationRecord>(
    `/appointments/${appointmentId}/consultation`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function completeConsultation(
  authorizedRequest: AuthorizedRequestFn,
  appointmentId: string,
  payload: {
    consultation_summary: string;
    patient_instructions?: string;
    consultation_notes?: string;
    follow_up_recommended?: boolean;
  }
): Promise<ApiResult<ConsultationRecord>> {
  return authorizedRequest<ConsultationRecord>(
    `/appointments/${appointmentId}/consultation/complete`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function listNotifications(
  authorizedRequest: AuthorizedRequestFn,
  unreadOnly = false
): Promise<ApiResult<NotificationListData>> {
  const suffix = unreadOnly ? "?unread_only=true" : "";
  return authorizedRequest<NotificationListData>(`/notifications${suffix}`, {
    method: "GET",
  });
}

export async function markNotificationRead(
  authorizedRequest: AuthorizedRequestFn,
  notificationId: string
): Promise<ApiResult<NotificationItem>> {
  return authorizedRequest<NotificationItem>(
    `/notifications/${notificationId}/read`,
    { method: "POST" }
  );
}

export async function markAllNotificationsRead(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<UnreadNotificationCountData>> {
  return authorizedRequest<UnreadNotificationCountData>(
    "/notifications/read-all",
    { method: "POST" }
  );
}

export async function getAdminAppointmentOverview(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<AdminAppointmentOverviewData>> {
  return authorizedRequest<AdminAppointmentOverviewData>(
    "/appointments/admin/overview",
    { method: "GET" }
  );
}
