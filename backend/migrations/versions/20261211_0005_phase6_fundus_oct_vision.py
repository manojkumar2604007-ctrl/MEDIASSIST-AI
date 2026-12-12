"""Create Phase 6 tables: fundus_images, oct_records, vision_tests.

Revision ID: 20261211_0005
Revises: 20261211_0004
Create Date: 2026-12-12 10:12:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_0005"
down_revision: Union[str, None] = "20261211_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fundus_images",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("eye_side", sa.String(length=32), nullable=False),
        sa.Column("image_type", sa.String(length=40), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("image_width", sa.Integer(), nullable=False),
        sa.Column("image_height", sa.Integer(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("image_description", sa.Text(), nullable=True),
        sa.Column("clinician_notes", sa.Text(), nullable=True),
        sa.Column("clinician_notes_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("clinician_notes_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "record_status",
            sa.String(length=32),
            server_default="UPLOADED",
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
            "eye_side IN ('RIGHT', 'LEFT', 'BOTH', 'NOT_SPECIFIED')",
            name="ck_fundus_images_eye_side_valid",
        ),
        sa.CheckConstraint(
            "image_type IN ('COLOR_FUNDUS', 'RED_FREE_FUNDUS', 'STEREO_FUNDUS', 'OTHER')",
            name="ck_fundus_images_type_valid",
        ),
        sa.CheckConstraint(
            "record_status IN ('UPLOADED', 'REVIEWED', 'ARCHIVED')",
            name="ck_fundus_images_status_valid",
        ),
        sa.CheckConstraint(
            "file_size > 0 AND file_size <= 10485760",
            name="ck_fundus_images_file_size_range",
        ),
        sa.CheckConstraint(
            "image_width > 0 AND image_height > 0",
            name="ck_fundus_images_dimensions_positive",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["clinician_notes_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index("ix_fundus_images_patient_user_id", "fundus_images", ["patient_user_id"])
    op.create_index("ix_fundus_images_uploaded_by_user_id", "fundus_images", ["uploaded_by_user_id"])
    op.create_index("ix_fundus_images_encounter_id", "fundus_images", ["encounter_id"])
    op.create_index("ix_fundus_images_eye_side", "fundus_images", ["eye_side"])
    op.create_index("ix_fundus_images_record_status", "fundus_images", ["record_status"])
    op.create_index(
        "ix_fundus_images_patient_uploaded",
        "fundus_images",
        ["patient_user_id", "uploaded_at"],
    )

    op.create_table(
        "oct_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("eye_side", sa.String(length=32), nullable=False),
        sa.Column("scan_type", sa.String(length=40), nullable=False),
        sa.Column("scan_date", sa.Date(), nullable=False),
        sa.Column("device_manufacturer", sa.String(length=150), nullable=True),
        sa.Column("device_model", sa.String(length=150), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("report_storage_key", sa.String(length=512), nullable=True),
        sa.Column("report_original_filename", sa.String(length=255), nullable=True),
        sa.Column("report_mime_type", sa.String(length=64), nullable=True),
        sa.Column("report_file_size", sa.Integer(), nullable=True),
        sa.Column("clinician_observations", sa.Text(), nullable=True),
        sa.Column("clinician_observations_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("clinician_observations_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "record_status",
            sa.String(length=32),
            server_default="UPLOADED",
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
            "eye_side IN ('RIGHT', 'LEFT', 'BOTH', 'NOT_SPECIFIED')",
            name="ck_oct_records_eye_side_valid",
        ),
        sa.CheckConstraint(
            "scan_type IN ('OCT_RNFL', 'OCT_MACULA', 'OCT_OPTIC_DISC', 'OCT_ANGIOGRAPHY', 'OTHER')",
            name="ck_oct_records_scan_type_valid",
        ),
        sa.CheckConstraint(
            "record_status IN ('UPLOADED', 'REVIEWED', 'ARCHIVED')",
            name="ck_oct_records_status_valid",
        ),
        sa.CheckConstraint(
            "file_size > 0 AND file_size <= 10485760",
            name="ck_oct_records_file_size_range",
        ),
        sa.CheckConstraint(
            "report_file_size IS NULL OR (report_file_size > 0 AND report_file_size <= 10485760)",
            name="ck_oct_records_report_file_size_range",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["clinician_observations_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
        sa.UniqueConstraint("report_storage_key"),
    )
    op.create_index("ix_oct_records_patient_user_id", "oct_records", ["patient_user_id"])
    op.create_index("ix_oct_records_uploaded_by_user_id", "oct_records", ["uploaded_by_user_id"])
    op.create_index("ix_oct_records_encounter_id", "oct_records", ["encounter_id"])
    op.create_index("ix_oct_records_eye_side", "oct_records", ["eye_side"])
    op.create_index("ix_oct_records_scan_date", "oct_records", ["scan_date"])
    op.create_index("ix_oct_records_record_status", "oct_records", ["record_status"])
    op.create_index(
        "ix_oct_records_patient_scan_date",
        "oct_records",
        ["patient_user_id", "scan_date"],
    )

    op.create_table(
        "vision_tests",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("encounter_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("test_type", sa.String(length=50), nullable=False),
        sa.Column("test_date", sa.Date(), nullable=False),
        sa.Column("right_eye_result", sa.String(length=64), nullable=True),
        sa.Column("left_eye_result", sa.String(length=64), nullable=True),
        sa.Column("right_eye_corrected_result", sa.String(length=64), nullable=True),
        sa.Column("left_eye_corrected_result", sa.String(length=64), nullable=True),
        sa.Column("right_eye_method", sa.String(length=100), nullable=True),
        sa.Column("left_eye_method", sa.String(length=100), nullable=True),
        sa.Column("right_eye_notes", sa.Text(), nullable=True),
        sa.Column("left_eye_notes", sa.Text(), nullable=True),
        sa.Column("test_conditions", sa.Text(), nullable=True),
        sa.Column("clinician_notes", sa.Text(), nullable=True),
        sa.Column(
            "record_status",
            sa.String(length=32),
            server_default="DRAFT",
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
            "test_type IN ('DISTANCE_VISUAL_ACUITY', 'NEAR_VISUAL_ACUITY', 'CORRECTED_VISUAL_ACUITY', 'UNCORRECTED_VISUAL_ACUITY', 'OTHER')",
            name="ck_vision_tests_type_valid",
        ),
        sa.CheckConstraint(
            "record_status IN ('DRAFT', 'FINALIZED', 'AMENDED')",
            name="ck_vision_tests_status_valid",
        ),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["encounter_id"], ["eye_medical_encounters.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_vision_tests_patient_user_id", "vision_tests", ["patient_user_id"])
    op.create_index("ix_vision_tests_recorded_by_user_id", "vision_tests", ["recorded_by_user_id"])
    op.create_index("ix_vision_tests_encounter_id", "vision_tests", ["encounter_id"])
    op.create_index("ix_vision_tests_test_date", "vision_tests", ["test_date"])
    op.create_index("ix_vision_tests_record_status", "vision_tests", ["record_status"])
    op.create_index(
        "ix_vision_tests_patient_test_date",
        "vision_tests",
        ["patient_user_id", "test_date"],
    )


def downgrade() -> None:
    op.drop_index("ix_vision_tests_patient_test_date", table_name="vision_tests")
    op.drop_index("ix_vision_tests_record_status", table_name="vision_tests")
    op.drop_index("ix_vision_tests_test_date", table_name="vision_tests")
    op.drop_index("ix_vision_tests_encounter_id", table_name="vision_tests")
    op.drop_index("ix_vision_tests_recorded_by_user_id", table_name="vision_tests")
    op.drop_index("ix_vision_tests_patient_user_id", table_name="vision_tests")
    op.drop_table("vision_tests")

    op.drop_index("ix_oct_records_patient_scan_date", table_name="oct_records")
    op.drop_index("ix_oct_records_record_status", table_name="oct_records")
    op.drop_index("ix_oct_records_scan_date", table_name="oct_records")
    op.drop_index("ix_oct_records_eye_side", table_name="oct_records")
    op.drop_index("ix_oct_records_encounter_id", table_name="oct_records")
    op.drop_index("ix_oct_records_uploaded_by_user_id", table_name="oct_records")
    op.drop_index("ix_oct_records_patient_user_id", table_name="oct_records")
    op.drop_table("oct_records")

    op.drop_index("ix_fundus_images_patient_uploaded", table_name="fundus_images")
    op.drop_index("ix_fundus_images_record_status", table_name="fundus_images")
    op.drop_index("ix_fundus_images_eye_side", table_name="fundus_images")
    op.drop_index("ix_fundus_images_encounter_id", table_name="fundus_images")
    op.drop_index("ix_fundus_images_uploaded_by_user_id", table_name="fundus_images")
    op.drop_index("ix_fundus_images_patient_user_id", table_name="fundus_images")
    op.drop_table("fundus_images")
