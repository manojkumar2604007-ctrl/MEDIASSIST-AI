import type { AccountStatus, DoctorVerificationStatus } from "@/types/auth";

export type VerificationDocumentType =
  | "medical_registration_certificate"
  | "medical_qualification_certificate"
  | "identity_verification"
  | "supporting_document";

export interface VerificationDocument {
  id: string;
  application_id: string;
  doctor_user_id: string;
  document_type: VerificationDocumentType | string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  uploaded_at: string;
  document_status: string;
  signed_url: string | null;
  signed_url_expires_in: number | null;
}

export interface VerificationApplication {
  id: string;
  doctor_user_id: string;
  application_status: DoctorVerificationStatus | string;
  is_submitted: boolean;
  submitted_at: string;
  reviewed_at: string | null;
  reviewed_by: string | null;
  rejection_reason: string | null;
  admin_notes: string | null;
  resubmission_requested_at: string | null;
  created_at: string;
  updated_at: string;
  documents: VerificationDocument[];
}

export interface DoctorVerificationMeData {
  verification_status: DoctorVerificationStatus;
  current_application: VerificationApplication | null;
  storage_configured: boolean;
}

export interface DoctorVerificationHistoryData {
  applications: VerificationApplication[];
}

export interface AdminVerificationApplicationSummary {
  application_id: string;
  doctor_user_id: string;
  doctor_name: string;
  doctor_email: string;
  specialization: string | null;
  qualification: string | null;
  medical_registration_number: string | null;
  experience_years: number | null;
  application_status: DoctorVerificationStatus | string;
  submitted_at: string;
  reviewed_at: string | null;
  document_count: number;
}

export interface AdminVerificationListData {
  total: number;
  applications: AdminVerificationApplicationSummary[];
}

export interface AdminVerificationDetailData {
  application: VerificationApplication;
  doctor_user_id: string;
  doctor_name: string;
  doctor_email: string;
  account_status: AccountStatus;
  verification_status: DoctorVerificationStatus;
  doctor_profile: {
    professional_title: string | null;
    specialization: string | null;
    sub_specialization: string | null;
    qualification: string | null;
    experience_years: number | null;
    medical_registration_number: string | null;
    clinic_name: string | null;
    clinic_address: string | null;
    phone_number: string | null;
    consultation_mode: string | null;
    profile_completion_percentage: number;
  } | null;
  history: VerificationApplication[];
  storage_configured: boolean;
}

export interface AuditLogItem {
  id: string;
  actor_user_id: string | null;
  actor_email: string | null;
  target_user_id: string | null;
  target_email: string | null;
  event_type: string;
  resource_type: string;
  resource_id: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogListData {
  total: number;
  logs: AuditLogItem[];
}
