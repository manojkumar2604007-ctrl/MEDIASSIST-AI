import type {
  ApiResponse,
  ApiResult,
  ApiV1HealthData,
  ConnectionErrorKind,
  SystemInfoData,
} from "@/types/api";

const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";
const DEFAULT_TIMEOUT_MS = 8000;

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (!configured) {
    return DEFAULT_API_BASE_URL;
  }
  return configured.replace(/\/+$/, "");
}

function classifyFetchError(error: unknown, timeoutMs: number): {
  kind: ConnectionErrorKind;
  message: string;
} {
  if (error instanceof DOMException && error.name === "AbortError") {
    return {
      kind: "timeout",
      message: `Request timed out after ${Math.round(timeoutMs / 1000)}s. Backend did not respond in time.`,
    };
  }

  if (error instanceof TypeError) {
    return {
      kind: "network",
      message:
        "Unable to reach the MediAssist AI backend. Ensure the FastAPI server is running and CORS allows this origin.",
    };
  }

  if (error instanceof Error) {
    return {
      kind: "unknown",
      message: error.message || "Unexpected error while communicating with backend.",
    };
  }

  return {
    kind: "unknown",
    message: "Unknown connection error while communicating with backend.",
  };
}

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
  accessToken?: string | null;
  csrfToken?: string | null;
}

export async function apiRequest<T>(
  endpoint: string,
  options: ApiRequestOptions = {}
): Promise<ApiResult<T>> {
  const {
    timeoutMs = DEFAULT_TIMEOUT_MS,
    headers,
    accessToken,
    csrfToken,
    ...fetchOptions
  } = options;
  const baseUrl = getApiBaseUrl();
  const normalizedPath = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${baseUrl}${normalizedPath}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const isFormDataBody =
    typeof FormData !== "undefined" && fetchOptions.body instanceof FormData;

  const mergedHeaders: Record<string, string> = {
    Accept: "application/json",
    ...(isFormDataBody ? {} : { "Content-Type": "application/json" }),
  };

  if (headers) {
    const incoming = new Headers(headers);
    incoming.forEach((value, key) => {
      mergedHeaders[key] = value;
    });
  }

  if (accessToken) {
    mergedHeaders.Authorization = `Bearer ${accessToken}`;
  }
  if (csrfToken) {
    mergedHeaders["X-CSRF-Token"] = csrfToken;
  }

  try {
    const response = await fetch(url, {
      ...fetchOptions,
      headers: mergedHeaders,
      cache: "no-store",
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = `Backend returned HTTP ${response.status}.`;
      try {
        const errorJson = (await response.json()) as {
          error?: {
            message?: string;
            details?: Array<{ msg?: string; loc?: Array<string | number> }>;
          };
          detail?: string;
        };
        if (errorJson?.error?.details && errorJson.error.details.length > 0) {
          const first = errorJson.error.details[0];
          if (first?.msg) {
            detail = first.msg.replace(/^Value error,\s*/i, "");
          } else if (errorJson.error.message) {
            detail = errorJson.error.message;
          }
        } else if (errorJson?.error?.message) {
          detail = errorJson.error.message;
        } else if (errorJson?.detail) {
          detail = errorJson.detail;
        }
      } catch {
        // Ignore JSON parse errors on non-JSON error responses
      }

      const kind: ConnectionErrorKind =
        response.status >= 500 ? "unavailable" : "http";

      return {
        ok: false,
        errorKind: kind,
        errorMessage: detail,
        statusCode: response.status,
      };
    }

    const payload = (await response.json()) as ApiResponse<T>;
    return {
      ok: true,
      data: payload.data,
      message: payload.message,
      statusCode: response.status,
    };
  } catch (error) {
    const classified = classifyFetchError(error, timeoutMs);
    return {
      ok: false,
      errorKind: classified.kind,
      errorMessage: classified.message,
    };
  } finally {
    clearTimeout(timer);
  }
}

export async function checkBackendHealth(
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<ApiResult<ApiV1HealthData>> {
  return apiRequest<ApiV1HealthData>("/health", {
    method: "GET",
    timeoutMs,
  });
}

export async function fetchSystemInfo(
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<ApiResult<SystemInfoData>> {
  return apiRequest<SystemInfoData>("/system/info", {
    method: "GET",
    timeoutMs,
  });
}
