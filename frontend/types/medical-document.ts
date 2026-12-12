export type DocumentType =
  | "EYE_EXAMINATION_REPORT"
  | "OCT_REPORT"
  | "FUNDUS_REPORT"
  | "VISUAL_ACUITY_REPORT"
  | "PRESCRIPTION_DOCUMENT"
  | "DISCHARGE_SUMMARY"
  | "MEDICAL_HISTORY_DOCUMENT"
  | "LAB_REPORT"
  | "OTHER";

export type DocumentStatus =
  | "UPLOADED"
  | "PROCESSING"
  | "PROCESSED"
  | "REVIEW_REQUIRED"
  | "REVIEWED"
  | "PROCESSING_FAILED"
  | "ARCHIVED";

export type OcrJobStatus =
  | "QUEUED"
  | "PROCESSING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type ExtractionMethod =
  | "PDF_TEXT_EXTRACTION"
  | "TESSERACT_OCR"
  | "MIXED";

export type FieldReviewStatus =
  | "PENDING"
  | "ACCEPTED"
  | "CORRECTED"
  | "REJECTED";

export interface DocumentOcrJob {
  id: string;
  document_id: string;
  processing_status: OcrJobStatus;
  processing_engine: string;
  processing_started_at: string | null;
  processing_completed_at: string | null;
  processing_duration_ms: number | null;
  retry_count: number;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentExtractedPage {
  id: string;
  document_id: string;
  ocr_job_id: string;
  page_number: number;
  extracted_text: string;
  extraction_method: ExtractionMethod;
  confidence_score: number | null;
  language: string;
  created_at: string;
}

export interface DocumentExtractedField {
  id: string;
  document_id: string;
  field_name: string;
  extracted_value: string;
  source_page: number;
  extraction_method: ExtractionMethod;
  confidence_score: number | null;
  review_status: FieldReviewStatus;
  reviewed_by_user_id: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  corrected_value: string | null;
  created_at: string;
  updated_at: string;
}

export interface MedicalDocumentSummary {
  id: string;
  patient_user_id: string;
  patient_name: string;
  uploaded_by_user_id: string;
  uploaded_by_name: string;
  uploaded_by_role: string;
  encounter_id: string | null;
  document_type: DocumentType;
  document_title: string;
  description: string | null;
  original_filename: string;
  mime_type: string;
  file_size: number;
  page_count: number | null;
  document_status: DocumentStatus;
  review_notes: string | null;
  reviewed_by_user_id: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  uploaded_at: string;
  updated_at: string;
  archived_at: string | null;
  latest_ocr_job: DocumentOcrJob | null;
  extracted_fields_count: number;
  pending_fields_count: number;
}

export interface MedicalDocumentDetail extends MedicalDocumentSummary {
  ocr_jobs: DocumentOcrJob[];
  extracted_pages: DocumentExtractedPage[];
  extracted_fields: DocumentExtractedField[];
}

export interface MedicalDocumentListData {
  documents: MedicalDocumentSummary[];
  total: number;
}

export interface DocumentDownloadUrlData {
  document_id: string;
  signed_url: string;
  expires_in_seconds: number;
  mime_type: string;
  original_filename: string;
}

export interface DocumentOcrCapabilityData {
  tesseract_available: boolean;
  tesseract_version: string | null;
  installed_languages: string[];
  digital_pdf_extraction_available: boolean;
  message: string;
}
