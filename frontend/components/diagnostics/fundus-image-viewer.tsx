"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import {
  Archive,
  ChevronLeft,
  ChevronRight,
  Eye,
  Maximize2,
  Minimize2,
  RotateCcw,
  ZoomIn,
  ZoomOut,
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
import { AFFECTED_EYE_LABELS } from "@/lib/phase5-validation";
import {
  FUNDUS_IMAGE_TYPE_LABELS,
  getMediaStatusMeta,
} from "@/lib/phase6-validation";
import type { FundusImage } from "@/types/clinical-diagnostics";

interface FundusImageViewerProps {
  images: FundusImage[];
  selectedIndex: number;
  signedUrl: string | null;
  loadingUrl: boolean;
  urlError: string | null;
  onSelectIndex: (index: number) => void;
  onArchive?: (image: FundusImage) => Promise<void>;
  archiving?: boolean;
}

export function FundusImageViewer({
  images,
  selectedIndex,
  signedUrl,
  loadingUrl,
  urlError,
  onSelectIndex,
  onArchive,
  archiving = false,
}: FundusImageViewerProps) {
  const image = images[selectedIndex] ?? null;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [zoom, setZoom] = useState(1);
  const [fitToScreen, setFitToScreen] = useState(true);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [confirmArchive, setConfirmArchive] = useState(false);

  useEffect(() => {
    setZoom(1);
    setFitToScreen(true);
  }, [image?.id]);

  useEffect(() => {
    const handleFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    document.addEventListener("fullscreenchange", handleFsChange);
    return () => document.removeEventListener("fullscreenchange", handleFsChange);
  }, []);

  if (!image) {
    return (
      <Card className="border-dashed border-slate-200">
        <CardContent className="flex flex-col items-center justify-center py-14 text-center">
          <Eye className="h-10 w-10 text-sky-400" aria-hidden="true" />
          <h3 className="mt-3 text-base font-semibold text-[#0f2b4c]">
            Select a Fundus Image to Inspect
          </h3>
          <p className="mt-1 max-w-md text-xs text-slate-500">
            Choose an uploaded retinal photograph to inspect dimensions, uploader
            attribution, clinician review notes, and zoom controls.
          </p>
        </CardContent>
      </Card>
    );
  }

  const statusMeta = getMediaStatusMeta(image.record_status);
  const uploaderRoleLabel =
    image.uploaded_by_role === "doctor" ? "Clinician Uploaded" : "Patient Uploaded";

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      try {
        await containerRef.current.requestFullscreen();
      } catch {
        setIsFullscreen((prev) => !prev);
      }
    } else {
      await document.exitFullscreen();
    }
  };

  return (
    <Card className="border-sky-100">
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="blue">{AFFECTED_EYE_LABELS[image.eye_side]}</Badge>
              <Badge tone="neutral">
                {FUNDUS_IMAGE_TYPE_LABELS[image.image_type]}
              </Badge>
              <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
              <Badge tone={image.uploaded_by_role === "doctor" ? "darkBlue" : "amber"}>
                {uploaderRoleLabel}
              </Badge>
            </div>
            <CardTitle className="mt-1.5 text-base text-[#0f2b4c]">
              {image.original_filename}
            </CardTitle>
            <CardDescription>
              Inspection-only retinal image viewer ({image.image_width} ×{" "}
              {image.image_height} px)
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <Button
              size="sm"
              variant="outline"
              disabled={selectedIndex <= 0}
              onClick={() => onSelectIndex(selectedIndex - 1)}
              aria-label="Previous fundus image"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              Prev
            </Button>
            <span className="px-2 text-xs text-slate-500">
              {selectedIndex + 1} / {images.length}
            </span>
            <Button
              size="sm"
              variant="outline"
              disabled={selectedIndex >= images.length - 1}
              onClick={() => onSelectIndex(selectedIndex + 1)}
              aria-label="Next fundus image"
            >
              Next
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setFitToScreen(false);
                setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))));
              }}
              aria-label="Zoom out"
            >
              <ZoomOut className="h-4 w-4" aria-hidden="true" />
            </Button>
            <span className="min-w-14 text-center text-xs font-semibold text-slate-700">
              {fitToScreen ? "Fit" : `${Math.round(zoom * 100)}%`}
            </span>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                setFitToScreen(false);
                setZoom((z) => Math.min(3, Number((z + 0.25).toFixed(2))));
              }}
              aria-label="Zoom in"
            >
              <ZoomIn className="h-4 w-4" aria-hidden="true" />
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setFitToScreen(true);
                setZoom(1);
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Fit Screen
            </Button>
          </div>

          <div className="flex items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => void toggleFullscreen()}>
              {isFullscreen ? (
                <Minimize2 className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Maximize2 className="h-4 w-4" aria-hidden="true" />
              )}
              {isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
            </Button>
            {onArchive && image.record_status !== "ARCHIVED" ? (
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

        {/* Viewport */}
        <div
          ref={containerRef}
          className="flex min-h-[320px] max-h-[520px] items-center justify-center overflow-auto rounded-2xl border border-slate-200 bg-slate-950 p-4"
        >
          {loadingUrl ? (
            <p className="text-xs text-slate-300">
              Generating short-lived signed image URL...
            </p>
          ) : urlError ? (
            <div className="max-w-md rounded-xl border border-amber-400/40 bg-amber-950/60 p-4 text-center text-xs text-amber-100">
              <p className="font-semibold">Image preview unavailable</p>
              <p className="mt-1">{urlError}</p>
            </div>
          ) : signedUrl ? (
            <Image
              src={signedUrl}
              alt={`${AFFECTED_EYE_LABELS[image.eye_side]} fundus photograph`}
              width={image.image_width || 1024}
              height={image.image_height || 1024}
              unoptimized
              style={
                fitToScreen
                  ? { maxHeight: "460px", maxWidth: "100%", width: "auto", height: "auto", objectFit: "contain" }
                  : {
                      transform: `scale(${zoom})`,
                      transformOrigin: "center center",
                      maxWidth: "none",
                      width: "auto",
                      height: "auto",
                    }
              }
              className="rounded-lg transition-transform duration-150"
            />
          ) : (
            <p className="text-xs text-slate-300">No preview URL loaded.</p>
          )}
        </div>

        {/* Image Information Panel */}
        <div className="grid grid-cols-1 gap-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <span className="text-slate-500">Eye Classification</span>
            <p className="font-semibold text-[#0f2b4c]">
              {AFFECTED_EYE_LABELS[image.eye_side]}
            </p>
          </div>
          <div>
            <span className="text-slate-500">Captured Date</span>
            <p className="font-semibold text-[#0f2b4c]">
              {image.captured_at
                ? new Date(image.captured_at).toLocaleDateString()
                : "Not specified"}
            </p>
          </div>
          <div>
            <span className="text-slate-500">Uploaded At</span>
            <p className="font-semibold text-[#0f2b4c]">
              {new Date(image.uploaded_at).toLocaleString()}
            </p>
          </div>
          <div>
            <span className="text-slate-500">Uploaded By</span>
            <p className="font-semibold text-[#0f2b4c]">
              {image.uploaded_by_name} ({uploaderRoleLabel})
            </p>
          </div>
        </div>

        {image.image_description ? (
          <div className="rounded-xl border border-slate-200 p-3 text-xs">
            <span className="font-semibold text-slate-600">Upload Description:</span>
            <p className="mt-1 whitespace-pre-wrap text-slate-800">
              {image.image_description}
            </p>
          </div>
        ) : null}

        <div className="rounded-xl border border-sky-100 bg-sky-50/50 p-3.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold uppercase tracking-wide text-[#0f3460]">
              Clinician Review Notes
            </span>
            {image.clinician_notes_author_name ? (
              <span className="text-slate-500">
                By {image.clinician_notes_author_name}
                {image.clinician_notes_updated_at
                  ? ` • ${new Date(image.clinician_notes_updated_at).toLocaleString()}`
                  : ""}
              </span>
            ) : null}
          </div>
          <p className="mt-1.5 whitespace-pre-wrap text-slate-800">
            {image.clinician_notes || "No clinician review notes added yet."}
          </p>
        </div>
      </CardContent>

      <ConfirmDialog
        open={confirmArchive}
        title="Archive Fundus Image?"
        description="Archived fundus images are preserved in audit records and hidden from active galleries."
        confirmLabel="Archive Image"
        loading={archiving}
        onCancel={() => setConfirmArchive(false)}
        onConfirm={async () => {
          if (onArchive) {
            await onArchive(image);
          }
          setConfirmArchive(false);
        }}
      />
    </Card>
  );
}
