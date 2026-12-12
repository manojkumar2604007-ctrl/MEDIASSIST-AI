"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  RefreshCw,
  UploadCloud,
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
  archiveMedicalDocument,
  getDocumentOcrCapabilities,
  getMedicalDocumentDownloadUrl,
  getMyMedicalDocumentDetail,
  listMyMedicalDocuments,
  retryDocumentOcrProcessing,
  triggerDocumentOcrProcessing,
  uploadMedicalDocument,
} from "@/services/medical-documents";
import type {
  DocumentOcrCapabilityData,
  DocumentType,
  MedicalDocumentDetail,
  MedicalDocumentSummary,
} from "@/types/medical-document";

export function PatientMedicalDocuments() {
  const { authorizedRequest } = useAuth();

  const [capabilities, setCapabilities] =
    useState<DocumentOcrCapabilityData | null>(null);
  const [documents, setDocuments] = useState<MedicalDocumentSummary[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<MedicalDocumentDetail | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);

  const [docType, setDocType] = useState<DocumentType>("EYE_EXAMINATION_REPORT");
  const [docTitle, setDocTitle] = useState("");
  const [docDescription, setDocDescription] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    const [capRes, listRes] = await Promise.all([
      getDocumentOcrCapabilities(authorizedRequest),
      listMyMedicalDocuments(authorizedRequest),
    ]);
    if (capRes.ok && capRes.data) {
      setCapabilities(capRes.data);
    }
    if (listRes.ok && listRes.data) {
      setDocuments(listRes.data.documents);
    }
    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  const openDocument = async (documentId: string) => {
    setBusyAction(true);
    const res = await getMyMedicalDocumentDetail(authorizedRequest, documentId);
    if (res.ok && res.data) {
      setSelectedDoc(res.data);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to load document details.",
      });
    }
    setBusyAction(false);
  };

  const handleUpload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!docFile) {
      setToast({ type: "error", text: "Select a PDF, JPG, PNG, or TIFF document." });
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
      description: docDescription,
    });
    if (res.ok && res.data) {
      setDocFile(null);
      setDocTitle("");
      setDocDescription("");
      setSelectedDoc(res.data);
      await loadDocuments();
      setToast({
        type: "success",
        text: "Medical document uploaded to private storage.",
      });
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
            <Badge tone="blue">My Medical Documents</Badge>
            <Badge tone="green">Private Storage &amp; OCR Extraction</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            Medical Documents &amp; OCR Extraction
          </h2>
          <p className="text-sm text-slate-600">
            Upload ophthalmology PDFs or scanned reports up to 15 MB, extract
            text page by page, and view clinician-reviewed document fields.
          </p>
        </div>

        <Button
          size="sm"
          variant="secondary"
          onClick={() => void loadDocuments()}
          disabled={loading}
        >
          <RefreshCw
            className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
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

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-5">
          <Card className="border-sky-100">
            <CardHeader>
              <CardTitle className="text-base">Upload Medical Document</CardTitle>
              <CardDescription>
                PDF (up to 20 pages), JPG, JPEG, PNG, or TIFF up to 15 MB.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleUpload} className="space-y-3 text-xs">
                <label className="block space-y-1">
                  <span className="font-medium text-slate-700">
                    Document Category *
                  </span>
                  <select
                    value={docType}
                    onChange={(e) => setDocType(e.target.value as DocumentType)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  >
                    {(Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[]).map(
                      (key) => (
                        <option key={key} value={key}>
                          {DOCUMENT_TYPE_LABELS[key]}
                        </option>
                      )
                    )}
                  </select>
                </label>
                <input
                  type="text"
                  value={docTitle}
                  onChange={(e) => setDocTitle(e.target.value)}
                  placeholder="Document title (optional)"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
                <input
                  type="text"
                  value={docDescription}
                  onChange={(e) => setDocDescription(e.target.value)}
                  placeholder="Optional description or clinic source"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,application/pdf,image/jpeg,image/png,image/tiff"
                  onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2"
                />
                <Button type="submit" size="sm" disabled={uploading}>
                  <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  {uploading ? "Uploading..." : "Upload Document"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Uploaded Documents ({documents.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {documents.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-500">
                  No medical documents uploaded yet.
                </p>
              ) : (
                documents.map((doc) => {
                  const meta = getDocumentStatusMeta(doc.document_status);
                  return (
                    <button
                      key={doc.id}
                      type="button"
                      onClick={() => void openDocument(doc.id)}
                      className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                        selectedDoc?.id === doc.id
                          ? "border-sky-500 bg-sky-50/70"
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
                      <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-500">
                        <FileText className="h-3 w-3" aria-hidden="true" />
                        {new Date(doc.uploaded_at).toLocaleDateString()} •{" "}
                        {doc.extracted_fields_count} extracted field(s)
                      </p>
                    </button>
                  );
                })
              )}
            </CardContent>
          </Card>
        </div>

        <div className="lg:col-span-7">
          <DocumentOcrViewer
            mode="patient"
            document={selectedDoc}
            busyAction={busyAction}
            onDownload={async (id) => {
              const res = await getMedicalDocumentDownloadUrl(
                authorizedRequest,
                id
              );
              if (res.ok && res.data) {
                window.open(res.data.signed_url, "_blank", "noopener,noreferrer");
              } else {
                setToast({
                  type: "error",
                  text: res.errorMessage ?? "Unable to get download URL.",
                });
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
                await Promise.all([loadDocuments(), openDocument(id)]);
                setToast({ type: "success", text: "Document extraction triggered." });
              } else {
                setToast({
                  type: "error",
                  text: res.errorMessage ?? "Unable to process document.",
                });
              }
              setBusyAction(false);
            }}
            onRetry={async (id) => {
              setBusyAction(true);
              const res = await retryDocumentOcrProcessing(authorizedRequest, id);
              if (res.ok) {
                await Promise.all([loadDocuments(), openDocument(id)]);
                setToast({ type: "success", text: "OCR retry triggered." });
              } else {
                setToast({
                  type: "error",
                  text: res.errorMessage ?? "Unable to retry OCR.",
                });
              }
              setBusyAction(false);
            }}
            onArchive={async (id) => {
              setBusyAction(true);
              const res = await archiveMedicalDocument(authorizedRequest, id);
              if (res.ok) {
                setSelectedDoc(null);
                await loadDocuments();
                setToast({ type: "success", text: "Document archived." });
              } else {
                setToast({
                  type: "error",
                  text: res.errorMessage ?? "Unable to archive document.",
                });
              }
              setBusyAction(false);
            }}
          />
        </div>
      </div>
    </div>
  );
}
