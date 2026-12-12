export type EncounterType =
  | "INITIAL_CONSULTATION"
  | "FOLLOW_UP"
  | "ROUTINE_EYE_EXAMINATION"
  | "EMERGENCY_CONSULTATION"
  | "OTHER";

export type EncounterStatus = "DRAFT" | "FINALIZED" | "AMENDED";

export type AffectedEye = "RIGHT" | "LEFT" | "BOTH" | "NOT_SPECIFIED";

export type DiagnosisType = "CONFIRMED" | "SUSPECTED" | "DIFFERENTIAL";

export type ClinicalStatus = "ACTIVE" | "RESOLVED" | "UNDER_OBSERVATION";

export interface PatientEyeMedicalHistory {
  id: string;
  patient_user_id: string;
  patient_name: string;
  information_source: string;
  past_eye_conditions: string | null;
  previous_eye_surgeries: string | null;
  family_eye_history: string | null;
  systemic_medical_conditions: string | null;
  current_medications: string | null;
  known_allergies: string | null;
  contact_lens_usage: string | null;
  glasses_usage: string | null;
  smoking_history: string | null;
  additional_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientEyeMedicalHistoryPayload {
  past_eye_conditions?: string | null;
  previous_eye_surgeries?: string | null;
  family_eye_history?: string | null;
  systemic_medical_conditions?: string | null;
  current_medications?: string | null;
  known_allergies?: string | null;
  contact_lens_usage?: string | null;
  glasses_usage?: string | null;
  smoking_history?: string | null;
  additional_notes?: string | null;
}

export interface EyeExaminationRecord {
  id: string;
  encounter_id: string;
  patient_user_id: string;
  doctor_user_id: string;
  doctor_name: string;
  examination_date: string;
  right_eye_findings: string | null;
  left_eye_findings: string | null;
  visual_acuity_right: string | null;
  visual_acuity_left: string | null;
  intraocular_pressure_right: number | null;
  intraocular_pressure_left: number | null;
  anterior_segment_findings: string | null;
  posterior_segment_findings: string | null;
  pupil_findings: string | null;
  eye_movement_findings: string | null;
  other_findings: string | null;
  created_at: string;
  updated_at: string;
}

export interface EyeExaminationCreatePayload {
  examination_date: string;
  right_eye_findings?: string | null;
  left_eye_findings?: string | null;
  visual_acuity_right?: string | null;
  visual_acuity_left?: string | null;
  intraocular_pressure_right?: number | null;
  intraocular_pressure_left?: number | null;
  anterior_segment_findings?: string | null;
  posterior_segment_findings?: string | null;
  pupil_findings?: string | null;
  eye_movement_findings?: string | null;
  other_findings?: string | null;
}

export interface EyeDiagnosisRecord {
  id: string;
  encounter_id: string;
  patient_user_id: string;
  doctor_user_id: string;
  doctor_name: string;
  condition_name: string;
  clinical_description: string | null;
  affected_eye: AffectedEye;
  diagnosis_type: DiagnosisType;
  clinical_status: ClinicalStatus;
  recorded_at: string;
  created_at: string;
  updated_at: string;
}

export interface EyeDiagnosisCreatePayload {
  condition_name: string;
  clinical_description?: string | null;
  affected_eye: AffectedEye;
  diagnosis_type: DiagnosisType;
  clinical_status: ClinicalStatus;
}

export interface EyeMedicalRecordVersion {
  id: string;
  encounter_id: string;
  version_number: number;
  previous_version_id: string | null;
  changed_by_user_id: string;
  changed_by_name: string;
  change_reason: string;
  snapshot_data: Record<string, unknown>;
  created_at: string;
}

export interface EncounterSummary {
  id: string;
  patient_user_id: string;
  patient_name: string;
  doctor_user_id: string;
  doctor_name: string;
  doctor_specialization: string | null;
  doctor_verification_status: string;
  encounter_type: EncounterType;
  visit_date: string;
  chief_complaint: string;
  symptoms_duration: string | null;
  encounter_status: EncounterStatus;
  finalized_at: string | null;
  examinations_count: number;
  diagnoses_count: number;
  versions_count: number;
  created_at: string;
  updated_at: string;
}

export interface EncounterDetail extends EncounterSummary {
  patient_reported_history: string | null;
  clinical_notes: string | null;
  assessment: string | null;
  follow_up_recommendation: string | null;
  examinations: EyeExaminationRecord[];
  diagnoses: EyeDiagnosisRecord[];
  versions: EyeMedicalRecordVersion[];
}

export interface EncounterCreatePayload {
  patient_user_id: string;
  encounter_type: EncounterType;
  visit_date: string;
  chief_complaint: string;
  symptoms_duration?: string | null;
  patient_reported_history?: string | null;
  clinical_notes?: string | null;
  assessment?: string | null;
  follow_up_recommendation?: string | null;
}

export interface EncounterUpdatePayload {
  encounter_type?: EncounterType;
  visit_date?: string;
  chief_complaint?: string;
  symptoms_duration?: string | null;
  patient_reported_history?: string | null;
  clinical_notes?: string | null;
  assessment?: string | null;
  follow_up_recommendation?: string | null;
}

export interface EncounterAmendPayload extends EncounterUpdatePayload {
  change_reason: string;
}

export interface EncounterListData {
  encounters: EncounterSummary[];
  total: number;
}

export interface PatientTimelineEntry {
  encounter_id: string;
  visit_date: string;
  encounter_type: EncounterType;
  encounter_status: EncounterStatus;
  chief_complaint: string;
  doctor_user_id: string;
  doctor_name: string;
  doctor_specialization: string | null;
  doctor_verification_status: string;
  diagnoses_summary: string[];
  examinations_count: number;
  versions_count: number;
  follow_up_recommendation: string | null;
  finalized_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientTimelineData {
  entries: PatientTimelineEntry[];
  total: number;
}

export interface AuthorizedPatientSummary {
  patient_user_id: string;
  patient_name: string;
  patient_email: string;
  consent_id: string;
  granted_scopes: string[];
  granted_at: string;
  expires_at: string | null;
  encounters_count: number;
  last_visit_date: string | null;
  has_eye_history: boolean;
}

export interface AuthorizedPatientListData {
  patients: AuthorizedPatientSummary[];
  total: number;
}

export interface DoctorPatientRecordOverviewData {
  patient_user_id: string;
  patient_name: string;
  patient_email: string;
  consent_id: string;
  granted_scopes: string[];
  expires_at: string | null;
  patient_history: PatientEyeMedicalHistory | null;
  encounters: EncounterSummary[];
}

export interface ExaminationListData {
  encounter_id: string;
  examinations: EyeExaminationRecord[];
  total: number;
}

export interface DiagnosisListData {
  encounter_id: string;
  diagnoses: EyeDiagnosisRecord[];
  total: number;
}

export interface EyeMedicalRecordVersionListData {
  encounter_id: string;
  versions: EyeMedicalRecordVersion[];
  total: number;
}
