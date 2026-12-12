"""Create Phase 3 profile tables: patient_profiles and doctor_profiles.

Revision ID: 20261211_0002
Revises: 20261211_0001
Create Date: 2026-12-11 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261211_0002"
down_revision: Union[str, None] = "20261211_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "patient_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("gender", sa.String(length=32), nullable=True),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("alternate_phone", sa.String(length=32), nullable=True),
        sa.Column("address_line_1", sa.String(length=255), nullable=True),
        sa.Column("address_line_2", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("postal_code", sa.String(length=30), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("profile_image_key", sa.String(length=512), nullable=True),
        sa.Column("emergency_contact_name", sa.String(length=150), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(length=32), nullable=True),
        sa.Column("preferred_language", sa.String(length=64), nullable=True),
        sa.Column(
            "profile_completion_percentage",
            sa.Integer(),
            server_default="0",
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
            "gender IS NULL OR gender IN ('female', 'male', 'non_binary', 'other', 'prefer_not_to_say')",
            name="ck_patient_profiles_gender_valid",
        ),
        sa.CheckConstraint(
            "profile_completion_percentage >= 0 AND profile_completion_percentage <= 100",
            name="ck_patient_profiles_completion_range",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_patient_profiles_user_id",
        "patient_profiles",
        ["user_id"],
        unique=True,
    )

    op.create_table(
        "doctor_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("professional_title", sa.String(length=80), nullable=True),
        sa.Column("specialization", sa.String(length=100), nullable=True),
        sa.Column("sub_specialization", sa.String(length=120), nullable=True),
        sa.Column("qualification", sa.String(length=200), nullable=True),
        sa.Column("experience_years", sa.Integer(), nullable=True),
        sa.Column("medical_registration_number", sa.String(length=100), nullable=True),
        sa.Column("clinic_name", sa.String(length=200), nullable=True),
        sa.Column("clinic_address", sa.String(length=500), nullable=True),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("consultation_fee", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("consultation_mode", sa.String(length=32), nullable=True),
        sa.Column("profile_image_key", sa.String(length=512), nullable=True),
        sa.Column("professional_bio", sa.Text(), nullable=True),
        sa.Column("languages_spoken", sa.JSON(), nullable=True),
        sa.Column(
            "profile_completion_percentage",
            sa.Integer(),
            server_default="0",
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
            "experience_years IS NULL OR (experience_years >= 0 AND experience_years <= 80)",
            name="ck_doctor_profiles_experience_range",
        ),
        sa.CheckConstraint(
            "consultation_fee IS NULL OR consultation_fee >= 0",
            name="ck_doctor_profiles_fee_non_negative",
        ),
        sa.CheckConstraint(
            "consultation_mode IS NULL OR consultation_mode IN ('in_person', 'teleconsultation', 'hybrid')",
            name="ck_doctor_profiles_consultation_mode_valid",
        ),
        sa.CheckConstraint(
            "profile_completion_percentage >= 0 AND profile_completion_percentage <= 100",
            name="ck_doctor_profiles_completion_range",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_doctor_profiles_user_id",
        "doctor_profiles",
        ["user_id"],
        unique=True,
    )
    op.create_index(
        "ix_doctor_profiles_specialization",
        "doctor_profiles",
        ["specialization"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_doctor_profiles_specialization", table_name="doctor_profiles")
    op.drop_index("ix_doctor_profiles_user_id", table_name="doctor_profiles")
    op.drop_table("doctor_profiles")

    op.drop_index("ix_patient_profiles_user_id", table_name="patient_profiles")
    op.drop_table("patient_profiles")
