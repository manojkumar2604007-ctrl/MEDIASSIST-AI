from app.core.config import Settings, get_settings
from app.schemas.system import (
    ApiV1HealthData,
    HealthData,
    RootInfoData,
    SystemInfoData,
)
from app.services.database_health import check_database_health

FIXED_AI_SLOTS = [
    {"slot": "llm", "provider": "Google Gemini Flash API", "purpose": "Clinical document summarization & Q&A support"},
    {"slot": "embeddings", "provider": "all-MiniLM-L6-v2", "purpose": "Semantic eye-care record text embeddings"},
    {"slot": "ocr", "provider": "Tesseract OCR", "purpose": "Document text extraction from reports & prescriptions"},
    {"slot": "vision_optional", "provider": "Validated Fundus Image Model (Optional)", "purpose": "Optional retinal image decision-support slot"},
]


def get_root_info(settings: Settings | None = None) -> RootInfoData:
    resolved = settings or get_settings()
    return RootInfoData(
        name=resolved.APP_NAME,
        description="AI-Powered Ophthalmology & Eye Care Collaboration Platform API",
        version=resolved.APP_VERSION,
        environment=resolved.APP_ENV,
        api_prefix=resolved.API_V1_PREFIX,
        docs_url="/docs",
        health_url="/health",
    )


def get_backend_health(settings: Settings | None = None) -> HealthData:
    resolved = settings or get_settings()
    db_status = check_database_health(resolved)
    overall_status = "healthy" if (not db_status.configured or db_status.connected) else "degraded"
    return HealthData(
        status=overall_status,
        service=resolved.APP_NAME,
        version=resolved.APP_VERSION,
        environment=resolved.APP_ENV,
        database=db_status,
    )


def get_api_v1_health(settings: Settings | None = None) -> ApiV1HealthData:
    resolved = settings or get_settings()
    db_status = check_database_health(resolved)
    overall_status = "healthy" if (not db_status.configured or db_status.connected) else "degraded"
    return ApiV1HealthData(
        status=overall_status,
        api_version="v1",
        service=resolved.APP_NAME,
        app_version=resolved.APP_VERSION,
        database=db_status,
    )


def get_system_info(settings: Settings | None = None) -> SystemInfoData:
    resolved = settings or get_settings()
    db_status = check_database_health(resolved)
    return SystemInfoData(
        app_name=resolved.APP_NAME,
        app_version=resolved.APP_VERSION,
        environment=resolved.APP_ENV,
        api_prefix=resolved.API_V1_PREFIX,
        docs_enabled=True,
        cors_origins=resolved.cors_origins,
        integrations={
            "database_configured": resolved.database_configured,
            "supabase_configured": resolved.supabase_configured,
            "gemini_configured": resolved.gemini_configured,
            "secret_key_configured": bool(resolved.SECRET_KEY.strip()),
        },
        ai_slots=FIXED_AI_SLOTS,
        database=db_status,
    )
