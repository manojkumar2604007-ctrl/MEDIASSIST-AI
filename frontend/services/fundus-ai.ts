import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  FundusAiAnalysis,
  FundusAiAnalysisListData,
  FundusAiCapabilities,
  FundusAiReviewStatus,
} from "@/types/fundus-ai";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getFundusAiCapabilities(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<FundusAiCapabilities>> {
  return authorizedRequest<FundusAiCapabilities>("/fundus-ai/capabilities", {
    method: "GET",
  });
}

export async function analyzeFundusImage(
  authorizedRequest: AuthorizedRequestFn,
  imageId: string
): Promise<ApiResult<FundusAiAnalysis>> {
  return authorizedRequest<FundusAiAnalysis>(
    `/fundus-ai/images/${imageId}/analyze`,
    {
      method: "POST",
    }
  );
}

export async function listFundusImageAnalyses(
  authorizedRequest: AuthorizedRequestFn,
  imageId: string
): Promise<ApiResult<FundusAiAnalysisListData>> {
  return authorizedRequest<FundusAiAnalysisListData>(
    `/fundus-ai/images/${imageId}/analyses`,
    {
      method: "GET",
    }
  );
}

export async function getFundusAiAnalysisDetail(
  authorizedRequest: AuthorizedRequestFn,
  analysisId: string
): Promise<ApiResult<FundusAiAnalysis>> {
  return authorizedRequest<FundusAiAnalysis>(
    `/fundus-ai/analyses/${analysisId}`,
    {
      method: "GET",
    }
  );
}

export async function submitFundusAiReview(
  authorizedRequest: AuthorizedRequestFn,
  analysisId: string,
  payload: {
    review_status: FundusAiReviewStatus;
    reviewer_notes?: string;
  }
): Promise<ApiResult<FundusAiAnalysis>> {
  return authorizedRequest<FundusAiAnalysis>(
    `/fundus-ai/analyses/${analysisId}/review`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function getPatientFundusAiHistory(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<FundusAiAnalysisListData>> {
  return authorizedRequest<FundusAiAnalysisListData>(
    "/fundus-ai/patient/me/history",
    {
      method: "GET",
    }
  );
}

export async function getDoctorPatientFundusAiHistory(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string
): Promise<ApiResult<FundusAiAnalysisListData>> {
  return authorizedRequest<FundusAiAnalysisListData>(
    `/fundus-ai/doctor/patients/${patientUserId}/history`,
    {
      method: "GET",
    }
  );
}
