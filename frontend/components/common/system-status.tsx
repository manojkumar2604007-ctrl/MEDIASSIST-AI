"use client";

import {
  AlertCircle,
  CheckCircle2,
  Database,
  Loader2,
  RefreshCw,
  Server,
  WifiOff,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useBackendHealth } from "@/hooks/use-backend-health";

export function SystemStatusCard() {
  const {
    state,
    healthData,
    statusMessage,
    errorKind,
    lastCheckedAt,
    apiBaseUrl,
    refresh,
  } = useBackendHealth();

  const isConnected = state === "connected" && healthData !== null;
  const isChecking = state === "checking";

  const dbStatus = healthData?.database;
  const dbTone = !dbStatus
    ? "neutral"
    : dbStatus.connected
      ? "green"
      : dbStatus.configured
        ? "red"
        : "amber";

  return (
    <Card className="border-sky-100 bg-white/95 shadow-md shadow-sky-950/5">
      <CardHeader className="flex flex-row items-start justify-between gap-4 pb-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Server className="h-4 w-4 text-[#0f3460]" aria-hidden="true" />
            <CardTitle className="text-base">Platform Connectivity Status</CardTitle>
          </div>
          <p className="text-xs text-slate-500">
            Live check against <code className="rounded bg-slate-100 px-1.5 py-0.5">{apiBaseUrl}/health</code>
          </p>
        </div>

        {isChecking ? (
          <Badge tone="blue">
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            Checking
          </Badge>
        ) : isConnected ? (
          <Badge tone="green">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Connected
          </Badge>
        ) : (
          <Badge tone="red">
            {errorKind === "network" || errorKind === "unavailable" ? (
              <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {errorKind === "timeout" ? "Timed Out" : "Unavailable"}
          </Badge>
        )}
      </CardHeader>

      <CardContent className="space-y-4">
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            isConnected
              ? "border-emerald-200 bg-emerald-50/70 text-emerald-950"
              : isChecking
                ? "border-sky-200 bg-sky-50/70 text-sky-950"
                : "border-rose-200 bg-rose-50/70 text-rose-950"
          }`}
        >
          <p className="font-medium">{statusMessage}</p>
          {!isConnected && !isChecking ? (
            <p className="mt-1 text-xs text-rose-800/90">
              Start the FastAPI backend with{" "}
              <code className="rounded bg-white/80 px-1.5 py-0.5 font-mono">
                uvicorn app.main:app --reload
              </code>{" "}
              and verify <code className="rounded bg-white/80 px-1.5 py-0.5 font-mono">NEXT_PUBLIC_API_URL</code>.
            </p>
          ) : null}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3">
            <div className="text-xs font-medium text-slate-500">Backend API</div>
            <div className="mt-1 flex items-center justify-between">
              <span className="text-sm font-semibold text-[#0f2b4c]">
                {healthData ? `${healthData.service} (${healthData.api_version})` : "FastAPI v1"}
              </span>
              <span className="text-xs text-slate-500">
                {healthData ? `v${healthData.app_version}` : "Offline"}
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-1">
                <Database className="h-3.5 w-3.5 text-sky-700" aria-hidden="true" />
                Supabase PostgreSQL
              </span>
              <Badge tone={dbTone} className="px-2 py-0 text-[11px]">
                {dbStatus ? dbStatus.status.replace("_", " ") : "unknown"}
              </Badge>
            </div>
            <p className="mt-1 line-clamp-2 text-xs text-slate-600">
              {dbStatus
                ? dbStatus.detail
                : "Database readiness is reported once backend responds."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <span className="text-xs text-slate-500">
            {lastCheckedAt ? `Last checked at ${lastCheckedAt}` : "Checking on mount..."}
          </span>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void refresh()}
            disabled={isChecking}
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${isChecking ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Recheck Connection
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
