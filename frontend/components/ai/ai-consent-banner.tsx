"use client";

import { useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import type { AiConsentStatus } from "@/types/rag-ai";

interface AiConsentBannerProps {
  consent: AiConsentStatus | null;
  busy?: boolean;
  onEnable: () => Promise<void>;
  onRevoke: () => Promise<void>;
}

export function AiConsentBanner({
  consent,
  busy = false,
  onEnable,
  onRevoke,
}: AiConsentBannerProps) {
  const [confirmRevoke, setConfirmRevoke] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);

  const enabled = Boolean(consent?.is_enabled);

  return (
    <Card
      className={
        enabled
          ? "border-emerald-200 bg-emerald-50/40"
          : "border-amber-200 bg-amber-50/60"
      }
    >
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            {enabled ? (
              <ShieldCheck
                className="h-5 w-5 text-emerald-700"
                aria-hidden="true"
              />
            ) : (
              <ShieldAlert
                className="h-5 w-5 text-amber-700"
                aria-hidden="true"
              />
            )}
            <CardTitle className="text-base text-[#0f2b4c]">
              AI Processing Consent ({enabled ? "Enabled" : "Disabled"})
            </CardTitle>
          </div>
          <Badge tone={enabled ? "green" : "amber"}>
            Policy {consent?.policy_version ?? "v1.0"}
          </Badge>
        </div>
        <CardDescription>
          Independent patient-controlled opt-in permission for Gemini AI
          record summarization. Separate from clinician record-sharing consent.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-3 text-xs text-slate-700">
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Patient-authorized clinical summaries may be processed via the
            configured Google Gemini API strictly for informational explanations.
          </li>
          <li>
            AI responses can make mistakes, are <strong>not</strong> medical
            diagnoses or prescriptions, and must be reviewed with an eye-care
            clinician.
          </li>
          <li>
            You may revoke AI processing permission at any time without deleting
            your clinical medical records.
          </li>
        </ul>

        {enabled ? (
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span className="text-slate-600">
              Enabled:{" "}
              {consent?.enabled_at
                ? new Date(consent.enabled_at).toLocaleString()
                : "Active"}
            </span>
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => setConfirmRevoke(true)}
            >
              Revoke AI Permission
            </Button>
          </div>
        ) : (
          <div className="space-y-2.5 pt-1">
            <label className="flex items-start gap-2 rounded-xl border border-amber-200 bg-white/80 p-3">
              <input
                type="checkbox"
                checked={acknowledged}
                onChange={(e) => setAcknowledged(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300"
              />
              <span>
                I acknowledge that Gemini AI is an informational assistant only,
                may contain mistakes, does not replace ophthalmologist judgment,
                and I explicitly enable AI processing for my authorized records.
              </span>
            </label>
            <Button
              size="sm"
              disabled={busy || !acknowledged}
              onClick={async () => {
                await onEnable();
                setAcknowledged(false);
              }}
            >
              Enable AI Processing Consent
            </Button>
          </div>
        )}
      </CardContent>

      <ConfirmDialog
        open={confirmRevoke}
        title="Revoke AI Processing Permission?"
        description="Revoking AI permission immediately blocks future patient-specific AI assistant requests. All existing clinical records and documents remain intact."
        confirmLabel="Revoke AI Permission"
        loading={busy}
        onCancel={() => setConfirmRevoke(false)}
        onConfirm={async () => {
          await onRevoke();
          setConfirmRevoke(false);
        }}
      />
    </Card>
  );
}
