"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  Edit3,
  PlusCircle,
  RefreshCw,
  Search,
  ShieldAlert,
  Users,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useAuth } from "@/hooks/use-auth";
import {
  COMMON_VISUAL_ACUITY_NOTATIONS,
  VISION_TEST_TYPE_LABELS,
  getVisionTestStatusMeta,
  validateVisionTestInput,
} from "@/lib/phase6-validation";
import {
  createVisionTest,
  finalizeVisionTest,
  getMyVisionTestHistory,
  listDoctorPatientVisionTests,
  listVisionTestAuthorizedPatients,
  updateVisionTest,
} from "@/services/clinical-diagnostics";
import { getDoctorPatientRecordOverview } from "@/services/medical-records";
import type {
  ScopedConsentedPatientItem,
  VisionTestRecord,
  VisionTestType,
} from "@/types/clinical-diagnostics";
import type { EncounterSummary } from "@/types/medical-record";

interface VisionTestPanelProps {
  mode: "patient" | "doctor";
}

const TODAY_ISO = new Date().toISOString().slice(0, 10);

export function VisionTestPanel({ mode }: VisionTestPanelProps) {
  const { user, authorizedRequest } = useAuth();

  const [tests, setTests] = useState<VisionTestRecord[]>([]);
  const [patients, setPatients] = useState<ScopedConsentedPatientItem[]>([]);
  const [search, setSearch] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState<string>("");
  const [encounters, setEncounters] = useState<EncounterSummary[]>([]);

  const [loading, setLoading] = useState(true);
  const [accessError, setAccessError] = useState<string | null>(null);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Doctor create/edit state
  const [editingTest, setEditingTest] = useState<VisionTestRecord | null>(null);
  const [testType, setTestType] = useState<VisionTestType>(
    "DISTANCE_VISUAL_ACUITY"
  );
  const [testDate, setTestDate] = useState(TODAY_ISO);
  const [encounterId, setEncounterId] = useState("");
  const [rightResult, setRightResult] = useState("");
  const [leftResult, setLeftResult] = useState("");
  const [rightCorrected, setRightCorrected] = useState("");
  const [leftCorrected, setLeftCorrected] = useState("");
  const [rightMethod, setRightMethod] = useState("");
  const [leftMethod, setLeftMethod] = useState("");
  const [testConditions, setTestConditions] = useState("");
  const [clinicianNotes, setClinicianNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const [finalizeTarget, setFinalizeTarget] = useState<VisionTestRecord | null>(
    null
  );
  const [finalizing, setFinalizing] = useState(false);

  const resetForm = () => {
    setEditingTest(null);
    setTestType("DISTANCE_VISUAL_ACUITY");
    setTestDate(TODAY_ISO);
    setEncounterId("");
    setRightResult("");
    setLeftResult("");
    setRightCorrected("");
    setLeftCorrected("");
    setRightMethod("");
    setLeftMethod("");
    setTestConditions("");
    setClinicianNotes("");
  };

  const loadPatientHistory = useCallback(async () => {
    setLoading(true);
    setAccessError(null);
    const res = await getMyVisionTestHistory(authorizedRequest);
    if (res.ok && res.data) {
      setTests(res.data.tests);
    } else {
      setAccessError(res.errorMessage ?? "Unable to load vision test history.");
    }
    setLoading(false);
  }, [authorizedRequest]);

  const loadDoctorPatients = useCallback(
    async (query = search) => {
      setLoading(true);
      setAccessError(null);
      const res = await listVisionTestAuthorizedPatients(
        authorizedRequest,
        query
      );
      if (res.ok && res.data) {
        setPatients(res.data.patients);
      } else {
        setPatients([]);
        setAccessError(
          res.errorMessage ?? "Unable to load vision-test authorized patients."
        );
      }
      setLoading(false);
    },
    [authorizedRequest, search]
  );

  const loadDoctorPatientTests = useCallback(
    async (patientUserId: string) => {
      setSelectedPatientId(patientUserId);
      setLoading(true);
      setToast(null);
      resetForm();

      const [testsRes, overviewRes] = await Promise.all([
        listDoctorPatientVisionTests(authorizedRequest, patientUserId),
        getDoctorPatientRecordOverview(authorizedRequest, patientUserId),
      ]);

      if (testsRes.ok && testsRes.data) {
        setTests(testsRes.data.tests);
      } else {
        setTests([]);
        setToast({
          type: "error",
          text: testsRes.errorMessage ?? "Unable to load patient vision tests.",
        });
      }

      if (overviewRes.ok && overviewRes.data) {
        setEncounters(overviewRes.data.encounters);
      } else {
        setEncounters([]);
      }
      setLoading(false);
    },
    [authorizedRequest]
  );

  useEffect(() => {
    if (mode === "patient") {
      void loadPatientHistory();
    } else {
      void loadDoctorPatients("");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

  const handleStartEdit = (test: VisionTestRecord) => {
    setEditingTest(test);
    setTestType(test.test_type);
    setTestDate(test.test_date);
    setEncounterId(test.encounter_id ?? "");
    setRightResult(test.right_eye_result ?? "");
    setLeftResult(test.left_eye_result ?? "");
    setRightCorrected(test.right_eye_corrected_result ?? "");
    setLeftCorrected(test.left_eye_corrected_result ?? "");
    setRightMethod(test.right_eye_method ?? "");
    setLeftMethod(test.left_eye_method ?? "");
    setTestConditions(test.test_conditions ?? "");
    setClinicianNotes(test.clinician_notes ?? "");
  };

  const handleSaveVisionTest = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (mode !== "doctor" || !selectedPatientId) return;

    const validationError = validateVisionTestInput({
      testDate,
      rightEyeResult: rightResult,
      leftEyeResult: leftResult,
      rightEyeCorrected: rightCorrected,
      leftEyeCorrected: leftCorrected,
    });
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setSaving(true);
    setToast(null);
    const res = editingTest
      ? await updateVisionTest(authorizedRequest, editingTest.id, {
          test_type: testType,
          test_date: testDate,
          right_eye_result: rightResult.trim() || null,
          left_eye_result: leftResult.trim() || null,
          right_eye_corrected_result: rightCorrected.trim() || null,
          left_eye_corrected_result: leftCorrected.trim() || null,
          right_eye_method: rightMethod.trim() || null,
          left_eye_method: leftMethod.trim() || null,
          test_conditions: testConditions.trim() || null,
          clinician_notes: clinicianNotes.trim() || null,
        })
      : await createVisionTest(authorizedRequest, {
          patient_user_id: selectedPatientId,
          encounter_id: encounterId || null,
          test_type: testType,
          test_date: testDate,
          right_eye_result: rightResult.trim() || null,
          left_eye_result: leftResult.trim() || null,
          right_eye_corrected_result: rightCorrected.trim() || null,
          left_eye_corrected_result: leftCorrected.trim() || null,
          right_eye_method: rightMethod.trim() || null,
          left_eye_method: leftMethod.trim() || null,
          test_conditions: testConditions.trim() || null,
          clinician_notes: clinicianNotes.trim() || null,
        });

    if (res.ok) {
      resetForm();
      await loadDoctorPatientTests(selectedPatientId);
      setToast({
        type: "success",
        text: editingTest
          ? "Draft vision test updated."
          : "Vision test recorded as draft.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to save vision test record.",
      });
    }
    setSaving(false);
  };

  const handleFinalize = async () => {
    if (!finalizeTarget) return;
    setFinalizing(true);
    setToast(null);
    const res = await finalizeVisionTest(authorizedRequest, finalizeTarget.id);
    if (res.ok) {
      setFinalizeTarget(null);
      if (selectedPatientId) {
        await loadDoctorPatientTests(selectedPatientId);
      }
      setToast({
        type: "success",
        text: "Vision test finalized and locked against silent edits.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to finalize vision test.",
      });
    }
    setFinalizing(false);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="blue">Vision Test Management</Badge>
            <Badge tone="green">VISION_TESTS Scope Enforced</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            {mode === "patient"
              ? "My Vision Test History & Comparison"
              : "Patient Vision Test Records"}
          </h2>
          <p className="text-sm text-slate-600">
            {mode === "patient"
              ? "Chronological record of uncorrected and corrected right/left visual acuity measurements recorded by eye-care clinicians."
              : "Record visual acuity measurements verbatim, link optional clinical encounters, and review chronological results for consenting patients."}
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={() =>
            void (mode === "patient"
              ? loadPatientHistory()
              : loadDoctorPatients())
          }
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

      {accessError ? (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-semibold">Vision Test Access Notice</p>
            <p className="mt-0.5 text-xs">{accessError}</p>
          </div>
        </div>
      ) : null}

      {mode === "doctor" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Patient Selector */}
          <Card className="border-sky-100 lg:col-span-4">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
                <CardTitle className="text-base">Authorized Patients</CardTitle>
              </div>
              <CardDescription>
                Patients granting VISION_TESTS consent.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void loadDoctorPatients(search);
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
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search patient..."
                    className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-xs"
                  />
                </div>
                <Button type="submit" size="sm" variant="secondary">
                  Search
                </Button>
              </form>

              {patients.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
                  No patients with active VISION_TESTS consent found.
                </p>
              ) : (
                <div className="space-y-2">
                  {patients.map((pt) => (
                    <button
                      key={pt.patient_user_id}
                      type="button"
                      onClick={() =>
                        void loadDoctorPatientTests(pt.patient_user_id)
                      }
                      className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                        selectedPatientId === pt.patient_user_id
                          ? "border-sky-500 bg-sky-50/70 shadow-sm"
                          : "border-slate-200 bg-white hover:border-sky-200"
                      }`}
                    >
                      <p className="font-semibold text-[#0f2b4c]">
                        {pt.patient_name}
                      </p>
                      <p className="text-slate-500">{pt.patient_email}</p>
                    </button>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Doctor Vision Test Entry + History */}
          <div className="space-y-6 lg:col-span-8">
            {!selectedPatientId ? (
              <Card className="border-dashed border-slate-200">
                <CardContent className="flex flex-col items-center justify-center py-14 text-center">
                  <Activity className="h-10 w-10 text-sky-400" aria-hidden="true" />
                  <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
                    Select a Consented Patient
                  </h3>
                  <p className="mt-1 max-w-md text-xs text-slate-500">
                    Select a patient with VISION_TESTS consent to record visual
                    acuity measurements or inspect chronological history.
                  </p>
                </CardContent>
              </Card>
            ) : (
              <>
                <Card className="border-sky-100">
                  <CardHeader>
                    <CardTitle className="text-base">
                      {editingTest
                        ? "Update Draft Vision Test"
                        : "Record New Vision Test"}
                    </CardTitle>
                    <CardDescription>
                      Original notations (e.g. 6/6, 20/20, LogMAR, CF @ 2m) are
                      stored verbatim. Leave unmeasured fields blank.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form
                      onSubmit={handleSaveVisionTest}
                      className="space-y-4 text-sm"
                    >
                      <datalist id="visual-acuity-presets">
                        {COMMON_VISUAL_ACUITY_NOTATIONS.map((n) => (
                          <option key={n} value={n} />
                        ))}
                      </datalist>

                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        <label className="space-y-1">
                          <span className="text-xs font-medium text-slate-700">
                            Test Type
                          </span>
                          <select
                            value={testType}
                            onChange={(e) =>
                              setTestType(e.target.value as VisionTestType)
                            }
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                          >
                            {(
                              Object.keys(
                                VISION_TEST_TYPE_LABELS
                              ) as VisionTestType[]
                            ).map((key) => (
                              <option key={key} value={key}>
                                {VISION_TEST_TYPE_LABELS[key]}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label className="space-y-1">
                          <span className="text-xs font-medium text-slate-700">
                            Test Date *
                          </span>
                          <input
                            type="date"
                            required
                            value={testDate}
                            onChange={(e) => setTestDate(e.target.value)}
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                          />
                        </label>
                        {!editingTest ? (
                          <label className="space-y-1">
                            <span className="text-xs font-medium text-slate-700">
                              Link Encounter (Optional)
                            </span>
                            <select
                              value={encounterId}
                              onChange={(e) => setEncounterId(e.target.value)}
                              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                            >
                              <option value="">None (Standalone)</option>
                              {encounters.map((enc) => (
                                <option key={enc.id} value={enc.id}>
                                  {enc.visit_date} — {enc.chief_complaint.slice(0, 32)}
                                </option>
                              ))}
                            </select>
                          </label>
                        ) : null}
                      </div>

                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                        <label className="space-y-1">
                          <span className="text-xs font-medium text-slate-700">
                            Right Eye (OD)
                          </span>
                          <input
                            type="text"
                            list="visual-acuity-presets"
                            value={rightResult}
                            onChange={(e) => setRightResult(e.target.value)}
                            placeholder="e.g., 6/9 or 20/25"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                          />
                        </label>
                        <label className="space-y-1">
                          <span className="text-xs font-medium text-slate-700">
                            Left Eye (OS)
                          </span>
                          <input
                            type="text"
                            list="visual-acuity-presets"
                            value={leftResult}
                            onChange={(e) => setLeftResult(e.target.value)}
                            placeholder="e.g., 6/6 or 20/20"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                          />
                        </label>
                        <label className="space-y-1">
                          <span className="text-xs font-medium text-slate-700">
                            Corrected OD
                          </span>
                          <input
                            type="text"
                            list="visual-acuity-presets"
                            value={rightCorrected}
                            onChange={(e) => setRightCorrected(e.target.value)}
                            placeholder="Optional"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                          />
                        </label>
                        <label className="space-y-1">
                          <span className="text-xs font-medium text-slate-700">
                            Corrected OS
                          </span>
                          <input
                            type="text"
                            list="visual-acuity-presets"
                            value={leftCorrected}
                            onChange={(e) => setLeftCorrected(e.target.value)}
                            placeholder="Optional"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                          />
                        </label>
                      </div>

                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        <input
                          type="text"
                          value={rightMethod}
                          onChange={(e) => setRightMethod(e.target.value)}
                          placeholder="Right eye testing method (e.g., Snellen chart)"
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                        />
                        <input
                          type="text"
                          value={leftMethod}
                          onChange={(e) => setLeftMethod(e.target.value)}
                          placeholder="Left eye testing method (optional)"
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                        />
                        <input
                          type="text"
                          value={testConditions}
                          onChange={(e) => setTestConditions(e.target.value)}
                          placeholder="Test conditions (e.g., Standard illumination, 6m)"
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                        />
                      </div>

                      <textarea
                        rows={2}
                        value={clinicianNotes}
                        onChange={(e) => setClinicianNotes(e.target.value)}
                        placeholder="Clinician notes (optional)"
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                      />

                      <div className="flex flex-wrap gap-2">
                        <Button type="submit" size="sm" disabled={saving}>
                          <PlusCircle className="h-4 w-4" aria-hidden="true" />
                          {saving
                            ? "Saving..."
                            : editingTest
                              ? "Save Draft Changes"
                              : "Save Vision Test (Draft)"}
                        </Button>
                        {editingTest ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={resetForm}
                          >
                            Cancel Edit
                          </Button>
                        ) : null}
                      </div>
                    </form>
                  </CardContent>
                </Card>

                <VisionTestHistoryTable
                  tests={tests}
                  mode="doctor"
                  currentUserId={user?.id ?? null}
                  onEdit={handleStartEdit}
                  onFinalize={(t) => setFinalizeTarget(t)}
                />
              </>
            )}
          </div>
        </div>
      ) : (
        <VisionTestHistoryTable tests={tests} mode="patient" />
      )}

      <ConfirmDialog
        open={Boolean(finalizeTarget)}
        title="Finalize Vision Test?"
        description="Finalized vision test measurements cannot be silently modified afterward."
        confirmLabel="Finalize Record"
        loading={finalizing}
        onCancel={() => setFinalizeTarget(null)}
        onConfirm={() => void handleFinalize()}
      />
    </div>
  );
}

function VisionTestHistoryTable({
  tests,
  mode,
  currentUserId = null,
  onEdit,
  onFinalize,
}: {
  tests: VisionTestRecord[];
  mode: "patient" | "doctor";
  currentUserId?: string | null;
  onEdit?: (test: VisionTestRecord) => void;
  onFinalize?: (test: VisionTestRecord) => void;
}) {
  return (
    <Card className="border-sky-100">
      <CardHeader>
        <CardTitle className="text-base">
          Chronological Vision Test Comparison
        </CardTitle>
        <CardDescription>
          Historical visual acuity readings shown strictly as recorded without
          automated clinical interpretation or rounding.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {tests.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
            No vision test records available yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2.5 pr-3 font-semibold">Date &amp; Type</th>
                  <th className="py-2.5 pr-3 font-semibold">Right Eye (OD)</th>
                  <th className="py-2.5 pr-3 font-semibold">Left Eye (OS)</th>
                  <th className="py-2.5 pr-3 font-semibold">Corrected OD / OS</th>
                  <th className="py-2.5 pr-3 font-semibold">Clinician &amp; Notes</th>
                  <th className="py-2.5 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {tests.map((test) => {
                  const statusMeta = getVisionTestStatusMeta(test.record_status);
                  const canEditDraft =
                    mode === "doctor" &&
                    test.record_status === "DRAFT" &&
                    currentUserId === test.recorded_by_user_id;

                  return (
                    <tr key={test.id} className="align-top">
                      <td className="py-3 pr-3">
                        <p className="font-semibold text-[#0f2b4c]">
                          {test.test_date}
                        </p>
                        <p className="text-slate-600">
                          {VISION_TEST_TYPE_LABELS[test.test_type]}
                        </p>
                        {test.encounter_id ? (
                          <span className="text-[11px] text-sky-700">
                            Encounter linked
                          </span>
                        ) : null}
                      </td>
                      <td className="py-3 pr-3 font-semibold text-slate-900">
                        {test.right_eye_result ?? "Unavailable"}
                        {test.right_eye_method ? (
                          <p className="font-normal text-slate-500">
                            {test.right_eye_method}
                          </p>
                        ) : null}
                      </td>
                      <td className="py-3 pr-3 font-semibold text-slate-900">
                        {test.left_eye_result ?? "Unavailable"}
                        {test.left_eye_method ? (
                          <p className="font-normal text-slate-500">
                            {test.left_eye_method}
                          </p>
                        ) : null}
                      </td>
                      <td className="py-3 pr-3 text-slate-800">
                        {test.right_eye_corrected_result ?? "Unavailable"} /{" "}
                        {test.left_eye_corrected_result ?? "Unavailable"}
                      </td>
                      <td className="py-3 pr-3">
                        <p className="font-medium text-[#0f2b4c]">
                          {test.recorded_by_name}
                        </p>
                        {test.test_conditions ? (
                          <p className="text-slate-500">{test.test_conditions}</p>
                        ) : null}
                        {test.clinician_notes ? (
                          <p className="mt-0.5 text-slate-700">
                            {test.clinician_notes}
                          </p>
                        ) : null}
                      </td>
                      <td className="py-3 space-y-1.5">
                        <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                        {canEditDraft && onEdit && onFinalize ? (
                          <div className="flex flex-wrap gap-1 pt-1">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => onEdit(test)}
                            >
                              <Edit3 className="h-3 w-3" aria-hidden="true" />
                              Edit
                            </Button>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => onFinalize(test)}
                            >
                              <ClipboardCheck
                                className="h-3 w-3"
                                aria-hidden="true"
                              />
                              Finalize
                            </Button>
                          </div>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
