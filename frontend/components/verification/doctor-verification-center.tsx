"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileCheck2,
  History,
  Loader2,
  RefreshCw,
  Send,
  ShieldCheck,
  Upload,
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
import { useAuth } from "@/hooks/use-auth";
import {
  DOCUMENT_TYPE_LABELS,
  formatFileSize,
  getVerificationStatusMeta,
  validateVerificationDocumentFile,
} from "@/lib/phase4-validation";
import {
  getDoctorVerificationDocumentUrl,
  getMyVerificationHistory,
  getMyVerificationStatus,
  submitVerificationApplication,
  uploadVerificationDocument,
} from "@/services/verification";
import type {
  DoctorVerificationMeData,
  VerificationApplication,
  VerificationDocumentType,
} from "@/types/verification";

interface DoctorVerificationCenterProps {
  onStatusUpdated?: () => Promise<void>;
}

export function DoctorVerificationCenter({
  onStatusUpdated,
}: DoctorVerificationCenterProps) {
  const { authorizedRequest } = useAuth();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [data, setData] = useState<DoctorVerificationMeData | null>(null);
  const [history, setHistory] = useState<VerificationApplication[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [docType, setDocType] = useState<VerificationDocumentType>(
    "medical_registration_certificate"
  );
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadVerification = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);

    const [meRes, histRes] = await Promise.all([
      getMyVerificationStatus(authorizedRequest),
      getMyVerificationHistory(authorizedRequest),
    ]);

    if (meRes.ok && meRes.data) {
      setData(meRes.data);
    } else {
      setErrorMsg(meRes.errorMessage || "Unable to load verification status.");
    }

    if (histRes.ok && histRes.data) {
      setHistory(histRes.data.applications);
    }

    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void loadVerification();
  }, [loadVerification]);

  const currentApp = data?.current_application ?? null;
  const currentStatus =
    currentApp?.application_status ?? data?.verification_status ?? "pending";
  const statusMeta = getVerificationStatusMeta(currentStatus);

  const canUploadDocs =
    currentStatus !== "under_review" && currentStatus !== "verified";
  const canSubmit =
    currentApp === null ||
    !currentApp.is_submitted ||
    currentStatus === "rejected" ||
    currentStatus === "resubmission_required";

  const handleFileSelected = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    const validationError = validateVerificationDocumentFile(file);
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setToast(null);
    setUploading(true);
    try {
      const res = await uploadVerificationDocument(authorizedRequest, docType, file);
      if (res.ok) {
        setToast({
          type: "success",
          text: `${DOCUMENT_TYPE_LABELS[docType]} uploaded securely.`,
        });
        await loadVerification();
        if (onStatusUpdated) await onStatusUpdated();
        return;
      }
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to upload verification document.",
      });
    } finally {
      setUploading(false);
    }
  };

  const handleSubmitApplication = async () => {
    setToast(null);
    setSubmitting(true);
    try {
      const res = await submitVerificationApplication(authorizedRequest);
      if (res.ok) {
        setToast({
          type: "success",
          text: "Verification application submitted for administrator review.",
        });
        await loadVerification();
        if (onStatusUpdated) await onStatusUpdated();
        return;
      }
      setToast({
        type: "error",
        text: res.errorMessage || "Unable to submit verification application.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenDocument = async (documentId: string, existingUrl: string | null) => {
    if (existingUrl) {
      window.open(existingUrl, "_blank", "noopener,noreferrer");
      return;
    }
    const res = await getDoctorVerificationDocumentUrl(authorizedRequest, documentId);
    if (res.ok && res.data?.signed_url) {
      window.open(res.data.signed_url, "_blank", "noopener,noreferrer");
      return;
    }
    setToast({
      type: "error",
      text: res.errorMessage || "Signed document URL unavailable.",
    });
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-40 animate-pulse rounded-2xl border border-slate-200 bg-white" />
        <div className="h-56 animate-pulse rounded-2xl border border-slate-200 bg-white" />
      </div>
    );
  }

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

      {errorMsg ? (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          <span>{errorMsg}</span>
          <Button variant="outline" size="sm" onClick={() => void loadVerification()}>
            Retry
          </Button>
        </div>
      ) : null}

      {/* Status Card */}
      <Card className="border-sky-100">
        <CardHeader className="flex flex-wrap flex-row items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
              <CardTitle>Doctor Verification Center</CardTitle>
              <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
            </div>
            <CardDescription>
              Submit your medical registration and qualification credentials for
              administrator review before patients can share eye-care consent with you.
            </CardDescription>
          </div>

          <Button
            variant="secondary"
            size="sm"
            onClick={() => void loadVerification()}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh
          </Button>
        </CardHeader>

        <CardContent className="space-y-4">
          {currentStatus === "verified" ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-sm text-emerald-950">
              <p className="font-semibold">Credential Verification Complete</p>
              <p className="mt-1 text-xs">
                Your clinician account is verified. Patients can now discover you in the
                verified doctor directory and explicitly grant record-sharing consent.
              </p>
            </div>
          ) : currentStatus === "under_review" ? (
            <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-4 text-sm text-sky-950">
              <p className="font-semibold">Application Under Administrator Review</p>
              <p className="mt-1 text-xs">
                An administrator is currently reviewing your submitted credentials.
                Document edits and duplicate submissions are locked during review.
              </p>
            </div>
          ) : currentStatus === "rejected" ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50/80 p-4 text-sm text-rose-950">
              <p className="font-semibold">Verification Application Rejected</p>
              <p className="mt-1 text-xs">
                <strong>Reason:</strong>{" "}
                {currentApp?.rejection_reason || "No reason provided."}
              </p>
              {currentApp?.admin_notes ? (
                <p className="mt-1 text-xs">
                  <strong>Admin Notes:</strong> {currentApp.admin_notes}
                </p>
              ) : null}
              <p className="mt-2 text-xs text-rose-800">
                You may upload updated documents and submit a new verification application.
              </p>
            </div>
          ) : currentStatus === "resubmission_required" ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50/90 p-4 text-sm text-amber-950">
              <p className="font-semibold">Resubmission Requested</p>
              <p className="mt-1 text-xs">
                <strong>Administrator Feedback:</strong>{" "}
                {currentApp?.rejection_reason || "Please update your verification documents."}
              </p>
              {currentApp?.admin_notes ? (
                <p className="mt-1 text-xs">
                  <strong>Notes:</strong> {currentApp.admin_notes}
                </p>
              ) : null}
              <p className="mt-2 text-xs">
                Upload corrected or additional documents below, then click Resubmit
                Application.
              </p>
            </div>
          ) : (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-950">
              <div className="flex items-center gap-2 font-semibold">
                <Clock className="h-4 w-4 text-amber-700" aria-hidden="true" />
                {currentApp?.is_submitted
                  ? "Application Submitted — Pending Review"
                  : "Verification Pending Submission"}
              </div>
              <p className="mt-1 text-xs">
                {currentApp?.is_submitted
                  ? "Your application has been queued for administrator review."
                  : "Upload your registration and qualification certificates, then submit your verification application."}
              </p>
            </div>
          )}

          {currentApp ? (
            <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 text-xs sm:grid-cols-3">
              <div>
                <span className="text-slate-500">Submitted At</span>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {new Date(currentApp.submitted_at).toLocaleString()}
                </p>
              </div>
              <div>
                <span className="text-slate-500">Last Reviewed At</span>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {currentApp.reviewed_at
                    ? new Date(currentApp.reviewed_at).toLocaleString()
                    : "Not yet reviewed"}
                </p>
              </div>
              <div>
                <span className="text-slate-500">Uploaded Documents</span>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {currentApp.documents.length}
                </p>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Document Upload & Submit */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Verification Documents</CardTitle>
          <CardDescription>
            Private Supabase Storage (PDF, JPG, JPEG, PNG up to 5 MB per document).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {!data?.storage_configured ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-xs text-amber-950">
              Supabase Storage credentials are not configured in the backend environment.
              Live document uploads require <code>SUPABASE_URL</code> and{" "}
              <code>SUPABASE_SERVICE_ROLE_KEY</code> with private bucket{" "}
              <code>doctor-verification-documents</code>.
            </div>
          ) : null}

          {canUploadDocs ? (
            <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200/80 bg-slate-50/60 p-4">
              <div className="min-w-[220px] flex-1 space-y-1.5">
                <label
                  htmlFor="verification-doc-type"
                  className="text-xs font-semibold text-slate-700"
                >
                  Document Type
                </label>
                <select
                  id="verification-doc-type"
                  value={docType}
                  onChange={(e) =>
                    setDocType(e.target.value as VerificationDocumentType)
                  }
                  className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm"
                >
                  {Object.entries(DOCUMENT_TYPE_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                onChange={(e) => void handleFileSelected(e)}
                className="hidden"
                aria-label="Choose verification document"
              />

              <Button
                type="button"
                variant="secondary"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
              >
                {uploading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Uploading...
                  </>
                ) : (
                  <>
                    <Upload className="h-4 w-4" aria-hidden="true" />
                    Upload Document
                  </>
                )}
              </Button>

              {canSubmit ? (
                <Button
                  type="button"
                  disabled={submitting}
                  onClick={() => void handleSubmitApplication()}
                >
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      Submitting...
                    </>
                  ) : (
                    <>
                      <Send className="h-4 w-4" aria-hidden="true" />
                      {currentStatus === "resubmission_required"
                        ? "Resubmit Application"
                        : "Submit Application"}
                    </>
                  )}
                </Button>
              ) : null}
            </div>
          ) : null}

          {currentApp && currentApp.documents.length > 0 ? (
            <div className="divide-y divide-slate-100 rounded-xl border border-slate-200/80">
              {currentApp.documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
                >
                  <div className="flex items-start gap-3">
                    <FileCheck2
                      className="mt-0.5 h-5 w-5 shrink-0 text-sky-700"
                      aria-hidden="true"
                    />
                    <div>
                      <p className="font-semibold text-slate-900">
                        {doc.original_filename}
                      </p>
                      <p className="text-xs text-slate-500">
                        {DOCUMENT_TYPE_LABELS[
                          doc.document_type as VerificationDocumentType
                        ] || doc.document_type}{" "}
                        · {formatFileSize(doc.file_size)} ·{" "}
                        <span className="capitalize">{doc.document_status}</span>
                      </p>
                    </div>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => void handleOpenDocument(doc.id, doc.signed_url)}
                  >
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    Preview
                  </Button>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              No verification documents uploaded for the current application yet.
            </p>
          )}
        </CardContent>
      </Card>

      {/* Application History */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
            <CardTitle className="text-base">Application History</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {history.length === 0 ? (
            <p className="text-sm text-slate-500">No applications recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {history.map((item) => {
                const meta = getVerificationStatusMeta(item.application_status);
                return (
                  <div
                    key={item.id}
                    className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-4 text-sm"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge tone={meta.tone}>{meta.label}</Badge>
                      <span className="text-xs text-slate-500">
                        Submitted {new Date(item.submitted_at).toLocaleString()}
                      </span>
                    </div>
                    {item.rejection_reason ? (
                      <p className="mt-2 text-xs text-slate-700">
                        <strong>Feedback:</strong> {item.rejection_reason}
                      </p>
                    ) : null}
                    {item.admin_notes ? (
                      <p className="mt-1 text-xs text-slate-600">
                        <strong>Admin Notes:</strong> {item.admin_notes}
                      </p>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
