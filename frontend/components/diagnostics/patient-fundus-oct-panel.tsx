"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  FileText,
  RefreshCw,
  ScanEye,
  UploadCloud,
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
  listMyFundusImages,
  listMyOctRecords,
  uploadFundusImage,
  uploadOctRecord,
} from "@/services/clinical-diagnostics";
import type {
  FundusImage,
  FundusImageType,
  OctRecord,
  OctScanType,
} from "@/types/clinical-diagnostics";
import type { AffectedEye } from "@/types/medical-record";

const TODAY_ISO = new Date().toISOString().slice(0, 10);

export function PatientFundusOctPanel() {
  const { authorizedRequest } = useAuth();

  const [subTab, setSubTab] = useState<"fundus" | "oct">("fundus");
  const [eyeFilter, setEyeFilter] = useState<string>("ALL");
  const [dateFilter, setDateFilter] = useState<string>("");

  const [fundusImages, setFundusImages] = useState<FundusImage[]>([]);
  const [selectedFundusIndex, setSelectedFundusIndex] = useState<number>(0);
  const [fundusSignedUrl, setFundusSignedUrl] = useState<string | null>(null);
  const [fundusUrlLoading, setFundusUrlLoading] = useState(false);
  const [fundusUrlError, setFundusUrlError] = useState<string | null>(null);

  const [octRecords, setOctRecords] = useState<OctRecord[]>([]);
  const [selectedOct, setSelectedOct] = useState<OctRecord | null>(null);
  const [octScanUrl, setOctScanUrl] = useState<string | null>(null);
  const [octScanUrlLoading, setOctScanUrlLoading] = useState(false);
  const [octScanUrlError, setOctScanUrlError] = useState<string | null>(null);
  const [openingReport, setOpeningReport] = useState(false);

  // Upload forms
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
  const [octManufacturer, setOctManufacturer] = useState("");
  const [octModel, setOctModel] = useState("");
  const [uploadingOct, setUploadingOct] = useState(false);

  const [loading, setLoading] = useState(true);
  const [archiving, setArchiving] = useState(false);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    const eyeParam =
      eyeFilter !== "ALL" ? (eyeFilter as AffectedEye) : undefined;
    const [fRes, oRes] = await Promise.all([
      listMyFundusImages(authorizedRequest, { eyeSide: eyeParam }),
      listMyOctRecords(authorizedRequest, { eyeSide: eyeParam }),
    ]);

    if (fRes.ok && fRes.data) {
      setFundusImages(fRes.data.images);
      setSelectedFundusIndex(0);
    }
    if (oRes.ok && oRes.data) {
      setOctRecords(oRes.data.records);
      setSelectedOct(oRes.data.records[0] ?? null);
    }
    setLoading(false);
  }, [authorizedRequest, eyeFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredFundus = dateFilter
    ? fundusImages.filter((img) => img.uploaded_at.startsWith(dateFilter))
    : fundusImages;

  const filteredOct = dateFilter
    ? octRecords.filter((rec) => rec.scan_date === dateFilter)
    : octRecords;

  const activeFundus = filteredFundus[selectedFundusIndex] ?? null;

  useEffect(() => {
    if (!activeFundus) {
      setFundusSignedUrl(null);
      setFundusUrlError(null);
      return;
    }
    let cancelled = false;
    setFundusUrlLoading(true);
    setFundusUrlError(null);
    void getFundusSignedUrl(authorizedRequest, activeFundus.id).then((res) => {
      if (cancelled) return;
      if (res.ok && res.data) {
        setFundusSignedUrl(res.data.signed_url);
      } else {
        setFundusSignedUrl(null);
        setFundusUrlError(res.errorMessage ?? "Unable to load signed image URL.");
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
    let cancelled = false;
    setOctScanUrlLoading(true);
    setOctScanUrlError(null);
    void getOctScanSignedUrl(authorizedRequest, selectedOct.id).then((res) => {
      if (cancelled) return;
      if (res.ok && res.data) {
        setOctScanUrl(res.data.signed_url);
      } else {
        setOctScanUrl(null);
        setOctScanUrlError(
          res.errorMessage ?? "Unable to load signed OCT scan URL."
        );
      }
      setOctScanUrlLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [selectedOct, authorizedRequest]);

  const handleUploadFundus = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!fundusFile) {
      setToast({ type: "error", text: "Select a JPG, PNG, or TIFF fundus image." });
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
      imageDescription: fundusDesc,
    });
    if (res.ok) {
      setFundusFile(null);
      setFundusDesc("");
      await loadData();
      setToast({
        type: "success",
        text: "Fundus image uploaded to private storage.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to upload fundus image.",
      });
    }
    setUploadingFundus(false);
  };

  const handleUploadOct = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!octScanFile) {
      setToast({ type: "error", text: "Select an OCT scan image file." });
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
      deviceManufacturer: octManufacturer,
      deviceModel: octModel,
      reportFile: octReportFile,
    });
    if (res.ok) {
      setOctScanFile(null);
      setOctReportFile(null);
      setOctManufacturer("");
      setOctModel("");
      await loadData();
      setToast({
        type: "success",
        text: "OCT scan and metadata saved securely.",
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to upload OCT record.",
      });
    }
    setUploadingOct(false);
  };

  const handleOpenOctReport = async (record: OctRecord) => {
    setOpeningReport(true);
    const res = await getOctReportSignedUrl(authorizedRequest, record.id);
    if (res.ok && res.data) {
      window.open(res.data.signed_url, "_blank", "noopener,noreferrer");
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to open signed OCT PDF report.",
      });
    }
    setOpeningReport(false);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="blue">Fundus &amp; OCT Diagnostics</Badge>
            <Badge tone="green">Private Signed Storage</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            My Fundus Images &amp; OCT Reports
          </h2>
          <p className="text-sm text-slate-600">
            Upload your retinal photographs and OCT scans with explicit right/left
            eye labels, inspect high-resolution previews, and read clinician notes.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant={subTab === "fundus" ? "primary" : "secondary"}
            onClick={() => setSubTab("fundus")}
          >
            <Eye className="h-4 w-4" aria-hidden="true" />
            Fundus Images ({filteredFundus.length})
          </Button>
          <Button
            size="sm"
            variant={subTab === "oct" ? "primary" : "secondary"}
            onClick={() => setSubTab("oct")}
          >
            <ScanEye className="h-4 w-4" aria-hidden="true" />
            OCT Reports ({filteredOct.length})
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => void loadData()}
            disabled={loading}
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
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

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-xs">
        <span className="font-semibold text-slate-600">Filter Gallery:</span>
        <select
          value={eyeFilter}
          onChange={(e) => setEyeFilter(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-1.5"
          aria-label="Filter by eye side"
        >
          <option value="ALL">All Eyes</option>
          <option value="RIGHT">Right Eye (OD)</option>
          <option value="LEFT">Left Eye (OS)</option>
          <option value="BOTH">Both Eyes (OU)</option>
          <option value="NOT_SPECIFIED">Not Specified</option>
        </select>
        <input
          type="date"
          value={dateFilter}
          onChange={(e) => setDateFilter(e.target.value)}
          aria-label="Filter by date"
          className="rounded-xl border border-slate-300 px-3 py-1.5"
        />
        {dateFilter ? (
          <Button size="sm" variant="outline" onClick={() => setDateFilter("")}>
            Clear Date
          </Button>
        ) : null}
      </div>

      {subTab === "fundus" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-5">
            <Card className="border-sky-100">
              <CardHeader>
                <CardTitle className="text-base">Upload Fundus Image</CardTitle>
                <CardDescription>
                  Select the eye side explicitly (JPG, PNG, or TIFF up to 10 MB).
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleUploadFundus} className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-3">
                    <label className="space-y-1">
                      <span className="font-medium text-slate-700">Eye Side *</span>
                      <select
                        value={fundusEyeSide}
                        onChange={(e) =>
                          setFundusEyeSide(e.target.value as AffectedEye)
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2"
                      >
                        <option value="RIGHT">Right Eye (OD)</option>
                        <option value="LEFT">Left Eye (OS)</option>
                        <option value="BOTH">Both Eyes</option>
                        <option value="NOT_SPECIFIED">Not Specified</option>
                      </select>
                    </label>
                    <label className="space-y-1">
                      <span className="font-medium text-slate-700">Image Type</span>
                      <select
                        value={fundusType}
                        onChange={(e) =>
                          setFundusType(e.target.value as FundusImageType)
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2"
                      >
                        {(
                          Object.keys(FUNDUS_IMAGE_TYPE_LABELS) as FundusImageType[]
                        ).map((key) => (
                          <option key={key} value={key}>
                            {FUNDUS_IMAGE_TYPE_LABELS[key]}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <input
                    type="file"
                    accept=".jpg,.jpeg,.png,.tif,.tiff,image/jpeg,image/png,image/tiff"
                    onChange={(e) => setFundusFile(e.target.files?.[0] ?? null)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  />
                  <input
                    type="text"
                    value={fundusDesc}
                    onChange={(e) => setFundusDesc(e.target.value)}
                    placeholder="Optional notes or clinic where taken"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2"
                  />
                  <Button type="submit" size="sm" disabled={uploadingFundus}>
                    <UploadCloud className="h-4 w-4" aria-hidden="true" />
                    {uploadingFundus ? "Uploading..." : "Upload Fundus Image"}
                  </Button>
                </form>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Fundus Gallery ({filteredFundus.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {filteredFundus.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-500">
                    No fundus images found matching your filter.
                  </p>
                ) : (
                  filteredFundus.map((img, idx) => {
                    const statusMeta = getMediaStatusMeta(img.record_status);
                    return (
                      <button
                        key={img.id}
                        type="button"
                        onClick={() => setSelectedFundusIndex(idx)}
                        className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                          idx === selectedFundusIndex
                            ? "border-sky-500 bg-sky-50/70"
                            : "border-slate-200 bg-white hover:border-sky-200"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#0f2b4c]">
                            {AFFECTED_EYE_LABELS[img.eye_side]}
                          </span>
                          <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                        </div>
                        <p className="mt-1 truncate text-slate-700">
                          {img.original_filename}
                        </p>
                        <p className="mt-1 text-[11px] text-slate-500">
                          {FUNDUS_IMAGE_TYPE_LABELS[img.image_type]} •{" "}
                          {new Date(img.uploaded_at).toLocaleDateString()}
                        </p>
                      </button>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>

          <div className="lg:col-span-7">
            <FundusImageViewer
              images={filteredFundus}
              selectedIndex={selectedFundusIndex}
              signedUrl={fundusSignedUrl}
              loadingUrl={fundusUrlLoading}
              urlError={fundusUrlError}
              onSelectIndex={setSelectedFundusIndex}
              archiving={archiving}
              onArchive={async (img) => {
                setArchiving(true);
                const res = await archiveFundusImage(authorizedRequest, img.id);
                if (res.ok) {
                  await loadData();
                  setToast({ type: "success", text: "Fundus image archived." });
                } else {
                  setToast({
                    type: "error",
                    text: res.errorMessage ?? "Failed to archive image.",
                  });
                }
                setArchiving(false);
              }}
            />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-5">
            <Card className="border-sky-100">
              <CardHeader>
                <CardTitle className="text-base">
                  Upload OCT Scan &amp; PDF Report
                </CardTitle>
                <CardDescription>
                  Scan image (JPG, PNG, TIFF up to 10 MB) and optional PDF report
                  (up to 10 MB).
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleUploadOct} className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-3">
                    <label className="space-y-1">
                      <span className="font-medium text-slate-700">Eye Side *</span>
                      <select
                        value={octEyeSide}
                        onChange={(e) =>
                          setOctEyeSide(e.target.value as AffectedEye)
                        }
                        className="w-full rounded-xl border border-slate-300 px-3 py-2"
                      >
                        <option value="RIGHT">Right Eye (OD)</option>
                        <option value="LEFT">Left Eye (OS)</option>
                        <option value="BOTH">Both Eyes</option>
                        <option value="NOT_SPECIFIED">Not Specified</option>
                      </select>
                    </label>
                    <label className="space-y-1">
                      <span className="font-medium text-slate-700">Scan Type</span>
                      <select
                        value={octType}
                        onChange={(e) => setOctType(e.target.value as OctScanType)}
                        className="w-full rounded-xl border border-slate-300 px-3 py-2"
                      >
                        {(Object.keys(OCT_SCAN_TYPE_LABELS) as OctScanType[]).map(
                          (key) => (
                            <option key={key} value={key}>
                              {OCT_SCAN_TYPE_LABELS[key]}
                            </option>
                          )
                        )}
                      </select>
                    </label>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <input
                      type="date"
                      required
                      value={octScanDate}
                      onChange={(e) => setOctScanDate(e.target.value)}
                      className="rounded-xl border border-slate-300 px-2.5 py-2"
                    />
                    <input
                      type="text"
                      value={octManufacturer}
                      onChange={(e) => setOctManufacturer(e.target.value)}
                      placeholder="Device brand"
                      className="rounded-xl border border-slate-300 px-2.5 py-2"
                    />
                    <input
                      type="text"
                      value={octModel}
                      onChange={(e) => setOctModel(e.target.value)}
                      placeholder="Model"
                      className="rounded-xl border border-slate-300 px-2.5 py-2"
                    />
                  </div>
                  <label className="block space-y-1">
                    <span className="font-medium text-slate-700">
                      OCT Scan Image *
                    </span>
                    <input
                      type="file"
                      accept=".jpg,.jpeg,.png,.tif,.tiff,image/jpeg,image/png,image/tiff"
                      onChange={(e) => setOctScanFile(e.target.files?.[0] ?? null)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="font-medium text-slate-700">
                      OCT PDF Report (Optional)
                    </span>
                    <input
                      type="file"
                      accept=".pdf,application/pdf"
                      onChange={(e) => setOctReportFile(e.target.files?.[0] ?? null)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2"
                    />
                  </label>
                  <Button type="submit" size="sm" disabled={uploadingOct}>
                    <UploadCloud className="h-4 w-4" aria-hidden="true" />
                    {uploadingOct ? "Uploading..." : "Upload OCT Record"}
                  </Button>
                </form>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  OCT Examination History ({filteredOct.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {filteredOct.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-slate-200 p-5 text-center text-xs text-slate-500">
                    No OCT records found matching your filter.
                  </p>
                ) : (
                  filteredOct.map((rec) => {
                    const statusMeta = getMediaStatusMeta(rec.record_status);
                    return (
                      <button
                        key={rec.id}
                        type="button"
                        onClick={() => setSelectedOct(rec)}
                        className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                          selectedOct?.id === rec.id
                            ? "border-sky-500 bg-sky-50/70"
                            : "border-slate-200 bg-white hover:border-sky-200"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#0f2b4c]">
                            {OCT_SCAN_TYPE_LABELS[rec.scan_type]}
                          </span>
                          <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                        </div>
                        <p className="mt-1 text-slate-700">
                          {AFFECTED_EYE_LABELS[rec.eye_side]} • {rec.scan_date}
                        </p>
                        {rec.has_report ? (
                          <div className="mt-1 flex items-center gap-1 text-[11px] text-sky-700">
                            <FileText className="h-3 w-3" aria-hidden="true" />
                            PDF report attached
                          </div>
                        ) : null}
                      </button>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>

          <div className="lg:col-span-7">
            <OctRecordViewer
              record={selectedOct}
              scanUrl={octScanUrl}
              loadingScanUrl={octScanUrlLoading}
              scanUrlError={octScanUrlError}
              loadingReportUrl={openingReport}
              onOpenReport={handleOpenOctReport}
              archiving={archiving}
              onArchive={async (rec) => {
                setArchiving(true);
                const res = await archiveOctRecord(authorizedRequest, rec.id);
                if (res.ok) {
                  await loadData();
                  setToast({ type: "success", text: "OCT record archived." });
                } else {
                  setToast({
                    type: "error",
                    text: res.errorMessage ?? "Unable to archive OCT record.",
                  });
                }
                setArchiving(false);
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
