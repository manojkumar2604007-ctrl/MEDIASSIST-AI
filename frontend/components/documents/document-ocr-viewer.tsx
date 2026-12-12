"use client";

import { useState } from "react";
import {
  Archive,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  Edit3,
  FileText,
  Play,
  RotateCw,
  X,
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
import {
  DOCUMENT_TYPE_LABELS,
  formatExtractedFieldName,
  getDocumentStatusMeta,
  getFieldReviewStatusMeta,
  validateFieldCorrectionInput,
} from "@/lib/phase7-validation";
import type {
  DocumentExtractedField,
  MedicalDocumentDetail,
} from "@/types/medical-document";

interface DocumentOcrViewerProps {
  mode: "patient" | "doctor";
  document: MedicalDocumentDetail | null;
  onDownload: (documentId: string) => Promise<void>;
  onProcess: (documentId: string, reprocess?: boolean) => Promise<void>;
  onRetry: (documentId: string) => Promise<void>;
  onArchive?: (documentId: string) => Promise<void>;
  onAcceptField?: (documentId: string, fieldId: string) => Promise<void>;
  onCorrectField?: (
    documentId: string,
    fieldId: string,
    correctedValue: string
  ) => Promise<void>;
  onRejectField?: (documentId: string, fieldId: string) => Promise<void>;
  onCompleteReview?: (
    documentId: string,
    reviewNotes: string
  ) => Promise<void>;
  busyAction?: boolean;
}

export function DocumentOcrViewer({
  mode,
  document: doc,
  onDownload,
  onProcess,
  onRetry,
  onArchive,
  onAcceptField,
  onCorrectField,
  onRejectField,
  onCompleteReview,
  busyAction = false,
}: DocumentOcrViewerProps) {
  const [pageIndex, setPageIndex] = useState(0);
  const [editingFieldId, setEditingFieldId] = useState<string | null>(null);
  const [correctionDraft, setCorrectionDraft] = useState("");
  const [correctionError, setCorrectionError] = useState<string | null>(null);
  const [reviewNotes, setReviewNotes] = useState("");
  const [confirmArchive, setConfirmArchive] = useState(false);

  if (!doc) {
    return (
      <Card className="border-dashed border-slate-200">
        <CardContent className="flex flex-col items-center justify-center py-14 text-center">
          <FileText className="h-10 w-10 text-sky-400" aria-hidden="true" />
          <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
            Select a Medical Document
          </h3>
          <p className="mt-1 max-w-md text-xs text-slate-500">
            Choose an uploaded PDF or scanned image to inspect OCR job progress,
            page-by-page extracted text, and unverified candidate fields.
          </p>
        </CardContent>
      </Card>
    );
  }

  const statusMeta = getDocumentStatusMeta(doc.document_status);
  const latestJob = doc.latest_ocr_job;
  const pages = doc.extracted_pages;
  const boundedPageIndex =
    pages.length > 0 ? Math.min(pageIndex, pages.length - 1) : 0;
  const currentPage = pages[boundedPageIndex] ?? null;

  const canStartOcr =
    doc.document_status === "UPLOADED" || doc.document_status === "PROCESSED";
  const canRetryOcr = doc.document_status === "PROCESSING_FAILED";
  const isArchived = doc.document_status === "ARCHIVED";

  const handleStartCorrection = (field: DocumentExtractedField) => {
    setEditingFieldId(field.id);
    setCorrectionDraft(field.corrected_value ?? field.extracted_value);
    setCorrectionError(null);
  };

  return (
    <div className="space-y-5">
      <Card className="border-sky-100">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                <Badge tone="blue">
                  {DOCUMENT_TYPE_LABELS[doc.document_type]}
                </Badge>
                <Badge tone={doc.uploaded_by_role === "doctor" ? "darkBlue" : "amber"}>
                  {doc.uploaded_by_role === "doctor"
                    ? "Clinician Uploaded"
                    : "Patient Uploaded"}
                </Badge>
              </div>
              <CardTitle className="text-lg text-[#0f2b4c]">
                {doc.document_title}
              </CardTitle>
              <CardDescription>
                {doc.original_filename} • {(doc.file_size / 1024).toFixed(1)} KB
                {doc.page_count ? ` • ${doc.page_count} page(s)` : ""}
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {!isArchived ? (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busyAction}
                  onClick={() => void onDownload(doc.id)}
                >
                  <Download className="h-4 w-4" aria-hidden="true" />
                  Download Original
                </Button>
              ) : null}

              {!isArchived && canStartOcr ? (
                <Button
                  size="sm"
                  disabled={busyAction}
                  onClick={() =>
                    void onProcess(
                      doc.id,
                      doc.document_status === "PROCESSED"
                    )
                  }
                >
                  <Play className="h-4 w-4" aria-hidden="true" />
                  {doc.document_status === "PROCESSED"
                    ? "Reprocess OCR"
                    : "Run Extraction / OCR"}
                </Button>
              ) : null}

              {!isArchived && canRetryOcr ? (
                <Button
                  size="sm"
                  disabled={busyAction}
                  onClick={() => void onRetry(doc.id)}
                >
                  <RotateCw className="h-4 w-4" aria-hidden="true" />
                  Retry Processing
                </Button>
              ) : null}

              {onArchive && !isArchived ? (
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busyAction}
                  onClick={() => setConfirmArchive(true)}
                >
                  <Archive className="h-4 w-4" aria-hidden="true" />
                  Archive
                </Button>
              ) : null}
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-4 text-xs">
          {doc.description ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
              <span className="font-semibold text-slate-600">Description: </span>
              <span className="text-slate-800">{doc.description}</span>
            </div>
          ) : null}

          {latestJob ? (
            <div className="rounded-xl border border-sky-100 bg-sky-50/50 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-[#0f3460]">
                  Latest Job: {latestJob.processing_status} (
                  {latestJob.processing_engine})
                </span>
                <span className="text-slate-500">
                  Retries: {latestJob.retry_count}
                  {latestJob.processing_duration_ms !== null
                    ? ` • ${latestJob.processing_duration_ms} ms`
                    : ""}
                </span>
              </div>
              {latestJob.error_message ? (
                <p className="mt-1.5 font-medium text-rose-700">
                  {latestJob.error_message}
                </p>
              ) : null}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-200 p-3 text-slate-500">
              Document uploaded. Click <strong>Run Extraction / OCR</strong> to
              extract text and candidate clinical fields.
            </div>
          )}

          {doc.reviewed_by_name ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 text-emerald-950">
              <p className="font-semibold">
                Clinician Review Completed by {doc.reviewed_by_name}
                {doc.reviewed_at
                  ? ` on ${new Date(doc.reviewed_at).toLocaleString()}`
                  : ""}
              </p>
              {doc.review_notes ? (
                <p className="mt-1 whitespace-pre-wrap">{doc.review_notes}</p>
              ) : null}
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Extracted Page Text */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-base">
                Page-Level Extracted Text
              </CardTitle>
              <CardDescription>
                Original extracted text preserved verbatim by page.
              </CardDescription>
            </div>
            {pages.length > 0 ? (
              <div className="flex items-center gap-1.5">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={boundedPageIndex <= 0}
                  onClick={() => setPageIndex(boundedPageIndex - 1)}
                >
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                  Prev
                </Button>
                <span className="px-2 text-xs text-slate-600">
                  Page {boundedPageIndex + 1} / {pages.length}
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={boundedPageIndex >= pages.length - 1}
                  onClick={() => setPageIndex(boundedPageIndex + 1)}
                >
                  Next
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            ) : null}
          </div>
        </CardHeader>
        <CardContent>
          {!currentPage ? (
            <p className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-500">
              No extracted text available yet.
            </p>
          ) : (
            <div className="space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 text-slate-500">
                <span>
                  Method: <strong>{currentPage.extraction_method}</strong> (
                  {currentPage.language})
                </span>
                <span>
                  {currentPage.confidence_score !== null
                    ? `OCR Confidence: ${currentPage.confidence_score}%`
                    : "Digital PDF extraction (no heuristic score)"}
                </span>
              </div>
              <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-3.5 font-mono text-xs text-slate-800">
                {currentPage.extracted_text || "(Blank page — no text detected)"}
              </pre>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Candidate Structured Fields & Review */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">
            Extracted Structured Fields ({doc.extracted_fields.length})
          </CardTitle>
          <CardDescription>
            Candidate values extracted deterministically from text. These remain
            unverified candidates until reviewed by an authorized clinician and do
            not alter clinical encounter charts automatically.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {doc.extracted_fields.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-500">
              No structured candidate fields extracted yet.
            </p>
          ) : (
            <div className="space-y-2.5">
              {doc.extracted_fields.map((field) => {
                const reviewMeta = getFieldReviewStatusMeta(field.review_status);
                const isEditing = editingFieldId === field.id;
                return (
                  <div
                    key={field.id}
                    className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-[#0f2b4c]">
                          {formatExtractedFieldName(field.field_name)}
                        </span>
                        <Badge tone={reviewMeta.tone}>{reviewMeta.label}</Badge>
                        <Badge tone="neutral">Page {field.source_page}</Badge>
                      </div>
                      {field.confidence_score !== null ? (
                        <span className="text-slate-500">
                          Confidence: {field.confidence_score}%
                        </span>
                      ) : null}
                    </div>

                    <div className="mt-2 space-y-1">
                      <p className="text-slate-800">
                        <span className="font-medium text-slate-500">
                          Original OCR / Text Value:{" "}
                        </span>
                        {field.extracted_value}
                      </p>
                      {field.corrected_value ? (
                        <p className="text-[#0f3460]">
                          <span className="font-semibold">
                            Clinician Corrected Value:{" "}
                          </span>
                          {field.corrected_value}
                        </p>
                      ) : null}
                      {field.reviewed_by_name ? (
                        <p className="text-[11px] text-slate-500">
                          Reviewed by {field.reviewed_by_name}
                          {field.reviewed_at
                            ? ` • ${new Date(field.reviewed_at).toLocaleString()}`
                            : ""}
                        </p>
                      ) : null}
                    </div>

                    {mode === "doctor" && !isArchived ? (
                      <div className="mt-3 space-y-2">
                        {isEditing ? (
                          <div className="space-y-2 rounded-lg border border-sky-200 bg-sky-50/40 p-2.5">
                            <input
                              type="text"
                              value={correctionDraft}
                              onChange={(e) => {
                                setCorrectionDraft(e.target.value);
                                setCorrectionError(null);
                              }}
                              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                              placeholder="Enter clinician-verified value"
                            />
                            {correctionError ? (
                              <p className="text-[11px] text-rose-700">
                                {correctionError}
                              </p>
                            ) : null}
                            <div className="flex gap-2">
                              <Button
                                size="sm"
                                disabled={busyAction}
                                onClick={async () => {
                                  const err =
                                    validateFieldCorrectionInput(correctionDraft);
                                  if (err) {
                                    setCorrectionError(err);
                                    return;
                                  }
                                  if (onCorrectField) {
                                    await onCorrectField(
                                      doc.id,
                                      field.id,
                                      correctionDraft.trim()
                                    );
                                  }
                                  setEditingFieldId(null);
                                }}
                              >
                                Save Correction
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => setEditingFieldId(null)}
                              >
                                Cancel
                              </Button>
                            </div>
                          </div>
                        ) : (
                          <div className="flex flex-wrap gap-1.5">
                            <Button
                              size="sm"
                              variant="secondary"
                              disabled={busyAction}
                              onClick={() =>
                                void onAcceptField?.(doc.id, field.id)
                              }
                            >
                              <Check className="h-3.5 w-3.5" aria-hidden="true" />
                              Accept
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busyAction}
                              onClick={() => handleStartCorrection(field)}
                            >
                              <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                              Correct
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busyAction}
                              onClick={() =>
                                void onRejectField?.(doc.id, field.id)
                              }
                            >
                              <X className="h-3.5 w-3.5" aria-hidden="true" />
                              Reject
                            </Button>
                          </div>
                        )}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}

          {mode === "doctor" && !isArchived && onCompleteReview ? (
            <div className="space-y-3 rounded-xl border border-sky-200 bg-sky-50/40 p-4 text-xs">
              <p className="font-semibold text-[#0f2b4c]">
                Complete Clinician Document Review
              </p>
              <textarea
                rows={2}
                value={reviewNotes}
                onChange={(e) => setReviewNotes(e.target.value)}
                placeholder="Optional clinician review summary notes..."
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs"
              />
              <Button
                size="sm"
                disabled={busyAction}
                onClick={async () => {
                  await onCompleteReview(doc.id, reviewNotes);
                  setReviewNotes("");
                }}
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Mark Document Review Complete
              </Button>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <ConfirmDialog
        open={confirmArchive}
        title="Archive Medical Document?"
        description="Archived documents remain preserved in audit history and are removed from active views."
        confirmLabel="Archive Document"
        loading={busyAction}
        onCancel={() => setConfirmArchive(false)}
        onConfirm={async () => {
          if (onArchive) {
            await onArchive(doc.id);
          }
          setConfirmArchive(false);
        }}
      />
    </div>
  );
}
