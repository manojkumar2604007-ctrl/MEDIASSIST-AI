"""Create Phase 5 tables for eye medical histories, encounters, examinations, diagnoses, and versions.

Revision ID: 20261211_0004
Revises: 20261211_0003
Create Date: 2026-12-12 09:58:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_0004"
down_revision: Union[str, None] = "20261211_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "patient_eye_medical_histories",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("past_eye_conditions", sa.Text(), nullable=True),
        sa.Column("previous_eye_surgeries", sa.Text(), nullable=True),
        sa.Column("family_eye_history", sa.Text(), nullable=True),
        sa.Column("systemic_medical_conditions", sa.Text(), nullable=True),
        sa.Column("current_medications", sa.Text(), nullable=True),
        sa.Column("known_allergies", sa.Text(), nullable=True),
        sa.Column("contact_lens_usage", sa.String(length=255), nullable=True),
        sa.Column("glasses_usage", sa.String(length=255), nullable=True),
        sa.Column("smoking_history", sa.String(length=255), nullable=True),
        sa.Column("additional_notes", sa.Text(), nullable=True),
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
        "ix_patient_eye_medical_histories_patient_user_id",
        "patient_eye_medical_histories",
        ["patient_user_id"],
        unique=True,
    )

    op.create_table(
        "eye_medical_encounters",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_type", sa.String(length=50), nullable=False),
        sa.Column("visit_date", sa.Date(), nullable=False),
        sa.Column("chief_complaint", sa.Text(), nullable=False),
        sa.Column("symptoms_duration", sa.String(length=255), nullable=True),
        sa.Column("patient_reported_history", sa.Text(), nullable=True),
        sa.Column("clinical_notes", sa.Text(), nullable=True),
        sa.Column("assessment", sa.Text(), nullable=True),
        sa.Column("follow_up_recommendation", sa.Text(), nullable=True),
        sa.Column(
            "encounter_status",
            sa.String(length=32),
            server_default="DRAFT",
            nullable=False,
        ),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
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
            "encounter_type IN ('INITIAL_CONSULTATION', 'FOLLOW_UP', 'ROUTINE_EYE_EXAMINATION', 'EMERGENCY_CONSULTATION', 'OTHER')",
            name="ck_eye_medical_encounters_type_valid",
        ),
        sa.CheckConstraint(
            "encounter_status IN ('DRAFT', 'FINALIZED', 'AMENDED')",
            name="ck_eye_medical_encounters_status_valid",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_eye_medical_encounters_patient_user_id",
        "eye_medical_encounters",
        ["patient_user_id"],
    )
    op.create_index(
        "ix_eye_medical_encounters_doctor_user_id",
        "eye_medical_encounters",
        ["doctor_user_id"],
    )
    op.create_index(
        "ix_eye_medical_encounters_visit_date",
        "eye_medical_encounters",
        ["visit_date"],
    )
    op.create_index(
        "ix_eye_medical_encounters_encounter_status",
        "eye_medical_encounters",
        ["encounter_status"],
    )
    op.create_index(
        "ix_eye_medical_encounters_patient_visit",
        "eye_medical_encounters",
        ["patient_user_id", "visit_date"],
    )
    op.create_index(
        "ix_eye_medical_encounters_doctor_patient",
        "eye_medical_encounters",
        ["doctor_user_id", "patient_user_id"],
    )

    op.create_table(
        "eye_examination_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("examination_date", sa.Date(), nullable=False),
        sa.Column("right_eye_findings", sa.Text(), nullable=True),
        sa.Column("left_eye_findings", sa.Text(), nullable=True),
        sa.Column("visual_acuity_right", sa.String(length=64), nullable=True),
        sa.Column("visual_acuity_left", sa.String(length=64), nullable=True),
        sa.Column("intraocular_pressure_right", sa.Float(), nullable=True),
        sa.Column("intraocular_pressure_left", sa.Float(), nullable=True),
        sa.Column("anterior_segment_findings", sa.Text(), nullable=True),
        sa.Column("posterior_segment_findings", sa.Text(), nullable=True),
        sa.Column("pupil_findings", sa.Text(), nullable=True),
        sa.Column("eye_movement_findings", sa.Text(), nullable=True),
        sa.Column("other_findings", sa.Text(), nullable=True),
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
            "intraocular_pressure_right IS NULL OR (intraocular_pressure_right >= 0 AND intraocular_pressure_right <= 100)",
            name="ck_eye_examination_records_iop_right_range",
        ),
        sa.CheckConstraint(
            "intraocular_pressure_left IS NULL OR (intraocular_pressure_left >= 0 AND intraocular_pressure_left <= 100)",
            name="ck_eye_examination_records_iop_left_range",
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_eye_examination_records_encounter_id",
        "eye_examination_records",
        ["encounter_id"],
    )
    op.create_index(
        "ix_eye_examination_records_patient_user_id",
        "eye_examination_records",
        ["patient_user_id"],
    )
    op.create_index(
        "ix_eye_examination_records_doctor_user_id",
        "eye_examination_records",
        ["doctor_user_id"],
    )
    op.create_index(
        "ix_eye_examination_records_examination_date",
        "eye_examination_records",
        ["examination_date"],
    )

    op.create_table(
        "eye_diagnoses",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("condition_name", sa.String(length=255), nullable=False),
        sa.Column("clinical_description", sa.Text(), nullable=True),
        sa.Column("affected_eye", sa.String(length=32), nullable=False),
        sa.Column("diagnosis_type", sa.String(length=32), nullable=False),
        sa.Column("clinical_status", sa.String(length=32), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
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
            "affected_eye IN ('RIGHT', 'LEFT', 'BOTH', 'NOT_SPECIFIED')",
            name="ck_eye_diagnoses_affected_eye_valid",
        ),
        sa.CheckConstraint(
            "diagnosis_type IN ('CONFIRMED', 'SUSPECTED', 'DIFFERENTIAL')",
            name="ck_eye_diagnoses_type_valid",
        ),
        sa.CheckConstraint(
            "clinical_status IN ('ACTIVE', 'RESOLVED', 'UNDER_OBSERVATION')",
            name="ck_eye_diagnoses_clinical_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_eye_diagnoses_encounter_id", "eye_diagnoses", ["encounter_id"])
    op.create_index("ix_eye_diagnoses_patient_user_id", "eye_diagnoses", ["patient_user_id"])
    op.create_index("ix_eye_diagnoses_doctor_user_id", "eye_diagnoses", ["doctor_user_id"])

    op.create_table(
        "eye_medical_record_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("previous_version_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("changed_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.Column("snapshot_data", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["previous_version_id"],
            ["eye_medical_record_versions.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "encounter_id",
            "version_number",
            name="uq_eye_medical_record_versions_encounter_version",
        ),
    )
    op.create_index(
        "ix_eye_medical_record_versions_encounter_id",
        "eye_medical_record_versions",
        ["encounter_id"],
    )
    op.create_index(
        "ix_eye_medical_record_versions_changed_by_user_id",
        "eye_medical_record_versions",
        ["changed_by_user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_eye_medical_record_versions_changed_by_user_id",
        table_name="eye_medical_record_versions",
    )
    op.drop_index(
        "ix_eye_medical_record_versions_encounter_id",
        table_name="eye_medical_record_versions",
    )
    op.drop_table("eye_medical_record_versions")

    op.drop_index("ix_eye_diagnoses_doctor_user_id", table_name="eye_diagnoses")
    op.drop_index("ix_eye_diagnoses_patient_user_id", table_name="eye_diagnoses")
    op.drop_index("ix_eye_diagnoses_encounter_id", table_name="eye_diagnoses")
    op.drop_table("eye_diagnoses")

    op.drop_index(
        "ix_eye_examination_records_examination_date",
        table_name="eye_examination_records",
    )
    op.drop_index(
        "ix_eye_examination_records_doctor_user_id",
        table_name="eye_examination_records",
    )
    op.drop_index(
        "ix_eye_examination_records_patient_user_id",
        table_name="eye_examination_records",
    )
    op.drop_index(
        "ix_eye_examination_records_encounter_id",
        table_name="eye_examination_records",
    )
    op.drop_table("eye_examination_records")

    op.drop_index(
        "ix_eye_medical_encounters_doctor_patient",
        table_name="eye_medical_encounters",
    )
    op.drop_index(
        "ix_eye_medical_encounters_patient_visit",
        table_name="eye_medical_encounters",
    )
    op.drop_index(
        "ix_eye_medical_encounters_encounter_status",
        table_name="eye_medical_encounters",
    )
    op.drop_index(
        "ix_eye_medical_encounters_visit_date",
        table_name="eye_medical_encounters",
    )
    op.drop_index(
        "ix_eye_medical_encounters_doctor_user_id",
        table_name="eye_medical_encounters",
    )
    op.drop_index(
        "ix_eye_medical_encounters_patient_user_id",
        table_name="eye_medical_encounters",
    )
    op.drop_table("eye_medical_encounters")

    op.drop_index(
        "ix_patient_eye_medical_histories_patient_user_id",
        table_name="patient_eye_medical_histories",
    )
    op.drop_table("patient_eye_medical_histories")
