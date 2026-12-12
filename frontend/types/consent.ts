export type ConsentScope =
  | "EYE_MEDICAL_RECORDS"
  | "FUNDUS_IMAGES"
  | "OCT_REPORTS"
  | "VISION_TESTS"
  | "PRESCRIPTIONS";

export type ConsentStatus = "active" | "revoked" | "expired";

export interface VerifiedDoctorDirectoryItem {
  doctor_user_id: string;
  full_name: string;
  professional_title: string | null;
  specialization: string | null;
  sub_specialization: string | null;
  qualification: string | null;
  experience_years: number | null;
  clinic_name: string | null;
  consultation_mode: string | null;
  languages_spoken: string[] | null;
  verification_status: string;
}

export interface VerifiedDoctorDirectoryData {
  doctors: VerifiedDoctorDirectoryItem[];
}

export interface PatientConsent {
  id: string;
  patient_user_id: string;
  doctor_user_id: string;
  doctor_name: string;
  doctor_specialization: string | null;
  doctor_clinic_name: string | null;
  consent_status: ConsentStatus | string;
  access_scopes: ConsentScope[];
  purpose: string | null;
  granted_at: string;
  expires_at: string | null;
  revoked_at: string | null;
  revocation_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientConsentListData {
  consents: PatientConsent[];
}

export interface DoctorConsentViewItem {
  consent_id: string;
  patient_user_id: string;
  patient_reference: string;
  consent_status: ConsentStatus | string;
  access_scopes: ConsentScope[];
  purpose: string | null;
  granted_at: string;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface DoctorConsentListData {
  consents: DoctorConsentViewItem[];
}
