import type {
  AppointmentStatus,
  AppointmentType,
} from "../types/appointment";

export const WEEKDAY_LABELS: Record<number, string> = {
  0: "Monday",
  1: "Tuesday",
  2: "Wednesday",
  3: "Thursday",
  4: "Friday",
  5: "Saturday",
  6: "Sunday",
};

export const SLOT_DURATION_OPTIONS = [15, 20, 30, 45, 60] as const;

export const APPOINTMENT_TYPE_LABELS: Record<AppointmentType, string> = {
  INITIAL_CONSULTATION: "Initial Consultation",
  FOLLOW_UP: "Follow-up Visit",
  EYE_EXAMINATION: "Eye Examination",
  REPORT_REVIEW: "Report Review",
  OTHER: "Other",
};

export function getAppointmentStatusMeta(
  status: AppointmentStatus
): { label: string; tone: "amber" | "blue" | "green" | "red" | "darkBlue" | "neutral" } {
  switch (status) {
    case "PENDING":
      return { label: "Pending Approval", tone: "amber" };
    case "CONFIRMED":
      return { label: "Confirmed", tone: "blue" };
    case "RESCHEDULE_REQUESTED":
      return { label: "Reschedule Pending", tone: "darkBlue" };
    case "COMPLETED":
      return { label: "Completed", tone: "green" };
    case "REJECTED":
      return { label: "Rejected", tone: "red" };
    case "CANCELLED":
      return { label: "Cancelled", tone: "neutral" };
    case "NO_SHOW":
      return { label: "No-Show", tone: "red" };
  }
}

export function validateAvailabilityWindowInput(
  startTime: string,
  endTime: string,
  durationMinutes: number
): string | null {
  if (!startTime || !endTime) {
    return "Start time and end time are required.";
  }
  if (endTime <= startTime) {
    return "End time must be after start time.";
  }
  if (!(SLOT_DURATION_OPTIONS as readonly number[]).includes(durationMinutes)) {
    return "Slot duration must be 15, 20, 30, 45, or 60 minutes.";
  }
  return null;
}

export function validateAppointmentBookingInput(
  doctorUserId: string,
  slotStartDatetime: string,
  reason: string
): string | null {
  if (!doctorUserId) {
    return "Select a verified doctor first.";
  }
  if (!slotStartDatetime) {
    return "Select an available appointment slot.";
  }
  const cleanReason = reason.trim();
  if (cleanReason.length < 3 || cleanReason.length > 500) {
    return "Appointment reason must be between 3 and 500 characters.";
  }
  return null;
}

export function validateReasonInput(reason: string, label = "Reason"): string | null {
  const cleaned = reason.trim();
  if (cleaned.length < 3) {
    return `${label} must be at least 3 characters.`;
  }
  return null;
}

export function validateConsultationCompletionInput(summary: string): string | null {
  const cleaned = summary.trim();
  if (cleaned.length < 5) {
    return "Consultation summary must be at least 5 characters before completing.";
  }
  return null;
}
