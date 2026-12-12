export interface DatabaseHealthStatus {
  configured: boolean;
  connected: boolean;
  status: "healthy" | "unhealthy" | "not_configured" | "unavailable" | string;
  driver: string | null;
  pgvector_available: boolean | null;
  detail: string;
}

export interface ApiV1HealthData {
  status: "healthy" | "degraded" | string;
  api_version: string;
  service: string;
  app_version: string;
  database: DatabaseHealthStatus;
}

export interface AiSlotInfo {
  slot: string;
  provider: string;
  purpose: string;
}

export interface SystemInfoData {
  app_name: string;
  app_version: string;
  environment: string;
  api_prefix: string;
  docs_enabled: boolean;
  cors_origins: string[];
  integrations: {
    database_configured: boolean;
    supabase_configured: boolean;
    gemini_configured: boolean;
    secret_key_configured: boolean;
  };
  ai_slots: AiSlotInfo[];
  database: DatabaseHealthStatus;
}

export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T;
  timestamp: string;
}

export type ConnectionErrorKind =
  | "timeout"
  | "network"
  | "unavailable"
  | "http"
  | "unknown";

export interface ApiResult<T> {
  ok: boolean;
  data?: T;
  message?: string;
  errorKind?: ConnectionErrorKind;
  errorMessage?: string;
  statusCode?: number;
}
