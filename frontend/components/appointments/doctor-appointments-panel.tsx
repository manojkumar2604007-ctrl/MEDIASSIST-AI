"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  Bell,
  CalendarClock,
  CalendarOff,
  CheckCircle2,
  ClipboardEdit,
  Plus,
  RefreshCw,
  Trash2,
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
  SLOT_DURATION_OPTIONS,
  WEEKDAY_LABELS,
  getAppointmentStatusMeta,
  validateAvailabilityWindowInput,
  validateConsultationCompletionInput,
  validateReasonInput,
} from "@/lib/phase10-validation";
import {
  approveRescheduleRequest,
  cancelAppointment,
  completeAppointment,
  completeConsultation,
  confirmAppointment,
  createDoctorAvailability,
  createDoctorAvailabilityException,
  deleteDoctorAvailability,
  deleteDoctorAvailabilityException,
  getMyDoctorSchedule,
  listMyDoctorAppointments,
  markAppointmentNoShow,
  rejectAppointment,
  rejectRescheduleRequest,
  sendAppointmentReminder,
  startConsultation,
  updateConsultation,
} from "@/services/appointments";
import type {
  AppointmentRecord,
  AppointmentStatus,
  AvailabilityExceptionType,
  DoctorScheduleData,
} from "@/types/appointment";

export function DoctorAppointmentsPanel() {
  const { authorizedRequest } = useAuth();
  const [notifSignal, setNotifSignal] = useState(0);

  const [schedule, setSchedule] = useState<DoctorScheduleData | null>(null);
  const [appointments, setAppointments] = useState<AppointmentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<AppointmentStatus | "">("");
  const [dateFilter, setDateFilter] = useState("");

  // Schedule form
  const [weekday, setWeekday] = useState(0);
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("13:00");
  const [slotDuration, setSlotDuration] = useState<number>(30);

  // Exception form
  const [exceptionDate, setExceptionDate] = useState(() =>
    new Date().toISOString().slice(0, 10)
  );
  const [exceptionType, setExceptionType] =
    useState<AvailabilityExceptionType>("UNAVAILABLE_ALL_DAY");
  const [exStartTime, setExStartTime] = useState("13:00");
  const [exEndTime, setExEndTime] = useState("14:00");
  const [exReason, setExReason] = useState("");

  // Reject / Cancel inline action
  const [actionTarget, setActionTarget] = useState<{
    id: string;
    mode: "reject" | "cancel";
  } | null>(null);
  const [actionReason, setActionReason] = useState("");

  // Consultation editor
  const [consultTarget, setConsultTarget] = useState<AppointmentRecord | null>(
    null
  );
  const [consultNotes, setConsultNotes] = useState("");
  const [consultSummary, setConsultSummary] = useState("");
  const [consultInstructions, setConsultInstructions] = useState("");
  const [followUpRecommended, setFollowUpRecommended] = useState(false);

  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    const [schedRes, apptRes] = await Promise.all([
      getMyDoctorSchedule(authorizedRequest),
      listMyDoctorAppointments(authorizedRequest, {
        status: statusFilter,
        appointmentDate: dateFilter || undefined,
      }),
    ]);
    if (schedRes.ok && schedRes.data) {
      setSchedule(schedRes.data);
    }
    if (apptRes.ok && apptRes.data) {
      setAppointments(apptRes.data.appointments);
    }
    setLoading(false);
  }, [authorizedRequest, dateFilter, statusFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAddAvailability = async (e: FormEvent) => {
    e.preventDefault();
    const err = validateAvailabilityWindowInput(startTime, endTime, slotDuration);
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    const res = await createDoctorAvailability(authorizedRequest, {
      weekday,
      start_time: `${startTime}:00`,
      end_time: `${endTime}:00`,
      slot_duration_minutes: slotDuration,
    });
    if (res.ok) {
      setToast({ type: "success", text: "Availability window saved." });
      await loadAll();
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to add schedule window.",
      });
    }
  };

  const handleAddException = async (e: FormEvent) => {
    e.preventDefault();
    const res = await createDoctorAvailabilityException(authorizedRequest, {
      exception_date: exceptionDate,
      exception_type: exceptionType,
      start_time:
        exceptionType === "UNAVAILABLE_ALL_DAY" ? undefined : `${exStartTime}:00`,
      end_time:
        exceptionType === "UNAVAILABLE_ALL_DAY" ? undefined : `${exEndTime}:00`,
      reason: exReason.trim() || undefined,
    });
    if (res.ok) {
      setToast({ type: "success", text: "Schedule exception saved." });
      setExReason("");
      await loadAll();
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to save exception.",
      });
    }
  };

  const handleSubmitAction = async () => {
    if (!actionTarget) return;
    const err = validateReasonInput(actionReason);
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    const res =
      actionTarget.mode === "reject"
        ? await rejectAppointment(
            authorizedRequest,
            actionTarget.id,
            actionReason.trim()
          )
        : await cancelAppointment(
            authorizedRequest,
            actionTarget.id,
            actionReason.trim()
          );
    if (res.ok) {
      setToast({
        type: "success",
        text:
          actionTarget.mode === "reject"
            ? "Appointment request rejected."
            : "Appointment cancelled.",
      });
      setActionTarget(null);
      setActionReason("");
      await loadAll();
      setNotifSignal((v) => v + 1);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Action failed.",
      });
    }
  };

  const openConsultation = async (appt: AppointmentRecord) => {
    if (!appt.consultation) {
      const started = await startConsultation(authorizedRequest, appt.id);
      if (!started.ok) {
        setToast({
          type: "error",
          text: started.errorMessage || "Unable to start consultation.",
        });
        return;
      }
    }
    setConsultTarget(appt);
    setConsultNotes(appt.consultation?.consultation_notes ?? "");
    setConsultSummary(appt.consultation?.consultation_summary ?? "");
    setConsultInstructions(appt.consultation?.patient_instructions ?? "");
    setFollowUpRecommended(appt.consultation?.follow_up_recommended ?? false);
    await loadAll();
  };

  const handleSaveConsultNotes = async () => {
    if (!consultTarget) return;
    const res = await updateConsultation(authorizedRequest, consultTarget.id, {
      consultation_notes: consultNotes.trim() || undefined,
      consultation_summary: consultSummary.trim() || undefined,
      patient_instructions: consultInstructions.trim() || undefined,
      follow_up_recommended: followUpRecommended,
    });
    if (res.ok) {
      setToast({ type: "success", text: "Consultation notes saved." });
      await loadAll();
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to update consultation.",
      });
    }
  };

  const handleCompleteConsult = async (e: FormEvent) => {
    e.preventDefault();
    if (!consultTarget) return;
    const err = validateConsultationCompletionInput(consultSummary);
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    const res = await completeConsultation(
      authorizedRequest,
      consultTarget.id,
      {
        consultation_summary: consultSummary.trim(),
        patient_instructions: consultInstructions.trim() || undefined,
        consultation_notes: consultNotes.trim() || undefined,
        follow_up_recommended: followUpRecommended,
      }
    );
    if (res.ok) {
      setToast({
        type: "success",
        text: "Consultation completed and summary shared with patient.",
      });
      setConsultTarget(null);
      await loadAll();
      setNotifSignal((v) => v + 1);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to complete consultation.",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sky-100 bg-white p-5 shadow-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Badge tone="darkBlue">Appointment Management</Badge>
            <Badge tone="green">
              Timezone: {schedule?.app_timezone ?? "Asia/Kolkata"}
            </Badge>
          </div>
          <h2 className="text-xl font-bold text-[#0f2b4c]">
            Clinician Schedule, Appointment Queue &amp; Consultations
          </h2>
          <p className="text-xs text-slate-600">
            Configure weekly working windows &amp; breaks, confirm or decline requests, and manage private consultation notes separately from Phase 5 clinical encounters.
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            void loadAll();
            setNotifSignal((v) => v + 1);
          }}
          disabled={loading}
        >
          <RefreshCw
            className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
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

      {/* Schedule & Exception Management */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="border-sky-100">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <CalendarClock className="h-4 w-4 text-sky-600" aria-hidden="true" />
              Weekly Working Hours
            </CardTitle>
            <CardDescription>
              Add multiple non-overlapping blocks per weekday to define lunch/break gaps.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={(e) => void handleAddAvailability(e)} className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
              <select
                value={weekday}
                onChange={(e) => setWeekday(Number(e.target.value))}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-2"
              >
                {Object.entries(WEEKDAY_LABELS).map(([num, label]) => (
                  <option key={num} value={num}>
                    {label}
                  </option>
                ))}
              </select>
              <input
                type="time"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="rounded-lg border border-slate-200 px-2.5 py-2"
              />
              <input
                type="time"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="rounded-lg border border-slate-200 px-2.5 py-2"
              />
              <select
                value={slotDuration}
                onChange={(e) => setSlotDuration(Number(e.target.value))}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-2"
              >
                {SLOT_DURATION_OPTIONS.map((d) => (
                  <option key={d} value={d}>
                    {d} min
                  </option>
                ))}
              </select>
              <Button type="submit" size="sm" className="col-span-2 sm:col-span-4">
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add Schedule Window
              </Button>
            </form>

            <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1 text-xs">
              {schedule?.availabilities.length ? (
                schedule.availabilities.map((av) => (
                  <div
                    key={av.id}
                    className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2"
                  >
                    <span>
                      <strong className="text-[#0f2b4c]">
                        {WEEKDAY_LABELS[av.weekday]}:
                      </strong>{" "}
                      {av.start_time.slice(0, 5)} – {av.end_time.slice(0, 5)} (
                      {av.slot_duration_minutes}m)
                    </span>
                    <button
                      type="button"
                      onClick={async () => {
                        await deleteDoctorAvailability(authorizedRequest, av.id);
                        await loadAll();
                      }}
                      className="text-rose-600 hover:text-rose-800"
                      aria-label="Remove schedule"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                ))
              ) : (
                <p className="text-slate-500">No recurring schedule windows added.</p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card className="border-sky-100">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <CalendarOff className="h-4 w-4 text-sky-600" aria-hidden="true" />
              Unavailable Dates &amp; Temporary Changes
            </CardTitle>
            <CardDescription>
              Block holidays, add break overrides, or open extra consultation hours.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={(e) => void handleAddException(e)} className="space-y-2 text-xs">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input
                  type="date"
                  value={exceptionDate}
                  onChange={(e) => setExceptionDate(e.target.value)}
                  className="rounded-lg border border-slate-200 px-2.5 py-2"
                />
                <select
                  value={exceptionType}
                  onChange={(e) =>
                    setExceptionType(e.target.value as AvailabilityExceptionType)
                  }
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-2"
                >
                  <option value="UNAVAILABLE_ALL_DAY">Unavailable All Day</option>
                  <option value="UNAVAILABLE_PERIOD">Unavailable Break Period</option>
                  <option value="EXTRA_AVAILABLE_PERIOD">Extra Available Period</option>
                </select>
              </div>
              {exceptionType !== "UNAVAILABLE_ALL_DAY" ? (
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="time"
                    value={exStartTime}
                    onChange={(e) => setExStartTime(e.target.value)}
                    className="rounded-lg border border-slate-200 px-2.5 py-2"
                  />
                  <input
                    type="time"
                    value={exEndTime}
                    onChange={(e) => setExEndTime(e.target.value)}
                    className="rounded-lg border border-slate-200 px-2.5 py-2"
                  />
                </div>
              ) : null}
              <input
                type="text"
                value={exReason}
                onChange={(e) => setExReason(e.target.value)}
                placeholder="Optional note (e.g. Surgical rounds, Conference)"
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2"
              />
              <Button type="submit" variant="secondary" size="sm" className="w-full">
                Save Schedule Override
              </Button>
            </form>

            <div className="space-y-1.5 max-h-36 overflow-y-auto pr-1 text-xs">
              {schedule?.exceptions.length ? (
                schedule.exceptions.map((ex) => (
                  <div
                    key={ex.id}
                    className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2"
                  >
                    <span>
                      <strong className="text-[#0f2b4c]">{ex.exception_date}:</strong>{" "}
                      {ex.exception_type}{" "}
                      {ex.start_time && ex.end_time
                        ? `(${ex.start_time.slice(0, 5)}–${ex.end_time.slice(0, 5)})`
                        : ""}
                    </span>
                    <button
                      type="button"
                      onClick={async () => {
                        await deleteDoctorAvailabilityException(
                          authorizedRequest,
                          ex.id
                        );
                        await loadAll();
                      }}
                      className="text-rose-600 hover:text-rose-800"
                      aria-label="Remove override"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                ))
              ) : (
                <p className="text-slate-500">No date overrides configured.</p>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Appointment Queue & Consultation Editor */}
      <Card className="border-sky-100">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="text-base">
                Doctor Appointment Queue
              </CardTitle>
              <CardDescription>
                Filter by status or date, confirm/decline requests, and record consultation summaries.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <input
                type="date"
                value={dateFilter}
                onChange={(e) => setDateFilter(e.target.value)}
                className="rounded-lg border border-slate-200 px-2.5 py-1.5"
              />
              <select
                value={statusFilter}
                onChange={(e) =>
                  setStatusFilter(e.target.value as AppointmentStatus | "")
                }
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5"
              >
                <option value="">All Statuses</option>
                <option value="PENDING">Pending</option>
                <option value="CONFIRMED">Confirmed</option>
                <option value="RESCHEDULE_REQUESTED">Reschedule Requested</option>
                <option value="COMPLETED">Completed</option>
                <option value="CANCELLED">Cancelled</option>
                <option value="REJECTED">Rejected</option>
                <option value="NO_SHOW">No-Show</option>
              </select>
              {dateFilter ? (
                <Button variant="outline" size="sm" onClick={() => setDateFilter("")}>
                  Clear Date
                </Button>
              ) : null}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {appointments.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-600">
              No appointments match the current filters.
            </p>
          ) : (
            <div className="space-y-3">
              {appointments.map((appt) => {
                const sMeta = getAppointmentStatusMeta(appt.status);
                const pendingPatientResched = appt.reschedule_requests.find(
                  (r) =>
                    r.request_status === "PENDING" &&
                    r.requested_by_role === "patient"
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
                            {appt.patient_name}
                          </span>
                          <Badge tone={sMeta.tone}>{sMeta.label}</Badge>
                          <Badge tone="neutral">
                            {APPOINTMENT_TYPE_LABELS[appt.appointment_type]}
                          </Badge>
                        </div>
                        <p className="text-slate-600">
                          {appt.appointment_date} • {appt.local_start_time} –{" "}
                          {appt.local_end_time} ({appt.app_timezone})
                        </p>
                        <p className="text-slate-700">
                          <span className="font-semibold">Reason:</span>{" "}
                          {appt.appointment_reason}
                        </p>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        {appt.status === "PENDING" ? (
                          <>
                            <Button
                              size="sm"
                              onClick={async () => {
                                const r = await confirmAppointment(
                                  authorizedRequest,
                                  appt.id
                                );
                                if (r.ok) {
                                  await loadAll();
                                  setNotifSignal((v) => v + 1);
                                }
                              }}
                            >
                              Confirm
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setActionTarget({ id: appt.id, mode: "reject" });
                                setActionReason("");
                              }}
                            >
                              Reject
                            </Button>
                          </>
                        ) : null}

                        {appt.status === "CONFIRMED" ? (
                          <>
                            <Button
                              size="sm"
                              onClick={() => void openConsultation(appt)}
                            >
                              <ClipboardEdit className="h-3.5 w-3.5" aria-hidden="true" />
                              {appt.consultation ? "Open Consultation" : "Start Consultation"}
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={async () => {
                                const r = await sendAppointmentReminder(
                                  authorizedRequest,
                                  appt.id
                                );
                                if (r.ok) {
                                  setToast({
                                    type: "success",
                                    text: "Reminder notification sent to patient.",
                                  });
                                }
                              }}
                            >
                              <Bell className="h-3.5 w-3.5" aria-hidden="true" />
                              Remind
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={async () => {
                                await completeAppointment(authorizedRequest, appt.id);
                                await loadAll();
                              }}
                            >
                              Mark Done
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={async () => {
                                await markAppointmentNoShow(authorizedRequest, appt.id);
                                await loadAll();
                              }}
                            >
                              No-Show
                            </Button>
                          </>
                        ) : null}

                        {appt.status === "PENDING" || appt.status === "CONFIRMED" ? (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setActionTarget({ id: appt.id, mode: "cancel" });
                              setActionReason("");
                            }}
                          >
                            Cancel
                          </Button>
                        ) : null}
                      </div>
                    </div>

                    {pendingPatientResched ? (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50 p-3">
                        <p className="text-xs text-[#0f2b4c]">
                          Patient requested reschedule to{" "}
                          <strong>
                            {pendingPatientResched.local_proposed_date}{" "}
                            {pendingPatientResched.local_proposed_start_time}
                          </strong>{" "}
                          — {pendingPatientResched.reason}
                        </p>
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            onClick={async () => {
                              const r = await approveRescheduleRequest(
                                authorizedRequest,
                                pendingPatientResched.id
                              );
                              if (r.ok) {
                                await loadAll();
                                setNotifSignal((v) => v + 1);
                              }
                            }}
                          >
                            Approve Move
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={async () => {
                              const r = await rejectRescheduleRequest(
                                authorizedRequest,
                                pendingPatientResched.id
                              );
                              if (r.ok) {
                                await loadAll();
                                setNotifSignal((v) => v + 1);
                              }
                            }}
                          >
                            Decline Move
                          </Button>
                        </div>
                      </div>
                    ) : null}

                    {actionTarget?.id === appt.id ? (
                      <div className="space-y-2 rounded-xl border border-rose-200 bg-rose-50/70 p-3">
                        <label className="block font-semibold text-rose-900">
                          {actionTarget.mode === "reject"
                            ? "Rejection Reason (Required)"
                            : "Cancellation Reason (Required)"}
                        </label>
                        <div className="flex flex-wrap gap-2">
                          <input
                            type="text"
                            value={actionReason}
                            onChange={(e) => setActionReason(e.target.value)}
                            placeholder="Enter reason..."
                            className="flex-1 rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-xs"
                          />
                          <Button size="sm" onClick={() => void handleSubmitAction()}>
                            Submit
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setActionTarget(null)}
                          >
                            Close
                          </Button>
                        </div>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}

          {consultTarget ? (
            <form
              onSubmit={(e) => void handleCompleteConsult(e)}
              className="space-y-3 rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-xs"
            >
              <div className="flex items-center justify-between">
                <p className="font-semibold text-[#0f2b4c]">
                  Consultation Notes — {consultTarget.patient_name} (
                  {consultTarget.appointment_date} {consultTarget.local_start_time})
                </p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setConsultTarget(null)}
                >
                  Close
                </Button>
              </div>
              <textarea
                rows={2}
                value={consultNotes}
                onChange={(e) => setConsultNotes(e.target.value)}
                placeholder="Private clinician working notes (hidden from patient & admin)..."
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
              />
              <textarea
                rows={2}
                value={consultSummary}
                onChange={(e) => setConsultSummary(e.target.value)}
                placeholder="Patient-shared consultation summary (required to complete)..."
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
              />
              <textarea
                rows={2}
                value={consultInstructions}
                onChange={(e) => setConsultInstructions(e.target.value)}
                placeholder="Patient care instructions (shared with patient)..."
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
              />
              <label className="flex items-center gap-2 font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={followUpRecommended}
                  onChange={(e) => setFollowUpRecommended(e.target.checked)}
                />
                Follow-up appointment recommended
              </label>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => void handleSaveConsultNotes()}
                >
                  Save Draft Notes
                </Button>
                <Button type="submit" size="sm">
                  Complete Consultation &amp; Share Summary
                </Button>
              </div>
            </form>
          ) : null}
        </CardContent>
      </Card>

      <NotificationsCenter refreshSignal={notifSignal} />
    </div>
  );
}
