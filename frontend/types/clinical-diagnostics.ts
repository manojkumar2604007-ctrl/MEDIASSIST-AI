import type { AffectedEye } from "@/types/medical-record";

export type FundusImageType =
  | "COLOR_FUNDUS"
  | "RED_FREE_FUNDUS"
  | "STEREO_FUNDUS"
  | "OTHER";

export type ClinicalMediaStatus = "UPLOADED" | "REVIEWED" | "ARCHIVED";

export type OctScanType =
  | "OCT_RNFL"
  | "OCT_MACULA"
  | "OCT_OPTIC_DISC"
  | "OCT_ANGIOGRAPHY"
  | "OTHER";

export type VisionTestType =
  | "DISTANCE_VISUAL_ACUITY"
  | "NEAR_VISUAL_ACUITY"
  | "CORRECTED_VISUAL_ACUITY"
  | "UNCORRECTED_VISUAL_ACUITY"
  | "OTHER";

export type VisionTestStatus = "DRAFT" | "FINALIZED" | "AMENDED";

export interface FundusImage {
  id: string;
  patient_user_id: string;
  patient_name: string;
  uploaded_by_user_id: string;
  uploaded_by_name: string;
  uploaded_by_role: string;
  encounter_id: string | null;
  eye_side: AffectedEye;
  image_type: FundusImageType;
  original_filename: string;
  mime_type: string;
  file_size: number;
  image_width: number;
  image_height: number;
  captured_at: string | null;
  uploaded_at: string;
  image_description: string | null;
  clinician_notes: string | null;
  clinician_notes_by_user_id: string | null;
  clinician_notes_author_name: string | null;
  clinician_notes_updated_at: string | null;
  record_status: ClinicalMediaStatus;
  created_at: string;
  updated_at: string;
}

export interface FundusImageListData {
  images: FundusImage[];
  total: number;
}

export interface SignedClinicalFileUrlData {
  record_id: string;
  signed_url: string;
  expires_in_seconds: number;
  mime_type: string;
  original_filename: string;
}

export interface OctRecord {
  id: string;
  patient_user_id: string;
  patient_name: string;
  uploaded_by_user_id: string;
  uploaded_by_name: string;
  uploaded_by_role: string;
  encounter_id: string | null;
  eye_side: AffectedEye;
  scan_type: OctScanType;
  scan_date: string;
  device_manufacturer: string | null;
  device_model: string | null;
  original_filename: string;
  mime_type: string;
  file_size: number;
  has_report: boolean;
  report_original_filename: string | null;
  report_mime_type: string | null;
  report_file_size: number | null;
  clinician_observations: string | null;
  clinician_observations_by_user_id: string | null;
  clinician_observations_author_name: string | null;
  clinician_observations_updated_at: string | null;
  record_status: ClinicalMediaStatus;
  created_at: string;
  updated_at: string;
}

export interface OctRecordListData {
  records: OctRecord[];
  total: number;
}

export interface VisionTestRecord {
  id: string;
  patient_user_id: string;
  patient_name: string;
  recorded_by_user_id: string;
  recorded_by_name: string;
  encounter_id: string | null;
  test_type: VisionTestType;
  test_date: string;
  right_eye_result: string | null;
  left_eye_result: string | null;
  right_eye_corrected_result: string | null;
  left_eye_corrected_result: string | null;
  right_eye_method: string | null;
  left_eye_method: string | null;
  right_eye_notes: string | null;
  left_eye_notes: string | null;
  test_conditions: string | null;
  clinician_notes: string | null;
  record_status: VisionTestStatus;
  created_at: string;
  updated_at: string;
}

export interface VisionTestCreatePayload {
  patient_user_id: string;
  encounter_id?: string | null;
  test_type: VisionTestType;
  test_date: string;
  right_eye_result?: string | null;
  left_eye_result?: string | null;
  right_eye_corrected_result?: string | null;
  left_eye_corrected_result?: string | null;
  right_eye_method?: string | null;
  left_eye_method?: string | null;
  right_eye_notes?: string | null;
  left_eye_notes?: string | null;
  test_conditions?: string | null;
  clinician_notes?: string | null;
}

export interface VisionTestUpdatePayload {
  test_type?: VisionTestType;
  test_date?: string;
  right_eye_result?: string | null;
  left_eye_result?: string | null;
  right_eye_corrected_result?: string | null;
  left_eye_corrected_result?: string | null;
  right_eye_method?: string | null;
  left_eye_method?: string | null;
  right_eye_notes?: string | null;
  left_eye_notes?: string | null;
  test_conditions?: string | null;
  clinician_notes?: string | null;
}

export interface VisionTestListData {
  tests: VisionTestRecord[];
  total: number;
}

export interface ScopedConsentedPatientItem {
  patient_user_id: string;
  patient_name: string;
  patient_email: string;
  consent_id: string;
  granted_scopes: string[];
  granted_at: string;
  expires_at: string | null;
}

export interface ScopedConsentedPatientListData {
  patients: ScopedConsentedPatientItem[];
  total: number;
}
