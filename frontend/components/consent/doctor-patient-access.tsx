"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldCheck, Users } from "lucide-react";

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
import { listDoctorReceivedConsents } from "@/services/consent";
import type { DoctorConsentViewItem } from "@/types/consent";

export function DoctorPatientAccessPanel() {
  const { authorizedRequest } = useAuth();

  const [consents, setConsents] = useState<DoctorConsentViewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadConsents = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    const res = await listDoctorReceivedConsents(authorizedRequest);
    if (res.ok && res.data) {
      setConsents(res.data.consents);
    } else {
      setErrorMsg(res.errorMessage || "Unable to load patient consent grants.");
    }
    setLoading(false);
  }, [authorizedRequest]);

  useEffect(() => {
    void loadConsents();
  }, [loadConsents]);

  return (
    <Card className="border-sky-100">
      <CardHeader className="flex flex-wrap flex-row items-start justify-between gap-4">
        <div>
          <CardTitle className="flex items-center gap-2 text-base">
            <Users className="h-5 w-5 text-[#0f3460]" aria-hidden="true" />
            Patient Access &amp; Consent Grants ({consents.length})
          </CardTitle>
          <CardDescription>
            Patients who have granted or previously granted record-sharing consent to your
            verified clinician account. Clinical eye records unlock in Phase 5.
          </CardDescription>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={() => void loadConsents()}
          disabled={loading}
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Refresh
        </Button>
      </CardHeader>

      <CardContent>
        {errorMsg ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
            {errorMsg}
          </div>
        ) : loading ? (
          <div className="h-36 animate-pulse rounded-xl bg-slate-100" />
        ) : consents.length === 0 ? (
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-6 text-center text-sm text-slate-600">
            No patient consent grants have been issued to your account yet. Patients must
            explicitly grant consent after your clinician verification is approved.
          </div>
        ) : (
          <div className="space-y-3">
            {consents.map((item) => (
              <div
                key={item.consent_id}
                className="rounded-xl border border-slate-200/80 bg-white p-4 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <ShieldCheck
                      className="h-4 w-4 text-emerald-600"
                      aria-hidden="true"
                    />
                    <span className="font-semibold text-[#0f2b4c]">
                      {item.patient_reference}
                    </span>
                  </div>
                  <Badge
                    tone={
                      item.consent_status === "active"
                        ? "green"
                        : item.consent_status === "revoked"
                          ? "red"
                          : "amber"
                    }
                  >
                    {item.consent_status.toUpperCase()}
                  </Badge>
                </div>

                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {item.access_scopes.map((scope) => (
                    <span
                      key={scope}
                      className="rounded-md border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-900"
                    >
                      {scope}
                    </span>
                  ))}
                </div>

                <p className="mt-2 text-xs text-slate-500">
                  Granted {new Date(item.granted_at).toLocaleString()}
                  {item.expires_at
                    ? ` · Expires ${new Date(item.expires_at).toLocaleString()}`
                    : " · No expiry"}
                  {item.revoked_at
                    ? ` · Revoked ${new Date(item.revoked_at).toLocaleString()}`
                    : ""}
                </p>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
