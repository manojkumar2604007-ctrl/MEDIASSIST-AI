export type FundusAiProcessingStatus =
  | "PENDING"
  | "PROCESSING"
  | "COMPLETED"
  | "FAILED";

export type FundusAiReviewStatus =
  | "PENDING"
  | "ACCEPTED"
  | "REJECTED"
  | "REQUIRES_FURTHER_REVIEW";

export interface FundusAiCapabilities {
  model_available: boolean;
  model_loaded: boolean;
  weights_cached: boolean;
  local_files_only: boolean;
  model_name: string;
  model_version: string;
  model_task: string;
  architecture: string;
  license_name: string;
  dataset_source: string;
  output_classes: string[];
  preprocessing_version: string;
  input_size: number;
  weight_size_mb: number;
  estimated_ram_mb: number;
  cpu_supported: boolean;
  configured_device: string;
  resolved_device: string;
  cuda_available: boolean;
  execution_mode: string;
  published_metrics_note: string;
  limitations: string[];
  label_notice: string;
  disclaimer: string;
}

export interface FundusAiPrediction {
  id: string;
  analysis_id: string;
  prediction_label: string;
  prediction_score: number | null;
  prediction_metadata: Record<string, unknown> | null;
  classification_notice: string;
  created_at: string;
}

export interface FundusAiReview {
  id: string;
  analysis_id: string;
  reviewer_user_id: string;
  reviewer_name: string;
  review_status: FundusAiReviewStatus;
  reviewer_notes: string | null;
  reviewed_at: string;
  created_at: string;
}

export interface FundusAiAnalysis {
  id: string;
  fundus_image_id: string;
  patient_user_id: string;
  patient_name: string;
  requested_by_user_id: string;
  requested_by_name: string;
  requested_by_role: string;
  eye_side: string;
  image_type: string;
  original_filename: string;
  image_width: number;
  image_height: number;
  image_uploaded_at: string;
  model_name: string;
  model_version: string;
  model_task: string;
  processing_status: FundusAiProcessingStatus;
  preprocessing_version: string;
  device_used: string | null;
  inference_duration_ms: number | null;
  label_notice: string;
  disclaimer_text: string;
  primary_prediction_label: string | null;
  primary_prediction_score: number | null;
  predictions: FundusAiPrediction[];
  reviews: FundusAiReview[];
  current_review_status: FundusAiReviewStatus;
  latest_reviewer_notes: string | null;
  latest_reviewed_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface FundusAiAnalysisListData {
  analyses: FundusAiAnalysis[];
  total: number;
}
