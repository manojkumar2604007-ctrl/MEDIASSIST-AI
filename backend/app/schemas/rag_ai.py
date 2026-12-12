from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.rag_ai import (
    AiMessageRole,
    AiResponseStatus,
    ConversationStatus,
    RagIndexingStatus,
    RagSourceType,
)


def _clean_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class AiConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    patient_user_id: UUID
    is_enabled: bool
    policy_version: str
    enabled_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None
    updated_at: Optional[datetime] = None


class AiConsentEnableRequest(BaseModel):
    acknowledged: bool = True
    policy_version: str = Field(default="v1.0", max_length=32)


class AiConsentRevokeRequest(BaseModel):
    revocation_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("revocation_reason")
    @classmethod
    def clean_reason(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class AiCapabilitiesResponse(BaseModel):
    gemini_configured: bool
    gemini_model_configured: bool
    embedding_model_name: str
    embedding_dimension: int
    database_dialect: str
    pgvector_supported: bool
    message: str


class RagIndexingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_user_id: UUID
    triggered_by_user_id: UUID
    target_scope: str
    target_record_id: Optional[str] = None
    job_status: RagIndexingStatus
    documents_indexed: int
    chunks_created: int
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class RagIndexStatusResponse(BaseModel):
    patient_user_id: UUID
    ai_consent_enabled: bool
    indexed_sources_count: int
    active_chunks_count: int
    source_type_counts: dict[str, int]
    recent_jobs: list[RagIndexingJobResponse]


class ConversationCreateRequest(BaseModel):
    patient_user_id: Optional[UUID] = None
    conversation_title: Optional[str] = Field(default=None, min_length=1, max_length=255)

    @field_validator("conversation_title")
    @classmethod
    def clean_title(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class ConversationRenameRequest(BaseModel):
    conversation_title: str = Field(..., min_length=2, max_length=255)

    @field_validator("conversation_title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Conversation title must be at least 2 characters.")
        return cleaned


class AiMessageSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chunk_id: UUID
    source_document_id: Optional[UUID] = None
    source_type: RagSourceType
    source_title: str
    page_number: Optional[int] = None
    relevance_score: float
    source_date: Optional[str] = None
    created_at: datetime


class AiMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: AiMessageRole
    message_content: str
    response_status: AiResponseStatus
    sources: list[AiMessageSourceResponse] = Field(default_factory=list)
    created_at: datetime


class AiConversationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    patient_user_id: Optional[UUID] = None
    patient_name: Optional[str] = None
    conversation_title: str
    conversation_status: ConversationStatus
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class AiConversationDetailResponse(AiConversationSummaryResponse):
    messages: list[AiMessageResponse] = Field(default_factory=list)


class AiConversationListData(BaseModel):
    conversations: list[AiConversationSummaryResponse]
    total: int


class AiMessageListData(BaseModel):
    conversation_id: UUID
    messages: list[AiMessageResponse]
    total: int


class AiMessageCreateRequest(BaseModel):
    message_content: str = Field(..., min_length=2, max_length=2000)

    @field_validator("message_content")
    @classmethod
    def clean_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Question must be at least 2 characters.")
        return cleaned


class AiChatExchangeResponse(BaseModel):
    conversation_id: UUID
    user_message: AiMessageResponse
    assistant_message: AiMessageResponse
    retrieved_chunks_count: int
