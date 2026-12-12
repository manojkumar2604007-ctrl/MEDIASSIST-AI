"""Create Phase 10 appointments, availability, reschedule, consultation, and notifications tables.

Revision ID: 20261212_0009
Revises: 20261212_0008
Create Date: 2026-12-12 11:10:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261212_0009"
down_revision: Union[str, None] = "20261212_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "doctor_availability",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("slot_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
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
        sa.CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_doctor_availability_weekday"),
        sa.CheckConstraint("end_time > start_time", name="ck_doctor_availability_time_range"),
        sa.CheckConstraint(
            "slot_duration_minutes IN (15, 20, 30, 45, 60)",
            name="ck_doctor_availability_slot_duration",
        ),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_doctor_availability_doctor_user_id"),
        "doctor_availability",
        ["doctor_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_doctor_availability_doctor_weekday_active",
        "doctor_availability",
        ["doctor_user_id", "weekday", "is_active"],
        unique=False,
    )

    op.create_table(
        "doctor_availability_exceptions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("exception_date", sa.Date(), nullable=False),
        sa.Column("exception_type", sa.String(length=40), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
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
            "exception_type IN ('UNAVAILABLE_ALL_DAY', 'UNAVAILABLE_PERIOD', 'EXTRA_AVAILABLE_PERIOD')",
            name="ck_doctor_availability_exceptions_type",
        ),
        sa.CheckConstraint(
            "(exception_type = 'UNAVAILABLE_ALL_DAY') OR (start_time IS NOT NULL AND end_time IS NOT NULL AND end_time > start_time)",
            name="ck_doctor_availability_exceptions_period",
        ),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_doctor_availability_exceptions_doctor_date",
        "doctor_availability_exceptions",
        ["doctor_user_id", "exception_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_doctor_availability_exceptions_doctor_user_id"),
        "doctor_availability_exceptions",
        ["doctor_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_doctor_availability_exceptions_exception_date"),
        "doctor_availability_exceptions",
        ["exception_date"],
        unique=False,
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("appointment_date", sa.Date(), nullable=False),
        sa.Column("start_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("appointment_type", sa.String(length=40), nullable=False),
        sa.Column("appointment_reason", sa.String(length=500), nullable=False),
        sa.Column("patient_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("end_datetime > start_datetime", name="ck_appointments_time_order"),
        sa.CheckConstraint(
            "appointment_type IN ('INITIAL_CONSULTATION', 'FOLLOW_UP', 'EYE_EXAMINATION', 'REPORT_REVIEW', 'OTHER')",
            name="ck_appointments_type_valid",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'REJECTED', 'CANCELLED', 'RESCHEDULE_REQUESTED', 'COMPLETED', 'NO_SHOW')",
            name="ck_appointments_status_valid",
        ),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_appointments_appointment_date"),
        "appointments",
        ["appointment_date"],
        unique=False,
    )
    op.create_index(
        "ix_appointments_doctor_start",
        "appointments",
        ["doctor_user_id", "start_datetime"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_doctor_user_id"),
        "appointments",
        ["doctor_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_appointments_patient_start",
        "appointments",
        ["patient_user_id", "start_datetime"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_patient_user_id"),
        "appointments",
        ["patient_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointments_status"),
        "appointments",
        ["status"],
        unique=False,
    )
    op.create_index(
        "uq_appointments_doctor_active_slot",
        "appointments",
        ["doctor_user_id", "start_datetime"],
        unique=True,
        postgresql_where=sa.text("status IN ('PENDING', 'CONFIRMED', 'RESCHEDULE_REQUESTED')"),
        sqlite_where=sa.text("status IN ('PENDING', 'CONFIRMED', 'RESCHEDULE_REQUESTED')"),
    )

    op.create_table(
        "appointment_reschedule_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("appointment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("proposed_start_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("proposed_end_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("request_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "proposed_end_datetime > proposed_start_datetime",
            name="ck_reschedule_requests_time_order",
        ),
        sa.CheckConstraint(
            "request_status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="ck_reschedule_requests_status_valid",
        ),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_appointment_reschedule_requests_appointment_id"),
        "appointment_reschedule_requests",
        ["appointment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointment_reschedule_requests_request_status"),
        "appointment_reschedule_requests",
        ["request_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_appointment_reschedule_requests_requested_by_user_id"),
        "appointment_reschedule_requests",
        ["requested_by_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_reschedule_requests_appointment_status",
        "appointment_reschedule_requests",
        ["appointment_id", "request_status"],
        unique=False,
    )

    op.create_table(
        "consultations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("appointment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("patient_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("doctor_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "consultation_started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("consultation_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consultation_status", sa.String(length=32), nullable=False),
        sa.Column("consultation_notes", sa.Text(), nullable=True),
        sa.Column("consultation_summary", sa.Text(), nullable=True),
        sa.Column("patient_instructions", sa.Text(), nullable=True),
        sa.Column("follow_up_recommended", sa.Boolean(), nullable=False),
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
            "consultation_status IN ('IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_consultations_status_valid",
        ),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["doctor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_consultations_appointment_id"),
        "consultations",
        ["appointment_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_consultations_consultation_status"),
        "consultations",
        ["consultation_status"],
        unique=False,
    )
    op.create_index(
        "ix_consultations_doctor_created",
        "consultations",
        ["doctor_user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_consultations_doctor_user_id"),
        "consultations",
        ["doctor_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_consultations_patient_created",
        "consultations",
        ["patient_user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_consultations_patient_user_id"),
        "consultations",
        ["patient_user_id"],
        unique=False,
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("notification_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("related_appointment_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "notification_type IN ('APPOINTMENT_REQUESTED', 'APPOINTMENT_CONFIRMED', 'APPOINTMENT_REJECTED', 'APPOINTMENT_CANCELLED', 'RESCHEDULE_REQUESTED', 'RESCHEDULE_APPROVED', 'RESCHEDULE_REJECTED', 'CONSULTATION_COMPLETED', 'APPOINTMENT_REMINDER')",
            name="ck_notifications_type_valid",
        ),
        sa.ForeignKeyConstraint(
            ["related_appointment_id"], ["appointments.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_notifications_notification_type"),
        "notifications",
        ["notification_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_related_appointment_id"),
        "notifications",
        ["related_appointment_id"],
        unique=False,
    )
    op.create_index(
        "ix_notifications_user_read_created",
        "notifications",
        ["user_id", "is_read", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_user_id"),
        "notifications",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_notifications_user_id"), table_name="notifications")
    op.drop_index("ix_notifications_user_read_created", table_name="notifications")
    op.drop_index(op.f("ix_notifications_related_appointment_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_notification_type"), table_name="notifications")
    op.drop_table("notifications")

    op.drop_index(op.f("ix_consultations_patient_user_id"), table_name="consultations")
    op.drop_index("ix_consultations_patient_created", table_name="consultations")
    op.drop_index(op.f("ix_consultations_doctor_user_id"), table_name="consultations")
    op.drop_index("ix_consultations_doctor_created", table_name="consultations")
    op.drop_index(op.f("ix_consultations_consultation_status"), table_name="consultations")
    op.drop_index(op.f("ix_consultations_appointment_id"), table_name="consultations")
    op.drop_table("consultations")

    op.drop_index("ix_reschedule_requests_appointment_status", table_name="appointment_reschedule_requests")
    op.drop_index(op.f("ix_appointment_reschedule_requests_requested_by_user_id"), table_name="appointment_reschedule_requests")
    op.drop_index(op.f("ix_appointment_reschedule_requests_request_status"), table_name="appointment_reschedule_requests")
    op.drop_index(op.f("ix_appointment_reschedule_requests_appointment_id"), table_name="appointment_reschedule_requests")
    op.drop_table("appointment_reschedule_requests")

    op.drop_index("uq_appointments_doctor_active_slot", table_name="appointments")
    op.drop_index(op.f("ix_appointments_status"), table_name="appointments")
    op.drop_index(op.f("ix_appointments_patient_user_id"), table_name="appointments")
    op.drop_index("ix_appointments_patient_start", table_name="appointments")
    op.drop_index(op.f("ix_appointments_doctor_user_id"), table_name="appointments")
    op.drop_index("ix_appointments_doctor_start", table_name="appointments")
    op.drop_index(op.f("ix_appointments_appointment_date"), table_name="appointments")
    op.drop_table("appointments")

    op.drop_index(op.f("ix_doctor_availability_exceptions_exception_date"), table_name="doctor_availability_exceptions")
    op.drop_index(op.f("ix_doctor_availability_exceptions_doctor_user_id"), table_name="doctor_availability_exceptions")
    op.drop_index("ix_doctor_availability_exceptions_doctor_date", table_name="doctor_availability_exceptions")
    op.drop_table("doctor_availability_exceptions")

    op.drop_index("ix_doctor_availability_doctor_weekday_active", table_name="doctor_availability")
    op.drop_index(op.f("ix_doctor_availability_doctor_user_id"), table_name="doctor_availability")
    op.drop_table("doctor_availability")
