from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_patient
from app.ai.embeddings import LocalEmbeddingService
from app.ai.gemini_client import GeminiClientService
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.rag_ai import (
    AiCapabilitiesResponse,
    AiChatExchangeResponse,
    AiConsentEnableRequest,
    AiConsentResponse,
    AiConsentRevokeRequest,
    AiConversationDetailResponse,
    AiConversationListData,
    AiConversationSummaryResponse,
    AiMessageCreateRequest,
    AiMessageListData,
    ConversationCreateRequest,
    ConversationRenameRequest,
    RagIndexStatusResponse,
    RagIndexingJobResponse,
)
from app.schemas.system import ApiResponse
from app.services.rag_ai_service import (
    RagAiService,
    get_gemini_client_service,
    get_local_embedding_service,
)

router = APIRouter(prefix="/ai", tags=["AI Assistant & RAG"])


@router.get(
    "/capabilities",
    response_model=ApiResponse[AiCapabilitiesResponse],
    summary="Report Gemini configuration, embedding dimension, and pgvector runtime status",
)
def get_ai_capabilities(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiCapabilitiesResponse]:
    data = RagAiService(db, settings=settings).get_capabilities()
    return ApiResponse(
        success=True,
        message="AI capabilities retrieved.",
        data=data,
    )


# ------------------------------------------------------------------
# Patient AI Processing Consent
# ------------------------------------------------------------------
@router.get(
    "/consent/me",
    response_model=ApiResponse[AiConsentResponse],
    summary="Get authenticated patient's explicit AI processing consent state",
)
def get_my_ai_consent(
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConsentResponse]:
    data = RagAiService(db, settings=settings).get_my_ai_consent(
        patient_user=current_user
    )
    return ApiResponse(
        success=True,
        message="AI consent status retrieved.",
        data=data,
    )


@router.post(
    "/consent/enable",
    response_model=ApiResponse[AiConsentResponse],
    summary="Enable explicit patient AI processing consent",
)
def enable_my_ai_consent(
    payload: Optional[AiConsentEnableRequest] = Body(default=None),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConsentResponse]:
    data = RagAiService(db, settings=settings).enable_my_ai_consent(
        patient_user=current_user,
        policy_version=payload.policy_version if payload else "v1.0",
    )
    return ApiResponse(
        success=True,
        message="AI processing permission enabled.",
        data=data,
    )


@router.post(
    "/consent/revoke",
    response_model=ApiResponse[AiConsentResponse],
    summary="Revoke patient AI processing consent immediately without deleting clinical records",
)
def revoke_my_ai_consent(
    payload: Optional[AiConsentRevokeRequest] = Body(default=None),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConsentResponse]:
    data = RagAiService(db, settings=settings).revoke_my_ai_consent(
        patient_user=current_user,
        revocation_reason=payload.revocation_reason if payload else None,
    )
    return ApiResponse(
        success=True,
        message="AI processing permission revoked.",
        data=data,
    )


# ------------------------------------------------------------------
# RAG Indexing Management
# ------------------------------------------------------------------
@router.post(
    "/index/documents/{document_id}",
    response_model=ApiResponse[RagIndexingJobResponse],
    summary="Index a processed or clinician-reviewed medical document into pgvector chunks",
)
def index_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: LocalEmbeddingService = Depends(get_local_embedding_service),
) -> ApiResponse[RagIndexingJobResponse]:
    data = RagAiService(
        db, settings=settings, embedder=embedder
    ).index_document(current_user=current_user, document_id=document_id)
    return ApiResponse(
        success=True,
        message="Document indexed for RAG retrieval.",
        data=data,
    )


@router.post(
    "/index/patient-records/{patient_user_id}",
    response_model=ApiResponse[RagIndexingJobResponse],
    summary="Index finalized clinical records and approved documents for an authorized patient",
)
def index_patient_records(
    patient_user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: LocalEmbeddingService = Depends(get_local_embedding_service),
) -> ApiResponse[RagIndexingJobResponse]:
    data = RagAiService(
        db, settings=settings, embedder=embedder
    ).index_patient_records(
        current_user=current_user,
        patient_user_id=patient_user_id,
        rebuild=False,
    )
    return ApiResponse(
        success=True,
        message="Authorized patient records indexed.",
        data=data,
    )


@router.get(
    "/index/status/{patient_user_id}",
    response_model=ApiResponse[RagIndexStatusResponse],
    summary="Get RAG chunk counts, source breakdown, and recent indexing jobs for an authorized patient",
)
def get_patient_index_status(
    patient_user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[RagIndexStatusResponse]:
    data = RagAiService(db, settings=settings).get_index_status(
        current_user=current_user,
        patient_user_id=patient_user_id,
    )
    return ApiResponse(
        success=True,
        message="RAG index status retrieved.",
        data=data,
    )


@router.post(
    "/index/rebuild/{patient_user_id}",
    response_model=ApiResponse[RagIndexingJobResponse],
    summary="Deactivate stale chunks and rebuild authorized patient RAG index safely",
)
def rebuild_patient_index(
    patient_user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedder: LocalEmbeddingService = Depends(get_local_embedding_service),
) -> ApiResponse[RagIndexingJobResponse]:
    data = RagAiService(
        db, settings=settings, embedder=embedder
    ).index_patient_records(
        current_user=current_user,
        patient_user_id=patient_user_id,
        rebuild=True,
    )
    return ApiResponse(
        success=True,
        message="Authorized patient RAG index rebuilt.",
        data=data,
    )


# ------------------------------------------------------------------
# AI Conversations & Grounded RAG Chat
# ------------------------------------------------------------------
@router.post(
    "/conversations",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AiConversationSummaryResponse],
    summary="Create a new patient- or consented-doctor-scoped AI conversation",
)
def create_ai_conversation(
    payload: Optional[ConversationCreateRequest] = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConversationSummaryResponse]:
    data = RagAiService(db, settings=settings).create_conversation(
        current_user=current_user,
        patient_user_id=payload.patient_user_id if payload else None,
        conversation_title=payload.conversation_title if payload else None,
    )
    return ApiResponse(
        success=True,
        message="AI conversation created.",
        data=data,
    )


@router.get(
    "/conversations",
    response_model=ApiResponse[AiConversationListData],
    summary="List authenticated user's AI conversations",
)
def list_ai_conversations(
    include_archived: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConversationListData]:
    data = RagAiService(db, settings=settings).list_conversations(
        current_user=current_user,
        include_archived=include_archived,
    )
    return ApiResponse(
        success=True,
        message="AI conversations retrieved.",
        data=data,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ApiResponse[AiConversationDetailResponse],
    summary="Retrieve conversation details, messages, and source citations",
)
def get_ai_conversation_detail(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConversationDetailResponse]:
    data = RagAiService(db, settings=settings).get_conversation_detail(
        current_user=current_user,
        conversation_id=conversation_id,
    )
    return ApiResponse(
        success=True,
        message="AI conversation retrieved.",
        data=data,
    )


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ApiResponse[AiConversationSummaryResponse],
    summary="Rename an AI conversation",
)
def rename_ai_conversation(
    conversation_id: UUID,
    payload: ConversationRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConversationSummaryResponse]:
    data = RagAiService(db, settings=settings).rename_conversation(
        current_user=current_user,
        conversation_id=conversation_id,
        new_title=payload.conversation_title,
    )
    return ApiResponse(
        success=True,
        message="AI conversation renamed.",
        data=data,
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=ApiResponse[AiConversationSummaryResponse],
    summary="Archive an AI conversation according to retention policy",
)
def archive_ai_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiConversationSummaryResponse]:
    data = RagAiService(db, settings=settings).archive_conversation(
        current_user=current_user,
        conversation_id=conversation_id,
    )
    return ApiResponse(
        success=True,
        message="AI conversation archived.",
        data=data,
    )


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ApiResponse[AiMessageListData],
    summary="Get messages and cited sources for an AI conversation",
)
def list_ai_messages(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AiMessageListData]:
    data = RagAiService(db, settings=settings).list_messages(
        current_user=current_user,
        conversation_id=conversation_id,
    )
    return ApiResponse(
        success=True,
        message="AI conversation messages retrieved.",
        data=data,
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AiChatExchangeResponse],
    summary="Submit a question to the consent-enforced RAG + Gemini AI assistant",
)
def send_ai_message(
    conversation_id: UUID,
    payload: AiMessageCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    gemini_client: GeminiClientService = Depends(get_gemini_client_service),
    embedder: LocalEmbeddingService = Depends(get_local_embedding_service),
) -> ApiResponse[AiChatExchangeResponse]:
    data = RagAiService(
        db,
        settings=settings,
        gemini_client=gemini_client,
        embedder=embedder,
    ).send_message(
        current_user=current_user,
        conversation_id=conversation_id,
        question=payload.message_content,
    )
    return ApiResponse(
        success=True,
        message="AI assistant response generated.",
        data=data,
    )
