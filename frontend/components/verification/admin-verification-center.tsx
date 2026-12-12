"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  XCircle,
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
  DOCUMENT_TYPE_LABELS,
  formatFileSize,
  getVerificationStatusMeta,
} from "@/lib/phase4-validation";
import {
  approveAdminVerification,
  getAdminVerificationDetail,
  getAdminVerificationDocumentUrl,
  listAdminVerifications,
  rejectAdminVerification,
  requestAdminVerificationResubmission,
  startAdminVerificationReview,
} from "@/services/verification";
import type { DoctorVerificationStatus } from "@/types/auth";
import type {
  AdminVerificationApplicationSummary,
  AdminVerificationDetailData,
  VerificationDocumentType,
} from "@/types/verification";

export function AdminVerificationCenter() {
  const { authorizedRequest } = useAuth();

  const [statusFilter, setStatusFilter] = useState<DoctorVerificationStatus | "">("");
  const [searchQuery, setSearchQuery] = useState("");
  const [applications, setApplications] = useState<AdminVerificationApplicationSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [selectedDetail, setSelectedDetail] = useState<AdminVerificationDetailData | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [decisionModal, setDecisionModal] = useState<{
    mode: "reject" | "resubmission";
    applicationId: string;
  } | null>(null);
  const [reasonInput, setReasonInput] = useState("");
  const [notesInput, setNotesInput] = useState("");
  const [processingDecision, setProcessingDecision] = useState(false);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadList = useCallback(
    async (status = statusFilter, search = searchQuery) => {
      setLoadingList(true);
      setListError(null);
      const res = await listAdminVerifications(authorizedRequest, { status, search });
      if (res.ok && res.data) {
        setApplications(res.data.applications);
        setTotal(res.data.total);
      } else {
        setListError(res.errorMessage || "Unable to load doctor verification applications.");
      }
      setLoadingList(false);
    },
    [authorizedRequest, searchQuery, statusFilter]
  );

  useEffect(() => {
    void loadList("", "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openDetail = async (applicationId: string) => {
    setLoadingDetail(true);
    const res = await getAdminVerificationDetail(authorizedRequest, applicationId);
    if (res.ok && res.data) {
      setSelectedDetail(res.data);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to load application details.",
      });
    }
    setLoadingDetail(false);
  };

  const handleSearch = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    await loadList(statusFilter, searchQuery);
  };

  const handleStartReview = async (applicationId: string) => {
    setProcessingDecision(true);
    setToast(null);
    try {
      const res = await startAdminVerificationReview(authorizedRequest, applicationId);
      if (res.ok) {
        setToast({ type: "success", text: "Application marked as Under Review." });
        await Promise.all([loadList(), openDetail(applicationId)]);
        return;
      }
      setToast({ type: "error", text: res.errorMessage || "Unable to start review." });
    } finally {
      setProcessingDecision(false);
    }
  };

  const handleApprove = async (applicationId: string) => {
    setProcessingDecision(true);
    setToast(null);
    try {
      const res = await approveAdminVerification(authorizedRequest, applicationId);
      if (res.ok) {
        setToast({ type: "success", text: "Doctor verification approved." });
        await Promise.all([loadList(), openDetail(applicationId)]);
        return;
      }
      setToast({ type: "error", text: res.errorMessage || "Unable to approve application." });
    } finally {
      setProcessingDecision(false);
    }
  };

  const handleDecisionConfirm = async () => {
    if (!decisionModal) return;
    if (reasonInput.trim().length < 5) {
      setToast({
        type: "error",
        text: "Please enter a reason of at least 5 characters.",
      });
      return;
    }

    setProcessingDecision(true);
    setToast(null);
    try {
      const payload = {
        reason: reasonInput.trim(),
        admin_notes: notesInput.trim() || undefined,
      };
      const res =
        decisionModal.mode === "reject"
          ? await rejectAdminVerification(
              authorizedRequest,
              decisionModal.applicationId,
              payload
            )
          : await requestAdminVerificationResubmission(
              authorizedRequest,
              decisionModal.applicationId,
              payload
            );

      if (res.ok) {
        const appId = decisionModal.applicationId;
        setDecisionModal(null);
        setReasonInput("");
        setNotesInput("");
        setToast({
          type: "success",
          text:
            decisionModal.mode === "reject"
              ? "Application rejected."
              : "Resubmission requested from doctor.",
        });
        await Promise.all([loadList(), openDetail(appId)]);
        return;
      }
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to submit decision.",
      });
    } finally {
      setProcessingDecision(false);
    }
  };

  const handlePreviewDocument = async (
    applicationId: string,
    documentId: string,
    existingUrl: string | null
  ) => {
    if (existingUrl) {
      window.open(existingUrl, "_blank", "noopener,noreferrer");
      return;
    }
    const res = await getAdminVerificationDocumentUrl(
      authorizedRequest,
      applicationId,
      documentId
    );
    if (res.ok && res.data?.signed_url) {
      window.open(res.data.signed_url, "_blank", "noopener,noreferrer");
      return;
    }
    setToast({
      type: "error",
      text: res.errorMessage || "Unable to generate signed document URL.",
    });
  };

  return (
    <div className="space-y-6">
      {toast ? (
        <div
          role="status"
          className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm ${
            toast.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : "border-rose-200 bg-rose-50 text-rose-950"
          }`}
        >
          {toast.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
          ) : (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          )}
          <span>{toast.text}</span>
        </div>
      ) : null}

      <Card className="border-sky-100">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldCheck className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
                Doctor Verification Center ({total})
              </CardTitle>
              <CardDescription>
                Review submitted clinician credentials, inspect verification documents via
                signed URLs, and issue verification decisions.
              </CardDescription>
            </div>

            <form
              onSubmit={(e) => void handleSearch(e)}
              className="flex flex-wrap items-center gap-2"
            >
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  placeholder="Name, email, or reg. no..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="h-9 w-56 rounded-lg border border-slate-200 pl-9 pr-3 text-sm"
                />
              </div>
              <select
                value={statusFilter}
                onChange={(e) => {
                  const next = e.target.value as DoctorVerificationStatus | "";
                  setStatusFilter(next);
                  void loadList(next, searchQuery);
                }}
                aria-label="Filter verification status"
                className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm"
              >
                <option value="">All applications</option>
                <option value="pending">Pending</option>
                <option value="under_review">Under review</option>
                <option value="verified">Verified</option>
                <option value="rejected">Rejected</option>
                <option value="resubmission_required">Resubmission required</option>
              </select>
              <Button type="submit" size="sm">
                Filter
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => void loadList()}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </form>
          </div>
        </CardHeader>

        <CardContent>
          {listError ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
              {listError}
            </div>
          ) : loadingList ? (
            <div className="h-36 animate-pulse rounded-xl bg-slate-100" />
          ) : applications.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No verification applications found for this filter.
            </p>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-200/80">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Doctor</th>
                    <th className="px-4 py-3">Specialization &amp; Qual.</th>
                    <th className="px-4 py-3">Reg. Number</th>
                    <th className="px-4 py-3">Docs</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Submitted</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {applications.map((item) => {
                    const meta = getVerificationStatusMeta(item.application_status);
                    return (
                      <tr key={item.application_id} className="hover:bg-sky-50/40">
                        <td className="px-4 py-3">
                          <p className="font-semibold text-slate-900">{item.doctor_name}</p>
                          <p className="text-xs text-slate-500">{item.doctor_email}</p>
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-700">
                          <p className="font-medium">
                            {item.specialization || "Not specified"}
                          </p>
                          <p className="text-slate-500">
                            {item.qualification || "—"}
                            {item.experience_years !== null
                              ? ` · ${item.experience_years} yrs`
                              : ""}
                          </p>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-700">
                          {item.medical_registration_number || "—"}
                        </td>
                        <td className="px-4 py-3 text-xs font-medium text-slate-700">
                          {item.document_count}
                        </td>
                        <td className="px-4 py-3">
                          <Badge tone={meta.tone}>{meta.label}</Badge>
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {new Date(item.submitted_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => void openDetail(item.application_id)}
                          >
                            Review
                          </Button>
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

      {loadingDetail ? (
        <div className="h-48 animate-pulse rounded-2xl border border-slate-200 bg-white" />
      ) : selectedDetail ? (
        <Card className="border-sky-200 shadow-sm">
          <CardHeader className="flex flex-wrap flex-row items-start justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-lg">
                  Application Review: {selectedDetail.doctor_name}
                </CardTitle>
                <Badge
                  tone={
                    getVerificationStatusMeta(
                      selectedDetail.application.application_status
                    ).tone
                  }
                >
                  {
                    getVerificationStatusMeta(
                      selectedDetail.application.application_status
                    ).label
                  }
                </Badge>
              </div>
              <CardDescription>{selectedDetail.doctor_email}</CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {selectedDetail.application.application_status === "pending" ? (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={processingDecision}
                  onClick={() =>
                    void handleStartReview(selectedDetail.application.id)
                  }
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  Start Review
                </Button>
              ) : null}

              {["pending", "under_review"].includes(
                selectedDetail.application.application_status
              ) ? (
                <>
                  <Button
                    size="sm"
                    disabled={processingDecision}
                    onClick={() => void handleApprove(selectedDetail.application.id)}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Approve
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={processingDecision}
                    onClick={() =>
                      setDecisionModal({
                        mode: "resubmission",
                        applicationId: selectedDetail.application.id,
                      })
                    }
                  >
                    <RotateCcw className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                    Request Resubmission
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={processingDecision}
                    onClick={() =>
                      setDecisionModal({
                        mode: "reject",
                        applicationId: selectedDetail.application.id,
                      })
                    }
                  >
                    <XCircle className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
                    Reject
                  </Button>
                </>
              ) : null}
            </div>
          </CardHeader>

          <CardContent className="space-y-6">
            {selectedDetail.doctor_profile ? (
              <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 text-xs sm:grid-cols-3">
                <div>
                  <span className="text-slate-500">Specialization</span>
                  <p className="font-semibold text-slate-900">
                    {selectedDetail.doctor_profile.specialization || "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Qualification</span>
                  <p className="font-semibold text-slate-900">
                    {selectedDetail.doctor_profile.qualification || "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Registration Number</span>
                  <p className="font-mono font-semibold text-slate-900">
                    {selectedDetail.doctor_profile.medical_registration_number || "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Experience</span>
                  <p className="font-semibold text-slate-900">
                    {selectedDetail.doctor_profile.experience_years !== null
                      ? `${selectedDetail.doctor_profile.experience_years} years`
                      : "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Clinic</span>
                  <p className="font-semibold text-slate-900">
                    {selectedDetail.doctor_profile.clinic_name || "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Profile Completion</span>
                  <p className="font-semibold text-slate-900">
                    {selectedDetail.doctor_profile.profile_completion_percentage}%
                  </p>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                Doctor has not completed extended profile fields yet.
              </p>
            )}

            <div className="space-y-2">
              <h4 className="text-sm font-semibold text-[#0f2b4c]">
                Submitted Verification Documents (
                {selectedDetail.application.documents.length})
              </h4>
              {selectedDetail.application.documents.length === 0 ? (
                <p className="text-xs text-slate-500">No documents uploaded.</p>
              ) : (
                <div className="divide-y divide-slate-100 rounded-xl border border-slate-200/80">
                  {selectedDetail.application.documents.map((doc) => (
                    <div
                      key={doc.id}
                      className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-sm"
                    >
                      <div className="flex items-center gap-2.5">
                        <FileCheck2 className="h-4 w-4 text-sky-700" aria-hidden="true" />
                        <div>
                          <p className="font-medium text-slate-900">
                            {doc.original_filename}
                          </p>
                          <p className="text-xs text-slate-500">
                            {DOCUMENT_TYPE_LABELS[
                              doc.document_type as VerificationDocumentType
                            ] || doc.document_type}{" "}
                            · {formatFileSize(doc.file_size)}
                          </p>
                        </div>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          void handlePreviewDocument(
                            selectedDetail.application.id,
                            doc.id,
                            doc.signed_url
                          )
                        }
                      >
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                        Open Signed URL
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {selectedDetail.history.length > 0 ? (
              <div className="space-y-2">
                <h4 className="text-sm font-semibold text-[#0f2b4c]">
                  Application History ({selectedDetail.history.length})
                </h4>
                <div className="space-y-2">
                  {selectedDetail.history.map((hist) => {
                    const meta = getVerificationStatusMeta(hist.application_status);
                    return (
                      <div
                        key={hist.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 text-xs"
                      >
                        <div className="flex items-center gap-2">
                          <Badge tone={meta.tone}>{meta.label}</Badge>
                          {hist.rejection_reason ? (
                            <span className="text-slate-700">{hist.rejection_reason}</span>
                          ) : null}
                        </div>
                        <span className="text-slate-500">
                          {new Date(hist.submitted_at).toLocaleString()}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      <ConfirmDialog
        open={decisionModal !== null}
        title={
          decisionModal?.mode === "reject"
            ? "Reject Doctor Verification"
            : "Request Document Resubmission"
        }
        description={
          decisionModal?.mode === "reject"
            ? "Provide a clear reason for rejecting this verification application."
            : "Explain what corrected or additional documents the doctor needs to upload."
        }
        confirmLabel={
          decisionModal?.mode === "reject"
            ? "Confirm Rejection"
            : "Send Resubmission Request"
        }
        destructive={decisionModal?.mode === "reject"}
        loading={processingDecision}
        onCancel={() => {
          setDecisionModal(null);
          setReasonInput("");
          setNotesInput("");
        }}
        onConfirm={handleDecisionConfirm}
      >
        <div className="space-y-3">
          <div>
            <label
              htmlFor="decision-reason"
              className="block text-xs font-semibold text-slate-700"
            >
              Reason (required, min 5 characters)
            </label>
            <textarea
              id="decision-reason"
              rows={3}
              value={reasonInput}
              onChange={(e) => setReasonInput(e.target.value)}
              placeholder="Enter clear verification feedback..."
              className="mt-1 w-full rounded-lg border border-slate-200 p-2.5 text-sm"
            />
          </div>
          <div>
            <label
              htmlFor="decision-notes"
              className="block text-xs font-semibold text-slate-700"
            >
              Additional Admin Notes (optional)
            </label>
            <input
              id="decision-notes"
              type="text"
              value={notesInput}
              onChange={(e) => setNotesInput(e.target.value)}
              className="mt-1 h-9 w-full rounded-lg border border-slate-200 px-3 text-sm"
            />
          </div>
        </div>
      </ConfirmDialog>
    </div>
  );
}
