"""Create Phase 9 Fundus AI analyses, predictions, and clinician review tables.

Revision ID: 20261212_0008
Revises: 20261212_0007
Create Date: 2026-12-12 10:55:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261212_0008"
down_revision: Union[str, None] = "20261212_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fundus_ai_analyses",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("fundus_image_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("model_name", sa.String(length=255), nullable=False),
        sa.Column("model_version", sa.String(length=128), nullable=False),
        sa.Column("model_task", sa.String(length=128), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("preprocessing_version", sa.String(length=64), nullable=False),
        sa.Column("device_used", sa.String(length=32), nullable=True),
        sa.Column("inference_duration_ms", sa.Integer(), nullable=True),
        sa.Column("disclaimer_text", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "processing_status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="ck_fundus_ai_analyses_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["fundus_image_id"], ["fundus_images.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_fundus_ai_analyses_fundus_image_id"),
        "fundus_ai_analyses",
        ["fundus_image_id"],
        unique=False,
    )
    op.create_index(
        "ix_fundus_ai_analyses_image_created",
        "fundus_ai_analyses",
        ["fundus_image_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_fundus_ai_analyses_patient_created",
        "fundus_ai_analyses",
        ["patient_user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fundus_ai_analyses_patient_user_id"),
        "fundus_ai_analyses",
        ["patient_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fundus_ai_analyses_processing_status"),
        "fundus_ai_analyses",
        ["processing_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fundus_ai_analyses_requested_by_user_id"),
        "fundus_ai_analyses",
        ["requested_by_user_id"],
        unique=False,
    )

    op.create_table(
        "fundus_ai_predictions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("analysis_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("prediction_label", sa.String(length=128), nullable=False),
        sa.Column("prediction_score", sa.Float(), nullable=True),
        sa.Column("prediction_metadata", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "prediction_score IS NULL OR (prediction_score >= 0.0 AND prediction_score <= 1.0)",
            name="ck_fundus_ai_predictions_score_range",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["fundus_ai_analyses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_fundus_ai_predictions_analysis_id"),
        "fundus_ai_predictions",
        ["analysis_id"],
        unique=False,
    )
    op.create_index(
        "ix_fundus_ai_predictions_analysis_created",
        "fundus_ai_predictions",
        ["analysis_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "fundus_ai_reviews",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("analysis_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reviewer_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("review_status", sa.String(length=40), nullable=False),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "review_status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'REQUIRES_FURTHER_REVIEW')",
            name="ck_fundus_ai_reviews_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"], ["fundus_ai_analyses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_fundus_ai_reviews_analysis_id"),
        "fundus_ai_reviews",
        ["analysis_id"],
        unique=False,
    )
    op.create_index(
        "ix_fundus_ai_reviews_analysis_reviewed",
        "fundus_ai_reviews",
        ["analysis_id", "reviewed_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fundus_ai_reviews_review_status"),
        "fundus_ai_reviews",
        ["review_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fundus_ai_reviews_reviewer_user_id"),
        "fundus_ai_reviews",
        ["reviewer_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_fundus_ai_reviews_reviewer_user_id"), table_name="fundus_ai_reviews")
    op.drop_index(op.f("ix_fundus_ai_reviews_review_status"), table_name="fundus_ai_reviews")
    op.drop_index("ix_fundus_ai_reviews_analysis_reviewed", table_name="fundus_ai_reviews")
    op.drop_index(op.f("ix_fundus_ai_reviews_analysis_id"), table_name="fundus_ai_reviews")
    op.drop_table("fundus_ai_reviews")

    op.drop_index("ix_fundus_ai_predictions_analysis_created", table_name="fundus_ai_predictions")
    op.drop_index(op.f("ix_fundus_ai_predictions_analysis_id"), table_name="fundus_ai_predictions")
    op.drop_table("fundus_ai_predictions")

    op.drop_index(op.f("ix_fundus_ai_analyses_requested_by_user_id"), table_name="fundus_ai_analyses")
    op.drop_index(op.f("ix_fundus_ai_analyses_processing_status"), table_name="fundus_ai_analyses")
    op.drop_index(op.f("ix_fundus_ai_analyses_patient_user_id"), table_name="fundus_ai_analyses")
    op.drop_index("ix_fundus_ai_analyses_patient_created", table_name="fundus_ai_analyses")
    op.drop_index("ix_fundus_ai_analyses_image_created", table_name="fundus_ai_analyses")
    op.drop_index(op.f("ix_fundus_ai_analyses_fundus_image_id"), table_name="fundus_ai_analyses")
    op.drop_table("fundus_ai_analyses")
