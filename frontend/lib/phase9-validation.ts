import type {
  FundusAiProcessingStatus,
  FundusAiReviewStatus,
} from "../types/fundus-ai";

export const FUNDUS_AI_LABEL_NOTICE =
  "AI MODEL PREDICTION – NOT A CONFIRMED DIAGNOSIS";

export const FUNDUS_AI_MEDICAL_DISCLAIMER =
  "AI-generated fundus analysis is an unverified model prediction intended for clinician support and educational use. It is not a confirmed diagnosis and must not be used as a substitute for professional ophthalmological assessment.";

export function getFundusProcessingStatusMeta(
  status: FundusAiProcessingStatus
): { label: string; tone: "amber" | "blue" | "green" | "red" } {
  switch (status) {
    case "COMPLETED":
      return { label: "Completed", tone: "green" };
    case "PROCESSING":
      return { label: "Processing", tone: "blue" };
    case "FAILED":
      return { label: "Failed", tone: "red" };
    default:
      return { label: "Pending", tone: "amber" };
  }
}

export function getFundusReviewStatusMeta(
  status: FundusAiReviewStatus
): { label: string; tone: "amber" | "green" | "red" | "blue" } {
  switch (status) {
    case "ACCEPTED":
      return { label: "Clinician Accepted", tone: "green" };
    case "REJECTED":
      return { label: "Clinician Rejected", tone: "red" };
    case "REQUIRES_FURTHER_REVIEW":
      return { label: "Further Review Needed", tone: "blue" };
    default:
      return { label: "Pending Clinician Review", tone: "amber" };
  }
}

export function validateFundusAiReviewInput(
  reviewStatus: FundusAiReviewStatus,
  notes: string
): string | null {
  const trimmed = notes.trim();
  if (
    (reviewStatus === "REJECTED" ||
      reviewStatus === "REQUIRES_FURTHER_REVIEW") &&
    !trimmed
  ) {
    return "Clinician notes are required when rejecting a prediction or requesting further review.";
  }
  if (trimmed.length > 2000) {
    return "Clinician notes cannot exceed 2000 characters.";
  }
  return null;
}

export function formatPredictionScorePercent(score: number | null): string {
  if (score === null || Number.isNaN(score)) {
    return "N/A";
  }
  return `${(score * 100).toFixed(1)}%`;
}
