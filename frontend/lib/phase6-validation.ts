import type {
  ClinicalMediaStatus,
  FundusImageType,
  OctScanType,
  VisionTestStatus,
  VisionTestType,
} from "@/types/clinical-diagnostics";

export const MAX_CLINICAL_FILE_BYTES = 10 * 1024 * 1024;

export const ALLOWED_CLINICAL_IMAGE_EXTENSIONS = [
  "jpg",
  "jpeg",
  "png",
  "tif",
  "tiff",
] as const;

export const FUNDUS_IMAGE_TYPE_LABELS: Record<FundusImageType, string> = {
  COLOR_FUNDUS: "Color Fundus",
  RED_FREE_FUNDUS: "Red-Free Fundus",
  STEREO_FUNDUS: "Stereo Fundus",
  OTHER: "Other Fundus",
};

export const OCT_SCAN_TYPE_LABELS: Record<OctScanType, string> = {
  OCT_RNFL: "OCT RNFL",
  OCT_MACULA: "OCT Macula",
  OCT_OPTIC_DISC: "OCT Optic Disc",
  OCT_ANGIOGRAPHY: "OCT Angiography",
  OTHER: "Other OCT",
};

export const VISION_TEST_TYPE_LABELS: Record<VisionTestType, string> = {
  DISTANCE_VISUAL_ACUITY: "Distance Visual Acuity",
  NEAR_VISUAL_ACUITY: "Near Visual Acuity",
  CORRECTED_VISUAL_ACUITY: "Corrected Visual Acuity",
  UNCORRECTED_VISUAL_ACUITY: "Uncorrected Visual Acuity",
  OTHER: "Other Vision Test",
};

export const COMMON_VISUAL_ACUITY_NOTATIONS = [
  "6/6",
  "6/9",
  "6/12",
  "6/18",
  "6/24",
  "6/36",
  "6/60",
  "20/20",
  "20/40",
  "20/200",
] as const;

const ACUITY_REGEX = /^[A-Za-z0-9\s./+\-@]+$/;
const ZERO_DENOM_REGEX = /\/0+(?:\.0+)?(?:\D|$)/;

export function getMediaStatusMeta(status: ClinicalMediaStatus): {
  label: string;
  tone: "amber" | "green" | "neutral";
} {
  switch (status) {
    case "REVIEWED":
      return { label: "Reviewed", tone: "green" };
    case "ARCHIVED":
      return { label: "Archived", tone: "neutral" };
    default:
      return { label: "Uploaded", tone: "amber" };
  }
}

export function getVisionTestStatusMeta(status: VisionTestStatus): {
  label: string;
  tone: "amber" | "green" | "blue";
} {
  switch (status) {
    case "FINALIZED":
      return { label: "Finalized", tone: "green" };
    case "AMENDED":
      return { label: "Amended", tone: "blue" };
    default:
      return { label: "Draft", tone: "amber" };
  }
}

export function validateClinicalImageFile(file: {
  name: string;
  type: string;
  size: number;
}): string | null {
  if (file.size <= 0) {
    return "Selected image file is empty.";
  }
  if (file.size > MAX_CLINICAL_FILE_BYTES) {
    return "Clinical image must not exceed 10 MB.";
  }
  const ext = file.name.includes(".")
    ? file.name.split(".").pop()?.toLowerCase() ?? ""
    : "";
  const validExt = ALLOWED_CLINICAL_IMAGE_EXTENSIONS.includes(
    ext as (typeof ALLOWED_CLINICAL_IMAGE_EXTENSIONS)[number]
  );
  const validMime = [
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/x-tiff",
  ].includes(file.type.toLowerCase());
  if (!validExt || (file.type && !validMime)) {
    return "Only JPG, JPEG, PNG, and TIFF images are supported.";
  }
  return null;
}

export function validateOctReportPdfFile(file: {
  name: string;
  type: string;
  size: number;
}): string | null {
  if (file.size <= 0) {
    return "Selected OCT PDF report is empty.";
  }
  if (file.size > MAX_CLINICAL_FILE_BYTES) {
    return "OCT PDF report must not exceed 10 MB.";
  }
  const ext = file.name.includes(".")
    ? file.name.split(".").pop()?.toLowerCase() ?? ""
    : "";
  if (ext !== "pdf" || (file.type && file.type.toLowerCase() !== "application/pdf")) {
    return "Only valid PDF files are accepted for OCT reports.";
  }
  return null;
}

export function validateVisualAcuityNotation(
  value: string,
  fieldLabel: string
): string | null {
  const cleaned = value.trim();
  if (!cleaned) {
    return null;
  }
  if (!/[A-Za-z0-9]/.test(cleaned) || !ACUITY_REGEX.test(cleaned)) {
    return `${fieldLabel} contains unsupported characters.`;
  }
  if (ZERO_DENOM_REGEX.test(cleaned)) {
    return `${fieldLabel} cannot contain a zero denominator.`;
  }
  return null;
}

export function validateVisionTestInput(input: {
  testDate: string;
  rightEyeResult?: string;
  leftEyeResult?: string;
  rightEyeCorrected?: string;
  leftEyeCorrected?: string;
}): string | null {
  if (!input.testDate.trim()) {
    return "Test date is required.";
  }
  const fields: Array<[string, string | undefined]> = [
    ["Right eye result", input.rightEyeResult],
    ["Left eye result", input.leftEyeResult],
    ["Right eye corrected result", input.rightEyeCorrected],
    ["Left eye corrected result", input.leftEyeCorrected],
  ];
  let hasAnyResult = false;
  for (const [label, raw] of fields) {
    if (raw && raw.trim()) {
      hasAnyResult = true;
      const err = validateVisualAcuityNotation(raw, label);
      if (err) {
        return err;
      }
    }
  }
  if (!hasAnyResult) {
    return "Enter at least one right-eye or left-eye visual acuity measurement.";
  }
  return null;
}
