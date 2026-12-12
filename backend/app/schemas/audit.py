from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: Optional[UUID] = None
    actor_email: Optional[str] = None
    target_user_id: Optional[UUID] = None
    target_email: Optional[str] = None
    event_type: str
    resource_type: str
    resource_id: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None
    created_at: datetime


class AuditLogListData(BaseModel):
    total: int
    logs: list[AuditLogItem]
