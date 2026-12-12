from typing import Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.user import User


class AdminRepository:
    """Read-only administrative user & profile summary queries for Phase 3."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_users(
        self,
        *,
        search: Optional[str] = None,
        role: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[User], int]:
        filters = []
        if role:
            filters.append(User.role == role)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    User.email.ilike(pattern),
                    User.full_name.ilike(pattern),
                )
            )

        count_stmt = select(func.count(User.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self.db.execute(count_stmt).scalar() or 0)

        stmt = (
            select(User)
            .options(
                joinedload(User.patient_profile),
                joinedload(User.doctor_profile),
                joinedload(User.doctor_auth_profile),
            )
            .order_by(User.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if filters:
            stmt = stmt.where(*filters)

        users = list(self.db.execute(stmt).scalars().unique().all())
        return users, total

    def get_user_detail(self, user_id: UUID) -> Optional[User]:
        stmt = (
            select(User)
            .options(
                joinedload(User.patient_profile),
                joinedload(User.doctor_profile),
                joinedload(User.doctor_auth_profile),
            )
            .where(User.id == user_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()
