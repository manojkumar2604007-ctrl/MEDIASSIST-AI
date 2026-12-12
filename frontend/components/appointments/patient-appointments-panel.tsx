"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CalendarClock,
  CalendarPlus,
  CheckCircle2,
  Clock,
  RefreshCw,
  Search,
  Stethoscope,
  XCircle,
} from "lucide-react";

import { NotificationsCenter } from "@/components/appointments/notifications-center";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import {
  APPOINTMENT_TYPE_LABELS,
  getAppointmentStatusMeta,
  validateAppointmentBookingInput,
  validateReasonInput,
} from "@/lib/phase10-validation";
import {
  approveRescheduleRequest,
  bookAppointment,
  cancelAppointment,
  getDoctorAvailableSlots,
  listMyPatientAppointments,
  rejectRescheduleRequest,
  requestAppointmentReschedule,
} from "@/services/appointments";
import { listVerifiedDoctorsDirectory } from "@/services/consent";
import type {
  AppointmentRecord,
  AppointmentStatus,
  AppointmentType,
  AvailableSlotItem,
} from "@/types/appointment";
import type { VerifiedDoctorDirectoryItem } from "@/types/consent";

const STATUS_FILTERS: Array<{ value: AppointmentStatus | ""; label: string }> = [
  { value: "", label: "All" },
  { value: "PENDING", label: "Pending" },
  { value: "CONFIRMED", label: "Confirmed" },
  { value: "RESCHEDULE_REQUESTED", label: "Reschedule" },
  { value: "COMPLETED", label: "Completed" },
  { value: "CANCELLED", label: "Cancelled" },
  { value: "REJECTED", label: "Rejected" },
];

export function PatientAppointmentsPanel() {
  const { authorizedRequest } = useAuth();
  const [notifSignal, setNotifSignal] = useState(0);

  // Verified doctors + slots
  const [doctorSearch, setDoctorSearch] = useState("");
  const [doctors, setDoctors] = useState<VerifiedDoctorDirectoryItem[]>([]);
  const [selectedDoctorId, setSelectedDoctorId] = useState("");
  const [startDateFilter, setStartDateFilter] = useState(() =>
    new Date().toISOString().slice(0, 10)
  );
  const [slots, setSlots] = useState<AvailableSlotItem[]>([]);
  const [slotsTimezone, setSlotsTimezone] = useState("Asia/Kolkata");
  const [selectedSlotIso, setSelectedSlotIso] = useState("");
  const [loadingDoctors, setLoadingDoctors] = useState(true);
  const [loadingSlots, setLoadingSlots] = useState(false);

  // Booking form
  const [appointmentType, setAppointmentType] =
    useState<AppointmentType>("INITIAL_CONSULTATION");
  const [appointmentReason, setAppointmentReason] = useState("");
  const [patientNotes, setPatientNotes] = useState("");
  const [submittingBooking, setSubmittingBooking] = useState(false);

  // My appointments list & actions
  const [statusFilter, setStatusFilter] = useState<AppointmentStatus | "">("");
  const [appointments, setAppointments] = useState<AppointmentRecord[]>([]);
  const [loadingAppointments, setLoadingAppointments] = useState(true);

  const [cancelTargetId, setCancelTargetId] = useState<string | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [rescheduleTarget, setRescheduleTarget] =
    useState<AppointmentRecord | null>(null);
  const [rescheduleSlots, setRescheduleSlots] = useState<AvailableSlotItem[]>([]);
  const [rescheduleSlotIso, setRescheduleSlotIso] = useState("");
  const [rescheduleReason, setRescheduleReason] = useState("");

  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadDoctors = useCallback(
    async (query = doctorSearch) => {
      setLoadingDoctors(true);
      const res = await listVerifiedDoctorsDirectory(authorizedRequest, {
        search: query,
      });
      if (res.ok && res.data) {
        setDoctors(res.data.doctors);
        setSelectedDoctorId((prev) =>
          prev && res.data!.doctors.some((d) => d.doctor_user_id === prev)
            ? prev
            : (res.data!.doctors[0]?.doctor_user_id ?? "")
        );
      }
      setLoadingDoctors(false);
    },
    [authorizedRequest, doctorSearch]
  );

  const loadSlots = useCallback(
    async (doctorId = selectedDoctorId, start = startDateFilter) => {
      if (!doctorId) {
        setSlots([]);
        setSelectedSlotIso("");
        return;
      }
      setLoadingSlots(true);
      const endObj = new Date(`${start}T00:00:00Z`);
      endObj.setUTCDate(endObj.getUTCDate() + 14);
      const res = await getDoctorAvailableSlots(authorizedRequest, doctorId, {
        startDate: start,
        endDate: endObj.toISOString().slice(0, 10),
      });
      if (res.ok && res.data) {
        setSlots(res.data.slots);
        setSlotsTimezone(res.data.app_timezone);
        setSelectedSlotIso(res.data.slots[0]?.start_datetime ?? "");
      } else {
        setSlots([]);
        setSelectedSlotIso("");
      }
      setLoadingSlots(false);
    },
    [authorizedRequest, selectedDoctorId, startDateFilter]
  );

  const loadAppointments = useCallback(
    async (filter = statusFilter) => {
      setLoadingAppointments(true);
      const res = await listMyPatientAppointments(authorizedRequest, filter);
      if (res.ok && res.data) {
        setAppointments(res.data.appointments);
      }
      setLoadingAppointments(false);
    },
    [authorizedRequest, statusFilter]
  );

  useEffect(() => {
    void loadDoctors("");
    void loadAppointments("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void loadSlots(selectedDoctorId, startDateFilter);
  }, [selectedDoctorId, startDateFilter, loadSlots]);

  useEffect(() => {
    void loadAppointments(statusFilter);
  }, [statusFilter, loadAppointments]);

  const selectedDoctor =
    doctors.find((d) => d.doctor_user_id === selectedDoctorId) ?? null;

  const slotsByDate = slots.reduce<Record<string, AvailableSlotItem[]>>(
    (acc, slot) => {
      if (!acc[slot.local_date]) acc[slot.local_date] = [];
      acc[slot.local_date].push(slot);
      return acc;
    },
    {}
  );

  const handleBook = async (event: FormEvent) => {
    event.preventDefault();
    const err = validateAppointmentBookingInput(
      selectedDoctorId,
      selectedSlotIso,
      appointmentReason
    );
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    setSubmittingBooking(true);
    setToast(null);
    const res = await bookAppointment(authorizedRequest, {
      doctor_user_id: selectedDoctorId,
      start_datetime: selectedSlotIso,
      appointment_type: appointmentType,
      appointment_reason: appointmentReason.trim(),
      patient_notes: patientNotes.trim() || undefined,
    });
    if (res.ok && res.data) {
      setToast({
        type: "success",
        text: "Appointment request submitted cleanly. Waiting for doctor confirmation.",
      });
      setAppointmentReason("");
      setPatientNotes("");
      await Promise.all([
        loadAppointments(statusFilter),
        loadSlots(selectedDoctorId, startDateFilter),
      ]);
      setNotifSignal((v) => v + 1);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to submit appointment request.",
      });
    }
    setSubmittingBooking(false);
  };

  const handleConfirmCancel = async (appointmentId: string) => {
    const err = validateReasonInput(cancelReason, "Cancellation reason");
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    const res = await cancelAppointment(
      authorizedRequest,
      appointmentId,
      cancelReason.trim()
    );
    if (res.ok) {
      setToast({ type: "success", text: "Appointment cancelled." });
      setCancelTargetId(null);
      setCancelReason("");
      await Promise.all([
        loadAppointments(statusFilter),
        loadSlots(selectedDoctorId, startDateFilter),
      ]);
      setNotifSignal((v) => v + 1);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to cancel appointment.",
      });
    }
  };

  const openReschedule = async (appt: AppointmentRecord) => {
    setRescheduleTarget(appt);
    setRescheduleReason("");
    const start = new Date().toISOString().slice(0, 10);
    const res = await getDoctorAvailableSlots(
      authorizedRequest,
      appt.doctor_user_id,
      { startDate: start }
    );
    if (res.ok && res.data) {
      setRescheduleSlots(res.data.slots);
      setRescheduleSlotIso(res.data.slots[0]?.start_datetime ?? "");
    } else {
      setRescheduleSlots([]);
      setRescheduleSlotIso("");
    }
  };

  const handleSubmitReschedule = async (event: FormEvent) => {
    event.preventDefault();
    if (!rescheduleTarget) return;
    if (!rescheduleSlotIso) {
      setToast({ type: "error", text: "Choose a new available slot." });
      return;
    }
    const err = validateReasonInput(rescheduleReason, "Reschedule reason");
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    const res = await requestAppointmentReschedule(
      authorizedRequest,
      rescheduleTarget.id,
      {
        proposed_start_datetime: rescheduleSlotIso,
        reason: rescheduleReason.trim(),
      }
    );
    if (res.ok) {
      setToast({
        type: "success",
        text: "Reschedule request submitted for clinician review.",
      });
      setRescheduleTarget(null);
      await loadAppointments(statusFilter);
      setNotifSignal((v) => v + 1);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to request reschedule.",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sky-100 bg-white p-5 shadow-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge tone="blue">My Appointments</Badge>
            <Badge tone="green">Timezone: {slotsTimezone}</Badge>
          </div>
          <h2 className="text-xl font-bold text-[#0f2b4c]">
            Eye Care Scheduling &amp; Consultation History
          </h2>
          <p className="text-xs text-slate-600">
            Book slots with verified ophthalmologists/optometrists, manage reschedules, and view consultation summaries. Booking an appointment does not automatically share medical records unless you grant consent separately.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            void loadDoctors(doctorSearch);
            void loadAppointments(statusFilter);
            setNotifSignal((v) => v + 1);
          }}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Refresh
        </Button>
      </div>

      {toast ? (
        <div
          className={`flex items-start gap-2 rounded-xl border p-3.5 text-sm ${
            toast.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          )}
          <span>{toast.text}</span>
        </div>
      ) : null}

      {/* Booking Split Workspace */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Verified Doctor Browser */}
        <Card className="border-sky-100 lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Stethoscope className="h-4 w-4 text-sky-600" aria-hidden="true" />
              1. Browse Verified Specialists
            </CardTitle>
            <CardDescription>
              Only active, verified ophthalmologists &amp; optometrists can accept bookings.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void loadDoctors(doctorSearch);
              }}
              className="flex gap-2"
            >
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  type="text"
                  value={doctorSearch}
                  onChange={(e) => setDoctorSearch(e.target.value)}
                  placeholder="Search doctor or specialization..."
                  className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <Button type="submit" variant="secondary" size="sm">
                Find
              </Button>
            </form>

            {loadingDoctors ? (
              <div className="h-32 animate-pulse rounded-xl bg-slate-100" />
            ) : doctors.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-600">
                No verified doctors found matching your search.
              </p>
            ) : (
              <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
                {doctors.map((doc) => {
                  const selected = doc.doctor_user_id === selectedDoctorId;
                  return (
                    <button
                      key={doc.doctor_user_id}
                      type="button"
                      onClick={() => setSelectedDoctorId(doc.doctor_user_id)}
                      className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                        selected
                          ? "border-sky-500 bg-sky-50/70"
                          : "border-slate-200 bg-white hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#0f2b4c]">
                          {doc.full_name}
                        </span>
                        <Badge tone="green">Verified</Badge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-600">
                        {doc.specialization || "Ophthalmology"}{" "}
                        {doc.clinic_name ? `• ${doc.clinic_name}` : ""}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}

            {selectedDoctor ? (
              <div className="rounded-xl border border-sky-100 bg-sky-50/50 p-3 text-xs text-slate-700">
                <p className="font-semibold text-[#0f2b4c]">
                  {selectedDoctor.professional_title || "Specialist"} •{" "}
                  {selectedDoctor.full_name}
                </p>
                <p className="mt-1">
                  {selectedDoctor.qualification || "Verified Clinician"}
                  {selectedDoctor.experience_years !== null
                    ? ` • ${selectedDoctor.experience_years} yrs experience`
                    : ""}
                </p>
              </div>
            ) : null}
          </CardContent>
        </Card>

        {/* Slot Selection & Booking Request */}
        <Card className="border-sky-100 lg:col-span-7">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <CalendarPlus className="h-4 w-4 text-sky-600" aria-hidden="true" />
              2. Select Available Slot &amp; Submit Request ({slotsTimezone})
            </CardTitle>
            <CardDescription>
              Slots are generated authoritatively from the doctor&apos;s verified schedule and exclude breaks &amp; reserved times.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <label className="text-xs font-semibold text-slate-700">
                Starting Date:
              </label>
              <input
                type="date"
                value={startDateFilter}
                onChange={(e) => setStartDateFilter(e.target.value)}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
              />
            </div>

            {loadingSlots ? (
              <div className="h-28 animate-pulse rounded-xl bg-slate-100" />
            ) : slots.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-600">
                No available slots in this 14-day window for the selected doctor.
              </p>
            ) : (
              <div className="space-y-3 max-h-52 overflow-y-auto pr-1">
                {Object.entries(slotsByDate).map(([day, daySlots]) => (
                  <div key={day} className="space-y-1.5">
                    <p className="text-xs font-semibold text-[#0f2b4c]">{day}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {daySlots.map((slot) => (
                        <button
                          key={slot.start_datetime}
                          type="button"
                          onClick={() => setSelectedSlotIso(slot.start_datetime)}
                          className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                            selectedSlotIso === slot.start_datetime
                              ? "border-sky-600 bg-sky-600 text-white"
                              : "border-slate-200 bg-white text-slate-700 hover:bg-sky-50"
                          }`}
                        >
                          {slot.local_start_time} – {slot.local_end_time}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <form onSubmit={(e) => void handleBook(e)} className="space-y-3 border-t border-slate-100 pt-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Appointment Type
                  </label>
                  <select
                    value={appointmentType}
                    onChange={(e) =>
                      setAppointmentType(e.target.value as AppointmentType)
                    }
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
                  >
                    {Object.entries(APPOINTMENT_TYPE_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Reason for Visit *
                  </label>
                  <input
                    type="text"
                    value={appointmentReason}
                    onChange={(e) => setAppointmentReason(e.target.value)}
                    placeholder="e.g. Blurry vision follow-up"
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Patient Notes (Optional)
                </label>
                <textarea
                  rows={2}
                  value={patientNotes}
                  onChange={(e) => setPatientNotes(e.target.value)}
                  placeholder="Optional symptom context..."
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <Button
                type="submit"
                size="sm"
                disabled={submittingBooking || !selectedSlotIso}
              >
                <Clock className="h-4 w-4" aria-hidden="true" />
                {submittingBooking ? "Submitting Request..." : "Request Appointment"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Appointments History & Actions */}
      <Card className="border-sky-100">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <CalendarClock className="h-4 w-4 text-sky-600" aria-hidden="true" />
                My Appointment Requests &amp; History
              </CardTitle>
              <CardDescription>
                Filter by status, review clinician feedback, manage reschedules, and read shared consultation summaries.
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {STATUS_FILTERS.map((f) => (
                <button
                  key={f.label}
                  type="button"
                  onClick={() => setStatusFilter(f.value)}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                    statusFilter === f.value
                      ? "bg-sky-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {loadingAppointments ? (
            <div className="h-32 animate-pulse rounded-xl bg-slate-100" />
          ) : appointments.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-600">
              No appointments found for the selected filter.
            </p>
          ) : (
            <div className="space-y-3">
              {appointments.map((appt) => {
                const sMeta = getAppointmentStatusMeta(appt.status);
                const canModify =
                  appt.status === "PENDING" || appt.status === "CONFIRMED";
                const pendingDoctorResched = appt.reschedule_requests.find(
                  (r) =>
                    r.request_status === "PENDING" &&
                    r.requested_by_role === "doctor"
                );
                return (
                  <div
                    key={appt.id}
                    className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 text-xs"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-[#0f2b4c]">
                            Dr. {appt.doctor_name}
                          </span>
                          <Badge tone={sMeta.tone}>{sMeta.label}</Badge>
                          <Badge tone="neutral">
                            {APPOINTMENT_TYPE_LABELS[appt.appointment_type]}
                          </Badge>
                        </div>
                        <p className="text-slate-600">
                          {appt.appointment_date} • {appt.local_start_time} –{" "}
                          {appt.local_end_time} ({appt.app_timezone})
                          {appt.doctor_specialization
                            ? ` • ${appt.doctor_specialization}`
                            : ""}
                        </p>
                        <p className="text-slate-700">
                          <span className="font-semibold">Reason:</span>{" "}
                          {appt.appointment_reason}
                        </p>
                        {appt.rejection_reason ? (
                          <p className="text-rose-700">
                            <span className="font-semibold">Rejection reason:</span>{" "}
                            {appt.rejection_reason}
                          </p>
                        ) : null}
                        {appt.cancellation_reason ? (
                          <p className="text-slate-600">
                            <span className="font-semibold">Cancellation reason:</span>{" "}
                            {appt.cancellation_reason}
                          </p>
                        ) : null}
                      </div>

                      <div className="flex flex-wrap gap-2">
                        {canModify ? (
                          <>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => void openReschedule(appt)}
                            >
                              Request Reschedule
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setCancelTargetId(appt.id);
                                setCancelReason("");
                              }}
                            >
                              <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                              Cancel
                            </Button>
                          </>
                        ) : null}
                      </div>
                    </div>

                    {pendingDoctorResched ? (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50 p-3">
                        <p className="text-xs text-[#0f2b4c]">
                          Doctor proposed rescheduling to{" "}
                          <strong>
                            {pendingDoctorResched.local_proposed_date}{" "}
                            {pendingDoctorResched.local_proposed_start_time}
                          </strong>{" "}
                          — {pendingDoctorResched.reason}
                        </p>
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            onClick={async () => {
                              const r = await approveRescheduleRequest(
                                authorizedRequest,
                                pendingDoctorResched.id
                              );
                              if (r.ok) {
                                await loadAppointments(statusFilter);
                                setNotifSignal((v) => v + 1);
                              }
                            }}
                          >
                            Approve
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={async () => {
                              const r = await rejectRescheduleRequest(
                                authorizedRequest,
                                pendingDoctorResched.id
                              );
                              if (r.ok) {
                                await loadAppointments(statusFilter);
                                setNotifSignal((v) => v + 1);
                              }
                            }}
                          >
                            Decline
                          </Button>
                        </div>
                      </div>
                    ) : null}

                    {cancelTargetId === appt.id ? (
                      <div className="space-y-2 rounded-xl border border-rose-200 bg-rose-50/70 p-3">
                        <label className="block font-semibold text-rose-900">
                          Cancellation Reason (Required)
                        </label>
                        <div className="flex flex-wrap gap-2">
                          <input
                            type="text"
                            value={cancelReason}
                            onChange={(e) => setCancelReason(e.target.value)}
                            placeholder="Explain why you need to cancel..."
                            className="flex-1 rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-xs focus:outline-none"
                          />
                          <Button
                            size="sm"
                            onClick={() => void handleConfirmCancel(appt.id)}
                          >
                            Confirm Cancel
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setCancelTargetId(null)}
                          >
                            Close
                          </Button>
                        </div>
                      </div>
                    ) : null}

                    {appt.consultation ? (
                      <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <p className="font-semibold text-emerald-950">
                            Consultation Summary ({appt.consultation.consultation_status})
                          </p>
                          {appt.consultation.follow_up_recommended ? (
                            <Badge tone="blue">Follow-up Recommended</Badge>
                          ) : null}
                        </div>
                        <p className="text-slate-700">
                          {appt.consultation.consultation_summary ||
                            "Consultation is currently in progress."}
                        </p>
                        {appt.consultation.patient_instructions ? (
                          <p className="text-slate-700">
                            <span className="font-semibold">Instructions:</span>{" "}
                            {appt.consultation.patient_instructions}
                          </p>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}

          {rescheduleTarget ? (
            <form
              onSubmit={(e) => void handleSubmitReschedule(e)}
              className="space-y-3 rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-xs"
            >
              <div className="flex items-center justify-between">
                <p className="font-semibold text-[#0f2b4c]">
                  Request Reschedule for Dr. {rescheduleTarget.doctor_name} (Currently{" "}
                  {rescheduleTarget.appointment_date}{" "}
                  {rescheduleTarget.local_start_time})
                </p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setRescheduleTarget(null)}
                >
                  Close
                </Button>
              </div>
              {rescheduleSlots.length === 0 ? (
                <p className="text-slate-600">
                  No alternative slots found in the next 14 days.
                </p>
              ) : (
                <select
                  value={rescheduleSlotIso}
                  onChange={(e) => setRescheduleSlotIso(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                >
                  {rescheduleSlots.map((s) => (
                    <option key={s.start_datetime} value={s.start_datetime}>
                      {s.local_date} • {s.local_start_time} – {s.local_end_time} (
                      {s.timezone})
                    </option>
                  ))}
                </select>
              )}
              <input
                type="text"
                value={rescheduleReason}
                onChange={(e) => setRescheduleReason(e.target.value)}
                placeholder="Reason for rescheduling..."
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
              />
              <Button type="submit" size="sm" disabled={!rescheduleSlotIso}>
                Submit Reschedule Request
              </Button>
            </form>
          ) : null}
        </CardContent>
      </Card>

      <NotificationsCenter refreshSignal={notifSignal} />
    </div>
  );
}
