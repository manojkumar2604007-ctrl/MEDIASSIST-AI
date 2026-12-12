"use client";

import { useCallback, useEffect, useState } from "react";

import { checkBackendHealth, getApiBaseUrl } from "@/services/api";
import type { ApiV1HealthData, ConnectionErrorKind } from "@/types/api";

export type HealthCheckState = "checking" | "connected" | "error";

export interface UseBackendHealthReturn {
  state: HealthCheckState;
  healthData: ApiV1HealthData | null;
  statusMessage: string;
  errorKind: ConnectionErrorKind | null;
  lastCheckedAt: string | null;
  apiBaseUrl: string;
  refresh: () => Promise<void>;
}

export function useBackendHealth(): UseBackendHealthReturn {
  const [state, setState] = useState<HealthCheckState>("checking");
  const [healthData, setHealthData] = useState<ApiV1HealthData | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>(
    "Checking FastAPI backend availability..."
  );
  const [errorKind, setErrorKind] = useState<ConnectionErrorKind | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);

  const apiBaseUrl = getApiBaseUrl();

  const refresh = useCallback(async () => {
    setState("checking");
    setErrorKind(null);
    setStatusMessage("Checking FastAPI backend availability...");

    const result = await checkBackendHealth();
    setLastCheckedAt(new Date().toLocaleTimeString());

    if (result.ok && result.data) {
      setState("connected");
      setHealthData(result.data);
      setStatusMessage(
        result.message || "Connected to MediAssist AI backend service."
      );
      return;
    }

    setState("error");
    setHealthData(null);
    setErrorKind(result.errorKind ?? "unavailable");
    setStatusMessage(
      result.errorMessage || "Backend service is currently unavailable."
    );
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return {
    state,
    healthData,
    statusMessage,
    errorKind,
    lastCheckedAt,
    apiBaseUrl,
    refresh,
  };
}
