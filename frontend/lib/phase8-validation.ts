import type { RagSourceType } from "@/types/rag-ai";

export const SUGGESTED_AI_QUESTIONS = [
  "Summarize my latest eye examination.",
  "Explain my OCT report.",
  "Show my previous vision test records.",
  "Compare my finalized examination records.",
  "What information is available in my uploaded eye-care documents?",
] as const;

export const RAG_SOURCE_TYPE_LABELS: Record<RagSourceType, string> = {
  MEDICAL_DOCUMENT: "Medical Document",
  CLINICAL_ENCOUNTER: "Clinical Encounter",
  EYE_EXAMINATION: "Eye Examination",
  DIAGNOSIS: "Clinician Diagnosis",
  VISION_TEST: "Vision Test",
  OCT_REPORT: "OCT Report",
  FUNDUS_REPORT: "Fundus Report",
};

export function validateAiQuestionInput(question: string): string | null {
  const cleaned = question.trim();
  if (cleaned.length < 2) {
    return "Enter a question of at least 2 characters.";
  }
  if (cleaned.length > 2000) {
    return "Question must not exceed 2,000 characters.";
  }
  return null;
}

export function validateConversationTitle(title: string): string | null {
  const cleaned = title.trim();
  if (cleaned.length < 2) {
    return "Conversation title must be at least 2 characters.";
  }
  if (cleaned.length > 255) {
    return "Conversation title must not exceed 255 characters.";
  }
  return null;
}
