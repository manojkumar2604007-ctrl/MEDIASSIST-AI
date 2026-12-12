from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.audit_log import AuditEventType
from app.repositories.audit_repository import AuditRepository
from app.schemas.audit import AuditLogItem, AuditLogListData


class AuditService:
    """Append-only audit logging and admin query service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AuditRepository(db)

    def record(
        self,
        *,
        actor_user_id: Optional[UUID],
        target_user_id: Optional[UUID],
        event_type: AuditEventType,
        resource_type: str,
        resource_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> None:
        self.repo.create_log(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata=metadata,
        )

    def list_audit_logs(
        self,
        *,
        event_type: Optional[str] = None,
        resource_type: Optional[str] = None,
        actor_user_id: Optional[UUID] = None,
        target_user_id: Optional[UUID] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AuditLogListData:
        logs, total = self.repo.list_logs(
            event_type=event_type,
            resource_type=resource_type,
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            limit=limit,
            offset=offset,
        )
        items = [
            AuditLogItem(
                id=entry.id,
                actor_user_id=entry.actor_user_id,
                actor_email=entry.actor.email if entry.actor is not None else None,
                target_user_id=entry.target_user_id,
                target_email=entry.target.email if entry.target is not None else None,
                event_type=entry.event_type,
                resource_type=entry.resource_type,
                resource_id=entry.resource_id,
                metadata=entry.metadata_json,
                created_at=entry.created_at,
            )
            for entry in logs
        ]
        return AuditLogListData(total=total, logs=items)
