import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  DoctorProfile,
  DoctorProfileUpsertPayload,
  ProfileCompletionSummary,
} from "@/types/profile";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getMyDoctorProfile(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<DoctorProfile>> {
  return authorizedRequest<DoctorProfile>("/doctors/me", { method: "GET" });
}

export async function createDoctorProfile(
  authorizedRequest: AuthorizedRequestFn,
  payload: DoctorProfileUpsertPayload
): Promise<ApiResult<DoctorProfile>> {
  return authorizedRequest<DoctorProfile>("/doctors/profile", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateMyDoctorProfile(
  authorizedRequest: AuthorizedRequestFn,
  payload: DoctorProfileUpsertPayload
): Promise<ApiResult<DoctorProfile>> {
  return authorizedRequest<DoctorProfile>("/doctors/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getMyDoctorCompletion(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<ProfileCompletionSummary>> {
  return authorizedRequest<ProfileCompletionSummary>("/doctors/me/completion", {
    method: "GET",
  });
}
