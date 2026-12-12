"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  RefreshCw,
  Search,
  ShieldAlert,
  UploadCloud,
  Users,
} from "lucide-react";

import { DocumentOcrViewer } from "@/components/documents/document-ocr-viewer";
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
  getDocumentStatusMeta,
  validateMedicalDocumentFile,
} from "@/lib/phase7-validation";
import {
  acceptExtractedField,
  archiveMedicalDocument,
  completeMedicalDocumentReview,
  correctExtractedField,
  getDocumentOcrCapabilities,
  getDoctorMedicalDocumentDetail,
  getMedicalDocumentDownloadUrl,
  listDoctorPatientDocuments,
  listDocumentAuthorizedPatients,
  rejectExtractedField,
  retryDocumentOcrProcessing,
  triggerDocumentOcrProcessing,
  uploadMedicalDocument,
} from "@/services/medical-documents";
import type { ScopedConsentedPatientItem } from "@/types/clinical-diagnostics";
import type {
  DocumentOcrCapabilityData,
  DocumentStatus,
  DocumentType,
  MedicalDocumentDetail,
  MedicalDocumentSummary,
} from "@/types/medical-document";

export function DoctorDocumentReviewCenter() {
  const { authorizedRequest } = useAuth();

  const [capabilities, setCapabilities] =
    useState<DocumentOcrCapabilityData | null>(null);
  const [patients, setPatients] = useState<ScopedConsentedPatientItem[]>([]);
  const [search, setSearch] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState("");

  const [typeFilter, setTypeFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [documents, setDocuments] = useState<MedicalDocumentSummary[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<MedicalDocumentDetail | null>(
    null
  );

  const [docType, setDocType] = useState<DocumentType>("EYE_EXAMINATION_REPORT");
  const [docTitle, setDocTitle] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const [loadingPatients, setLoadingPatients] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [accessError, setAccessError] = useState<string | null>(null);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadAuthorizedPatients = useCallback(
    async (query = search) => {
      setLoadingPatients(true);
      setAccessError(null);
      const [capRes, ptRes] = await Promise.all([
        getDocumentOcrCapabilities(authorizedRequest),
        listDocumentAuthorizedPatients(authorizedRequest, query),
      ]);
      if (capRes.ok && capRes.data) {
        setCapabilities(capRes.data);
      }
      if (ptRes.ok && ptRes.data) {
        setPatients(ptRes.data.patients);
      } else {
        setPatients([]);
        setAccessError(
          ptRes.errorMessage ?? "Unable to load consented document patients."
        );
      }
      setLoadingPatients(false);
    },
    [authorizedRequest, search]
  );

  useEffect(() => {
    void loadAuthorizedPatients("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadPatientDocs = useCallback(
    async (
      patientUserId: string,
      docTypeParam = typeFilter,
      docStatusParam = statusFilter
    ) => {
      if (!patientUserId) return;
      setSelectedPatientId(patientUserId);
      setBusyAction(true);
      const res = await listDoctorPatientDocuments(
        authorizedRequest,
        patientUserId,
        {
          documentType:
            docTypeParam !== "ALL" ? (docTypeParam as DocumentType) : undefined,
          documentStatus:
            docStatusParam !== "ALL"
              ? (docStatusParam as DocumentStatus)
              : undefined,
        }
      );
      if (res.ok && res.data) {
        setDocuments(res.data.documents);
      } else {
        setDocuments([]);
        setToast({
          type: "error",
          text: res.errorMessage ?? "Unable to load patient documents.",
        });
      }
      setBusyAction(false);
    },
    [authorizedRequest, statusFilter, typeFilter]
  );

  const openDocument = async (documentId: string) => {
    setBusyAction(true);
    const res = await getDoctorMedicalDocumentDetail(
      authorizedRequest,
      documentId
    );
    if (res.ok && res.data) {
      setSelectedDoc(res.data);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to open document.",
      });
    }
    setBusyAction(false);
  };

  const handleDoctorUpload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedPatientId || !docFile) {
      setToast({
        type: "error",
        text: "Select a patient and a valid PDF or image document.",
      });
      return;
    }
    const err = validateMedicalDocumentFile(docFile);
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    setUploading(true);
    setToast(null);
    const res = await uploadMedicalDocument(authorizedRequest, {
      file: docFile,
      documentType: docType,
      documentTitle: docTitle,
      patientUserId: selectedPatientId,
    });
    if (res.ok && res.data) {
      setDocFile(null);
      setDocTitle("");
      setSelectedDoc(res.data);
      await loadPatientDocs(selectedPatientId);
      setToast({ type: "success", text: "Document uploaded for patient." });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to upload medical document.",
      });
    }
    setUploading(false);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="darkBlue">Document Review Center</Badge>
            <Badge tone="green">Consent-Scoped OCR Review</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            Clinician Medical Document Review Center
          </h2>
          <p className="text-sm text-slate-600">
            Inspect original patient documents, review page-level OCR text, and
            accept, correct, or reject candidate structured fields without losing
            original OCR values.
          </p>
        </div>

        <Button
          size="sm"
          variant="secondary"
          onClick={() => void loadAuthorizedPatients(search)}
          disabled={loadingPatients}
        >
          <RefreshCw
            className={`h-4 w-4 ${loadingPatients ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Refresh
        </Button>
      </div>

      {capabilities && !capabilities.tesseract_available ? (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-xs text-amber-950">
          <strong>Runtime OCR Notice:</strong> {capabilities.message}
        </div>
      ) : null}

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
            <p className="font-semibold">Document Access Restricted</p>
            <p className="mt-0.5 text-xs">{accessError}</p>
          </div>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Patient Selector & Filters */}
        <Card className="border-sky-100 lg:col-span-4">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
              <CardTitle className="text-base">Authorized Patients</CardTitle>
            </div>
            <CardDescription>
              Patients with active consent for document categories.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void loadAuthorizedPatients(search);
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
                No consented patients available.
              </p>
            ) : (
              <div className="space-y-2">
                {patients.map((pt) => (
                  <button
                    key={pt.patient_user_id}
                    type="button"
                    onClick={() => {
                      setSelectedDoc(null);
                      void loadPatientDocs(pt.patient_user_id);
                    }}
                    className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                      selectedPatientId === pt.patient_user_id
                        ? "border-sky-500 bg-sky-50/70"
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

        <div className="space-y-6 lg:col-span-8">
          {!selectedPatientId ? (
            <Card className="border-dashed border-slate-200">
              <CardContent className="flex flex-col items-center justify-center py-14 text-center">
                <Users className="h-10 w-10 text-sky-400" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
                  Select a Consented Patient
                </h3>
                <p className="mt-1 max-w-md text-xs text-slate-500">
                  Choose an authorized patient on the left to inspect uploaded
                  clinical documents, trigger OCR extraction, and review extracted
                  fields.
                </p>
              </CardContent>
            </Card>
          ) : (
            <>
              {/* Filter Bar & Quick Upload */}
              <Card className="border-sky-100">
                <CardHeader className="pb-3">
                  <CardTitle className="text-base">
                    Patient Documents &amp; Filters
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4 text-xs">
                  <div className="flex flex-wrap gap-3">
                    <select
                      value={typeFilter}
                      onChange={(e) => {
                        setTypeFilter(e.target.value);
                        void loadPatientDocs(
                          selectedPatientId,
                          e.target.value,
                          statusFilter
                        );
                      }}
                      className="rounded-xl border border-slate-300 px-3 py-1.5"
                    >
                      <option value="ALL">All Categories</option>
                      {(Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[]).map(
                        (key) => (
                          <option key={key} value={key}>
                            {DOCUMENT_TYPE_LABELS[key]}
                          </option>
                        )
                      )}
                    </select>
                    <select
                      value={statusFilter}
                      onChange={(e) => {
                        setStatusFilter(e.target.value);
                        void loadPatientDocs(
                          selectedPatientId,
                          typeFilter,
                          e.target.value
                        );
                      }}
                      className="rounded-xl border border-slate-300 px-3 py-1.5"
                    >
                      <option value="ALL">All OCR Statuses</option>
                      <option value="UPLOADED">Uploaded</option>
                      <option value="PROCESSING">Processing</option>
                      <option value="PROCESSED">Processed</option>
                      <option value="REVIEW_REQUIRED">Review Required</option>
                      <option value="REVIEWED">Reviewed</option>
                      <option value="PROCESSING_FAILED">Processing Failed</option>
                    </select>
                  </div>

                  <form
                    onSubmit={handleDoctorUpload}
                    className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3 sm:grid-cols-4"
                  >
                    <select
                      value={docType}
                      onChange={(e) =>
                        setDocType(e.target.value as DocumentType)
                      }
                      className="rounded-xl border border-slate-300 bg-white px-2.5 py-1.5"
                    >
                      {(Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[]).map(
                        (key) => (
                          <option key={key} value={key}>
                            {DOCUMENT_TYPE_LABELS[key]}
                          </option>
                        )
                      )}
                    </select>
                    <input
                      type="text"
                      value={docTitle}
                      onChange={(e) => setDocTitle(e.target.value)}
                      placeholder="Title (optional)"
                      className="rounded-xl border border-slate-300 bg-white px-2.5 py-1.5"
                    />
                    <input
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,application/pdf,image/jpeg,image/png,image/tiff"
                      onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
                      className="rounded-xl border border-slate-300 bg-white px-2.5 py-1.5"
                    />
                    <Button type="submit" size="sm" disabled={uploading}>
                      <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
                      {uploading ? "Uploading..." : "Upload"}
                    </Button>
                  </form>

                  {documents.length === 0 ? (
                    <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-slate-500">
                      No authorized documents match the current filter.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {documents.map((doc) => {
                        const meta = getDocumentStatusMeta(doc.document_status);
                        return (
                          <button
                            key={doc.id}
                            type="button"
                            onClick={() => void openDocument(doc.id)}
                            className={`rounded-xl border p-3 text-left transition ${
                              selectedDoc?.id === doc.id
                                ? "border-sky-500 bg-sky-50/70 shadow-sm"
                                : "border-slate-200 bg-white hover:border-sky-200"
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="truncate font-semibold text-[#0f2b4c]">
                                {doc.document_title}
                              </span>
                              <Badge tone={meta.tone}>{meta.label}</Badge>
                            </div>
                            <p className="mt-1 text-slate-600">
                              {DOCUMENT_TYPE_LABELS[doc.document_type]}
                            </p>
                            <p className="mt-1 text-[11px] text-slate-500">
                              Pending fields: {doc.pending_fields_count} /{" "}
                              {doc.extracted_fields_count}
                            </p>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </CardContent>
              </Card>

              <DocumentOcrViewer
                mode="doctor"
                document={selectedDoc}
                busyAction={busyAction}
                onDownload={async (id) => {
                  const res = await getMedicalDocumentDownloadUrl(
                    authorizedRequest,
                    id
                  );
                  if (res.ok && res.data) {
                    window.open(
                      res.data.signed_url,
                      "_blank",
                      "noopener,noreferrer"
                    );
                  }
                }}
                onProcess={async (id, reprocess = false) => {
                  setBusyAction(true);
                  const res = await triggerDocumentOcrProcessing(
                    authorizedRequest,
                    id,
                    reprocess
                  );
                  if (res.ok) {
                    await Promise.all([
                      loadPatientDocs(selectedPatientId),
                      openDocument(id),
                    ]);
                    setToast({ type: "success", text: "Document processed." });
                  } else {
                    setToast({
                      type: "error",
                      text: res.errorMessage ?? "Processing failed.",
                    });
                  }
                  setBusyAction(false);
                }}
                onRetry={async (id) => {
                  setBusyAction(true);
                  const res = await retryDocumentOcrProcessing(
                    authorizedRequest,
                    id
                  );
                  if (res.ok) {
                    await Promise.all([
                      loadPatientDocs(selectedPatientId),
                      openDocument(id),
                    ]);
                    setToast({ type: "success", text: "Retry completed." });
                  } else {
                    setToast({
                      type: "error",
                      text: res.errorMessage ?? "Retry failed.",
                    });
                  }
                  setBusyAction(false);
                }}
                onArchive={async (id) => {
                  setBusyAction(true);
                  const res = await archiveMedicalDocument(authorizedRequest, id);
                  if (res.ok) {
                    setSelectedDoc(null);
                    await loadPatientDocs(selectedPatientId);
                    setToast({ type: "success", text: "Document archived." });
                  }
                  setBusyAction(false);
                }}
                onAcceptField={async (docId, fieldId) => {
                  setBusyAction(true);
                  const res = await acceptExtractedField(
                    authorizedRequest,
                    docId,
                    fieldId
                  );
                  if (res.ok) {
                    await openDocument(docId);
                    setToast({ type: "success", text: "Field accepted." });
                  }
                  setBusyAction(false);
                }}
                onCorrectField={async (docId, fieldId, correctedVal) => {
                  setBusyAction(true);
                  const res = await correctExtractedField(
                    authorizedRequest,
                    docId,
                    fieldId,
                    correctedVal
                  );
                  if (res.ok) {
                    await openDocument(docId);
                    setToast({
                      type: "success",
                      text: "Field corrected (original OCR preserved).",
                    });
                  }
                  setBusyAction(false);
                }}
                onRejectField={async (docId, fieldId) => {
                  setBusyAction(true);
                  const res = await rejectExtractedField(
                    authorizedRequest,
                    docId,
                    fieldId
                  );
                  if (res.ok) {
                    await openDocument(docId);
                    setToast({ type: "success", text: "Field rejected." });
                  }
                  setBusyAction(false);
                }}
                onCompleteReview={async (docId, notes) => {
                  setBusyAction(true);
                  const res = await completeMedicalDocumentReview(
                    authorizedRequest,
                    docId,
                    notes
                  );
                  if (res.ok && res.data) {
                    setSelectedDoc(res.data);
                    await loadPatientDocs(selectedPatientId);
                    setToast({
                      type: "success",
                      text: "Document review marked completed.",
                    });
                  }
                  setBusyAction(false);
                }}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
