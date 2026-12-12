import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  PatientProfile,
  PatientProfileUpsertPayload,
  ProfileCompletionSummary,
} from "@/types/profile";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getMyPatientProfile(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<PatientProfile>> {
  return authorizedRequest<PatientProfile>("/patients/me", { method: "GET" });
}

export async function createPatientProfile(
  authorizedRequest: AuthorizedRequestFn,
  payload: PatientProfileUpsertPayload
): Promise<ApiResult<PatientProfile>> {
  return authorizedRequest<PatientProfile>("/patients/profile", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateMyPatientProfile(
  authorizedRequest: AuthorizedRequestFn,
  payload: PatientProfileUpsertPayload
): Promise<ApiResult<PatientProfile>> {
  return authorizedRequest<PatientProfile>("/patients/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getMyPatientCompletion(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<ProfileCompletionSummary>> {
  return authorizedRequest<ProfileCompletionSummary>("/patients/me/completion", {
    method: "GET",
  });
}
