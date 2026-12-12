from datetime import datetime, timezone
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Standard structured API response envelope."""

    success: bool = True
    message: str
    data: T
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DatabaseHealthStatus(BaseModel):
    configured: bool
    connected: bool
    status: str
    driver: Optional[str] = None
    pgvector_available: Optional[bool] = None
    detail: str


class RootInfoData(BaseModel):
    name: str
    description: str
    version: str
    environment: str
    api_prefix: str
    docs_url: str
    health_url: str


class HealthData(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database: DatabaseHealthStatus


class ApiV1HealthData(BaseModel):
    status: str
    api_version: str
    service: str
    app_version: str
    database: DatabaseHealthStatus


class SystemInfoData(BaseModel):
    app_name: str
    app_version: str
    environment: str
    api_prefix: str
    docs_enabled: bool
    cors_origins: list[str]
    integrations: dict[str, bool]
    ai_slots: list[dict[str, str]]
    database: DatabaseHealthStatus
