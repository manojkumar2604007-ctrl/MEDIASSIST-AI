import type {
  DocumentStatus,
  DocumentType,
  FieldReviewStatus,
} from "@/types/medical-document";

export const MAX_MEDICAL_DOCUMENT_BYTES = 15 * 1024 * 1024;
export const ALLOWED_MEDICAL_DOCUMENT_EXTENSIONS = [
  "pdf",
  "jpg",
  "jpeg",
  "png",
  "tif",
  "tiff",
] as const;

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  EYE_EXAMINATION_REPORT: "Eye Examination Report",
  OCT_REPORT: "OCT Report",
  FUNDUS_REPORT: "Fundus Report",
  VISUAL_ACUITY_REPORT: "Visual Acuity Report",
  PRESCRIPTION_DOCUMENT: "Prescription Document",
  DISCHARGE_SUMMARY: "Discharge Summary",
  MEDICAL_HISTORY_DOCUMENT: "Medical History Document",
  LAB_REPORT: "Lab Report",
  OTHER: "Other Document",
};

export function getDocumentStatusMeta(status: DocumentStatus): {
  label: string;
  tone: "amber" | "green" | "blue" | "red" | "neutral";
} {
  switch (status) {
    case "REVIEWED":
      return { label: "Reviewed", tone: "green" };
    case "REVIEW_REQUIRED":
      return { label: "Review Required", tone: "amber" };
    case "PROCESSED":
      return { label: "Processed", tone: "blue" };
    case "PROCESSING":
      return { label: "Processing", tone: "blue" };
    case "PROCESSING_FAILED":
      return { label: "Processing Failed", tone: "red" };
    case "ARCHIVED":
      return { label: "Archived", tone: "neutral" };
    default:
      return { label: "Uploaded", tone: "neutral" };
  }
}

export function getFieldReviewStatusMeta(status: FieldReviewStatus): {
  label: string;
  tone: "amber" | "green" | "blue" | "red";
} {
  switch (status) {
    case "ACCEPTED":
      return { label: "Accepted", tone: "green" };
    case "CORRECTED":
      return { label: "Corrected", tone: "blue" };
    case "REJECTED":
      return { label: "Rejected", tone: "red" };
    default:
      return { label: "Pending Review", tone: "amber" };
  }
}

export function formatExtractedFieldName(fieldName: string): string {
  return fieldName
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function validateMedicalDocumentFile(file: {
  name: string;
  type: string;
  size: number;
}): string | null {
  if (file.size <= 0) {
    return "Selected medical document is empty.";
  }
  if (file.size > MAX_MEDICAL_DOCUMENT_BYTES) {
    return "Medical document must not exceed 15 MB.";
  }
  const ext = file.name.includes(".")
    ? file.name.split(".").pop()?.toLowerCase() ?? ""
    : "";
  const validExt = ALLOWED_MEDICAL_DOCUMENT_EXTENSIONS.includes(
    ext as (typeof ALLOWED_MEDICAL_DOCUMENT_EXTENSIONS)[number]
  );
  const validMime = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/x-tiff",
  ].includes(file.type.toLowerCase());
  if (!validExt || (file.type && !validMime)) {
    return "Only PDF, JPG, JPEG, PNG, and TIFF medical documents are supported.";
  }
  return null;
}

export function validateFieldCorrectionInput(value: string): string | null {
  if (!value.trim()) {
    return "Corrected value cannot be empty.";
  }
  return null;
}
