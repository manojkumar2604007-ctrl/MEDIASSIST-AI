export type AvailabilityExceptionType =
  | "UNAVAILABLE_ALL_DAY"
  | "UNAVAILABLE_PERIOD"
  | "EXTRA_AVAILABLE_PERIOD";

export type AppointmentType =
  | "INITIAL_CONSULTATION"
  | "FOLLOW_UP"
  | "EYE_EXAMINATION"
  | "REPORT_REVIEW"
  | "OTHER";

export type AppointmentStatus =
  | "PENDING"
  | "CONFIRMED"
  | "REJECTED"
  | "CANCELLED"
  | "RESCHEDULE_REQUESTED"
  | "COMPLETED"
  | "NO_SHOW";

export type RescheduleRequestStatus =
  | "PENDING"
  | "APPROVED"
  | "REJECTED"
  | "CANCELLED";

export type ConsultationStatus = "IN_PROGRESS" | "COMPLETED" | "CANCELLED";

export type NotificationType =
  | "APPOINTMENT_REQUESTED"
  | "APPOINTMENT_CONFIRMED"
  | "APPOINTMENT_REJECTED"
  | "APPOINTMENT_CANCELLED"
  | "RESCHEDULE_REQUESTED"
  | "RESCHEDULE_APPROVED"
  | "RESCHEDULE_REJECTED"
  | "CONSULTATION_COMPLETED"
  | "APPOINTMENT_REMINDER";

export interface DoctorAvailability {
  id: string;
  doctor_user_id: string;
  weekday: number;
  start_time: string;
  end_time: string;
  slot_duration_minutes: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DoctorAvailabilityException {
  id: string;
  doctor_user_id: string;
  exception_date: string;
  exception_type: AvailabilityExceptionType;
  start_time: string | null;
  end_time: string | null;
  reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface DoctorScheduleData {
  doctor_user_id: string;
  app_timezone: string;
  availabilities: DoctorAvailability[];
  exceptions: DoctorAvailabilityException[];
}

export interface AvailableSlotItem {
  start_datetime: string;
  end_datetime: string;
  local_date: string;
  local_start_time: string;
  local_end_time: string;
  duration_minutes: number;
  timezone: string;
}

export interface DoctorSlotsResponse {
  doctor_user_id: string;
  doctor_name: string;
  specialization: string | null;
  app_timezone: string;
  slots: AvailableSlotItem[];
  total: number;
}

export interface AppointmentRescheduleRequest {
  id: string;
  appointment_id: string;
  requested_by_user_id: string;
  requested_by_name: string;
  requested_by_role: string;
  proposed_start_datetime: string;
  proposed_end_datetime: string;
  local_proposed_date: string;
  local_proposed_start_time: string;
  local_proposed_end_time: string;
  reason: string;
  request_status: RescheduleRequestStatus;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface ConsultationRecord {
  id: string;
  appointment_id: string;
  patient_user_id: string;
  patient_name: string;
  doctor_user_id: string;
  doctor_name: string;
  consultation_started_at: string;
  consultation_completed_at: string | null;
  consultation_status: ConsultationStatus;
  consultation_notes: string | null;
  consultation_summary: string | null;
  patient_instructions: string | null;
  follow_up_recommended: boolean;
  created_at: string;
  updated_at: string;
}

export interface AppointmentRecord {
  id: string;
  patient_user_id: string;
  patient_name: string;
  doctor_user_id: string;
  doctor_name: string;
  doctor_specialization: string | null;
  clinic_name: string | null;
  appointment_date: string;
  start_datetime: string;
  end_datetime: string;
  local_start_time: string;
  local_end_time: string;
  app_timezone: string;
  appointment_type: AppointmentType;
  appointment_reason: string;
  patient_notes: string | null;
  status: AppointmentStatus;
  rejection_reason: string | null;
  cancellation_reason: string | null;
  requested_at: string;
  confirmed_at: string | null;
  cancelled_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  has_pending_reschedule: boolean;
  consultation_status: ConsultationStatus | null;
  reschedule_requests: AppointmentRescheduleRequest[];
  consultation: ConsultationRecord | null;
}

export interface AppointmentListData {
  app_timezone: string;
  appointments: AppointmentRecord[];
  total: number;
}

export interface NotificationItem {
  id: string;
  user_id: string;
  notification_type: NotificationType;
  title: string;
  message: string;
  related_appointment_id: string | null;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationListData {
  notifications: NotificationItem[];
  total: number;
  unread_count: number;
}

export interface UnreadNotificationCountData {
  unread_count: number;
}

export interface AdminDoctorAppointmentStat {
  doctor_user_id: string;
  doctor_name: string;
  specialization: string | null;
  total_appointments: number;
  pending_count: number;
  confirmed_count: number;
  completed_count: number;
  cancelled_count: number;
}

export interface AdminAppointmentOverviewData {
  app_timezone: string;
  today_date: string;
  total_appointments: number;
  pending_count: number;
  confirmed_count: number;
  completed_count: number;
  cancelled_count: number;
  rejected_count: number;
  reschedule_requested_count: number;
  no_show_count: number;
  today_appointments_count: number;
  doctor_statistics: AdminDoctorAppointmentStat[];
}
