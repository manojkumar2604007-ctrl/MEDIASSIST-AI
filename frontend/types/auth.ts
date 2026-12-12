export type UserRole = "patient" | "doctor" | "admin";

export type AccountStatus = "active" | "suspended" | "disabled";

export type DoctorVerificationStatus =
  | "pending"
  | "under_review"
  | "verified"
  | "rejected"
  | "resubmission_required";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  account_status: AccountStatus;
  is_active: boolean;
  verification_status: DoctorVerificationStatus | null;
  created_at: string;
  updated_at: string;
  last_login_at: string | null;
}

export interface AuthTokenData {
  user: AuthUser;
  access_token: string;
  token_type: string;
  expires_in: number;
  csrf_token: string;
}

export interface PatientRegisterData {
  user: AuthUser;
}

export interface DoctorRegisterData {
  user: AuthUser;
  verification_status: DoctorVerificationStatus;
}

export interface CsrfTokenData {
  csrf_token: string;
}

export interface SessionItem {
  id: string;
  family_id: string;
  created_at: string;
  last_used_at: string | null;
  expires_at: string;
  is_current: boolean;
}

export interface SessionListData {
  sessions: SessionItem[];
}

export interface RoleAccessTestData {
  user_id: string;
  email: string;
  role: UserRole;
  account_status: AccountStatus;
  verification_status: DoctorVerificationStatus | null;
  access_scope: string;
}
