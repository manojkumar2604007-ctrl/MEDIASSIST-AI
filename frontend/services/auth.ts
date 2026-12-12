import { apiRequest } from "@/services/api";
import type { ApiResult } from "@/types/api";
import type {
  AuthTokenData,
  AuthUser,
  CsrfTokenData,
  DoctorRegisterData,
  PatientRegisterData,
  RoleAccessTestData,
  SessionListData,
  UserRole,
} from "@/types/auth";

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  confirm_password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
  confirm_new_password: string;
}

export async function getCsrfToken(): Promise<ApiResult<CsrfTokenData>> {
  return apiRequest<CsrfTokenData>("/auth/csrf", {
    method: "GET",
    credentials: "include",
  });
}

export async function registerPatientRequest(
  payload: RegisterPayload
): Promise<ApiResult<PatientRegisterData>> {
  return apiRequest<PatientRegisterData>("/auth/register/patient", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function registerDoctorRequest(
  payload: RegisterPayload
): Promise<ApiResult<DoctorRegisterData>> {
  return apiRequest<DoctorRegisterData>("/auth/register/doctor", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginRequest(
  payload: LoginPayload
): Promise<ApiResult<AuthTokenData>> {
  return apiRequest<AuthTokenData>("/auth/login", {
    method: "POST",
    credentials: "include",
    body: JSON.stringify(payload),
  });
}

export async function refreshSessionRequest(
  csrfToken: string
): Promise<ApiResult<AuthTokenData>> {
  return apiRequest<AuthTokenData>("/auth/refresh", {
    method: "POST",
    credentials: "include",
    csrfToken,
  });
}

export async function logoutRequest(
  csrfToken: string | null
): Promise<ApiResult<{ logged_out: boolean }>> {
  return apiRequest<{ logged_out: boolean }>("/auth/logout", {
    method: "POST",
    credentials: "include",
    csrfToken,
  });
}

export async function fetchCurrentUser(
  accessToken: string
): Promise<ApiResult<AuthUser>> {
  return apiRequest<AuthUser>("/auth/me", {
    method: "GET",
    accessToken,
  });
}

export async function fetchActiveSessions(
  accessToken: string
): Promise<ApiResult<SessionListData>> {
  return apiRequest<SessionListData>("/auth/sessions", {
    method: "GET",
    credentials: "include",
    accessToken,
  });
}

export async function revokeUserSession(
  sessionId: string,
  accessToken: string
): Promise<ApiResult<{ revoked_session_id: string }>> {
  return apiRequest<{ revoked_session_id: string }>(
    `/auth/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: "DELETE",
      credentials: "include",
      accessToken,
    }
  );
}

export async function changeUserPassword(
  payload: ChangePasswordPayload,
  accessToken: string
): Promise<ApiResult<{ relogin_required: boolean }>> {
  return apiRequest<{ relogin_required: boolean }>("/auth/change-password", {
    method: "POST",
    credentials: "include",
    accessToken,
    body: JSON.stringify(payload),
  });
}

export async function verifyRoleAccess(
  role: UserRole,
  accessToken: string
): Promise<ApiResult<RoleAccessTestData>> {
  return apiRequest<RoleAccessTestData>(`/${role}/test-access`, {
    method: "GET",
    accessToken,
  });
}
