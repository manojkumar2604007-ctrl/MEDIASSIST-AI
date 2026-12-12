import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import reset_database_state
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.schemas.system import ApiResponse, HealthData, RootInfoData
from app.services.system_service import get_backend_health, get_root_info

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    yield
    reset_database_state()
    logger.info("Shutting down %s", settings.APP_NAME)


def create_application() -> FastAPI:
    current_settings = get_settings()
    application = FastAPI(
        title=current_settings.APP_NAME,
        description=(
            "MediAssist AI – AI-Powered Ophthalmology & Eye Care Collaboration Platform. "
            "Clinician support and eye-care record management API."
        ),
        version=current_settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=current_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        if request.url.path.startswith(current_settings.API_V1_PREFIX):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @application.get("/", response_model=ApiResponse[RootInfoData], tags=["Root"])
    def root() -> ApiResponse[RootInfoData]:
        """Return application metadata and entry endpoints."""
        return ApiResponse(
            success=True,
            message=f"Welcome to {current_settings.APP_NAME} API.",
            data=get_root_info(current_settings),
        )

    @application.get("/health", response_model=ApiResponse[HealthData], tags=["Health"])
    def health() -> ApiResponse[HealthData]:
        """Return backend health status."""
        return ApiResponse(
            success=True,
            message="Backend service is healthy.",
            data=get_backend_health(current_settings),
        )

    application.include_router(api_v1_router, prefix=current_settings.API_V1_PREFIX)
    return application


app = create_application()
