export type RagSourceType =
  | "MEDICAL_DOCUMENT"
  | "CLINICAL_ENCOUNTER"
  | "EYE_EXAMINATION"
  | "DIAGNOSIS"
  | "VISION_TEST"
  | "OCT_REPORT"
  | "FUNDUS_REPORT";

export type ConversationStatus = "ACTIVE" | "ARCHIVED";
export type AiMessageRole = "USER" | "ASSISTANT";
export type AiResponseStatus = "COMPLETED" | "FAILED" | "BLOCKED";
export type RagIndexingStatus = "QUEUED" | "PROCESSING" | "COMPLETED" | "FAILED";

export interface AiConsentStatus {
  patient_user_id: string;
  is_enabled: boolean;
  policy_version: string;
  enabled_at: string | null;
  revoked_at: string | null;
  revocation_reason: string | null;
  updated_at: string | null;
}

export interface AiCapabilities {
  gemini_configured: boolean;
  gemini_model_configured: boolean;
  embedding_model_name: string;
  embedding_dimension: number;
  database_dialect: string;
  pgvector_supported: boolean;
  message: string;
}

export interface RagIndexingJob {
  id: string;
  patient_user_id: string;
  triggered_by_user_id: string;
  target_scope: string;
  target_record_id: string | null;
  job_status: RagIndexingStatus;
  documents_indexed: number;
  chunks_created: number;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface RagIndexStatus {
  patient_user_id: string;
  ai_consent_enabled: boolean;
  indexed_sources_count: number;
  active_chunks_count: number;
  source_type_counts: Record<string, number>;
  recent_jobs: RagIndexingJob[];
}

export interface AiMessageSource {
  id: string;
  chunk_id: string;
  source_document_id: string | null;
  source_type: RagSourceType;
  source_title: string;
  page_number: number | null;
  relevance_score: number;
  source_date: string | null;
  created_at: string;
}

export interface AiMessage {
  id: string;
  conversation_id: string;
  role: AiMessageRole;
  message_content: string;
  response_status: AiResponseStatus;
  sources: AiMessageSource[];
  created_at: string;
}

export interface AiConversationSummary {
  id: string;
  user_id: string;
  patient_user_id: string | null;
  patient_name: string | null;
  conversation_title: string;
  conversation_status: ConversationStatus;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface AiConversationDetail extends AiConversationSummary {
  messages: AiMessage[];
}

export interface AiConversationListData {
  conversations: AiConversationSummary[];
  total: number;
}

export interface AiChatExchange {
  conversation_id: string;
  user_message: AiMessage;
  assistant_message: AiMessage;
  retrieved_chunks_count: number;
}
