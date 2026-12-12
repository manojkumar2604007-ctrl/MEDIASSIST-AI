"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Image from "next/image";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Eye,
  Info,
  RefreshCw,
  ScanEye,
  Search,
  ShieldAlert,
  Sparkles,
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
import { useAuth } from "@/hooks/use-auth";
import { AFFECTED_EYE_LABELS } from "@/lib/phase5-validation";
import { FUNDUS_IMAGE_TYPE_LABELS } from "@/lib/phase6-validation";
import {
  FUNDUS_AI_LABEL_NOTICE,
  FUNDUS_AI_MEDICAL_DISCLAIMER,
  formatPredictionScorePercent,
  getFundusProcessingStatusMeta,
  getFundusReviewStatusMeta,
  validateFundusAiReviewInput,
} from "@/lib/phase9-validation";
import {
  getFundusSignedUrl,
  listDoctorPatientFundusImages,
  listFundusAuthorizedPatients,
  listMyFundusImages,
} from "@/services/clinical-diagnostics";
import {
  analyzeFundusImage,
  getDoctorPatientFundusAiHistory,
  getFundusAiCapabilities,
  getPatientFundusAiHistory,
  submitFundusAiReview,
} from "@/services/fundus-ai";
import type {
  FundusImage,
  ScopedConsentedPatientItem,
} from "@/types/clinical-diagnostics";
import type {
  FundusAiAnalysis,
  FundusAiCapabilities,
  FundusAiReviewStatus,
} from "@/types/fundus-ai";

interface FundusAiPanelProps {
  mode: "doctor" | "patient";
}

export function FundusAiPanel({ mode }: FundusAiPanelProps) {
  const { authorizedRequest } = useAuth();
  const isDoctor = mode === "doctor";

  const [capabilities, setCapabilities] = useState<FundusAiCapabilities | null>(null);
  const [showLimitations, setShowLimitations] = useState(false);

  // Doctor patient selection
  const [search, setSearch] = useState("");
  const [patients, setPatients] = useState<ScopedConsentedPatientItem[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [loadingPatients, setLoadingPatients] = useState(isDoctor);

  // Fundus images + AI analyses
  const [images, setImages] = useState<FundusImage[]>([]);
  const [selectedImageId, setSelectedImageId] = useState("");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [analyses, setAnalyses] = useState<FundusAiAnalysis[]>([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [loadingData, setLoadingData] = useState(true);
  const [runningAnalysis, setRunningAnalysis] = useState(false);

  // Clinician review form
  const [reviewStatus, setReviewStatus] =
    useState<FundusAiReviewStatus>("ACCEPTED");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [submittingReview, setSubmittingReview] = useState(false);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadCapabilities = useCallback(async () => {
    const res = await getFundusAiCapabilities(authorizedRequest);
    if (res.ok && res.data) {
      setCapabilities(res.data);
    }
  }, [authorizedRequest]);

  const loadDoctorPatients = useCallback(
    async (query = "") => {
      setLoadingPatients(true);
      setErrorMsg(null);
      const res = await listFundusAuthorizedPatients(authorizedRequest, query);
      if (res.ok && res.data) {
        setPatients(res.data.patients);
        setSelectedPatientId((prev) =>
          prev && res.data!.patients.some((p) => p.patient_user_id === prev)
            ? prev
            : (res.data!.patients[0]?.patient_user_id ?? "")
        );
      } else {
        setPatients([]);
        setSelectedPatientId("");
        setErrorMsg(
          res.errorMessage || "Unable to load fundus-consented patients."
        );
      }
      setLoadingPatients(false);
    },
    [authorizedRequest]
  );

  const loadPatientOrSelectedData = useCallback(
    async (patientId?: string) => {
      setLoadingData(true);
      setErrorMsg(null);

      if (isDoctor) {
        if (!patientId) {
          setImages([]);
          setAnalyses([]);
          setSelectedImageId("");
          setSelectedAnalysisId("");
          setLoadingData(false);
          return;
        }
        const [imgRes, histRes] = await Promise.all([
          listDoctorPatientFundusImages(authorizedRequest, patientId),
          getDoctorPatientFundusAiHistory(authorizedRequest, patientId),
        ]);
        if (imgRes.ok && imgRes.data) {
          const active = imgRes.data.images.filter(
            (img) => img.record_status !== "ARCHIVED"
          );
          setImages(active);
          setSelectedImageId((prev) =>
            prev && active.some((i) => i.id === prev)
              ? prev
              : (active[0]?.id ?? "")
          );
        } else {
          setImages([]);
          setSelectedImageId("");
          setErrorMsg(imgRes.errorMessage || "Unable to load patient fundus images.");
        }

        if (histRes.ok && histRes.data) {
          setAnalyses(histRes.data.analyses);
          setSelectedAnalysisId((prev) =>
            prev && histRes.data!.analyses.some((a) => a.id === prev)
              ? prev
              : (histRes.data!.analyses[0]?.id ?? "")
          );
        } else {
          setAnalyses([]);
          setSelectedAnalysisId("");
        }
      } else {
        const [imgRes, histRes] = await Promise.all([
          listMyFundusImages(authorizedRequest),
          getPatientFundusAiHistory(authorizedRequest),
        ]);
        if (imgRes.ok && imgRes.data) {
          const active = imgRes.data.images.filter(
            (img) => img.record_status !== "ARCHIVED"
          );
          setImages(active);
          setSelectedImageId((prev) =>
            prev && active.some((i) => i.id === prev)
              ? prev
              : (active[0]?.id ?? "")
          );
        }
        if (histRes.ok && histRes.data) {
          setAnalyses(histRes.data.analyses);
          setSelectedAnalysisId((prev) =>
            prev && histRes.data!.analyses.some((a) => a.id === prev)
              ? prev
              : (histRes.data!.analyses[0]?.id ?? "")
          );
        } else if (!histRes.ok) {
          setErrorMsg(histRes.errorMessage || "Unable to load fundus AI history.");
        }
      }

      setLoadingData(false);
    },
    [authorizedRequest, isDoctor]
  );

  useEffect(() => {
    void loadCapabilities();
    if (isDoctor) {
      void loadDoctorPatients("");
    } else {
      void loadPatientOrSelectedData();
    }
  }, [isDoctor, loadCapabilities, loadDoctorPatients, loadPatientOrSelectedData]);

  useEffect(() => {
    if (isDoctor) {
      void loadPatientOrSelectedData(selectedPatientId);
    }
  }, [isDoctor, selectedPatientId, loadPatientOrSelectedData]);

  useEffect(() => {
    if (!selectedImageId) {
      setPreviewUrl(null);
      setPreviewError(null);
      return;
    }
    let cancelled = false;
    setPreviewUrl(null);
    setPreviewError(null);
    void getFundusSignedUrl(authorizedRequest, selectedImageId).then((res) => {
      if (cancelled) return;
      if (res.ok && res.data) {
        setPreviewUrl(res.data.signed_url);
      } else {
        setPreviewError(
          res.errorMessage || "Private image preview unavailable without storage credentials."
        );
      }
    });
    return () => {
      cancelled = true;
    };
  }, [authorizedRequest, selectedImageId]);

  const selectedImage = images.find((img) => img.id === selectedImageId) ?? null;
  const selectedAnalysis =
    analyses.find((a) => a.id === selectedAnalysisId) ?? analyses[0] ?? null;

  const handleRunAnalysis = async () => {
    if (!selectedImageId) return;
    setRunningAnalysis(true);
    setToast(null);
    const res = await analyzeFundusImage(authorizedRequest, selectedImageId);
    if (res.ok && res.data) {
      setToast({
        type: "success",
        text: "Local fundus AI analysis completed. Prediction requires clinician review.",
      });
      await loadPatientOrSelectedData(selectedPatientId || undefined);
      setSelectedAnalysisId(res.data.id);
    } else {
      setToast({
        type: "error",
        text:
          res.errorMessage ||
          "Unable to complete fundus AI analysis for the selected image.",
      });
      await loadPatientOrSelectedData(selectedPatientId || undefined);
    }
    setRunningAnalysis(false);
  };

  const handleSubmitReview = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedAnalysis) return;

    const validationError = validateFundusAiReviewInput(
      reviewStatus,
      reviewerNotes
    );
    if (validationError) {
      setToast({ type: "error", text: validationError });
      return;
    }

    setSubmittingReview(true);
    setToast(null);
    const res = await submitFundusAiReview(
      authorizedRequest,
      selectedAnalysis.id,
      {
        review_status: reviewStatus,
        reviewer_notes: reviewerNotes.trim() || undefined,
      }
    );
    if (res.ok && res.data) {
      setToast({
        type: "success",
        text: "Clinician review recorded while preserving raw model predictions.",
      });
      setReviewerNotes("");
      await loadPatientOrSelectedData(selectedPatientId || undefined);
      setSelectedAnalysisId(res.data.id);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage || "Failed to record clinician review.",
      });
    }
    setSubmittingReview(false);
  };

  return (
    <div className="space-y-6">
      {/* Safety Disclaimer Banner */}
      <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50/90 p-4 text-sm text-amber-950 shadow-sm">
        <AlertTriangle
          className="mt-0.5 h-5 w-5 shrink-0 text-amber-700"
          aria-hidden="true"
        />
        <div className="space-y-1">
          <p className="font-semibold text-[#0f2b4c]">
            {FUNDUS_AI_LABEL_NOTICE}
          </p>
          <p className="text-xs leading-relaxed text-amber-900">
            {capabilities?.disclaimer ?? FUNDUS_AI_MEDICAL_DISCLAIMER}
          </p>
        </div>
      </div>

      {/* Model Capabilities Summary */}
      <Card className="border-sky-100">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Cpu className="h-4 w-4 text-sky-600" aria-hidden="true" />
                  Fundus AI Model Adapter
                </CardTitle>
                <Badge tone={capabilities?.model_available ? "green" : "amber"}>
                  {capabilities?.model_available
                    ? "Local Adapter Ready"
                    : "Model Unavailable / Cache Pending"}
                </Badge>
                {capabilities ? (
                  <Badge tone="blue">{capabilities.license_name}</Badge>
                ) : null}
              </div>
              <CardDescription>
                Local backend inference only — fundus images are never sent to external LLM or cloud inference APIs.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowLimitations((v) => !v)}
              >
                <Info className="h-4 w-4" aria-hidden="true" />
                {showLimitations ? "Hide Model Card" : "Model Limitations"}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  void loadCapabilities();
                  if (isDoctor) {
                    void loadDoctorPatients(search);
                  } else {
                    void loadPatientOrSelectedData();
                  }
                }}
              >
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
                Refresh
              </Button>
            </div>
          </div>
        </CardHeader>
        {capabilities ? (
          <CardContent className="space-y-3 pt-0 text-xs text-slate-600">
            <div className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <p className="font-semibold text-slate-800">Model</p>
                <p className="truncate">{capabilities.model_name}</p>
              </div>
              <div>
                <p className="font-semibold text-slate-800">Task &amp; Classes</p>
                <p>{capabilities.output_classes.join(" / ")}</p>
              </div>
              <div>
                <p className="font-semibold text-slate-800">Dataset &amp; Input</p>
                <p>
                  {capabilities.dataset_source} ({capabilities.input_size}x{capabilities.input_size} RGB)
                </p>
              </div>
              <div>
                <p className="font-semibold text-slate-800">Runtime Device</p>
                <p>
                  {capabilities.resolved_device.toUpperCase()} ({capabilities.weight_size_mb} MB weights)
                </p>
              </div>
            </div>

            {showLimitations ? (
              <div className="rounded-xl border border-sky-100 bg-sky-50/60 p-3 text-xs text-slate-700">
                <p className="font-semibold text-[#0f2b4c]">
                  Documented Model Limitations &amp; Metrics Note
                </p>
                <p className="mt-1 text-slate-600">
                  {capabilities.published_metrics_note}
                </p>
                <ul className="mt-2 list-disc space-y-1 pl-4">
                  {capabilities.limitations.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </CardContent>
        ) : null}
      </Card>

      {toast ? (
        <div
          className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-sm ${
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

      {errorMsg ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      {/* Doctor Consented Patient Selector */}
      {isDoctor ? (
        <Card className="border-sky-100">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Users className="h-4 w-4 text-sky-600" aria-hidden="true" />
              Authorized Patients (FUNDUS_IMAGES Consent)
            </CardTitle>
            <CardDescription>
              Verified clinicians can analyze fundus images only for patients with active fundus consent.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void loadDoctorPatients(search);
              }}
              className="flex flex-wrap gap-2"
            >
              <div className="relative flex-1 min-w-[200px]">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search authorized patients by name or email..."
                  className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-800 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <Button type="submit" variant="secondary" size="sm" disabled={loadingPatients}>
                Search
              </Button>
            </form>

            {loadingPatients ? (
              <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            ) : patients.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-600">
                No patients with active FUNDUS_IMAGES consent were found.
              </p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {patients.map((patient) => (
                  <button
                    key={patient.patient_user_id}
                    type="button"
                    onClick={() => setSelectedPatientId(patient.patient_user_id)}
                    className={`rounded-xl border px-3 py-2 text-left text-xs transition ${
                      selectedPatientId === patient.patient_user_id
                        ? "border-sky-500 bg-sky-50 text-[#0f2b4c] shadow-sm"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <p className="font-semibold">{patient.patient_name}</p>
                    <p className="text-[11px] text-slate-500">{patient.patient_email}</p>
                  </button>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}

      {/* Main Split Workspace: Fundus Image Selector + Analysis Detail & Review */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Authorized Fundus Images & Run Trigger */}
        <Card className="border-sky-100 lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ScanEye className="h-4 w-4 text-sky-600" aria-hidden="true" />
              {isDoctor ? "Patient Fundus Images" : "My Fundus Images"}
            </CardTitle>
            <CardDescription>
              Select an image to run local screening analysis or view existing predictions.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {loadingData ? (
              <div className="h-40 animate-pulse rounded-xl bg-slate-100" />
            ) : images.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-600">
                No active fundus images available. Upload images from the Fundus &amp; OCT tab first.
              </div>
            ) : (
              <>
                <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
                  {images.map((img) => {
                    const isSelected = img.id === selectedImageId;
                    return (
                      <button
                        key={img.id}
                        type="button"
                        onClick={() => setSelectedImageId(img.id)}
                        className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                          isSelected
                            ? "border-sky-500 bg-sky-50/70"
                            : "border-slate-200 bg-white hover:bg-slate-50"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="truncate font-semibold text-[#0f2b4c]">
                            {img.original_filename}
                          </span>
                          <Badge tone="blue">
                            {AFFECTED_EYE_LABELS[img.eye_side] ?? img.eye_side}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[11px] text-slate-500">
                          {FUNDUS_IMAGE_TYPE_LABELS[img.image_type] ?? img.image_type} •{" "}
                          {img.image_width}x{img.image_height}
                        </p>
                      </button>
                    );
                  })}
                </div>

                {selectedImage ? (
                  <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                    {previewUrl ? (
                      <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-950">
                        <Image
                          src={previewUrl}
                          alt={`Fundus ${selectedImage.original_filename}`}
                          width={selectedImage.image_width || 512}
                          height={selectedImage.image_height || 512}
                          unoptimized
                          className="h-44 w-full object-contain"
                        />
                      </div>
                    ) : (
                      <div className="flex h-28 flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-white p-3 text-center text-[11px] text-slate-500">
                        <Eye className="mb-1 h-4 w-4 text-slate-400" aria-hidden="true" />
                        <span>
                          {previewError || "Loading private image preview..."}
                        </span>
                      </div>
                    )}

                    <Button
                      className="w-full"
                      size="sm"
                      disabled={runningAnalysis}
                      onClick={() => void handleRunAnalysis()}
                    >
                      <Sparkles className="h-4 w-4" aria-hidden="true" />
                      {runningAnalysis
                        ? "Running Local Fundus Analysis..."
                        : "Run Fundus AI Analysis"}
                    </Button>
                  </div>
                ) : null}
              </>
            )}
          </CardContent>
        </Card>

        {/* Right: AI Predictions, History, and Clinician Review */}
        <Card className="border-sky-100 lg:col-span-7">
          <CardHeader>
            <CardTitle className="text-base">
              Fundus AI Results &amp; Clinician Review
            </CardTitle>
            <CardDescription>
              Historical predictions remain immutable; clinician notes are recorded separately.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {analyses.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-600">
                No fundus AI analyses have been recorded yet for this view.
              </div>
            ) : (
              <>
                {/* Analysis History Selector */}
                <div className="flex flex-wrap gap-2">
                  {analyses.map((a) => {
                    const pMeta = getFundusProcessingStatusMeta(a.processing_status);
                    const rMeta = getFundusReviewStatusMeta(a.current_review_status);
                    const active = selectedAnalysis?.id === a.id;
                    return (
                      <button
                        key={a.id}
                        type="button"
                        onClick={() => setSelectedAnalysisId(a.id)}
                        className={`rounded-xl border px-3 py-2 text-left text-xs transition ${
                          active
                            ? "border-sky-500 bg-sky-50 shadow-sm"
                            : "border-slate-200 bg-white hover:bg-slate-50"
                        }`}
                      >
                        <div className="flex items-center gap-1.5">
                          <span className="font-semibold text-[#0f2b4c]">
                            {a.original_filename}
                          </span>
                          <Badge tone={pMeta.tone}>{pMeta.label}</Badge>
                          <Badge tone={rMeta.tone}>{rMeta.label}</Badge>
                        </div>
                        <p className="mt-1 text-[11px] text-slate-500">
                          {new Date(a.created_at).toLocaleString()} •{" "}
                          {a.primary_prediction_label
                            ? `${a.primary_prediction_label} (${formatPredictionScorePercent(a.primary_prediction_score)})`
                            : a.error_code || a.processing_status}
                        </p>
                      </button>
                    );
                  })}
                </div>

                {selectedAnalysis ? (
                  <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                      <div className="space-y-1">
                        <Badge tone="amber">{selectedAnalysis.label_notice}</Badge>
                        <p className="text-xs text-slate-600">
                          Model: <span className="font-medium text-slate-800">{selectedAnalysis.model_name}</span>{" "}
                          ({selectedAnalysis.model_version.slice(0, 12)}) • Preprocessing:{" "}
                          <span className="font-medium text-slate-800">{selectedAnalysis.preprocessing_version}</span>
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge
                          tone={
                            getFundusProcessingStatusMeta(
                              selectedAnalysis.processing_status
                            ).tone
                          }
                        >
                          {
                            getFundusProcessingStatusMeta(
                              selectedAnalysis.processing_status
                            ).label
                          }
                        </Badge>
                        <Badge
                          tone={
                            getFundusReviewStatusMeta(
                              selectedAnalysis.current_review_status
                            ).tone
                          }
                        >
                          {
                            getFundusReviewStatusMeta(
                              selectedAnalysis.current_review_status
                            ).label
                          }
                        </Badge>
                      </div>
                    </div>

                    {selectedAnalysis.processing_status === "FAILED" ? (
                      <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
                        <p className="font-semibold">
                          Analysis Failed ({selectedAnalysis.error_code || "ERROR"})
                        </p>
                        <p className="mt-1">
                          {selectedAnalysis.error_message ||
                            "The model could not process this fundus image."}
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-2.5">
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                          Model Output Scores (Unverified Screening Output)
                        </p>
                        {selectedAnalysis.predictions.map((pred) => (
                          <div
                            key={pred.id}
                            className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold text-[#0f2b4c]">
                                {pred.prediction_label}
                              </span>
                              <span className="font-semibold text-sky-700">
                                {formatPredictionScorePercent(pred.prediction_score)}
                              </span>
                            </div>
                            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                              <div
                                className="h-full rounded-full bg-sky-600"
                                style={{
                                  width: `${Math.min(
                                    100,
                                    Math.max(0, (pred.prediction_score ?? 0) * 100)
                                  )}%`,
                                }}
                              />
                            </div>
                          </div>
                        ))}
                        <p className="text-[11px] text-slate-500">
                          Executed on {selectedAnalysis.device_used || "cpu"} in{" "}
                          {selectedAnalysis.inference_duration_ms ?? 0} ms • Requested by{" "}
                          {selectedAnalysis.requested_by_name}
                        </p>
                      </div>
                    )}

                    {/* Clinician Review History */}
                    <div className="space-y-2 border-t border-slate-100 pt-3">
                      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Clinician Review History
                      </p>
                      {selectedAnalysis.reviews.length === 0 ? (
                        <p className="text-xs text-slate-500">
                          No clinician review has been submitted yet.
                        </p>
                      ) : (
                        <div className="space-y-2">
                          {selectedAnalysis.reviews.map((rev) => {
                            const rMeta = getFundusReviewStatusMeta(rev.review_status);
                            return (
                              <div
                                key={rev.id}
                                className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-semibold text-slate-800">
                                    {rev.reviewer_name}
                                  </span>
                                  <div className="flex items-center gap-2">
                                    <Badge tone={rMeta.tone}>{rMeta.label}</Badge>
                                    <span className="text-[11px] text-slate-500">
                                      {new Date(rev.reviewed_at).toLocaleString()}
                                    </span>
                                  </div>
                                </div>
                                {rev.reviewer_notes ? (
                                  <p className="mt-1.5 text-slate-700">
                                    {rev.reviewer_notes}
                                  </p>
                                ) : null}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>

                    {/* Doctor Review Submission Form */}
                    {isDoctor &&
                    selectedAnalysis.processing_status === "COMPLETED" ? (
                      <form
                        onSubmit={(e) => void handleSubmitReview(e)}
                        className="space-y-3 rounded-xl border border-sky-100 bg-sky-50/50 p-3.5"
                      >
                        <p className="text-xs font-semibold text-[#0f2b4c]">
                          Submit Clinician Review
                        </p>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <div>
                            <label className="mb-1 block text-[11px] font-semibold text-slate-700">
                              Review Decision
                            </label>
                            <select
                              value={reviewStatus}
                              onChange={(e) =>
                                setReviewStatus(
                                  e.target.value as FundusAiReviewStatus
                                )
                              }
                              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
                            >
                              <option value="ACCEPTED">Accepted (Clinician Agrees)</option>
                              <option value="REQUIRES_FURTHER_REVIEW">
                                Requires Further Review
                              </option>
                              <option value="REJECTED">
                                Rejected (Clinician Disagrees)
                              </option>
                              <option value="PENDING">Keep Pending</option>
                            </select>
                          </div>
                        </div>
                        <div>
                          <label className="mb-1 block text-[11px] font-semibold text-slate-700">
                            Clinician Notes
                            {reviewStatus === "REJECTED" ||
                            reviewStatus === "REQUIRES_FURTHER_REVIEW"
                              ? " (Required)"
                              : " (Optional)"}
                          </label>
                          <textarea
                            rows={2}
                            value={reviewerNotes}
                            onChange={(e) => setReviewerNotes(e.target.value)}
                            placeholder="Document clinical correlation notes (does not alter stored AI outputs or eye diagnosis records)..."
                            className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 focus:border-sky-500 focus:outline-none"
                          />
                        </div>
                        <Button
                          type="submit"
                          size="sm"
                          disabled={submittingReview}
                        >
                          {submittingReview
                            ? "Recording Review..."
                            : "Save Clinician Review"}
                        </Button>
                      </form>
                    ) : null}
                  </div>
                ) : null}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
