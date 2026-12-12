import type { AuthContextValue } from "@/context/auth-context";
import type { ApiResult } from "@/types/api";
import type {
  AiCapabilities,
  AiChatExchange,
  AiConsentStatus,
  AiConversationDetail,
  AiConversationListData,
  AiConversationSummary,
  RagIndexStatus,
  RagIndexingJob,
} from "@/types/rag-ai";

type AuthorizedRequestFn = AuthContextValue["authorizedRequest"];

export async function getAiCapabilities(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<AiCapabilities>> {
  return authorizedRequest<AiCapabilities>("/ai/capabilities", {
    method: "GET",
  });
}

// Patient AI Consent
export async function getMyAiConsent(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<AiConsentStatus>> {
  return authorizedRequest<AiConsentStatus>("/ai/consent/me", {
    method: "GET",
  });
}

export async function enableMyAiConsent(
  authorizedRequest: AuthorizedRequestFn,
  policyVersion = "v1.0"
): Promise<ApiResult<AiConsentStatus>> {
  return authorizedRequest<AiConsentStatus>("/ai/consent/enable", {
    method: "POST",
    body: JSON.stringify({ acknowledged: true, policy_version: policyVersion }),
  });
}

export async function revokeMyAiConsent(
  authorizedRequest: AuthorizedRequestFn,
  revocationReason?: string
): Promise<ApiResult<AiConsentStatus>> {
  return authorizedRequest<AiConsentStatus>("/ai/consent/revoke", {
    method: "POST",
    body: JSON.stringify(
      revocationReason?.trim()
        ? { revocation_reason: revocationReason.trim() }
        : {}
    ),
  });
}

// RAG Indexing
export async function getPatientRagIndexStatus(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string
): Promise<ApiResult<RagIndexStatus>> {
  return authorizedRequest<RagIndexStatus>(
    `/ai/index/status/${patientUserId}`,
    { method: "GET" }
  );
}

export async function indexPatientRecordsForRag(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string
): Promise<ApiResult<RagIndexingJob>> {
  return authorizedRequest<RagIndexingJob>(
    `/ai/index/patient-records/${patientUserId}`,
    { method: "POST" }
  );
}

export async function rebuildPatientRagIndex(
  authorizedRequest: AuthorizedRequestFn,
  patientUserId: string
): Promise<ApiResult<RagIndexingJob>> {
  return authorizedRequest<RagIndexingJob>(
    `/ai/index/rebuild/${patientUserId}`,
    { method: "POST" }
  );
}

// Conversations & Chat
export async function listAiConversations(
  authorizedRequest: AuthorizedRequestFn
): Promise<ApiResult<AiConversationListData>> {
  return authorizedRequest<AiConversationListData>("/ai/conversations", {
    method: "GET",
  });
}

export async function createAiConversation(
  authorizedRequest: AuthorizedRequestFn,
  input: { patientUserId?: string; conversationTitle?: string } = {}
): Promise<ApiResult<AiConversationSummary>> {
  return authorizedRequest<AiConversationSummary>("/ai/conversations", {
    method: "POST",
    body: JSON.stringify({
      ...(input.patientUserId ? { patient_user_id: input.patientUserId } : {}),
      ...(input.conversationTitle
        ? { conversation_title: input.conversationTitle }
        : {}),
    }),
  });
}

export async function getAiConversationDetail(
  authorizedRequest: AuthorizedRequestFn,
  conversationId: string
): Promise<ApiResult<AiConversationDetail>> {
  return authorizedRequest<AiConversationDetail>(
    `/ai/conversations/${conversationId}`,
    { method: "GET" }
  );
}

export async function renameAiConversation(
  authorizedRequest: AuthorizedRequestFn,
  conversationId: string,
  conversationTitle: string
): Promise<ApiResult<AiConversationSummary>> {
  return authorizedRequest<AiConversationSummary>(
    `/ai/conversations/${conversationId}`,
    {
      method: "PATCH",
      body: JSON.stringify({ conversation_title: conversationTitle }),
    }
  );
}

export async function archiveAiConversation(
  authorizedRequest: AuthorizedRequestFn,
  conversationId: string
): Promise<ApiResult<AiConversationSummary>> {
  return authorizedRequest<AiConversationSummary>(
    `/ai/conversations/${conversationId}`,
    { method: "DELETE" }
  );
}

export async function sendAiChatMessage(
  authorizedRequest: AuthorizedRequestFn,
  conversationId: string,
  messageContent: string
): Promise<ApiResult<AiChatExchange>> {
  return authorizedRequest<AiChatExchange>(
    `/ai/conversations/${conversationId}/messages`,
    {
      method: "POST",
      body: JSON.stringify({ message_content: messageContent }),
    }
  );
}
