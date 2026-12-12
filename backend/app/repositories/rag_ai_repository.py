import math
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.models.clinical_diagnostics import FundusImage, OctRecord, VisionTest
from app.models.medical_document import MedicalDocument
from app.models.medical_record import EyeMedicalEncounter
from app.models.rag_ai import (
    AiConversation,
    AiMessage,
    AiMessageSource,
    ConversationStatus,
    MedicalDocumentChunk,
    PatientAiConsent,
    RagIndexingJob,
)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


class RagAiRepository:
    """Data access layer for Phase 8 AI consents, pgvector chunks, indexing jobs, and conversations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Patient AI Consent
    # ------------------------------------------------------------------
    def get_ai_consent(self, patient_user_id: UUID) -> Optional[PatientAiConsent]:
        stmt = select(PatientAiConsent).where(
            PatientAiConsent.patient_user_id == patient_user_id
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def save_ai_consent(self, consent: PatientAiConsent) -> PatientAiConsent:
        self.db.add(consent)
        self.db.flush()
        return consent

    # ------------------------------------------------------------------
    # Source Loaders for Clinical Indexing
    # ------------------------------------------------------------------
    def get_document_for_indexing(
        self, document_id: UUID
    ) -> Optional[MedicalDocument]:
        stmt = (
            select(MedicalDocument)
            .options(
                joinedload(MedicalDocument.extracted_pages),
                joinedload(MedicalDocument.extracted_fields),
            )
            .where(MedicalDocument.id == document_id)
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def list_patient_documents_for_indexing(
        self, patient_user_id: UUID
    ) -> list[MedicalDocument]:
        stmt = (
            select(MedicalDocument)
            .options(
                joinedload(MedicalDocument.extracted_pages),
                joinedload(MedicalDocument.extracted_fields),
            )
            .where(MedicalDocument.patient_user_id == patient_user_id)
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def list_patient_encounters_for_indexing(
        self, patient_user_id: UUID
    ) -> list[EyeMedicalEncounter]:
        stmt = (
            select(EyeMedicalEncounter)
            .options(
                joinedload(EyeMedicalEncounter.doctor),
                joinedload(EyeMedicalEncounter.examinations),
                joinedload(EyeMedicalEncounter.diagnoses),
                joinedload(EyeMedicalEncounter.versions),
            )
            .where(EyeMedicalEncounter.patient_user_id == patient_user_id)
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def list_patient_vision_tests_for_indexing(
        self, patient_user_id: UUID
    ) -> list[VisionTest]:
        stmt = (
            select(VisionTest)
            .options(joinedload(VisionTest.recorded_by))
            .where(VisionTest.patient_user_id == patient_user_id)
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def list_patient_oct_records_for_indexing(
        self, patient_user_id: UUID
    ) -> list[OctRecord]:
        stmt = (
            select(OctRecord)
            .options(joinedload(OctRecord.clinician_observations_author))
            .where(OctRecord.patient_user_id == patient_user_id)
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    def list_patient_fundus_images_for_indexing(
        self, patient_user_id: UUID
    ) -> list[FundusImage]:
        stmt = (
            select(FundusImage)
            .options(joinedload(FundusImage.clinician_notes_author))
            .where(FundusImage.patient_user_id == patient_user_id)
        )
        return list(self.db.execute(stmt).scalars().unique().all())

    # ------------------------------------------------------------------
    # Chunks & Similarity Search
    # ------------------------------------------------------------------
    def deactivate_chunks_for_source(
        self,
        *,
        patient_user_id: UUID,
        source_type: str,
        source_record_id: str,
    ) -> None:
        stmt = (
            update(MedicalDocumentChunk)
            .where(
                MedicalDocumentChunk.patient_user_id == patient_user_id,
                MedicalDocumentChunk.source_type == source_type,
                MedicalDocumentChunk.source_record_id == source_record_id,
                MedicalDocumentChunk.is_active.is_(True),
            )
            .values(is_active=False)
        )
        self.db.execute(stmt)

    def deactivate_all_patient_chunks(self, patient_user_id: UUID) -> None:
        stmt = (
            update(MedicalDocumentChunk)
            .where(
                MedicalDocumentChunk.patient_user_id == patient_user_id,
                MedicalDocumentChunk.is_active.is_(True),
            )
            .values(is_active=False)
        )
        self.db.execute(stmt)

    def bulk_add_chunks(self, chunks: list[MedicalDocumentChunk]) -> None:
        for chunk in chunks:
            self.db.add(chunk)
        self.db.flush()

    def search_similar_chunks(
        self,
        *,
        patient_user_id: UUID,
        query_embedding: list[float],
        allowed_source_types: list[str],
        top_k: int,
    ) -> list[tuple[MedicalDocumentChunk, float]]:
        """Execute patient-scoped vector similarity search inside the DB query."""
        if not allowed_source_types or top_k <= 0:
            return []

        bind = self.db.get_bind()
        is_postgres = bind is not None and bind.dialect.name == "postgresql"

        if is_postgres:
            distance_expr = MedicalDocumentChunk.embedding.cosine_distance(
                query_embedding
            )
            stmt = (
                select(MedicalDocumentChunk, distance_expr.label("distance"))
                .where(
                    MedicalDocumentChunk.patient_user_id == patient_user_id,
                    MedicalDocumentChunk.is_active.is_(True),
                    MedicalDocumentChunk.source_type.in_(allowed_source_types),
                )
                .order_by(distance_expr.asc())
                .limit(top_k)
            )
            rows = self.db.execute(stmt).all()
            return [
                (chunk, round(max(0.0, 1.0 - float(distance)), 4))
                for chunk, distance in rows
            ]

        # SQLite isolated test fallback: filter strictly in SQL by patient_user_id & active/source_type first
        stmt = select(MedicalDocumentChunk).where(
            MedicalDocumentChunk.patient_user_id == patient_user_id,
            MedicalDocumentChunk.is_active.is_(True),
            MedicalDocumentChunk.source_type.in_(allowed_source_types),
        )
        patient_chunks = list(self.db.execute(stmt).scalars().all())
        scored = [
            (chunk, round(_cosine_similarity(query_embedding, chunk.embedding), 4))
            for chunk in patient_chunks
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def get_index_stats_for_patient(
        self, patient_user_id: UUID
    ) -> tuple[int, int, dict[str, int]]:
        stmt = (
            select(
                MedicalDocumentChunk.source_type,
                func.count(MedicalDocumentChunk.id),
            )
            .where(
                MedicalDocumentChunk.patient_user_id == patient_user_id,
                MedicalDocumentChunk.is_active.is_(True),
            )
            .group_by(MedicalDocumentChunk.source_type)
        )
        type_counts = {
            str(source_type): int(count)
            for source_type, count in self.db.execute(stmt).all()
        }
        distinct_sources_stmt = select(
            func.count(func.distinct(MedicalDocumentChunk.source_record_id))
        ).where(
            MedicalDocumentChunk.patient_user_id == patient_user_id,
            MedicalDocumentChunk.is_active.is_(True),
        )
        sources_count = int(self.db.execute(distinct_sources_stmt).scalar_one() or 0)
        chunks_count = sum(type_counts.values())
        return sources_count, chunks_count, type_counts

    # ------------------------------------------------------------------
    # Indexing Jobs
    # ------------------------------------------------------------------
    def create_indexing_job(self, job: RagIndexingJob) -> RagIndexingJob:
        self.db.add(job)
        self.db.flush()
        return job

    def list_indexing_jobs_for_patient(
        self, patient_user_id: UUID, *, limit: int = 10
    ) -> list[RagIndexingJob]:
        stmt = (
            select(RagIndexingJob)
            .where(RagIndexingJob.patient_user_id == patient_user_id)
            .order_by(RagIndexingJob.created_at.desc())
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars().all())

    # ------------------------------------------------------------------
    # Conversations, Messages & Sources
    # ------------------------------------------------------------------
    def create_conversation(self, conv: AiConversation) -> AiConversation:
        self.db.add(conv)
        self.db.flush()
        return conv

    def get_conversation_by_id(
        self, conversation_id: UUID
    ) -> Optional[AiConversation]:
        stmt = (
            select(AiConversation)
            .options(
                joinedload(AiConversation.patient),
                joinedload(AiConversation.messages).joinedload(AiMessage.sources),
            )
            .where(AiConversation.id == conversation_id)
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def list_conversations_for_user(
        self,
        user_id: UUID,
        *,
        include_archived: bool = False,
    ) -> list[AiConversation]:
        stmt = (
            select(AiConversation)
            .options(
                joinedload(AiConversation.patient),
                joinedload(AiConversation.messages),
            )
            .where(AiConversation.user_id == user_id)
        )
        if not include_archived:
            stmt = stmt.where(
                AiConversation.conversation_status == ConversationStatus.ACTIVE.value
            )
        stmt = stmt.order_by(AiConversation.updated_at.desc())
        return list(self.db.execute(stmt).scalars().unique().all())

    def add_message(self, msg: AiMessage) -> AiMessage:
        self.db.add(msg)
        self.db.flush()
        return msg

    def add_message_sources(self, sources: list[AiMessageSource]) -> None:
        for src in sources:
            self.db.add(src)
        self.db.flush()
