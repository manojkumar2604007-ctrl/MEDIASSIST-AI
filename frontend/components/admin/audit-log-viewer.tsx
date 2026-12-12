"use client";

import { useCallback, useEffect, useState } from "react";
import { ClipboardList, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { listAdminAuditLogs } from "@/services/audit";
import type { AuditLogItem } from "@/types/verification";

const AUDIT_EVENT_OPTIONS = [
  "",
  "doctor_application_submitted",
  "verification_review_started",
  "verification_approved",
  "verification_rejected",
  "verification_resubmission_requested",
  "verification_document_uploaded",
  "consent_granted",
  "consent_revoked",
  "consent_expired",
  "unauthorized_consent_access_attempt",
];

export function AuditLogViewer() {
  const { authorizedRequest } = useAuth();

  const [eventType, setEventType] = useState("");
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadLogs = useCallback(
    async (filterEvent = eventType) => {
      setLoading(true);
      setErrorMsg(null);
      const res = await listAdminAuditLogs(authorizedRequest, {
        event_type: filterEvent || undefined,
        limit: 100,
      });
      if (res.ok && res.data) {
        setLogs(res.data.logs);
        setTotal(res.data.total);
      } else {
        setErrorMsg(res.errorMessage || "Unable to load audit logs.");
      }
      setLoading(false);
    },
    [authorizedRequest, eventType]
  );

  useEffect(() => {
    void loadLogs("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <Card className="border-sky-100">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <ClipboardList className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
              Security Audit Logs ({total})
            </CardTitle>
            <CardDescription>
              Immutable append-only trail for doctor verification and patient consent
              events.
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={eventType}
              onChange={(e) => {
                const next = e.target.value;
                setEventType(next);
                void loadLogs(next);
              }}
              aria-label="Filter audit event type"
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm"
            >
              <option value="">All event types</option>
              {AUDIT_EVENT_OPTIONS.filter(Boolean).map((ev) => (
                <option key={ev} value={ev}>
                  {ev}
                </option>
              ))}
            </select>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void loadLogs(eventType)}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {errorMsg ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
            {errorMsg}
          </div>
        ) : loading ? (
          <div className="h-40 animate-pulse rounded-xl bg-slate-100" />
        ) : logs.length === 0 ? (
          <p className="py-8 text-center text-sm text-slate-500">
            No audit events recorded for this filter.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-200/80">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Event</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Target</th>
                  <th className="px-4 py-3">Resource</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {logs.map((entry) => (
                  <tr key={entry.id} className="hover:bg-sky-50/30">
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-500">
                      {new Date(entry.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge
                        tone={
                          entry.event_type.includes("rejected") ||
                          entry.event_type.includes("unauthorized") ||
                          entry.event_type.includes("revoked")
                            ? "red"
                            : entry.event_type.includes("approved") ||
                                entry.event_type.includes("granted")
                              ? "green"
                              : "blue"
                        }
                      >
                        {entry.event_type}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">
                      {entry.actor_email || entry.actor_user_id || "System"}
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">
                      {entry.target_email || entry.target_user_id || "—"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-600">
                      {entry.resource_type}
                      {entry.resource_id ? ` (${entry.resource_id.slice(0, 8)})` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
