from fastapi import APIRouter

from app.schemas.system import ApiResponse, ApiV1HealthData, SystemInfoData
from app.services.system_service import get_api_v1_health, get_system_info

router = APIRouter(tags=["System & Health"])


@router.get("/health", response_model=ApiResponse[ApiV1HealthData], summary="API v1 health check")
def api_v1_health() -> ApiResponse[ApiV1HealthData]:
    """Return API version v1 health and database readiness status."""
    data = get_api_v1_health()
    return ApiResponse(
        success=True,
        message="MediAssist AI API v1 is operational.",
        data=data,
    )


@router.get(
    "/system/info",
    response_model=ApiResponse[SystemInfoData],
    summary="Safe system configuration information",
)
def system_info() -> ApiResponse[SystemInfoData]:
    """Return non-sensitive application configuration and integration readiness."""
    data = get_system_info()
    return ApiResponse(
        success=True,
        message="System configuration retrieved successfully.",
        data=data,
    )
