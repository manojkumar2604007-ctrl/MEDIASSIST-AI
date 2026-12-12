"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  RefreshCw,
  Save,
  ScanEye,
  Search,
  ShieldAlert,
  UploadCloud,
  Users,
} from "lucide-react";

import { FundusImageViewer } from "@/components/diagnostics/fundus-image-viewer";
import { OctRecordViewer } from "@/components/diagnostics/oct-record-viewer";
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
import {
  FUNDUS_IMAGE_TYPE_LABELS,
  OCT_SCAN_TYPE_LABELS,
  getMediaStatusMeta,
  validateClinicalImageFile,
  validateOctReportPdfFile,
} from "@/lib/phase6-validation";
import {
  archiveFundusImage,
  archiveOctRecord,
  getFundusSignedUrl,
  getOctReportSignedUrl,
  getOctScanSignedUrl,
  listDoctorPatientFundusImages,
  listDoctorPatientOctRecords,
  listFundusAuthorizedPatients,
  listOctAuthorizedPatients,
  updateFundusClinicianNotes,
  updateOctObservations,
  uploadFundusImage,
  uploadOctRecord,
} from "@/services/clinical-diagnostics";
import type {
  FundusImage,
  FundusImageType,
  OctRecord,
  OctScanType,
  ScopedConsentedPatientItem,
} from "@/types/clinical-diagnostics";
import type { AffectedEye } from "@/types/medical-record";

const TODAY_ISO = new Date().toISOString().slice(0, 10);

export function DoctorFundusOctPanel() {
  const { authorizedRequest } = useAuth();

  const [subTab, setSubTab] = useState<"fundus" | "oct">("fundus");
  const [search, setSearch] = useState("");
  const [patients, setPatients] = useState<ScopedConsentedPatientItem[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState<string>("");
  const [loadingPatients, setLoadingPatients] = useState(true);
  const [accessError, setAccessError] = useState<string | null>(null);

  const [fundusImages, setFundusImages] = useState<FundusImage[]>([]);
  const [selectedFundusIndex, setSelectedFundusIndex] = useState(0);
  const [fundusSignedUrl, setFundusSignedUrl] = useState<string | null>(null);
  const [fundusUrlLoading, setFundusUrlLoading] = useState(false);
  const [fundusUrlError, setFundusUrlError] = useState<string | null>(null);
  const [fundusNoteDraft, setFundusNoteDraft] = useState("");
  const [savingFundusNotes, setSavingFundusNotes] = useState(false);

  const [octRecords, setOctRecords] = useState<OctRecord[]>([]);
  const [selectedOct, setSelectedOct] = useState<OctRecord | null>(null);
  const [octScanUrl, setOctScanUrl] = useState<string | null>(null);
  const [octScanUrlLoading, setOctScanUrlLoading] = useState(false);
  const [octScanUrlError, setOctScanUrlError] = useState<string | null>(null);
  const [octObsDraft, setOctObsDraft] = useState("");
  const [savingOctObs, setSavingOctObs] = useState(false);
  const [openingReport, setOpeningReport] = useState(false);

  // Clinician upload forms
  const [fundusFile, setFundusFile] = useState<File | null>(null);
  const [fundusEyeSide, setFundusEyeSide] = useState<AffectedEye>("RIGHT");
  const [fundusType, setFundusType] = useState<FundusImageType>("COLOR_FUNDUS");
  const [fundusDesc, setFundusDesc] = useState("");
  const [uploadingFundus, setUploadingFundus] = useState(false);

  const [octScanFile, setOctScanFile] = useState<File | null>(null);
  const [octReportFile, setOctReportFile] = useState<File | null>(null);
  const [octEyeSide, setOctEyeSide] = useState<AffectedEye>("RIGHT");
  const [octType, setOctType] = useState<OctScanType>("OCT_MACULA");
  const [octScanDate, setOctScanDate] = useState(TODAY_ISO);
  const [uploadingOct, setUploadingOct] = useState(false);

  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadAuthorizedPatients = useCallback(
    async (tab = subTab, query = search) => {
      setLoadingPatients(true);
      setAccessError(null);
      setSelectedPatientId("");
      setFundusImages([]);
      setOctRecords([]);
      setSelectedOct(null);

      const res =
        tab === "fundus"
          ? await listFundusAuthorizedPatients(authorizedRequest, query)
          : await listOctAuthorizedPatients(authorizedRequest, query);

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
    [authorizedRequest, search, subTab]
  );

  useEffect(() => {
    void loadAuthorizedPatients(subTab, "");
    // Switch list cleanly on subTab toggle
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subTab]);

  const loadPatientDiagnostics = useCallback(
    async (patientUserId: string) => {
      setSelectedPatientId(patientUserId);
      setToast(null);
      if (subTab === "fundus") {
        const res = await listDoctorPatientFundusImages(
          authorizedRequest,
          patientUserId
        );
        if (res.ok && res.data) {
          setFundusImages(res.data.images);
          setSelectedFundusIndex(0);
          setFundusNoteDraft(res.data.images[0]?.clinician_notes ?? "");
        } else {
          setToast({
            type: "error",
            text: res.errorMessage ?? "Unable to load fundus images.",
          });
        }
      } else {
        const res = await listDoctorPatientOctRecords(
          authorizedRequest,
          patientUserId
        );
        if (res.ok && res.data) {
          setOctRecords(res.data.records);
          const first = res.data.records[0] ?? null;
          setSelectedOct(first);
          setOctObsDraft(first?.clinician_observations ?? "");
        } else {
          setToast({
            type: "error",
            text: res.errorMessage ?? "Unable to load OCT records.",
          });
        }
      }
    },
    [authorizedRequest, subTab]
  );

  const activeFundus = fundusImages[selectedFundusIndex] ?? null;

  useEffect(() => {
    if (!activeFundus) {
      setFundusSignedUrl(null);
      setFundusUrlError(null);
      return;
    }
    setFundusNoteDraft(activeFundus.clinician_notes ?? "");
    let cancelled = false;
    setFundusUrlLoading(true);
    setFundusUrlError(null);
    void getFundusSignedUrl(authorizedRequest, activeFundus.id).then((res) => {
      if (cancelled) return;
      if (res.ok && res.data) {
        setFundusSignedUrl(res.data.signed_url);
      } else {
        setFundusSignedUrl(null);
        setFundusUrlError(res.errorMessage ?? "Unable to load image URL.");
      }
      setFundusUrlLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [activeFundus, authorizedRequest]);

  useEffect(() => {
    if (!selectedOct) {
      setOctScanUrl(null);
      setOctScanUrlError(null);
      return;
    }
    setOctObsDraft(selectedOct.clinician_observations ?? "");
    let cancelled = false;
    setOctScanUrlLoading(true);
    setOctScanUrlError(null);
    void getOctScanSignedUrl(authorizedRequest, selectedOct.id).then((res) => {
      if (cancelled) return;
      if (res.ok && res.data) {
        setOctScanUrl(res.data.signed_url);
      } else {
        setOctScanUrl(null);
        setOctScanUrlError(res.errorMessage ?? "Unable to load OCT scan URL.");
      }
      setOctScanUrlLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [selectedOct, authorizedRequest]);

  const handleUploadFundus = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedPatientId || !fundusFile) {
      setToast({
        type: "error",
        text: "Select a patient and a valid fundus image.",
      });
      return;
    }
    const err = validateClinicalImageFile(fundusFile);
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }
    setUploadingFundus(true);
    setToast(null);
    const res = await uploadFundusImage(authorizedRequest, {
      file: fundusFile,
      eyeSide: fundusEyeSide,
      imageType: fundusType,
      patientUserId: selectedPatientId,
      imageDescription: fundusDesc,
    });
    if (res.ok) {
      setFundusFile(null);
      setFundusDesc("");
      await loadPatientDiagnostics(selectedPatientId);
      setToast({
        type: "success",
        text: "Fundus image uploaded for patient.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to upload fundus image.",
      });
    }
    setUploadingFundus(false);
  };

  const handleSaveFundusNotes = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeFundus || fundusNoteDraft.trim().length < 2) {
      setToast({
        type: "error",
        text: "Clinician notes must be at least 2 characters.",
      });
      return;
    }
    setSavingFundusNotes(true);
    const res = await updateFundusClinicianNotes(
      authorizedRequest,
      activeFundus.id,
      fundusNoteDraft.trim()
    );
    if (res.ok && res.data) {
      await loadPatientDiagnostics(selectedPatientId);
      setToast({
        type: "success",
        text: "Clinician review notes saved.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to save clinician notes.",
      });
    }
    setSavingFundusNotes(false);
  };

  const handleUploadOct = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedPatientId || !octScanFile) {
      setToast({
        type: "error",
        text: "Select a patient and a valid OCT scan image.",
      });
      return;
    }
    const scanErr = validateClinicalImageFile(octScanFile);
    if (scanErr) {
      setToast({ type: "error", text: scanErr });
      return;
    }
    if (octReportFile) {
      const pdfErr = validateOctReportPdfFile(octReportFile);
      if (pdfErr) {
        setToast({ type: "error", text: pdfErr });
        return;
      }
    }
    setUploadingOct(true);
    setToast(null);
    const res = await uploadOctRecord(authorizedRequest, {
      scanFile: octScanFile,
      eyeSide: octEyeSide,
      scanType: octType,
      scanDate: octScanDate,
      patientUserId: selectedPatientId,
      reportFile: octReportFile,
    });
    if (res.ok) {
      setOctScanFile(null);
      setOctReportFile(null);
      await loadPatientDiagnostics(selectedPatientId);
      setToast({ type: "success", text: "OCT record uploaded for patient." });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to upload OCT record.",
      });
    }
    setUploadingOct(false);
  };

  const handleSaveOctObs = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedOct || octObsDraft.trim().length < 2) {
      setToast({
        type: "error",
        text: "Clinician observations must be at least 2 characters.",
      });
      return;
    }
    setSavingOctObs(true);
    const res = await updateOctObservations(
      authorizedRequest,
      selectedOct.id,
      octObsDraft.trim()
    );
    if (res.ok) {
      await loadPatientDiagnostics(selectedPatientId);
      setToast({ type: "success", text: "Clinician OCT observations saved." });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to save OCT observations.",
      });
    }
    setSavingOctObs(false);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="darkBlue">Clinical Imaging &amp; OCT</Badge>
            <Badge tone="green">
              {subTab === "fundus"
                ? "FUNDUS_IMAGES Scope Enforced"
                : "OCT_REPORTS Scope Enforced"}
            </Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            {subTab === "fundus"
              ? "Patient Fundus Imaging"
              : "Patient OCT Records"}
          </h2>
          <p className="text-sm text-slate-600">
            Upload, preview, and document clinician review notes on retinal and OCT
            studies solely for patients who granted the matching consent scope.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant={subTab === "fundus" ? "primary" : "secondary"}
            onClick={() => setSubTab("fundus")}
          >
            <Eye className="h-4 w-4" aria-hidden="true" />
            Fundus Imaging
          </Button>
          <Button
            size="sm"
            variant={subTab === "oct" ? "primary" : "secondary"}
            onClick={() => setSubTab("oct")}
          >
            <ScanEye className="h-4 w-4" aria-hidden="true" />
            OCT Records
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => void loadAuthorizedPatients(subTab, search)}
            disabled={loadingPatients}
          >
            <RefreshCw
              className={`h-4 w-4 ${loadingPatients ? "animate-spin" : ""}`}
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

      {accessError ? (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <p className="font-semibold">Imaging Access Restricted</p>
            <p className="mt-0.5 text-xs">{accessError}</p>
          </div>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="border-sky-100 lg:col-span-4">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
              <CardTitle className="text-base">Authorized Patients</CardTitle>
            </div>
            <CardDescription>
              Filtered by active{" "}
              {subTab === "fundus" ? "FUNDUS_IMAGES" : "OCT_REPORTS"} consent.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void loadAuthorizedPatients(subTab, search);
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
                No patients granting this consent scope were found.
              </p>
            ) : (
              <div className="space-y-2">
                {patients.map((pt) => (
                  <button
                    key={pt.patient_user_id}
                    type="button"
                    onClick={() => void loadPatientDiagnostics(pt.patient_user_id)}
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
                <ScanEye className="h-10 w-10 text-sky-400" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
                  Select a Consented Patient
                </h3>
                <p className="mt-1 max-w-md text-xs text-slate-500">
                  Select an authorized patient on the left to upload imaging, review
                  previews, or record clinical observations.
                </p>
              </CardContent>
            </Card>
          ) : subTab === "fundus" ? (
            <>
              <Card className="border-sky-100">
                <CardHeader>
                  <CardTitle className="text-base">
                    Upload Fundus Image for Patient
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <form
                    onSubmit={handleUploadFundus}
                    className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2"
                  >
                    <select
                      value={fundusEyeSide}
                      onChange={(e) =>
                        setFundusEyeSide(e.target.value as AffectedEye)
                      }
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    >
                      <option value="RIGHT">Right Eye (OD)</option>
                      <option value="LEFT">Left Eye (OS)</option>
                      <option value="BOTH">Both Eyes</option>
                      <option value="NOT_SPECIFIED">Not Specified</option>
                    </select>
                    <select
                      value={fundusType}
                      onChange={(e) =>
                        setFundusType(e.target.value as FundusImageType)
                      }
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    >
                      {(
                        Object.keys(FUNDUS_IMAGE_TYPE_LABELS) as FundusImageType[]
                      ).map((key) => (
                        <option key={key} value={key}>
                          {FUNDUS_IMAGE_TYPE_LABELS[key]}
                        </option>
                      ))}
                    </select>
                    <input
                      type="file"
                      accept=".jpg,.jpeg,.png,.tif,.tiff,image/jpeg,image/png,image/tiff"
                      onChange={(e) => setFundusFile(e.target.files?.[0] ?? null)}
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    />
                    <input
                      type="text"
                      value={fundusDesc}
                      onChange={(e) => setFundusDesc(e.target.value)}
                      placeholder="Image description (optional)"
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    />
                    <div className="sm:col-span-2">
                      <Button type="submit" size="sm" disabled={uploadingFundus}>
                        <UploadCloud className="h-4 w-4" aria-hidden="true" />
                        {uploadingFundus ? "Uploading..." : "Upload Fundus Image"}
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>

              {fundusImages.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {fundusImages.map((img, idx) => (
                    <button
                      key={img.id}
                      type="button"
                      onClick={() => setSelectedFundusIndex(idx)}
                      className={`rounded-xl border px-3 py-2 text-xs ${
                        idx === selectedFundusIndex
                          ? "border-sky-500 bg-sky-50 font-semibold text-[#0f2b4c]"
                          : "border-slate-200 bg-white text-slate-700"
                      }`}
                    >
                      {AFFECTED_EYE_LABELS[img.eye_side]} •{" "}
                      {img.original_filename}
                    </button>
                  ))}
                </div>
              ) : null}

              <FundusImageViewer
                images={fundusImages}
                selectedIndex={selectedFundusIndex}
                signedUrl={fundusSignedUrl}
                loadingUrl={fundusUrlLoading}
                urlError={fundusUrlError}
                onSelectIndex={setSelectedFundusIndex}
                onArchive={async (img) => {
                  const res = await archiveFundusImage(authorizedRequest, img.id);
                  if (res.ok) {
                    await loadPatientDiagnostics(selectedPatientId);
                    setToast({ type: "success", text: "Fundus image archived." });
                  }
                }}
              />

              {activeFundus && activeFundus.record_status !== "ARCHIVED" ? (
                <Card className="border-sky-100">
                  <CardHeader>
                    <CardTitle className="text-base">
                      Clinician Review Notes (Fundus)
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form
                      onSubmit={handleSaveFundusNotes}
                      className="space-y-3 text-xs"
                    >
                      <textarea
                        rows={3}
                        value={fundusNoteDraft}
                        onChange={(e) => setFundusNoteDraft(e.target.value)}
                        placeholder="Record clinician review notes for this fundus image..."
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                      />
                      <Button type="submit" size="sm" disabled={savingFundusNotes}>
                        <Save className="h-4 w-4" aria-hidden="true" />
                        {savingFundusNotes
                          ? "Saving Notes..."
                          : "Save Clinician Notes"}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              ) : null}
            </>
          ) : (
            <>
              <Card className="border-sky-100">
                <CardHeader>
                  <CardTitle className="text-base">
                    Upload OCT Scan &amp; PDF Report for Patient
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <form
                    onSubmit={handleUploadOct}
                    className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3"
                  >
                    <select
                      value={octEyeSide}
                      onChange={(e) =>
                        setOctEyeSide(e.target.value as AffectedEye)
                      }
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    >
                      <option value="RIGHT">Right Eye (OD)</option>
                      <option value="LEFT">Left Eye (OS)</option>
                      <option value="BOTH">Both Eyes</option>
                      <option value="NOT_SPECIFIED">Not Specified</option>
                    </select>
                    <select
                      value={octType}
                      onChange={(e) => setOctType(e.target.value as OctScanType)}
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    >
                      {(Object.keys(OCT_SCAN_TYPE_LABELS) as OctScanType[]).map(
                        (key) => (
                          <option key={key} value={key}>
                            {OCT_SCAN_TYPE_LABELS[key]}
                          </option>
                        )
                      )}
                    </select>
                    <input
                      type="date"
                      required
                      value={octScanDate}
                      onChange={(e) => setOctScanDate(e.target.value)}
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    />
                    <input
                      type="file"
                      accept=".jpg,.jpeg,.png,.tif,.tiff,image/jpeg,image/png,image/tiff"
                      onChange={(e) => setOctScanFile(e.target.files?.[0] ?? null)}
                      className="rounded-xl border border-slate-300 px-3 py-2 sm:col-span-2"
                    />
                    <input
                      type="file"
                      accept=".pdf,application/pdf"
                      onChange={(e) =>
                        setOctReportFile(e.target.files?.[0] ?? null)
                      }
                      className="rounded-xl border border-slate-300 px-3 py-2"
                    />
                    <div className="sm:col-span-3">
                      <Button type="submit" size="sm" disabled={uploadingOct}>
                        <UploadCloud className="h-4 w-4" aria-hidden="true" />
                        {uploadingOct ? "Uploading..." : "Upload OCT Record"}
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>

              {octRecords.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {octRecords.map((rec) => {
                    const meta = getMediaStatusMeta(rec.record_status);
                    return (
                      <button
                        key={rec.id}
                        type="button"
                        onClick={() => setSelectedOct(rec)}
                        className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs ${
                          selectedOct?.id === rec.id
                            ? "border-sky-500 bg-sky-50 font-semibold text-[#0f2b4c]"
                            : "border-slate-200 bg-white text-slate-700"
                        }`}
                      >
                        <span>
                          {OCT_SCAN_TYPE_LABELS[rec.scan_type]} ({rec.scan_date})
                        </span>
                        <Badge tone={meta.tone}>{meta.label}</Badge>
                      </button>
                    );
                  })}
                </div>
              ) : null}

              <OctRecordViewer
                record={selectedOct}
                scanUrl={octScanUrl}
                loadingScanUrl={octScanUrlLoading}
                scanUrlError={octScanUrlError}
                loadingReportUrl={openingReport}
                onOpenReport={async (rec) => {
                  setOpeningReport(true);
                  const res = await getOctReportSignedUrl(
                    authorizedRequest,
                    rec.id
                  );
                  if (res.ok && res.data) {
                    window.open(
                      res.data.signed_url,
                      "_blank",
                      "noopener,noreferrer"
                    );
                  } else {
                    setToast({
                      type: "error",
                      text:
                        res.errorMessage ?? "Unable to open signed OCT PDF report.",
                    });
                  }
                  setOpeningReport(false);
                }}
                onArchive={async (rec) => {
                  const res = await archiveOctRecord(authorizedRequest, rec.id);
                  if (res.ok) {
                    await loadPatientDiagnostics(selectedPatientId);
                    setToast({ type: "success", text: "OCT record archived." });
                  }
                }}
              />

              {selectedOct && selectedOct.record_status !== "ARCHIVED" ? (
                <Card className="border-sky-100">
                  <CardHeader>
                    <CardTitle className="text-base">
                      Clinician Observations (OCT)
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form
                      onSubmit={handleSaveOctObs}
                      className="space-y-3 text-xs"
                    >
                      <textarea
                        rows={3}
                        value={octObsDraft}
                        onChange={(e) => setOctObsDraft(e.target.value)}
                        placeholder="Record clinician OCT observations..."
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                      />
                      <Button type="submit" size="sm" disabled={savingOctObs}>
                        <Save className="h-4 w-4" aria-hidden="true" />
                        {savingOctObs
                          ? "Saving Observations..."
                          : "Save Clinician Observations"}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              ) : null}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
