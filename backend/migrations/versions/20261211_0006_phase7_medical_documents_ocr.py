"""Create Phase 7 tables: medical_documents, document_ocr_jobs, document_extracted_text, document_extracted_fields.

Revision ID: 20261211_0006
Revises: 20261211_0005
Create Date: 2026-12-12 10:25:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_0006"
down_revision: Union[str, None] = "20261211_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "medical_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("document_type", sa.String(length=50), nullable=False),
        sa.Column("document_title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column(
            "document_status",
            sa.String(length=32),
            server_default="UPLOADED",
            nullable=False,
        ),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "uploaded_at",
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
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "document_type IN ('EYE_EXAMINATION_REPORT', 'OCT_REPORT', 'FUNDUS_REPORT', 'VISUAL_ACUITY_REPORT', 'PRESCRIPTION_DOCUMENT', 'DISCHARGE_SUMMARY', 'MEDICAL_HISTORY_DOCUMENT', 'LAB_REPORT', 'OTHER')",
            name="ck_medical_documents_type_valid",
        ),
        sa.CheckConstraint(
            "document_status IN ('UPLOADED', 'PROCESSING', 'PROCESSED', 'REVIEW_REQUIRED', 'REVIEWED', 'PROCESSING_FAILED', 'ARCHIVED')",
            name="ck_medical_documents_status_valid",
        ),
        sa.CheckConstraint(
            "file_size > 0 AND file_size <= 15728640",
            name="ck_medical_documents_file_size_range",
        ),
        sa.CheckConstraint(
            "page_count IS NULL OR (page_count > 0 AND page_count <= 20)",
            name="ck_medical_documents_page_count_range",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index("ix_medical_documents_patient_user_id", "medical_documents", ["patient_user_id"])
    op.create_index("ix_medical_documents_uploaded_by_user_id", "medical_documents", ["uploaded_by_user_id"])
    op.create_index("ix_medical_documents_encounter_id", "medical_documents", ["encounter_id"])
    op.create_index("ix_medical_documents_document_type", "medical_documents", ["document_type"])
    op.create_index("ix_medical_documents_document_status", "medical_documents", ["document_status"])
    op.create_index(
        "ix_medical_documents_patient_status_uploaded",
        "medical_documents",
        ["patient_user_id", "document_status", "uploaded_at"],
    )

    op.create_table(
        "document_ocr_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "processing_status",
            sa.String(length=32),
            server_default="QUEUED",
            nullable=False,
        ),
        sa.Column(
            "processing_engine",
            sa.String(length=64),
            server_default="AUTO",
            nullable=False,
        ),
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_duration_ms", sa.Integer(), nullable=True),
        sa.Column("retry_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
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
            "processing_status IN ('QUEUED', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="ck_document_ocr_jobs_status_valid",
        ),
        sa.ForeignKeyConstraint(["document_id"], ["medical_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_ocr_jobs_document_id", "document_ocr_jobs", ["document_id"])
    op.create_index("ix_document_ocr_jobs_processing_status", "document_ocr_jobs", ["processing_status"])
    op.create_index(
        "ix_document_ocr_jobs_doc_status",
        "document_ocr_jobs",
        ["document_id", "processing_status"],
    )

    op.create_table(
        "document_extracted_text",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("ocr_job_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("extraction_method", sa.String(length=32), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column(
            "language",
            sa.String(length=32),
            server_default="eng",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "extraction_method IN ('PDF_TEXT_EXTRACTION', 'TESSERACT_OCR', 'MIXED')",
            name="ck_document_extracted_text_method_valid",
        ),
        sa.CheckConstraint(
            "page_number >= 1",
            name="ck_document_extracted_text_page_positive",
        ),
        sa.ForeignKeyConstraint(["document_id"], ["medical_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ocr_job_id"], ["document_ocr_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id",
            "ocr_job_id",
            "page_number",
            name="uq_doc_extracted_text_doc_job_page",
        ),
    )
    op.create_index("ix_document_extracted_text_document_id", "document_extracted_text", ["document_id"])
    op.create_index("ix_document_extracted_text_ocr_job_id", "document_extracted_text", ["ocr_job_id"])

    op.create_table(
        "document_extracted_fields",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("field_name", sa.String(length=80), nullable=False),
        sa.Column("extracted_value", sa.Text(), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=False),
        sa.Column("extraction_method", sa.String(length=32), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column(
            "review_status",
            sa.String(length=32),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("reviewed_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("corrected_value", sa.Text(), nullable=True),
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
            "extraction_method IN ('PDF_TEXT_EXTRACTION', 'TESSERACT_OCR', 'MIXED')",
            name="ck_document_extracted_fields_method_valid",
        ),
        sa.CheckConstraint(
            "review_status IN ('PENDING', 'ACCEPTED', 'CORRECTED', 'REJECTED')",
            name="ck_document_extracted_fields_review_status_valid",
        ),
        sa.CheckConstraint(
            "source_page >= 1",
            name="ck_document_extracted_fields_page_positive",
        ),
        sa.ForeignKeyConstraint(["document_id"], ["medical_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_extracted_fields_document_id", "document_extracted_fields", ["document_id"])
    op.create_index("ix_document_extracted_fields_field_name", "document_extracted_fields", ["field_name"])
    op.create_index("ix_document_extracted_fields_review_status", "document_extracted_fields", ["review_status"])


def downgrade() -> None:
    op.drop_index("ix_document_extracted_fields_review_status", table_name="document_extracted_fields")
    op.drop_index("ix_document_extracted_fields_field_name", table_name="document_extracted_fields")
    op.drop_index("ix_document_extracted_fields_document_id", table_name="document_extracted_fields")
    op.drop_table("document_extracted_fields")

    op.drop_index("ix_document_extracted_text_ocr_job_id", table_name="document_extracted_text")
    op.drop_index("ix_document_extracted_text_document_id", table_name="document_extracted_text")
    op.drop_table("document_extracted_text")

    op.drop_index("ix_document_ocr_jobs_doc_status", table_name="document_ocr_jobs")
    op.drop_index("ix_document_ocr_jobs_processing_status", table_name="document_ocr_jobs")
    op.drop_index("ix_document_ocr_jobs_document_id", table_name="document_ocr_jobs")
    op.drop_table("document_ocr_jobs")

    op.drop_index("ix_medical_documents_patient_status_uploaded", table_name="medical_documents")
    op.drop_index("ix_medical_documents_document_status", table_name="medical_documents")
    op.drop_index("ix_medical_documents_document_type", table_name="medical_documents")
    op.drop_index("ix_medical_documents_encounter_id", table_name="medical_documents")
    op.drop_index("ix_medical_documents_uploaded_by_user_id", table_name="medical_documents")
    op.drop_index("ix_medical_documents_patient_user_id", table_name="medical_documents")
    op.drop_table("medical_documents")
