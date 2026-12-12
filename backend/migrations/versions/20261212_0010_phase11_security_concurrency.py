"""Add PostgreSQL GiST exclusion constraint preventing overlapping active appointments.

Revision ID: 20261212_0010
Revises: 20261212_0009
Create Date: 2026-12-12 11:25:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261212_0010"
down_revision: Union[str, None] = "20261212_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
        op.execute(
            """
            ALTER TABLE appointments
            ADD CONSTRAINT excl_appointments_doctor_active_range
            EXCLUDE USING gist (
                doctor_user_id WITH =,
                tstzrange(start_datetime, end_datetime, '[)') WITH &&
            )
            WHERE (status IN ('PENDING', 'CONFIRMED', 'RESCHEDULE_REQUESTED'))
            """
        )

    # Helpful composite index across both SQLite and PostgreSQL for fast overlap & timeline queries
    op.create_index(
        "ix_appointments_doctor_status_range",
        "appointments",
        ["doctor_user_id", "status", "start_datetime", "end_datetime"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_appointments_doctor_status_range", table_name="appointments")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            """
            ALTER TABLE appointments
            DROP CONSTRAINT IF EXISTS excl_appointments_doctor_active_range
            """
        )
