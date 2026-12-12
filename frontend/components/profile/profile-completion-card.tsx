import { CheckCircle2, CircleDashed } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { formatFieldLabel } from "@/lib/profile-validation";
import type { ProfileCompletionSummary } from "@/types/profile";

interface ProfileCompletionCardProps {
  completion: ProfileCompletionSummary;
  subtitle?: string;
}

export function ProfileCompletionCard({
  completion,
  subtitle = "Calculated dynamically from your saved account and profile details.",
}: ProfileCompletionCardProps) {
  const pct = completion.completion_percentage;
  const tone = pct >= 80 ? "green" : pct >= 40 ? "blue" : "amber";

  return (
    <Card className="border-sky-100">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="text-base">Profile Completion</CardTitle>
          <Badge tone={tone}>{pct}% Complete</Badge>
        </div>
        <CardDescription>{subtitle}</CardDescription>
      </CardHeader>

      <CardContent className="space-y-4">
        <div
          className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100"
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className="h-full rounded-full bg-gradient-to-r from-[#0f3460] to-sky-500 transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">
              Completed ({completion.completed_fields.length})
            </p>
            <div className="flex flex-wrap gap-1.5">
              {completion.completed_fields.map((field) => (
                <span
                  key={field}
                  className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs text-emerald-800"
                >
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  {formatFieldLabel(field)}
                </span>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Remaining ({completion.missing_fields.length})
            </p>
            {completion.missing_fields.length === 0 ? (
              <p className="text-xs text-emerald-700">All profile fields completed.</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {completion.missing_fields.map((field) => (
                  <span
                    key={field}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs text-slate-600"
                  >
                    <CircleDashed className="h-3 w-3" aria-hidden="true" />
                    {formatFieldLabel(field)}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
