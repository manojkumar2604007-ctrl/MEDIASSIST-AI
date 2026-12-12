import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type { DoctorVerificationStatus } from "@/types/auth";
import type {
  AdminVerificationDetailData,
  AdminVerificationListData,
  DoctorVerificationHistoryData,
  DoctorVerificationMeData,
  VerificationApplication,
  VerificationDocument,
  VerificationDocumentType,
} from "@/types/verification";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getMyVerificationStatus(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<DoctorVerificationMeData>> {
  return authorizedRequest<DoctorVerificationMeData>("/verification/doctor/me", {
    method: "GET",
  });
}

export async function getMyVerificationHistory(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<DoctorVerificationHistoryData>> {
  return authorizedRequest<DoctorVerificationHistoryData>(
    "/verification/doctor/me/history",
    { method: "GET" }
  );
}

export async function uploadVerificationDocument(
  authorizedRequest: AuthorizedRequestFn,
  documentType: VerificationDocumentType,
  file: File
): Promise<ApiResult<VerificationDocument>> {
  const formData = new FormData();
  formData.append("document_type", documentType);
  formData.append("file", file);

  return authorizedRequest<VerificationDocument>(
    "/verification/doctor/me/documents",
    {
      method: "POST",
      body: formData,
    }
  );
}

export async function submitVerificationApplication(
  authorizedRequest: AuthorizedRequestFn,
  notes?: string
): Promise<ApiResult<VerificationApplication>> {
  return authorizedRequest<VerificationApplication>(
    "/verification/doctor/submit",
    {
      method: "POST",
      body: JSON.stringify(notes ? { notes } : {}),
    }
  );
}

export async function getDoctorVerificationDocumentUrl(
  authorizedRequest: AuthorizedRequestFn,
  documentId: string
): Promise<ApiResult<{ document_id: string; signed_url: string; expires_in: number }>> {
  return authorizedRequest(
    `/verification/doctor/me/documents/${encodeURIComponent(documentId)}/url`,
    { method: "GET" }
  );
}

// Admin Verification Endpoints
export async function listAdminVerifications(
  authorizedRequest: AuthorizedRequestFn,
  params: { status?: DoctorVerificationStatus | ""; search?: string } = {}
): Promise<ApiResult<AdminVerificationListData>> {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.search?.trim()) query.set("search", params.search.trim());
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<AdminVerificationListData>(
    `/admin/verifications/doctors${suffix}`,
    { method: "GET" }
  );
}

export async function getAdminVerificationDetail(
  authorizedRequest: AuthorizedRequestFn,
  applicationId: string
): Promise<ApiResult<AdminVerificationDetailData>> {
  return authorizedRequest<AdminVerificationDetailData>(
    `/admin/verifications/doctors/${encodeURIComponent(applicationId)}`,
    { method: "GET" }
  );
}

export async function getAdminVerificationDocumentUrl(
  authorizedRequest: AuthorizedRequestFn,
  applicationId: string,
  documentId: string
): Promise<ApiResult<{ document_id: string; signed_url: string; expires_in: number }>> {
  return authorizedRequest(
    `/admin/verifications/doctors/${encodeURIComponent(applicationId)}/documents/${encodeURIComponent(documentId)}/url`,
    { method: "GET" }
  );
}

export async function startAdminVerificationReview(
  authorizedRequest: AuthorizedRequestFn,
  applicationId: string
): Promise<ApiResult<VerificationApplication>> {
  return authorizedRequest<VerificationApplication>(
    `/admin/verifications/doctors/${encodeURIComponent(applicationId)}/review`,
    { method: "POST" }
  );
}

export async function approveAdminVerification(
  authorizedRequest: AuthorizedRequestFn,
  applicationId: string,
  adminNotes?: string
): Promise<ApiResult<VerificationApplication>> {
  return authorizedRequest<VerificationApplication>(
    `/admin/verifications/doctors/${encodeURIComponent(applicationId)}/approve`,
    {
      method: "POST",
      body: JSON.stringify(adminNotes ? { admin_notes: adminNotes } : {}),
    }
  );
}

export async function rejectAdminVerification(
  authorizedRequest: AuthorizedRequestFn,
  applicationId: string,
  payload: { reason: string; admin_notes?: string }
): Promise<ApiResult<VerificationApplication>> {
  return authorizedRequest<VerificationApplication>(
    `/admin/verifications/doctors/${encodeURIComponent(applicationId)}/reject`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function requestAdminVerificationResubmission(
  authorizedRequest: AuthorizedRequestFn,
  applicationId: string,
  payload: { reason: string; admin_notes?: string }
): Promise<ApiResult<VerificationApplication>> {
  return authorizedRequest<VerificationApplication>(
    `/admin/verifications/doctors/${encodeURIComponent(applicationId)}/request-resubmission`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}
