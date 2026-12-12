"""Create Phase 4 tables: verification applications, verification documents, patient consents, audit logs.

Revision ID: 20261211_0003
Revises: 20261211_0002
Create Date: 2026-12-11 18:20:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_0003"
down_revision: Union[str, None] = "20261211_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("doctor_auth_profiles", schema=None) as batch_op:
        batch_op.drop_constraint(
            "ck_doctor_auth_profiles_verification_status_valid",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_doctor_auth_profiles_verification_status_valid",
            "verification_status IN ('pending', 'under_review', 'verified', 'rejected', 'resubmission_required')",
        )

    op.create_table(
        "doctor_verification_applications",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "application_status",
            sa.String(length=32),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "is_submitted",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("resubmission_requested_at", sa.DateTime(timezone=True), nullable=True),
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
            "application_status IN ('pending', 'under_review', 'verified', 'rejected', 'resubmission_required')",
            name="ck_doctor_verification_applications_status_valid",
        ),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_doctor_verification_applications_application_status",
        "doctor_verification_applications",
        ["application_status"],
        unique=False,
    )
    op.create_index(
        "ix_doctor_verification_applications_doctor_status",
        "doctor_verification_applications",
        ["doctor_user_id", "application_status"],
        unique=False,
    )
    op.create_index(
        "ix_doctor_verification_applications_doctor_user_id",
        "doctor_verification_applications",
        ["doctor_user_id"],
        unique=False,
    )

    op.create_table(
        "doctor_verification_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("application_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "document_status",
            sa.String(length=32),
            server_default="uploaded",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "document_type IN ('medical_registration_certificate', 'medical_qualification_certificate', 'identity_verification', 'supporting_document')",
            name="ck_doctor_verification_documents_type_valid",
        ),
        sa.CheckConstraint(
            "document_status IN ('uploaded', 'under_review', 'accepted', 'rejected', 'replaced')",
            name="ck_doctor_verification_documents_status_valid",
        ),
        sa.CheckConstraint(
            "file_size > 0 AND file_size <= 5242880",
            name="ck_doctor_verification_documents_size_valid",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["doctor_verification_applications.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(
        "ix_doctor_verification_documents_application_id",
        "doctor_verification_documents",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        "ix_doctor_verification_documents_doctor_user_id",
        "doctor_verification_documents",
        ["doctor_user_id"],
        unique=False,
    )

    op.create_table(
        "patient_consents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "consent_status",
            sa.String(length=32),
            server_default="active",
            nullable=False,
        ),
        sa.Column("access_scopes", sa.JSON(), nullable=False),
        sa.Column("purpose", sa.String(length=500), nullable=True),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "consent_status IN ('active', 'revoked', 'expired')",
            name="ck_patient_consents_status_valid",
        ),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_patient_consents_consent_status",
        "patient_consents",
        ["consent_status"],
        unique=False,
    )
    op.create_index(
        "ix_patient_consents_doctor_user_id",
        "patient_consents",
        ["doctor_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_patient_consents_expires_at",
        "patient_consents",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_patient_consents_patient_doctor_status",
        "patient_consents",
        ["patient_user_id", "doctor_user_id", "consent_status"],
        unique=False,
    )
    op.create_index(
        "ix_patient_consents_patient_user_id",
        "patient_consents",
        ["patient_user_id"],
        unique=False,
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("target_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_actor_user_id", "audit_logs", ["actor_user_id"], unique=False)
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)
    op.create_index("ix_audit_logs_event_created", "audit_logs", ["event_type", "created_at"], unique=False)
    op.create_index("ix_audit_logs_event_type", "audit_logs", ["event_type"], unique=False)
    op.create_index("ix_audit_logs_resource_id", "audit_logs", ["resource_id"], unique=False)
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"], unique=False)
    op.create_index("ix_audit_logs_target_user_id", "audit_logs", ["target_user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_target_user_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_resource_type", table_name="audit_logs")
    op.drop_index("ix_audit_logs_resource_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_event_type", table_name="audit_logs")
    op.drop_index("ix_audit_logs_event_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_actor_user_id", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_patient_consents_patient_user_id", table_name="patient_consents")
    op.drop_index("ix_patient_consents_patient_doctor_status", table_name="patient_consents")
    op.drop_index("ix_patient_consents_expires_at", table_name="patient_consents")
    op.drop_index("ix_patient_consents_doctor_user_id", table_name="patient_consents")
    op.drop_index("ix_patient_consents_consent_status", table_name="patient_consents")
    op.drop_table("patient_consents")

    op.drop_index("ix_doctor_verification_documents_doctor_user_id", table_name="doctor_verification_documents")
    op.drop_index("ix_doctor_verification_documents_application_id", table_name="doctor_verification_documents")
    op.drop_table("doctor_verification_documents")

    op.drop_index("ix_doctor_verification_applications_doctor_user_id", table_name="doctor_verification_applications")
    op.drop_index("ix_doctor_verification_applications_doctor_status", table_name="doctor_verification_applications")
    op.drop_index("ix_doctor_verification_applications_application_status", table_name="doctor_verification_applications")
    op.drop_table("doctor_verification_applications")

    op.execute(
        "UPDATE doctor_auth_profiles SET verification_status = 'pending' "
        "WHERE verification_status IN ('under_review', 'resubmission_required')"
    )
    with op.batch_alter_table("doctor_auth_profiles", schema=None) as batch_op:
        batch_op.drop_constraint(
            "ck_doctor_auth_profiles_verification_status_valid",
            type_="check",
        )
        batch_op.create_check_constraint(
            "ck_doctor_auth_profiles_verification_status_valid",
            "verification_status IN ('pending', 'verified', 'rejected')",
        )
