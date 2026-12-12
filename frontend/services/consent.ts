import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  ConsentScope,
  DoctorConsentListData,
  PatientConsent,
  PatientConsentListData,
  VerifiedDoctorDirectoryData,
} from "@/types/consent";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function listVerifiedDoctorsDirectory(
  authorizedRequest: AuthorizedRequestFn,
  params: { search?: string; specialization?: string } = {}
): Promise<ApiResult<VerifiedDoctorDirectoryData>> {
  const query = new URLSearchParams();
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.specialization) query.set("specialization", params.specialization);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<VerifiedDoctorDirectoryData>(
    `/consents/doctors/directory${suffix}`,
    { method: "GET" }
  );
}

export async function grantPatientConsent(
  authorizedRequest: AuthorizedRequestFn,
  payload: {
    doctor_user_id: string;
    access_scopes: ConsentScope[];
    purpose?: string | null;
    expires_at?: string | null;
  }
): Promise<ApiResult<PatientConsent>> {
  return authorizedRequest<PatientConsent>("/consents", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listMyConsents(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<PatientConsentListData>> {
  return authorizedRequest<PatientConsentListData>("/consents/me", {
    method: "GET",
  });
}

export async function revokeMyConsent(
  authorizedRequest: AuthorizedRequestFn,
  consentId: string,
  revocationReason?: string
): Promise<ApiResult<PatientConsent>> {
  return authorizedRequest<PatientConsent>(
    `/consents/me/${encodeURIComponent(consentId)}/revoke`,
    {
      method: "POST",
      body: JSON.stringify(
        revocationReason ? { revocation_reason: revocationReason } : {}
      ),
    }
  );
}

export async function listDoctorReceivedConsents(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<DoctorConsentListData>> {
  return authorizedRequest<DoctorConsentListData>("/consents/doctor/me", {
    method: "GET",
  });
}
