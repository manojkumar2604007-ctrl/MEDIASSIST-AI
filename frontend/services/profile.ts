import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type { ProfileImageData } from "@/types/profile";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getMyProfileImage(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<ProfileImageData>> {
  return authorizedRequest<ProfileImageData>("/profiles/me/image", {
    method: "GET",
  });
}

export async function uploadMyProfileImage(
  authorizedRequest: AuthorizedRequestFn,
  file: File
): Promise<ApiResult<ProfileImageData>> {
  const formData = new FormData();
  formData.append("file", file);

  return authorizedRequest<ProfileImageData>("/profiles/me/image", {
    method: "POST",
    body: formData,
  });
}

export async function deleteMyProfileImage(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<ProfileImageData>> {
  return authorizedRequest<ProfileImageData>("/profiles/me/image", {
    method: "DELETE",
  });
}
