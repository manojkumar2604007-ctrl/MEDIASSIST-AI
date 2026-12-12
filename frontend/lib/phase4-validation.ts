import type { DoctorVerificationStatus } from "@/types/auth";
import type { ConsentScope } from "@/types/consent";
import type { VerificationDocumentType } from "@/types/verification";

export const MAX_VERIFICATION_DOC_BYTES = 5 * 1024 * 1024;
export const ALLOWED_VERIFICATION_DOC_MIME_TYPES = [
  "application/pdf",
  "image/jpeg",
  "image/png",
] as const;

export const CONSENT_SCOPE_OPTIONS: Array<{
  value: ConsentScope;
  label: string;
  description: string;
}> = [
  {
    value: "EYE_MEDICAL_RECORDS",
    label: "Eye Medical Records",
    description: "Longitudinal ophthalmic charts and clinical notes",
  },
  {
    value: "FUNDUS_IMAGES",
    label: "Fundus & Retinal Images",
    description: "Retinal photographs and optic disc imagery",
  },
  {
    value: "OCT_REPORTS",
    label: "OCT Scans & Reports",
    description: "Macular and RNFL Optical Coherence Tomography reports",
  },
  {
    value: "VISION_TESTS",
    label: "Vision Test History",
    description: "Visual acuity, refraction, and visual field measurements",
  },
  {
    value: "PRESCRIPTIONS",
    label: "Prescriptions",
    description: "Optical and ophthalmic medication prescriptions",
  },
];

export const DOCUMENT_TYPE_LABELS: Record<VerificationDocumentType, string> = {
  medical_registration_certificate: "Medical Registration Certificate",
  medical_qualification_certificate: "Medical Qualification Certificate",
  identity_verification: "Identity Verification Document",
  supporting_document: "Additional Supporting Document",
};

export function validateVerificationDocumentFile(file: {
  size: number;
  type: string;
  name: string;
}): string | null {
  if (file.size <= 0) {
    return "Selected document file is empty.";
  }
  if (file.size > MAX_VERIFICATION_DOC_BYTES) {
    return "Verification document must not exceed 5 MB.";
  }
  const ext = file.name.includes(".")
    ? file.name.split(".").pop()?.toLowerCase() ?? ""
    : "";
  const validExt = ["pdf", "jpg", "jpeg", "png"].includes(ext);
  const validMime = ALLOWED_VERIFICATION_DOC_MIME_TYPES.includes(
    file.type as (typeof ALLOWED_VERIFICATION_DOC_MIME_TYPES)[number]
  );
  if (!validMime && !validExt) {
    return "Only PDF, JPG, JPEG, and PNG documents are supported.";
  }
  return null;
}

export function validateConsentGrantInput(input: {
  doctorUserId: string;
  scopes: ConsentScope[];
  expiresAt: string;
  confirmed: boolean;
}): string | null {
  if (!input.doctorUserId) {
    return "Please select a verified doctor.";
  }
  if (input.scopes.length === 0) {
    return "Select at least one record access scope.";
  }
  if (input.expiresAt) {
    const parsed = new Date(input.expiresAt);
    if (Number.isNaN(parsed.getTime()) || parsed <= new Date()) {
      return "Consent expiry date must be in the future.";
    }
  }
  if (!input.confirmed) {
    return "Please confirm explicit consent before granting access.";
  }
  return null;
}

export function getVerificationStatusMeta(status: DoctorVerificationStatus | string): {
  label: string;
  tone: "green" | "amber" | "red" | "blue" | "neutral";
} {
  switch (status) {
    case "verified":
      return { label: "Verified", tone: "green" };
    case "under_review":
      return { label: "Under Review", tone: "blue" };
    case "resubmission_required":
      return { label: "Resubmission Required", tone: "amber" };
    case "rejected":
      return { label: "Rejected", tone: "red" };
    case "pending":
    default:
      return { label: "Pending", tone: "amber" };
  }
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
