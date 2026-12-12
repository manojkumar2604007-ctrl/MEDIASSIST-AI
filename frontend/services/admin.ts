import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type { UserRole } from "@/types/auth";
import type { AdminUserDetailData, AdminUserListData } from "@/types/profile";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function listAdminUsers(
  authorizedRequest: AuthorizedRequestFn,
  params: { search?: string; role?: UserRole | ""; limit?: number; offset?: number } = {}
): Promise<ApiResult<AdminUserListData>> {
  const query = new URLSearchParams();
  if (params.search?.trim()) {
    query.set("search", params.search.trim());
  }
  if (params.role) {
    query.set("role", params.role);
  }
  if (params.limit) {
    query.set("limit", String(params.limit));
  }
  if (params.offset) {
    query.set("offset", String(params.offset));
  }
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<AdminUserListData>(`/admin/users${suffix}`, {
    method: "GET",
  });
}

export async function getAdminUserDetail(
  authorizedRequest: AuthorizedRequestFn,
  userId: string
): Promise<ApiResult<AdminUserDetailData>> {
  return authorizedRequest<AdminUserDetailData>(
    `/admin/users/${encodeURIComponent(userId)}`,
    { method: "GET" }
  );
}
