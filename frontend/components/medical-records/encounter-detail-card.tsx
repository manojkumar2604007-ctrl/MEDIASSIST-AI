"use client";

import {
  Activity,
  CalendarClock,
  ClipboardCheck,
  FileClock,
  History,
  Stethoscope,
  UserCheck,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { getVerificationStatusMeta } from "@/lib/phase4-validation";
import {
  AFFECTED_EYE_LABELS,
  CLINICAL_STATUS_LABELS,
  DIAGNOSIS_TYPE_LABELS,
  ENCOUNTER_TYPE_LABELS,
  getEncounterStatusMeta,
} from "@/lib/phase5-validation";
import type { DoctorVerificationStatus } from "@/types/auth";
import type { EncounterDetail } from "@/types/medical-record";

interface EncounterDetailCardProps {
  encounter: EncounterDetail;
}

export function EncounterDetailCard({ encounter }: EncounterDetailCardProps) {
  const statusMeta = getEncounterStatusMeta(encounter.encounter_status);
  const verificationMeta = getVerificationStatusMeta(
    (encounter.doctor_verification_status as DoctorVerificationStatus) || "pending"
  );

  return (
    <div className="space-y-5">
      {/* Header & Clinician Identity */}
      <Card className="border-sky-100">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                <Badge tone="neutral">
                  {ENCOUNTER_TYPE_LABELS[encounter.encounter_type]}
                </Badge>
                <span className="text-xs font-medium text-slate-500">
                  Visit Date: {encounter.visit_date}
                </span>
              </div>
              <CardTitle className="text-lg text-[#0f2b4c]">
                {encounter.chief_complaint}
              </CardTitle>
              <CardDescription>
                Authoring Clinician: {encounter.doctor_name}
                {encounter.doctor_specialization
                  ? ` • ${encounter.doctor_specialization}`
                  : ""}
              </CardDescription>
            </div>

            <div className="flex flex-col items-end gap-1 text-right text-xs text-slate-500">
              <Badge tone={verificationMeta.tone}>
                Clinician: {verificationMeta.label}
              </Badge>
              <span>Recorded: {new Date(encounter.created_at).toLocaleString()}</span>
              {encounter.finalized_at ? (
                <span>
                  Finalized: {new Date(encounter.finalized_at).toLocaleString()}
                </span>
              ) : null}
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-4 text-sm">
          {encounter.encounter_status === "DRAFT" ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs text-amber-950">
              <strong>Clinician Work in Progress (Draft):</strong> This encounter has not
              been finalized yet and is not a finalized clinical record.
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Symptoms Duration
              </span>
              <p className="mt-1 text-slate-800">
                {encounter.symptoms_duration || "Not recorded"}
              </p>
            </div>
            <div className="rounded-xl border border-sky-100 bg-sky-50/50 p-3.5">
              <span className="text-xs font-semibold uppercase tracking-wide text-[#0f3460]">
                Patient-Reported History (Encounter Intake)
              </span>
              <p className="mt-1 whitespace-pre-wrap text-slate-800">
                {encounter.patient_reported_history || "None documented for this visit."}
              </p>
            </div>
          </div>

          <div className="space-y-3">
            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#0f3460]">
                <Stethoscope className="h-3.5 w-3.5" aria-hidden="true" />
                Clinician Observations &amp; Notes
              </div>
              <p className="mt-1.5 whitespace-pre-wrap text-slate-800">
                {encounter.clinical_notes || "No clinical notes documented."}
              </p>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[#0f3460]">
                  <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Clinician Assessment
                </div>
                <p className="mt-1.5 whitespace-pre-wrap text-slate-800">
                  {encounter.assessment || "No clinician assessment recorded."}
                </p>
              </div>
              <div className="rounded-xl border border-emerald-100 bg-emerald-50/40 p-3.5">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-emerald-900">
                  <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
                  Follow-up Recommendation
                </div>
                <p className="mt-1.5 whitespace-pre-wrap text-slate-800">
                  {encounter.follow_up_recommendation ||
                    "No follow-up recommendation recorded."}
                </p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Eye Examinations */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
              <CardTitle className="text-base">Eye Examination Records</CardTitle>
            </div>
            <Badge tone="neutral">{encounter.examinations.length} recorded</Badge>
          </div>
          <CardDescription>
            Measurements left blank were not recorded during the examination.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {encounter.examinations.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
              No eye examination measurements recorded for this encounter yet.
            </p>
          ) : (
            <div className="space-y-3">
              {encounter.examinations.map((exam) => (
                <div
                  key={exam.id}
                  className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/50 p-4 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2">
                    <span className="font-semibold text-[#0f2b4c]">
                      Exam Date: {exam.examination_date}
                    </span>
                    <span className="text-slate-500">
                      Recorded by {exam.doctor_name}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div>
                      <span className="text-slate-500">Visual Acuity (OD)</span>
                      <p className="font-semibold text-slate-900">
                        {exam.visual_acuity_right ?? "Not measured"}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-500">Visual Acuity (OS)</span>
                      <p className="font-semibold text-slate-900">
                        {exam.visual_acuity_left ?? "Not measured"}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-500">IOP Right (mmHg)</span>
                      <p className="font-semibold text-slate-900">
                        {exam.intraocular_pressure_right !== null
                          ? `${exam.intraocular_pressure_right} mmHg`
                          : "Not measured"}
                      </p>
                    </div>
                    <div>
                      <span className="text-slate-500">IOP Left (mmHg)</span>
                      <p className="font-semibold text-slate-900">
                        {exam.intraocular_pressure_left !== null
                          ? `${exam.intraocular_pressure_left} mmHg`
                          : "Not measured"}
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
                    {exam.right_eye_findings ? (
                      <div>
                        <span className="font-medium text-slate-600">Right Eye Findings:</span>
                        <p className="text-slate-800">{exam.right_eye_findings}</p>
                      </div>
                    ) : null}
                    {exam.left_eye_findings ? (
                      <div>
                        <span className="font-medium text-slate-600">Left Eye Findings:</span>
                        <p className="text-slate-800">{exam.left_eye_findings}</p>
                      </div>
                    ) : null}
                    {exam.anterior_segment_findings ? (
                      <div>
                        <span className="font-medium text-slate-600">Anterior Segment:</span>
                        <p className="text-slate-800">{exam.anterior_segment_findings}</p>
                      </div>
                    ) : null}
                    {exam.posterior_segment_findings ? (
                      <div>
                        <span className="font-medium text-slate-600">Posterior Segment:</span>
                        <p className="text-slate-800">{exam.posterior_segment_findings}</p>
                      </div>
                    ) : null}
                    {exam.pupil_findings ? (
                      <div>
                        <span className="font-medium text-slate-600">Pupils:</span>
                        <p className="text-slate-800">{exam.pupil_findings}</p>
                      </div>
                    ) : null}
                    {exam.eye_movement_findings ? (
                      <div>
                        <span className="font-medium text-slate-600">Eye Movements:</span>
                        <p className="text-slate-800">{exam.eye_movement_findings}</p>
                      </div>
                    ) : null}
                    {exam.other_findings ? (
                      <div className="md:col-span-2">
                        <span className="font-medium text-slate-600">Other Findings:</span>
                        <p className="text-slate-800">{exam.other_findings}</p>
                      </div>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Clinician-Recorded Diagnoses */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
              <CardTitle className="text-base">
                Clinician-Authored Conditions &amp; Diagnoses
              </CardTitle>
            </div>
            <Badge tone="neutral">{encounter.diagnoses.length} recorded</Badge>
          </div>
          <CardDescription>
            All diagnoses are documented directly by the examining eye-care clinician.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {encounter.diagnoses.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
              No clinical diagnoses recorded for this encounter yet.
            </p>
          ) : (
            <div className="space-y-2.5">
              {encounter.diagnoses.map((diag) => (
                <div
                  key={diag.id}
                  className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-[#0f2b4c]">
                      {diag.condition_name}
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge tone="blue">{AFFECTED_EYE_LABELS[diag.affected_eye]}</Badge>
                      <Badge
                        tone={
                          diag.diagnosis_type === "CONFIRMED" ? "green" : "amber"
                        }
                      >
                        {DIAGNOSIS_TYPE_LABELS[diag.diagnosis_type]}
                      </Badge>
                      <Badge tone="neutral">
                        {CLINICAL_STATUS_LABELS[diag.clinical_status]}
                      </Badge>
                    </div>
                  </div>
                  {diag.clinical_description ? (
                    <p className="mt-1.5 text-slate-700">{diag.clinical_description}</p>
                  ) : null}
                  <p className="mt-1.5 text-[11px] text-slate-500">
                    Recorded by {diag.doctor_name} on{" "}
                    {new Date(diag.recorded_at).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Immutable Version & Amendment History */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <History className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
              <CardTitle className="text-base">
                Record Version &amp; Amendment History
              </CardTitle>
            </div>
            <Badge tone="neutral">{encounter.versions.length} versions</Badge>
          </div>
          <CardDescription>
            Read-only audit archive of finalized states and clinician-approved amendments.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {encounter.versions.length === 0 ? (
            <div className="flex items-center gap-2 rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-500">
              <FileClock className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
              <span>
                No finalized snapshots yet. Version 1 is created automatically when the
                clinician finalizes this encounter.
              </span>
            </div>
          ) : (
            <div className="space-y-2.5">
              {encounter.versions.map((ver) => (
                <div
                  key={ver.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge tone={ver.version_number === 1 ? "green" : "blue"}>
                        Version {ver.version_number}
                      </Badge>
                      <span className="font-semibold text-[#0f2b4c]">
                        {ver.changed_by_name}
                      </span>
                    </div>
                    <span className="text-slate-500">
                      {new Date(ver.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="mt-1.5 text-slate-800">
                    <strong>Reason:</strong> {ver.change_reason}
                  </p>
                  <details className="mt-2">
                    <summary className="cursor-pointer font-medium text-[#0f3460]">
                      View archived clinical snapshot
                    </summary>
                    <pre className="mt-2 max-h-48 overflow-auto rounded-lg border border-slate-200 bg-white p-2.5 text-[11px] text-slate-700">
                      {JSON.stringify(ver.snapshot_data, null, 2)}
                    </pre>
                  </details>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
