import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type { AuditLogListData } from "@/types/verification";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function listAdminAuditLogs(
  authorizedRequest: AuthorizedRequestFn,
  params: { event_type?: string; resource_type?: string; limit?: number } = {}
): Promise<ApiResult<AuditLogListData>> {
  const query = new URLSearchParams();
  if (params.event_type) query.set("event_type", params.event_type);
  if (params.resource_type) query.set("resource_type", params.resource_type);
  if (params.limit) query.set("limit", String(params.limit));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return authorizedRequest<AuditLogListData>(`/admin/audit-logs${suffix}`, {
    method: "GET",
  });
}
