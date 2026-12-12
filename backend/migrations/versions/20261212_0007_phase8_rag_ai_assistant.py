"""Create Phase 8 RAG and AI Assistant tables with pgvector(384) support.

Revision ID: 20261212_0007
Revises: 20261211_0006
Create Date: 2026-12-12 10:40:00

"""
from typing import Sequence, Union

from alembic import op
from pgvector.sqlalchemy import Vector
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "20261212_0007"
down_revision: Union[str, None] = "20261211_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    embedding_col_type = Vector(384) if is_postgres else sa.JSON()
    metadata_col_type = postgresql.JSONB() if is_postgres else sa.JSON()

    op.create_table(
        "patient_ai_consents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "policy_version",
            sa.String(length=32),
            server_default="v1.0",
            nullable=False,
        ),
        sa.Column("enabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("patient_user_id"),
    )
    op.create_index(
        "ix_patient_ai_consents_patient_user_id",
        "patient_ai_consents",
        ["patient_user_id"],
        unique=True,
    )

    op.create_table(
        "medical_document_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_document_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("source_record_id", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_version", sa.String(length=64), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("embedding", embedding_col_type, nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("source_metadata", metadata_col_type, nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_type IN ('MEDICAL_DOCUMENT', 'CLINICAL_ENCOUNTER', 'EYE_EXAMINATION', 'DIAGNOSIS', 'VISION_TEST', 'OCT_REPORT', 'FUNDUS_REPORT')",
            name="ck_medical_document_chunks_source_type_valid",
        ),
        sa.CheckConstraint(
            "chunk_index >= 0",
            name="ck_medical_document_chunks_index_nonneg",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["source_document_id"], ["medical_documents.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_medical_document_chunks_patient_user_id",
        "medical_document_chunks",
        ["patient_user_id"],
    )
    op.create_index(
        "ix_medical_document_chunks_source_document_id",
        "medical_document_chunks",
        ["source_document_id"],
    )
    op.create_index(
        "ix_medical_document_chunks_source_record_id",
        "medical_document_chunks",
        ["source_record_id"],
    )
    op.create_index(
        "ix_medical_document_chunks_source_type",
        "medical_document_chunks",
        ["source_type"],
    )
    op.create_index(
        "ix_medical_document_chunks_content_hash",
        "medical_document_chunks",
        ["content_hash"],
    )
    op.create_index(
        "ix_medical_document_chunks_is_active",
        "medical_document_chunks",
        ["is_active"],
    )
    op.create_index(
        "ix_medical_document_chunks_patient_type_active",
        "medical_document_chunks",
        ["patient_user_id", "source_type", "is_active"],
    )
    op.create_index(
        "ix_medical_document_chunks_source_lookup",
        "medical_document_chunks",
        ["source_type", "source_record_id", "is_active"],
    )

    if is_postgres:
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_medical_document_chunks_embedding_hnsw "
            "ON medical_document_chunks USING hnsw (embedding vector_cosine_ops)"
        )

    op.create_table(
        "rag_indexing_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("triggered_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("target_scope", sa.String(length=64), nullable=False),
        sa.Column("target_record_id", sa.String(length=64), nullable=True),
        sa.Column(
            "job_status",
            sa.String(length=32),
            server_default="QUEUED",
            nullable=False,
        ),
        sa.Column("documents_indexed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("chunks_created", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "job_status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_rag_indexing_jobs_status_valid",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["triggered_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rag_indexing_jobs_patient_user_id", "rag_indexing_jobs", ["patient_user_id"])
    op.create_index("ix_rag_indexing_jobs_job_status", "rag_indexing_jobs", ["job_status"])

    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("conversation_title", sa.String(length=255), nullable=False),
        sa.Column(
            "conversation_status",
            sa.String(length=32),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "conversation_status IN ('ACTIVE', 'ARCHIVED')",
            name="ck_ai_conversations_status_valid",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_conversations_user_id", "ai_conversations", ["user_id"])
    op.create_index("ix_ai_conversations_patient_user_id", "ai_conversations", ["patient_user_id"])
    op.create_index("ix_ai_conversations_conversation_status", "ai_conversations", ["conversation_status"])

    op.create_table(
        "ai_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("message_content", sa.Text(), nullable=False),
        sa.Column(
            "response_status",
            sa.String(length=24),
            server_default="COMPLETED",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('USER', 'ASSISTANT')", name="ck_ai_messages_role_valid"),
        sa.CheckConstraint(
            "response_status IN ('COMPLETED', 'FAILED', 'BLOCKED')",
            name="ck_ai_messages_response_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["ai_conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_messages_conversation_id", "ai_messages", ["conversation_id"])

    op.create_table(
        "ai_message_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("message_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("chunk_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_document_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("relevance_score", sa.Float(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["message_id"], ["ai_messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["chunk_id"], ["medical_document_chunks.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id"], ["medical_documents.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_message_sources_message_id", "ai_message_sources", ["message_id"])
    op.create_index("ix_ai_message_sources_chunk_id", "ai_message_sources", ["chunk_id"])


def downgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    op.drop_index("ix_ai_message_sources_chunk_id", table_name="ai_message_sources")
    op.drop_index("ix_ai_message_sources_message_id", table_name="ai_message_sources")
    op.drop_table("ai_message_sources")

    op.drop_index("ix_ai_messages_conversation_id", table_name="ai_messages")
    op.drop_table("ai_messages")

    op.drop_index("ix_ai_conversations_conversation_status", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_patient_user_id", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_user_id", table_name="ai_conversations")
    op.drop_table("ai_conversations")

    op.drop_index("ix_rag_indexing_jobs_job_status", table_name="rag_indexing_jobs")
    op.drop_index("ix_rag_indexing_jobs_patient_user_id", table_name="rag_indexing_jobs")
    op.drop_table("rag_indexing_jobs")

    if is_postgres:
        op.execute("DROP INDEX IF EXISTS ix_medical_document_chunks_embedding_hnsw")
    op.drop_index("ix_medical_document_chunks_source_lookup", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_patient_type_active", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_is_active", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_content_hash", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_source_type", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_source_record_id", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_source_document_id", table_name="medical_document_chunks")
    op.drop_index("ix_medical_document_chunks_patient_user_id", table_name="medical_document_chunks")
    op.drop_table("medical_document_chunks")

    op.drop_index("ix_patient_ai_consents_patient_user_id", table_name="patient_ai_consents")
    op.drop_table("patient_ai_consents")
