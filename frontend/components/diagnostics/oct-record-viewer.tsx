"use client";

import { useState } from "react";
import Image from "next/image";
import { Archive, ExternalLink, FileText, ScanEye } from "lucide-react";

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
import { AFFECTED_EYE_LABELS } from "@/lib/phase5-validation";
import {
  OCT_SCAN_TYPE_LABELS,
  getMediaStatusMeta,
} from "@/lib/phase6-validation";
import type { OctRecord } from "@/types/clinical-diagnostics";

interface OctRecordViewerProps {
  record: OctRecord | null;
  scanUrl: string | null;
  loadingScanUrl: boolean;
  scanUrlError: string | null;
  onOpenReport?: (record: OctRecord) => Promise<void>;
  loadingReportUrl?: boolean;
  onArchive?: (record: OctRecord) => Promise<void>;
  archiving?: boolean;
}

export function OctRecordViewer({
  record,
  scanUrl,
  loadingScanUrl,
  scanUrlError,
  onOpenReport,
  loadingReportUrl = false,
  onArchive,
  archiving = false,
}: OctRecordViewerProps) {
  const [confirmArchive, setConfirmArchive] = useState(false);

  if (!record) {
    return (
      <Card className="border-dashed border-slate-200">
        <CardContent className="flex flex-col items-center justify-center py-14 text-center">
          <ScanEye className="h-10 w-10 text-sky-400" aria-hidden="true" />
          <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
            Select an OCT Record to Preview
          </h3>
          <p className="mt-1 max-w-md text-xs text-slate-500">
            Choose an Optical Coherence Tomography record to inspect the scan
            preview, device metadata, PDF report, and clinician observations.
          </p>
        </CardContent>
      </Card>
    );
  }

  const statusMeta = getMediaStatusMeta(record.record_status);
  const uploaderRoleLabel =
    record.uploaded_by_role === "doctor" ? "Clinician Uploaded" : "Patient Uploaded";

  return (
    <Card className="border-sky-100">
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="blue">{AFFECTED_EYE_LABELS[record.eye_side]}</Badge>
              <Badge tone="neutral">
                {OCT_SCAN_TYPE_LABELS[record.scan_type]}
              </Badge>
              <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
              <Badge tone={record.uploaded_by_role === "doctor" ? "darkBlue" : "amber"}>
                {uploaderRoleLabel}
              </Badge>
            </div>
            <CardTitle className="mt-1.5 text-base text-[#0f2b4c]">
              {record.original_filename}
            </CardTitle>
            <CardDescription>
              Scan Date: {record.scan_date}
              {record.device_manufacturer || record.device_model
                ? ` • ${[record.device_manufacturer, record.device_model].filter(Boolean).join(" ")}`
                : ""}
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {record.has_report && onOpenReport ? (
              <Button
                size="sm"
                variant="secondary"
                disabled={loadingReportUrl}
                onClick={() => void onOpenReport(record)}
              >
                <FileText className="h-4 w-4" aria-hidden="true" />
                {loadingReportUrl ? "Opening PDF..." : "Open PDF Report"}
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            ) : null}
            {onArchive && record.record_status !== "ARCHIVED" ? (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setConfirmArchive(true)}
              >
                <Archive className="h-4 w-4" aria-hidden="true" />
                Archive
              </Button>
            ) : null}
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="flex min-h-[280px] max-h-[460px] items-center justify-center overflow-auto rounded-2xl border border-slate-200 bg-slate-950 p-4">
          {loadingScanUrl ? (
            <p className="text-xs text-slate-300">
              Generating short-lived signed OCT scan URL...
            </p>
          ) : scanUrlError ? (
            <div className="max-w-md rounded-xl border border-amber-400/40 bg-amber-950/60 p-4 text-center text-xs text-amber-100">
              <p className="font-semibold">OCT scan preview unavailable</p>
              <p className="mt-1">{scanUrlError}</p>
            </div>
          ) : scanUrl ? (
            <Image
              src={scanUrl}
              alt={`${OCT_SCAN_TYPE_LABELS[record.scan_type]} scan preview`}
              width={1024}
              height={768}
              unoptimized
              className="max-h-[420px] w-auto max-w-full rounded-lg object-contain"
            />
          ) : (
            <p className="text-xs text-slate-300">No scan preview available.</p>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <span className="text-slate-500">Scan Type</span>
            <p className="font-semibold text-[#0f2b4c]">
              {OCT_SCAN_TYPE_LABELS[record.scan_type]}
            </p>
          </div>
          <div>
            <span className="text-slate-500">Device</span>
            <p className="font-semibold text-[#0f2b4c]">
              {[record.device_manufacturer, record.device_model]
                .filter(Boolean)
                .join(" ") || "Not specified"}
            </p>
          </div>
          <div>
            <span className="text-slate-500">Attached PDF Report</span>
            <p className="font-semibold text-[#0f2b4c]">
              {record.has_report
                ? record.report_original_filename || "PDF attached"
                : "No PDF attached"}
            </p>
          </div>
          <div>
            <span className="text-slate-500">Uploaded By</span>
            <p className="font-semibold text-[#0f2b4c]">
              {record.uploaded_by_name} ({uploaderRoleLabel})
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-sky-100 bg-sky-50/50 p-3.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold uppercase tracking-wide text-[#0f3460]">
              Clinician Observations
            </span>
            {record.clinician_observations_author_name ? (
              <span className="text-slate-500">
                By {record.clinician_observations_author_name}
                {record.clinician_observations_updated_at
                  ? ` • ${new Date(record.clinician_observations_updated_at).toLocaleString()}`
                  : ""}
              </span>
            ) : null}
          </div>
          <p className="mt-1.5 whitespace-pre-wrap text-slate-800">
            {record.clinician_observations ||
              "No clinician OCT observations recorded yet."}
          </p>
        </div>
      </CardContent>

      <ConfirmDialog
        open={confirmArchive}
        title="Archive OCT Record?"
        description="Archived OCT scans and reports remain preserved in the audit log and are hidden from active galleries."
        confirmLabel="Archive Record"
        loading={archiving}
        onCancel={() => setConfirmArchive(false)}
        onConfirm={async () => {
          if (onArchive) {
            await onArchive(record);
          }
          setConfirmArchive(false);
        }}
      />
    </Card>
  );
}
