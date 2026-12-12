"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Edit3,
  Eye,
  FileText,
  RefreshCw,
  Save,
} from "lucide-react";

import { EncounterDetailCard } from "@/components/medical-records/encounter-detail-card";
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
import { getVerificationStatusMeta } from "@/lib/phase4-validation";
import {
  ENCOUNTER_TYPE_LABELS,
  getEncounterStatusMeta,
} from "@/lib/phase5-validation";
import {
  createMyEyeHistory,
  getMyEncounterDetail,
  getMyEyeHistory,
  getMyMedicalTimeline,
  listMyEncounters,
  updateMyEyeHistory,
} from "@/services/medical-records";
import type { DoctorVerificationStatus } from "@/types/auth";
import type {
  EncounterDetail,
  EncounterSummary,
  PatientEyeMedicalHistory,
  PatientEyeMedicalHistoryPayload,
  PatientTimelineEntry,
} from "@/types/medical-record";

const EMPTY_HISTORY_FORM: PatientEyeMedicalHistoryPayload = {
  past_eye_conditions: "",
  previous_eye_surgeries: "",
  family_eye_history: "",
  systemic_medical_conditions: "",
  current_medications: "",
  known_allergies: "",
  contact_lens_usage: "",
  glasses_usage: "",
  smoking_history: "",
  additional_notes: "",
};

function historyToForm(
  history: PatientEyeMedicalHistory
): PatientEyeMedicalHistoryPayload {
  return {
    past_eye_conditions: history.past_eye_conditions ?? "",
    previous_eye_surgeries: history.previous_eye_surgeries ?? "",
    family_eye_history: history.family_eye_history ?? "",
    systemic_medical_conditions: history.systemic_medical_conditions ?? "",
    current_medications: history.current_medications ?? "",
    known_allergies: history.known_allergies ?? "",
    contact_lens_usage: history.contact_lens_usage ?? "",
    glasses_usage: history.glasses_usage ?? "",
    smoking_history: history.smoking_history ?? "",
    additional_notes: history.additional_notes ?? "",
  };
}

export function PatientMedicalRecords() {
  const { authorizedRequest } = useAuth();

  const [sectionTab, setSectionTab] = useState<"records" | "history">("records");
  const [history, setHistory] = useState<PatientEyeMedicalHistory | null>(null);
  const [historyForm, setHistoryForm] =
    useState<PatientEyeMedicalHistoryPayload>(EMPTY_HISTORY_FORM);
  const [editingHistory, setEditingHistory] = useState(false);
  const [savingHistory, setSavingHistory] = useState(false);

  const [encounters, setEncounters] = useState<EncounterSummary[]>([]);
  const [timeline, setTimeline] = useState<PatientTimelineEntry[]>([]);
  const [selectedEncounter, setSelectedEncounter] =
    useState<EncounterDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);

    const [historyRes, encountersRes, timelineRes] = await Promise.all([
      getMyEyeHistory(authorizedRequest),
      listMyEncounters(authorizedRequest),
      getMyMedicalTimeline(authorizedRequest),
    ]);

    if (historyRes.ok && historyRes.data) {
      setHistory(historyRes.data);
      setHistoryForm(historyToForm(historyRes.data));
      setEditingHistory(false);
    } else if (historyRes.statusCode === 404) {
      setHistory(null);
      setHistoryForm(EMPTY_HISTORY_FORM);
    } else {
      setErrorMsg(historyRes.errorMessage ?? "Unable to load eye history.");
    }

    if (encountersRes.ok && encountersRes.data) {
      setEncounters(encountersRes.data.encounters);
    } else {
      setErrorMsg(encountersRes.errorMessage ?? "Unable to load medical encounters.");
    }

    if (timelineRes.ok && timelineRes.data) {
      setTimeline(timelineRes.data.entries);
    }

    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleOpenEncounter = async (encounterId: string) => {
    setLoadingDetail(true);
    setToast(null);
    const res = await getMyEncounterDetail(authorizedRequest, encounterId);
    if (res.ok && res.data) {
      setSelectedEncounter(res.data);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Failed to open encounter record.",
      });
    }
    setLoadingDetail(false);
  };

  const handleSaveHistory = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSavingHistory(true);
    setToast(null);

    const res = history
      ? await updateMyEyeHistory(authorizedRequest, historyForm)
      : await createMyEyeHistory(authorizedRequest, historyForm);

    if (res.ok && res.data) {
      setHistory(res.data);
      setHistoryForm(historyToForm(res.data));
      setEditingHistory(false);
      setToast({
        type: "success",
        text: history
          ? "Patient-reported eye history updated."
          : "Patient-reported eye history saved.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to save eye medical history.",
      });
    }
    setSavingHistory(false);
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="blue">My Eye Medical Records</Badge>
            <Badge tone="green">Consent-Protected Chart</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            Eye Medical Records &amp; History
          </h2>
          <p className="text-sm text-slate-600">
            Review your clinician-authored consultations, examinations, diagnoses,
            and manage your self-reported eye medical history.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={sectionTab === "records" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setSectionTab("records")}
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            Records &amp; Timeline ({encounters.length})
          </Button>
          <Button
            variant={sectionTab === "history" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setSectionTab("history")}
          >
            <ClipboardList className="h-4 w-4" aria-hidden="true" />
            My Eye History
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadAll()}
            disabled={loading}
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Refresh
          </Button>
        </div>
      </div>

      {toast ? (
        <div
          role="status"
          className={`flex items-center gap-2.5 rounded-2xl border px-4 py-3 text-sm ${
            toast.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : "border-rose-200 bg-rose-50 text-rose-950"
          }`}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
          )}
          <span>{toast.text}</span>
        </div>
      ) : null}

      {errorMsg ? (
        <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
          <div className="flex-1">
            <p className="font-semibold">Unable to load medical records</p>
            <p className="mt-0.5 text-xs">{errorMsg}</p>
          </div>
          <Button variant="outline" size="sm" onClick={() => void loadAll()}>
            Retry
          </Button>
        </div>
      ) : null}

      {loading ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="h-56 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          <div className="h-56 animate-pulse rounded-2xl border border-slate-200 bg-white" />
        </div>
      ) : sectionTab === "history" ? (
        <Card className="border-sky-100">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="mb-1.5 flex items-center gap-2">
                  <Badge tone="amber">PATIENT-REPORTED INFORMATION</Badge>
                  {history ? (
                    <span className="text-xs text-slate-500">
                      Last updated:{" "}
                      {new Date(history.updated_at).toLocaleString()}
                    </span>
                  ) : null}
                </div>
                <CardTitle className="text-lg">My Eye Medical History</CardTitle>
                <CardDescription>
                  Self-reported background information shared only with verified
                  clinicians to whom you grant EYE_MEDICAL_RECORDS consent.
                </CardDescription>
              </div>
              {history && !editingHistory ? (
                <Button
                  size="sm"
                  onClick={() => setEditingHistory(true)}
                >
                  <Edit3 className="h-4 w-4" aria-hidden="true" />
                  Edit Eye History
                </Button>
              ) : null}
            </div>
          </CardHeader>
          <CardContent>
            {editingHistory || !history ? (
              <form onSubmit={handleSaveHistory} className="space-y-4 text-sm">
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Past Eye Conditions
                    </span>
                    <textarea
                      rows={3}
                      value={historyForm.past_eye_conditions ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          past_eye_conditions: e.target.value,
                        }))
                      }
                      placeholder="e.g., Myopia, dry eyes, allergic conjunctivitis"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Previous Eye Surgeries
                    </span>
                    <textarea
                      rows={3}
                      value={historyForm.previous_eye_surgeries ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          previous_eye_surgeries: e.target.value,
                        }))
                      }
                      placeholder="e.g., LASIK right eye (2021), cataract surgery"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Family Eye History
                    </span>
                    <textarea
                      rows={3}
                      value={historyForm.family_eye_history ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          family_eye_history: e.target.value,
                        }))
                      }
                      placeholder="e.g., Mother diagnosed with glaucoma"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Systemic Medical Conditions
                    </span>
                    <textarea
                      rows={3}
                      value={historyForm.systemic_medical_conditions ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          systemic_medical_conditions: e.target.value,
                        }))
                      }
                      placeholder="e.g., Type 2 Diabetes, Hypertension"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Current Medications &amp; Eye Drops
                    </span>
                    <textarea
                      rows={2}
                      value={historyForm.current_medications ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          current_medications: e.target.value,
                        }))
                      }
                      placeholder="List oral medications or ophthalmic drops"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Known Allergies
                    </span>
                    <textarea
                      rows={2}
                      value={historyForm.known_allergies ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          known_allergies: e.target.value,
                        }))
                      }
                      placeholder="e.g., Sulfonamides, preservative sensitivity"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Contact Lens Usage
                    </span>
                    <input
                      type="text"
                      value={historyForm.contact_lens_usage ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          contact_lens_usage: e.target.value,
                        }))
                      }
                      placeholder="e.g., Daily soft lenses, 8 hrs/day, or None"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Glasses Usage
                    </span>
                    <input
                      type="text"
                      value={historyForm.glasses_usage ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          glasses_usage: e.target.value,
                        }))
                      }
                      placeholder="e.g., Distance prescription worn daily"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Smoking History (Optional)
                    </span>
                    <input
                      type="text"
                      value={historyForm.smoking_history ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          smoking_history: e.target.value,
                        }))
                      }
                      placeholder="e.g., Non-smoker"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-xs font-medium text-slate-700">
                      Additional Notes
                    </span>
                    <input
                      type="text"
                      value={historyForm.additional_notes ?? ""}
                      onChange={(e) =>
                        setHistoryForm((prev) => ({
                          ...prev,
                          additional_notes: e.target.value,
                        }))
                      }
                      placeholder="Any additional background notes"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                    />
                  </label>
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-2">
                  <Button type="submit" disabled={savingHistory}>
                    <Save className="h-4 w-4" aria-hidden="true" />
                    {savingHistory
                      ? "Saving..."
                      : history
                        ? "Save History Changes"
                        : "Save Eye History"}
                  </Button>
                  {history ? (
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        setHistoryForm(historyToForm(history));
                        setEditingHistory(false);
                      }}
                    >
                      Cancel
                    </Button>
                  ) : null}
                </div>
              </form>
            ) : (
              <div className="grid grid-cols-1 gap-4 text-sm md:grid-cols-2">
                {[
                  ["Past Eye Conditions", history.past_eye_conditions],
                  ["Previous Eye Surgeries", history.previous_eye_surgeries],
                  ["Family Eye History", history.family_eye_history],
                  ["Systemic Medical Conditions", history.systemic_medical_conditions],
                  ["Current Medications", history.current_medications],
                  ["Known Allergies", history.known_allergies],
                  ["Contact Lens Usage", history.contact_lens_usage],
                  ["Glasses Usage", history.glasses_usage],
                  ["Smoking History", history.smoking_history],
                  ["Additional Notes", history.additional_notes],
                ].map(([label, value]) => (
                  <div
                    key={label}
                    className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5"
                  >
                    <span className="text-xs font-medium text-slate-500">{label}</span>
                    <p className="mt-1 whitespace-pre-wrap font-medium text-slate-900">
                      {value || "Not provided"}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Consultation Timeline */}
          <Card className="border-sky-100 lg:col-span-5">
            <CardHeader>
              <div className="flex items-center gap-2">
                <CalendarClock className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                <CardTitle className="text-base">
                  Patient Medical Record Timeline
                </CardTitle>
              </div>
              <CardDescription>
                Chronological eye consultations, examination counts, and clinician status.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {timeline.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                  No eye medical encounters recorded yet. After you grant consent to a
                  verified eye-care specialist, clinical consultations will appear here.
                </div>
              ) : (
                <div className="space-y-3">
                  {timeline.map((item) => {
                    const statusMeta = getEncounterStatusMeta(item.encounter_status);
                    const docVerMeta = getVerificationStatusMeta(
                      (item.doctor_verification_status as DoctorVerificationStatus) ||
                        "pending"
                    );
                    const isSelected =
                      selectedEncounter?.id === item.encounter_id;
                    return (
                      <div
                        key={item.encounter_id}
                        className={`rounded-2xl border p-4 transition ${
                          isSelected
                            ? "border-sky-500 bg-sky-50/70 shadow-sm"
                            : "border-slate-200 bg-white hover:border-sky-200"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-bold text-[#0f3460]">
                            {item.visit_date}
                          </span>
                          <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                        </div>
                        <p className="mt-1 text-sm font-semibold text-[#0f2b4c]">
                          {ENCOUNTER_TYPE_LABELS[item.encounter_type]}
                        </p>
                        <p className="mt-1 line-clamp-2 text-xs text-slate-700">
                          {item.chief_complaint}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500">
                          <span>
                            Doctor: {item.doctor_name}
                            {item.doctor_specialization
                              ? ` (${item.doctor_specialization})`
                              : ""}
                          </span>
                          <Badge tone={docVerMeta.tone}>{docVerMeta.label}</Badge>
                        </div>
                        {item.diagnoses_summary.length > 0 ? (
                          <div className="mt-2 flex flex-wrap gap-1">
                            {item.diagnoses_summary.map((diag, idx) => (
                              <Badge key={idx} tone="neutral">
                                {diag}
                              </Badge>
                            ))}
                          </div>
                        ) : null}
                        <div className="mt-3 flex items-center justify-between text-[11px] text-slate-500">
                          <span>
                            {item.examinations_count} exam(s) • {item.versions_count}{" "}
                            version(s)
                          </span>
                          <Button
                            size="sm"
                            variant={isSelected ? "primary" : "outline"}
                            onClick={() => void handleOpenEncounter(item.encounter_id)}
                            disabled={loadingDetail}
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            View Record
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Encounter Details Panel */}
          <div className="lg:col-span-7">
            {loadingDetail ? (
              <div className="h-96 animate-pulse rounded-2xl border border-slate-200 bg-white" />
            ) : selectedEncounter ? (
              <EncounterDetailCard encounter={selectedEncounter} />
            ) : (
              <Card className="border-dashed border-slate-200">
                <CardContent className="flex flex-col items-center justify-center py-16 text-center">
                  <FileText
                    className="h-10 w-10 text-sky-400"
                    aria-hidden="true"
                  />
                  <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
                    Select a Consultation Record
                  </h3>
                  <p className="mt-1 max-w-md text-xs text-slate-500">
                    Choose an encounter from your Medical Record Timeline to inspect
                    eye examination measurements, clinician-authored diagnoses,
                    follow-up guidance, and immutable record version history.
                  </p>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
