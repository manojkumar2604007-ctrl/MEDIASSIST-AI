from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.audit_log import AuditEventType, AuditLog


class AuditRepository:
    """Append-only persistence layer for security audit events."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_log(
        self,
        *,
        actor_user_id: Optional[UUID],
        target_user_id: Optional[UUID],
        event_type: AuditEventType | str,
        resource_type: str,
        resource_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            event_type=event_type.value if isinstance(event_type, AuditEventType) else str(event_type),
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=metadata,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def list_logs(
        self,
        *,
        event_type: Optional[str] = None,
        resource_type: Optional[str] = None,
        actor_user_id: Optional[UUID] = None,
        target_user_id: Optional[UUID] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditLog], int]:
        filters = []
        if event_type:
            filters.append(AuditLog.event_type == event_type)
        if resource_type:
            filters.append(AuditLog.resource_type == resource_type)
        if actor_user_id is not None:
            filters.append(AuditLog.actor_user_id == actor_user_id)
        if target_user_id is not None:
            filters.append(AuditLog.target_user_id == target_user_id)

        count_stmt = select(func.count(AuditLog.id))
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(self.db.execute(count_stmt).scalar() or 0)

        stmt = (
            select(AuditLog)
            .options(joinedload(AuditLog.actor), joinedload(AuditLog.target))
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if filters:
            stmt = stmt.where(*filters)

        logs = list(self.db.execute(stmt).scalars().unique().all())
        return logs, total
