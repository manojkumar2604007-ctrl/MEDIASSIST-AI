import type {
  AccountStatus,
  DoctorVerificationStatus,
  UserRole,
} from "@/types/auth";

export type GenderOption =
  | "female"
  | "male"
  | "non_binary"
  | "other"
  | "prefer_not_to_say";

export type ConsultationMode = "in_person" | "teleconsultation" | "hybrid";

export interface ProfileCompletionSummary {
  completion_percentage: number;
  completed_fields: string[];
  missing_fields: string[];
}

export interface PatientProfile {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  account_status: AccountStatus;
  date_of_birth: string | null;
  gender: GenderOption | null;
  phone_number: string | null;
  alternate_phone: string | null;
  address_line_1: string | null;
  address_line_2: string | null;
  city: string | null;
  state: string | null;
  postal_code: string | null;
  country: string | null;
  has_profile_image: boolean;
  profile_image_url: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  preferred_language: string | null;
  profile_completion_percentage: number;
  completion: ProfileCompletionSummary;
  created_at: string;
  updated_at: string;
}

export interface PatientProfileUpsertPayload {
  full_name?: string | null;
  date_of_birth?: string | null;
  gender?: GenderOption | null;
  phone_number?: string | null;
  alternate_phone?: string | null;
  address_line_1?: string | null;
  address_line_2?: string | null;
  city?: string | null;
  state?: string | null;
  postal_code?: string | null;
  country?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  preferred_language?: string | null;
}

export interface DoctorProfile {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  account_status: AccountStatus;
  verification_status: DoctorVerificationStatus;
  professional_title: string | null;
  specialization: string | null;
  sub_specialization: string | null;
  qualification: string | null;
  experience_years: number | null;
  medical_registration_number: string | null;
  clinic_name: string | null;
  clinic_address: string | null;
  phone_number: string | null;
  consultation_fee: string | number | null;
  consultation_mode: ConsultationMode | null;
  has_profile_image: boolean;
  profile_image_url: string | null;
  professional_bio: string | null;
  languages_spoken: string[] | null;
  profile_completion_percentage: number;
  completion: ProfileCompletionSummary;
  created_at: string;
  updated_at: string;
}

export interface DoctorProfileUpsertPayload {
  full_name?: string | null;
  professional_title?: string | null;
  specialization?: string | null;
  sub_specialization?: string | null;
  qualification?: string | null;
  experience_years?: number | null;
  medical_registration_number?: string | null;
  clinic_name?: string | null;
  clinic_address?: string | null;
  phone_number?: string | null;
  consultation_fee?: number | null;
  consultation_mode?: ConsultationMode | null;
  professional_bio?: string | null;
  languages_spoken?: string[] | null;
}

export interface ProfileImageData {
  has_image: boolean;
  signed_url: string | null;
  expires_in: number | null;
  storage_configured: boolean;
  completion: ProfileCompletionSummary | null;
}

export interface AdminUserSummary {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  account_status: AccountStatus;
  is_active: boolean;
  profile_exists: boolean;
  profile_completion_percentage: number;
  verification_status: DoctorVerificationStatus | null;
  specialization: string | null;
  created_at: string;
  last_login_at: string | null;
}

export interface AdminUserListData {
  total: number;
  users: AdminUserSummary[];
}

export interface AdminUserDetailData {
  user: AdminUserSummary;
  patient_profile: PatientProfile | null;
  doctor_profile: DoctorProfile | null;
}
