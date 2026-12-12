"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  ClipboardPlus,
  Edit3,
  FileCheck2,
  FilePlus2,
  History,
  RefreshCw,
  Search,
  ShieldAlert,
  Stethoscope,
  Users,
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
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useAuth } from "@/hooks/use-auth";
import {
  ENCOUNTER_TYPE_LABELS,
  getEncounterStatusMeta,
  validateAmendmentInput,
  validateDiagnosisInput,
  validateEncounterInput,
  validateExaminationInput,
} from "@/lib/phase5-validation";
import {
  amendDoctorEncounter,
  createDoctorEncounter,
  createEncounterDiagnosis,
  createEncounterExamination,
  finalizeDoctorEncounter,
  getDoctorEncounterDetail,
  getDoctorPatientRecordOverview,
  listAuthorizedPatients,
  updateDoctorDraftEncounter,
} from "@/services/medical-records";
import type {
  AffectedEye,
  AuthorizedPatientSummary,
  ClinicalStatus,
  DiagnosisType,
  DoctorPatientRecordOverviewData,
  EncounterDetail,
  EncounterType,
} from "@/types/medical-record";

const TODAY_ISO = new Date().toISOString().slice(0, 10);

export function DoctorPatientMedicalRecords() {
  const { user, authorizedRequest } = useAuth();

  const [patients, setPatients] = useState<AuthorizedPatientSummary[]>([]);
  const [search, setSearch] = useState("");
  const [loadingPatients, setLoadingPatients] = useState(true);
  const [accessError, setAccessError] = useState<string | null>(null);

  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(null);
  const [overview, setOverview] =
    useState<DoctorPatientRecordOverviewData | null>(null);
  const [loadingOverview, setLoadingOverview] = useState(false);

  const [selectedEncounter, setSelectedEncounter] =
    useState<EncounterDetail | null>(null);
  const [loadingEncounter, setLoadingEncounter] = useState(false);

  // Create new draft encounter
  const [showNewEncounterForm, setShowNewEncounterForm] = useState(false);
  const [newEncounterType, setNewEncounterType] = useState<EncounterType>(
    "INITIAL_CONSULTATION"
  );
  const [newVisitDate, setNewVisitDate] = useState(TODAY_ISO);
  const [newChiefComplaint, setNewChiefComplaint] = useState("");
  const [newSymptomsDuration, setNewSymptomsDuration] = useState("");
  const [newPatientHistoryNote, setNewPatientHistoryNote] = useState("");
  const [newClinicalNotes, setNewClinicalNotes] = useState("");
  const [newAssessment, setNewAssessment] = useState("");
  const [newFollowUp, setNewFollowUp] = useState("");
  const [creatingEncounter, setCreatingEncounter] = useState(false);

  // Update draft encounter
  const [draftChiefComplaint, setDraftChiefComplaint] = useState("");
  const [draftSymptomsDuration, setDraftSymptomsDuration] = useState("");
  const [draftClinicalNotes, setDraftClinicalNotes] = useState("");
  const [draftAssessment, setDraftAssessment] = useState("");
  const [draftFollowUp, setDraftFollowUp] = useState("");
  const [savingDraft, setSavingDraft] = useState(false);

  // Add examination
  const [examDate, setExamDate] = useState(TODAY_ISO);
  const [vaRight, setVaRight] = useState("");
  const [vaLeft, setVaLeft] = useState("");
  const [iopRight, setIopRight] = useState("");
  const [iopLeft, setIopLeft] = useState("");
  const [rightEyeFindings, setRightEyeFindings] = useState("");
  const [leftEyeFindings, setLeftEyeFindings] = useState("");
  const [anteriorFindings, setAnteriorFindings] = useState("");
  const [posteriorFindings, setPosteriorFindings] = useState("");
  const [pupilFindings, setPupilFindings] = useState("");
  const [movementFindings, setMovementFindings] = useState("");
  const [otherFindings, setOtherFindings] = useState("");
  const [savingExam, setSavingExam] = useState(false);

  // Add diagnosis
  const [conditionName, setConditionName] = useState("");
  const [affectedEye, setAffectedEye] = useState<AffectedEye>("BOTH");
  const [diagnosisType, setDiagnosisType] = useState<DiagnosisType>("CONFIRMED");
  const [clinicalStatus, setClinicalStatus] = useState<ClinicalStatus>("ACTIVE");
  const [diagnosisDesc, setDiagnosisDesc] = useState("");
  const [savingDiagnosis, setSavingDiagnosis] = useState(false);

  // Finalize & amend
  const [confirmFinalizeOpen, setConfirmFinalizeOpen] = useState(false);
  const [finalizationNote, setFinalizationNote] = useState("");
  const [finalizing, setFinalizing] = useState(false);

  const [amendReason, setAmendReason] = useState("");
  const [amendClinicalNotes, setAmendClinicalNotes] = useState("");
  const [amendAssessment, setAmendAssessment] = useState("");
  const [amendFollowUp, setAmendFollowUp] = useState("");
  const [amending, setAmending] = useState(false);

  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const syncEncounterFormState = useCallback((enc: EncounterDetail) => {
    setDraftChiefComplaint(enc.chief_complaint);
    setDraftSymptomsDuration(enc.symptoms_duration ?? "");
    setDraftClinicalNotes(enc.clinical_notes ?? "");
    setDraftAssessment(enc.assessment ?? "");
    setDraftFollowUp(enc.follow_up_recommendation ?? "");

    setAmendClinicalNotes(enc.clinical_notes ?? "");
    setAmendAssessment(enc.assessment ?? "");
    setAmendFollowUp(enc.follow_up_recommendation ?? "");
    setAmendReason("");
  }, []);

  const loadAuthorizedPatientsList = useCallback(
    async (query = search) => {
      setLoadingPatients(true);
      setAccessError(null);
      const res = await listAuthorizedPatients(authorizedRequest, query);
      if (res.ok && res.data) {
        setPatients(res.data.patients);
      } else {
        setPatients([]);
        setAccessError(
          res.errorMessage ?? "Unable to load consented patients."
        );
      }
      setLoadingPatients(false);
    },
    [authorizedRequest, search]
  );

  useEffect(() => {
    void loadAuthorizedPatientsList("");
    // Initial mount load
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadPatientOverview = useCallback(
    async (patientUserId: string) => {
      setSelectedPatientId(patientUserId);
      setSelectedEncounter(null);
      setShowNewEncounterForm(false);
      setLoadingOverview(true);
      setToast(null);

      const res = await getDoctorPatientRecordOverview(
        authorizedRequest,
        patientUserId
      );
      if (res.ok && res.data) {
        setOverview(res.data);
      } else {
        setOverview(null);
        setToast({
          type: "error",
          text: res.errorMessage ?? "Unable to load patient medical record.",
        });
      }
      setLoadingOverview(false);
    },
    [authorizedRequest]
  );

  const loadEncounterDetail = useCallback(
    async (encounterId: string) => {
      setLoadingEncounter(true);
      const res = await getDoctorEncounterDetail(authorizedRequest, encounterId);
      if (res.ok && res.data) {
        setSelectedEncounter(res.data);
        syncEncounterFormState(res.data);
      } else {
        setToast({
          type: "error",
          text: res.errorMessage ?? "Unable to open encounter details.",
        });
      }
      setLoadingEncounter(false);
    },
    [authorizedRequest, syncEncounterFormState]
  );

  const handleCreateEncounter = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedPatientId) return;

    const validationError = validateEncounterInput({
      visitDate: newVisitDate,
      chiefComplaint: newChiefComplaint,
    });
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setCreatingEncounter(true);
    setToast(null);
    const res = await createDoctorEncounter(authorizedRequest, {
      patient_user_id: selectedPatientId,
      encounter_type: newEncounterType,
      visit_date: newVisitDate,
      chief_complaint: newChiefComplaint.trim(),
      symptoms_duration: newSymptomsDuration.trim() || null,
      patient_reported_history: newPatientHistoryNote.trim() || null,
      clinical_notes: newClinicalNotes.trim() || null,
      assessment: newAssessment.trim() || null,
      follow_up_recommendation: newFollowUp.trim() || null,
    });

    if (res.ok && res.data) {
      setSelectedEncounter(res.data);
      syncEncounterFormState(res.data);
      setShowNewEncounterForm(false);
      setNewChiefComplaint("");
      setNewSymptomsDuration("");
      setNewPatientHistoryNote("");
      setNewClinicalNotes("");
      setNewAssessment("");
      setNewFollowUp("");
      await loadPatientOverview(selectedPatientId);
      setSelectedEncounter(res.data);
      syncEncounterFormState(res.data);
      setToast({
        type: "success",
        text: "Draft clinical encounter created.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Failed to create clinical encounter.",
      });
    }
    setCreatingEncounter(false);
  };

  const handleUpdateDraft = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedEncounter) return;
    if (draftChiefComplaint.trim().length < 2) {
      setToast({
        type: "error",
        text: "Chief complaint must be at least 2 characters.",
      });
      return;
    }

    setSavingDraft(true);
    setToast(null);
    const res = await updateDoctorDraftEncounter(
      authorizedRequest,
      selectedEncounter.id,
      {
        chief_complaint: draftChiefComplaint.trim(),
        symptoms_duration: draftSymptomsDuration.trim() || null,
        clinical_notes: draftClinicalNotes.trim() || null,
        assessment: draftAssessment.trim() || null,
        follow_up_recommendation: draftFollowUp.trim() || null,
      }
    );

    if (res.ok && res.data) {
      setSelectedEncounter(res.data);
      syncEncounterFormState(res.data);
      setToast({ type: "success", text: "Draft encounter saved." });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to save draft encounter.",
      });
    }
    setSavingDraft(false);
  };

  const handleAddExamination = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedEncounter) return;

    const hasAnyFinding = Boolean(
      vaRight.trim() ||
        vaLeft.trim() ||
        iopRight.trim() ||
        iopLeft.trim() ||
        rightEyeFindings.trim() ||
        leftEyeFindings.trim() ||
        anteriorFindings.trim() ||
        posteriorFindings.trim() ||
        pupilFindings.trim() ||
        movementFindings.trim() ||
        otherFindings.trim()
    );

    const validationError = validateExaminationInput({
      examinationDate: examDate,
      iopRight,
      iopLeft,
      hasAnyFinding,
    });
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setSavingExam(true);
    setToast(null);
    const res = await createEncounterExamination(
      authorizedRequest,
      selectedEncounter.id,
      {
        examination_date: examDate,
        visual_acuity_right: vaRight.trim() || null,
        visual_acuity_left: vaLeft.trim() || null,
        intraocular_pressure_right: iopRight.trim() ? Number(iopRight) : null,
        intraocular_pressure_left: iopLeft.trim() ? Number(iopLeft) : null,
        right_eye_findings: rightEyeFindings.trim() || null,
        left_eye_findings: leftEyeFindings.trim() || null,
        anterior_segment_findings: anteriorFindings.trim() || null,
        posterior_segment_findings: posteriorFindings.trim() || null,
        pupil_findings: pupilFindings.trim() || null,
        eye_movement_findings: movementFindings.trim() || null,
        other_findings: otherFindings.trim() || null,
      }
    );

    if (res.ok) {
      setVaRight("");
      setVaLeft("");
      setIopRight("");
      setIopLeft("");
      setRightEyeFindings("");
      setLeftEyeFindings("");
      setAnteriorFindings("");
      setPosteriorFindings("");
      setPupilFindings("");
      setMovementFindings("");
      setOtherFindings("");
      await loadEncounterDetail(selectedEncounter.id);
      setToast({ type: "success", text: "Eye examination recorded." });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to record examination findings.",
      });
    }
    setSavingExam(false);
  };

  const handleAddDiagnosis = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedEncounter) return;

    const validationError = validateDiagnosisInput({ conditionName });
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setSavingDiagnosis(true);
    setToast(null);
    const res = await createEncounterDiagnosis(
      authorizedRequest,
      selectedEncounter.id,
      {
        condition_name: conditionName.trim(),
        affected_eye: affectedEye,
        diagnosis_type: diagnosisType,
        clinical_status: clinicalStatus,
        clinical_description: diagnosisDesc.trim() || null,
      }
    );

    if (res.ok) {
      setConditionName("");
      setDiagnosisDesc("");
      await loadEncounterDetail(selectedEncounter.id);
      setToast({
        type: "success",
        text: "Clinician diagnosis recorded.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to record diagnosis.",
      });
    }
    setSavingDiagnosis(false);
  };

  const handleFinalizeEncounter = async () => {
    if (!selectedEncounter) return;
    setFinalizing(true);
    setToast(null);
    const res = await finalizeDoctorEncounter(
      authorizedRequest,
      selectedEncounter.id,
      finalizationNote.trim() || null
    );
    if (res.ok && res.data) {
      setSelectedEncounter(res.data);
      syncEncounterFormState(res.data);
      setConfirmFinalizeOpen(false);
      setFinalizationNote("");
      if (selectedPatientId) {
        const ov = await getDoctorPatientRecordOverview(
          authorizedRequest,
          selectedPatientId
        );
        if (ov.ok && ov.data) setOverview(ov.data);
      }
      setToast({
        type: "success",
        text: "Encounter finalized and Version 1 snapshot archived.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to finalize encounter.",
      });
    }
    setFinalizing(false);
  };

  const handleAmendEncounter = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedEncounter) return;

    const hasChange =
      amendClinicalNotes.trim() !== (selectedEncounter.clinical_notes ?? "").trim() ||
      amendAssessment.trim() !== (selectedEncounter.assessment ?? "").trim() ||
      amendFollowUp.trim() !==
        (selectedEncounter.follow_up_recommendation ?? "").trim();

    const validationError = validateAmendmentInput({
      changeReason: amendReason,
      hasClinicalChange: hasChange,
    });
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setAmending(true);
    setToast(null);
    const res = await amendDoctorEncounter(
      authorizedRequest,
      selectedEncounter.id,
      {
        change_reason: amendReason.trim(),
        clinical_notes: amendClinicalNotes.trim() || undefined,
        assessment: amendAssessment.trim() || undefined,
        follow_up_recommendation: amendFollowUp.trim() || undefined,
      }
    );

    if (res.ok && res.data) {
      setSelectedEncounter(res.data);
      syncEncounterFormState(res.data);
      if (selectedPatientId) {
        const ov = await getDoctorPatientRecordOverview(
          authorizedRequest,
          selectedPatientId
        );
        if (ov.ok && ov.data) setOverview(ov.data);
      }
      setToast({
        type: "success",
        text: "Encounter amended and historical snapshot preserved.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to amend finalized encounter.",
      });
    }
    setAmending(false);
  };

  const isAuthoringDoctor =
    selectedEncounter !== null &&
    user !== null &&
    selectedEncounter.doctor_user_id === user.id;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="darkBlue">Patient Medical Records</Badge>
            <Badge tone="green">EYE_MEDICAL_RECORDS Consent Enforced</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            Consented Patient Eye Records
          </h2>
          <p className="text-sm text-slate-600">
            View eye histories and manage clinical encounters, measurements,
            diagnoses, and versioned amendments exclusively for consenting
            patients.
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={() => void loadAuthorizedPatientsList()}
          disabled={loadingPatients}
        >
          <RefreshCw
            className={`h-4 w-4 ${loadingPatients ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Refresh Patients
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
            <p className="font-semibold">Clinical Access Restricted</p>
            <p className="mt-0.5 text-xs">{accessError}</p>
          </div>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Authorized Patient List */}
        <Card className="border-sky-100 lg:col-span-4">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
              <CardTitle className="text-base">Authorized Patients</CardTitle>
            </div>
            <CardDescription>
              Patients with active EYE_MEDICAL_RECORDS consent.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void loadAuthorizedPatientsList(search);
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
                  placeholder="Search authorized patient..."
                  className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-xs focus:border-sky-500 focus:outline-none"
                />
              </div>
              <Button type="submit" size="sm" variant="secondary">
                Search
              </Button>
            </form>

            {loadingPatients ? (
              <div className="h-40 animate-pulse rounded-xl bg-slate-100" />
            ) : patients.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-500">
                No patients with active EYE_MEDICAL_RECORDS consent found.
              </div>
            ) : (
              <div className="space-y-2.5">
                {patients.map((pt) => {
                  const active = selectedPatientId === pt.patient_user_id;
                  return (
                    <button
                      key={pt.patient_user_id}
                      type="button"
                      onClick={() => void loadPatientOverview(pt.patient_user_id)}
                      className={`w-full rounded-xl border p-3.5 text-left transition ${
                        active
                          ? "border-sky-500 bg-sky-50/70 shadow-sm"
                          : "border-slate-200 bg-white hover:border-sky-200"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-[#0f2b4c]">
                          {pt.patient_name}
                        </span>
                        <Badge tone="blue">{pt.encounters_count} visits</Badge>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">{pt.patient_email}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500">
                        {pt.has_eye_history ? (
                          <Badge tone="green">History provided</Badge>
                        ) : (
                          <Badge tone="neutral">No history yet</Badge>
                        )}
                        {pt.last_visit_date ? (
                          <span>Last visit: {pt.last_visit_date}</span>
                        ) : null}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Patient Medical Record Workspace */}
        <div className="space-y-6 lg:col-span-8">
          {loadingOverview ? (
            <div className="h-72 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          ) : !overview ? (
            <Card className="border-dashed border-slate-200">
              <CardContent className="flex flex-col items-center justify-center py-16 text-center">
                <Stethoscope className="h-10 w-10 text-sky-400" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
                  Select a Consented Patient
                </h3>
                <p className="mt-1 max-w-md text-xs text-slate-500">
                  Choose an authorized patient from the left panel to review their
                  self-reported eye history, view existing clinical encounters, or
                  document a new consultation.
                </p>
              </CardContent>
            </Card>
          ) : (
            <>
              {/* Overview & Action Header */}
              <Card className="border-sky-100">
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <CardTitle className="text-lg text-[#0f2b4c]">
                        {overview.patient_name}
                      </CardTitle>
                      <CardDescription>
                        {overview.patient_email} • Active Consent ID:{" "}
                        {overview.consent_id.slice(0, 8)}...
                      </CardDescription>
                    </div>
                    <Button
                      size="sm"
                      onClick={() => {
                        setShowNewEncounterForm((prev) => !prev);
                        setSelectedEncounter(null);
                      }}
                    >
                      <FilePlus2 className="h-4 w-4" aria-hidden="true" />
                      {showNewEncounterForm
                        ? "Close New Encounter"
                        : "New Draft Encounter"}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Read-Only Patient-Reported History */}
                  <div className="rounded-2xl border border-amber-200 bg-amber-50/40 p-4 text-xs">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <Badge tone="amber">
                        PATIENT-REPORTED INFORMATION (READ-ONLY)
                      </Badge>
                      {overview.patient_history ? (
                        <span className="text-slate-500">
                          Updated:{" "}
                          {new Date(
                            overview.patient_history.updated_at
                          ).toLocaleString()}
                        </span>
                      ) : null}
                    </div>
                    {overview.patient_history ? (
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        <p>
                          <strong>Past Conditions:</strong>{" "}
                          {overview.patient_history.past_eye_conditions || "None listed"}
                        </p>
                        <p>
                          <strong>Surgeries:</strong>{" "}
                          {overview.patient_history.previous_eye_surgeries ||
                            "None listed"}
                        </p>
                        <p>
                          <strong>Allergies:</strong>{" "}
                          {overview.patient_history.known_allergies || "None listed"}
                        </p>
                        <p>
                          <strong>Medications:</strong>{" "}
                          {overview.patient_history.current_medications || "None listed"}
                        </p>
                        <p>
                          <strong>Family Eye History:</strong>{" "}
                          {overview.patient_history.family_eye_history || "None listed"}
                        </p>
                        <p>
                          <strong>Glasses / Contacts:</strong>{" "}
                          {[
                            overview.patient_history.glasses_usage,
                            overview.patient_history.contact_lens_usage,
                          ]
                            .filter(Boolean)
                            .join(" / ") || "None listed"}
                        </p>
                      </div>
                    ) : (
                      <p className="text-slate-600">
                        This patient has not documented self-reported baseline eye
                        history yet.
                      </p>
                    )}
                  </div>

                  {/* Encounter selector list */}
                  <div>
                    <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Clinical Encounters ({overview.encounters.length})
                    </h4>
                    {overview.encounters.length === 0 ? (
                      <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
                        No encounters documented yet. Click &ldquo;New Draft Encounter&rdquo;
                        to start a consultation record.
                      </p>
                    ) : (
                      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                        {overview.encounters.map((enc) => {
                          const meta = getEncounterStatusMeta(enc.encounter_status);
                          const isSelected = selectedEncounter?.id === enc.id;
                          return (
                            <button
                              key={enc.id}
                              type="button"
                              onClick={() => void loadEncounterDetail(enc.id)}
                              className={`rounded-xl border p-3 text-left text-xs transition ${
                                isSelected
                                  ? "border-sky-500 bg-sky-50/70 shadow-sm"
                                  : "border-slate-200 bg-white hover:border-sky-200"
                              }`}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-semibold text-[#0f3460]">
                                  {enc.visit_date}
                                </span>
                                <Badge tone={meta.tone}>{meta.label}</Badge>
                              </div>
                              <p className="mt-1 font-medium text-slate-900">
                                {ENCOUNTER_TYPE_LABELS[enc.encounter_type]}
                              </p>
                              <p className="mt-0.5 line-clamp-1 text-slate-600">
                                {enc.chief_complaint}
                              </p>
                              <p className="mt-1 text-[11px] text-slate-500">
                                By {enc.doctor_name} • {enc.examinations_count} exam(s) •{" "}
                                {enc.diagnoses_count} dx
                              </p>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>

              {/* New Draft Encounter Form */}
              {showNewEncounterForm ? (
                <Card className="border-sky-200">
                  <CardHeader>
                    <CardTitle className="text-base">
                      Create New Clinical Encounter (Draft)
                    </CardTitle>
                    <CardDescription>
                      Save initial visit findings as a draft. You can record eye
                      examinations and diagnoses before finalizing.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleCreateEncounter} className="space-y-4 text-sm">
                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <label className="space-y-1.5">
                          <span className="text-xs font-medium text-slate-700">
                            Encounter Type
                          </span>
                          <select
                            value={newEncounterType}
                            onChange={(e) =>
                              setNewEncounterType(e.target.value as EncounterType)
                            }
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                          >
                            {(
                              Object.keys(ENCOUNTER_TYPE_LABELS) as EncounterType[]
                            ).map((key) => (
                              <option key={key} value={key}>
                                {ENCOUNTER_TYPE_LABELS[key]}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label className="space-y-1.5">
                          <span className="text-xs font-medium text-slate-700">
                            Visit Date
                          </span>
                          <input
                            type="date"
                            required
                            value={newVisitDate}
                            onChange={(e) => setNewVisitDate(e.target.value)}
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                          />
                        </label>
                      </div>

                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <label className="space-y-1.5">
                          <span className="text-xs font-medium text-slate-700">
                            Chief Complaint *
                          </span>
                          <input
                            type="text"
                            required
                            value={newChiefComplaint}
                            onChange={(e) => setNewChiefComplaint(e.target.value)}
                            placeholder="e.g., Progressive blurred distance vision"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                          />
                        </label>
                        <label className="space-y-1.5">
                          <span className="text-xs font-medium text-slate-700">
                            Symptoms Duration
                          </span>
                          <input
                            type="text"
                            value={newSymptomsDuration}
                            onChange={(e) => setNewSymptomsDuration(e.target.value)}
                            placeholder="e.g., 3 weeks"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                          />
                        </label>
                      </div>

                      <label className="block space-y-1.5">
                        <span className="text-xs font-medium text-slate-700">
                          Patient-Reported Intake Summary
                        </span>
                        <textarea
                          rows={2}
                          value={newPatientHistoryNote}
                          onChange={(e) => setNewPatientHistoryNote(e.target.value)}
                          placeholder="Symptoms and context described by patient during consultation"
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                        />
                      </label>

                      <label className="block space-y-1.5">
                        <span className="text-xs font-medium text-slate-700">
                          Clinical Notes &amp; Observations
                        </span>
                        <textarea
                          rows={3}
                          value={newClinicalNotes}
                          onChange={(e) => setNewClinicalNotes(e.target.value)}
                          placeholder="Objective slit-lamp / clinical observations"
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                        />
                      </label>

                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        <label className="space-y-1.5">
                          <span className="text-xs font-medium text-slate-700">
                            Clinician Assessment
                          </span>
                          <textarea
                            rows={2}
                            value={newAssessment}
                            onChange={(e) => setNewAssessment(e.target.value)}
                            placeholder="Clinician clinical summary"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                          />
                        </label>
                        <label className="space-y-1.5">
                          <span className="text-xs font-medium text-slate-700">
                            Follow-up Recommendation
                          </span>
                          <textarea
                            rows={2}
                            value={newFollowUp}
                            onChange={(e) => setNewFollowUp(e.target.value)}
                            placeholder="Recommended follow-up timeline or care guidance"
                            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                          />
                        </label>
                      </div>

                      <Button type="submit" disabled={creatingEncounter}>
                        <FilePlus2 className="h-4 w-4" aria-hidden="true" />
                        {creatingEncounter ? "Creating..." : "Create Draft Encounter"}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              ) : null}

              {/* Active Encounter Detail + Clinical Authoring Controls */}
              {loadingEncounter ? (
                <div className="h-96 animate-pulse rounded-2xl border border-slate-200 bg-white" />
              ) : selectedEncounter ? (
                <div className="space-y-6">
                  <EncounterDetailCard encounter={selectedEncounter} />

                  {!isAuthoringDoctor ? (
                    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
                      This encounter was authored by{" "}
                      <strong>{selectedEncounter.doctor_name}</strong>. Read-only access
                      is enabled via patient consent; create your own consultation
                      encounter above to document new clinical findings.
                    </div>
                  ) : selectedEncounter.encounter_status === "DRAFT" ? (
                    <div className="space-y-5">
                      {/* Edit Draft Fields + Finalize */}
                      <Card className="border-amber-200">
                        <CardHeader>
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <Edit3
                                className="h-4 w-4 text-amber-700"
                                aria-hidden="true"
                              />
                              <CardTitle className="text-base">
                                Edit Draft &amp; Finalize Encounter
                              </CardTitle>
                            </div>
                            <Button
                              size="sm"
                              onClick={() => setConfirmFinalizeOpen(true)}
                            >
                              <FileCheck2 className="h-4 w-4" aria-hidden="true" />
                              Finalize Encounter
                            </Button>
                          </div>
                        </CardHeader>
                        <CardContent>
                          <form onSubmit={handleUpdateDraft} className="space-y-3 text-sm">
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Chief Complaint
                                </span>
                                <input
                                  type="text"
                                  value={draftChiefComplaint}
                                  onChange={(e) => setDraftChiefComplaint(e.target.value)}
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Symptoms Duration
                                </span>
                                <input
                                  type="text"
                                  value={draftSymptomsDuration}
                                  onChange={(e) => setDraftSymptomsDuration(e.target.value)}
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                                />
                              </label>
                            </div>
                            <label className="block space-y-1">
                              <span className="text-xs font-medium text-slate-700">
                                Clinical Notes
                              </span>
                              <textarea
                                rows={2}
                                value={draftClinicalNotes}
                                onChange={(e) => setDraftClinicalNotes(e.target.value)}
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                              />
                            </label>
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Assessment
                                </span>
                                <textarea
                                  rows={2}
                                  value={draftAssessment}
                                  onChange={(e) => setDraftAssessment(e.target.value)}
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Follow-up Recommendation
                                </span>
                                <textarea
                                  rows={2}
                                  value={draftFollowUp}
                                  onChange={(e) => setDraftFollowUp(e.target.value)}
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                                />
                              </label>
                            </div>
                            <Button type="submit" variant="secondary" disabled={savingDraft}>
                              {savingDraft ? "Saving Draft..." : "Save Draft Updates"}
                            </Button>
                          </form>
                        </CardContent>
                      </Card>

                      {/* Add Eye Examination Form */}
                      <Card>
                        <CardHeader>
                          <div className="flex items-center gap-2">
                            <Activity
                              className="h-4 w-4 text-[#0f3460]"
                              aria-hidden="true"
                            />
                            <CardTitle className="text-base">
                              Record Eye Examination Findings
                            </CardTitle>
                          </div>
                          <CardDescription>
                            Leave unmeasured fields blank; never enter estimated values.
                          </CardDescription>
                        </CardHeader>
                        <CardContent>
                          <form onSubmit={handleAddExamination} className="space-y-3 text-sm">
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-5">
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Exam Date
                                </span>
                                <input
                                  type="date"
                                  value={examDate}
                                  onChange={(e) => setExamDate(e.target.value)}
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  VA Right (OD)
                                </span>
                                <input
                                  type="text"
                                  value={vaRight}
                                  onChange={(e) => setVaRight(e.target.value)}
                                  placeholder="e.g., 20/25"
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  VA Left (OS)
                                </span>
                                <input
                                  type="text"
                                  value={vaLeft}
                                  onChange={(e) => setVaLeft(e.target.value)}
                                  placeholder="e.g., 20/20"
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  IOP OD (mmHg)
                                </span>
                                <input
                                  type="number"
                                  step="0.1"
                                  min="0"
                                  max="100"
                                  value={iopRight}
                                  onChange={(e) => setIopRight(e.target.value)}
                                  placeholder="Optional"
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  IOP OS (mmHg)
                                </span>
                                <input
                                  type="number"
                                  step="0.1"
                                  min="0"
                                  max="100"
                                  value={iopLeft}
                                  onChange={(e) => setIopLeft(e.target.value)}
                                  placeholder="Optional"
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                            </div>
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                              <input
                                type="text"
                                value={rightEyeFindings}
                                onChange={(e) => setRightEyeFindings(e.target.value)}
                                placeholder="Right eye general findings (optional)"
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                              />
                              <input
                                type="text"
                                value={leftEyeFindings}
                                onChange={(e) => setLeftEyeFindings(e.target.value)}
                                placeholder="Left eye general findings (optional)"
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                              />
                              <input
                                type="text"
                                value={anteriorFindings}
                                onChange={(e) => setAnteriorFindings(e.target.value)}
                                placeholder="Anterior segment findings (optional)"
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                              />
                              <input
                                type="text"
                                value={posteriorFindings}
                                onChange={(e) => setPosteriorFindings(e.target.value)}
                                placeholder="Posterior segment findings (optional)"
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                              />
                              <input
                                type="text"
                                value={pupilFindings}
                                onChange={(e) => setPupilFindings(e.target.value)}
                                placeholder="Pupil response findings (optional)"
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                              />
                              <input
                                type="text"
                                value={movementFindings}
                                onChange={(e) => setMovementFindings(e.target.value)}
                                placeholder="Extraocular movements (optional)"
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                              />
                            </div>
                            <input
                              type="text"
                              value={otherFindings}
                              onChange={(e) => setOtherFindings(e.target.value)}
                              placeholder="Other examination findings (optional)"
                              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                            />
                            <Button type="submit" size="sm" disabled={savingExam}>
                              <ClipboardPlus className="h-4 w-4" aria-hidden="true" />
                              {savingExam ? "Recording..." : "Add Eye Examination"}
                            </Button>
                          </form>
                        </CardContent>
                      </Card>

                      {/* Add Diagnosis Form */}
                      <Card>
                        <CardHeader>
                          <CardTitle className="text-base">
                            Record Clinician Diagnosis
                          </CardTitle>
                          <CardDescription>
                            All conditions must be explicitly entered by the clinician.
                          </CardDescription>
                        </CardHeader>
                        <CardContent>
                          <form onSubmit={handleAddDiagnosis} className="space-y-3 text-sm">
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                              <label className="space-y-1 sm:col-span-2">
                                <span className="text-xs font-medium text-slate-700">
                                  Condition Name *
                                </span>
                                <input
                                  type="text"
                                  value={conditionName}
                                  onChange={(e) => setConditionName(e.target.value)}
                                  placeholder="e.g., Primary Open-Angle Glaucoma"
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Affected Eye
                                </span>
                                <select
                                  value={affectedEye}
                                  onChange={(e) =>
                                    setAffectedEye(e.target.value as AffectedEye)
                                  }
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                >
                                  <option value="RIGHT">Right (OD)</option>
                                  <option value="LEFT">Left (OS)</option>
                                  <option value="BOTH">Both (OU)</option>
                                  <option value="NOT_SPECIFIED">Not Specified</option>
                                </select>
                              </label>
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Diagnosis Type
                                </span>
                                <select
                                  value={diagnosisType}
                                  onChange={(e) =>
                                    setDiagnosisType(e.target.value as DiagnosisType)
                                  }
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                >
                                  <option value="CONFIRMED">Confirmed</option>
                                  <option value="SUSPECTED">Suspected</option>
                                  <option value="DIFFERENTIAL">Differential</option>
                                </select>
                              </label>
                            </div>
                            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                              <label className="space-y-1">
                                <span className="text-xs font-medium text-slate-700">
                                  Clinical Status
                                </span>
                                <select
                                  value={clinicalStatus}
                                  onChange={(e) =>
                                    setClinicalStatus(e.target.value as ClinicalStatus)
                                  }
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                >
                                  <option value="ACTIVE">Active</option>
                                  <option value="UNDER_OBSERVATION">
                                    Under Observation
                                  </option>
                                  <option value="RESOLVED">Resolved</option>
                                </select>
                              </label>
                              <label className="space-y-1 sm:col-span-3">
                                <span className="text-xs font-medium text-slate-700">
                                  Clinical Description (Optional)
                                </span>
                                <input
                                  type="text"
                                  value={diagnosisDesc}
                                  onChange={(e) => setDiagnosisDesc(e.target.value)}
                                  placeholder="Additional clinician observations for this diagnosis"
                                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                                />
                              </label>
                            </div>
                            <Button type="submit" size="sm" disabled={savingDiagnosis}>
                              {savingDiagnosis ? "Saving..." : "Record Diagnosis"}
                            </Button>
                          </form>
                        </CardContent>
                      </Card>
                    </div>
                  ) : (
                    /* Finalized / Amended -> Explicit Amendment Workflow */
                    <Card className="border-sky-200">
                      <CardHeader>
                        <div className="flex items-center gap-2">
                          <History
                            className="h-4 w-4 text-[#0f3460]"
                            aria-hidden="true"
                          />
                          <CardTitle className="text-base">
                            Amend Finalized Clinical Record
                          </CardTitle>
                        </div>
                        <CardDescription>
                          Finalized records cannot be silently overwritten. Submitting an
                          amendment requires a mandatory reason and archives a new
                          immutable version snapshot.
                        </CardDescription>
                      </CardHeader>
                      <CardContent>
                        <form onSubmit={handleAmendEncounter} className="space-y-3 text-sm">
                          <label className="block space-y-1">
                            <span className="text-xs font-semibold text-slate-800">
                              Mandatory Amendment Reason *
                            </span>
                            <input
                              type="text"
                              required
                              value={amendReason}
                              onChange={(e) => setAmendReason(e.target.value)}
                              placeholder="Explain why this finalized record is being amended"
                              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                            />
                          </label>
                          <label className="block space-y-1">
                            <span className="text-xs font-medium text-slate-700">
                              Updated Clinical Notes
                            </span>
                            <textarea
                              rows={2}
                              value={amendClinicalNotes}
                              onChange={(e) => setAmendClinicalNotes(e.target.value)}
                              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                            />
                          </label>
                          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                            <label className="space-y-1">
                              <span className="text-xs font-medium text-slate-700">
                                Updated Clinician Assessment
                              </span>
                              <textarea
                                rows={2}
                                value={amendAssessment}
                                onChange={(e) => setAmendAssessment(e.target.value)}
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                              />
                            </label>
                            <label className="space-y-1">
                              <span className="text-xs font-medium text-slate-700">
                                Updated Follow-up Recommendation
                              </span>
                              <textarea
                                rows={2}
                                value={amendFollowUp}
                                onChange={(e) => setAmendFollowUp(e.target.value)}
                                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                              />
                            </label>
                          </div>
                          <Button type="submit" disabled={amending}>
                            <History className="h-4 w-4" aria-hidden="true" />
                            {amending ? "Recording Amendment..." : "Submit Amendment"}
                          </Button>
                        </form>
                      </CardContent>
                    </Card>
                  )}
                </div>
              ) : null}
            </>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirmFinalizeOpen}
        title="Finalize Clinical Encounter?"
        description="Once finalized, this encounter is locked against silent edits and Version 1 will be archived. Future corrections will require an explicit amendment with a mandatory reason."
        confirmLabel="Finalize & Archive Version 1"
        loading={finalizing}
        onCancel={() => {
          setConfirmFinalizeOpen(false);
          setFinalizationNote("");
        }}
        onConfirm={() => void handleFinalizeEncounter()}
      />
    </div>
  );
}
