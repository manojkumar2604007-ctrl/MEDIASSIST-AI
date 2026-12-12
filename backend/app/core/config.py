from functools import lru_cache
import logging
import secrets
from typing import List, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)
_EPHEMERAL_DEV_JWT_SECRET: str | None = None


def _get_ephemeral_dev_jwt_secret() -> str:
    global _EPHEMERAL_DEV_JWT_SECRET
    if _EPHEMERAL_DEV_JWT_SECRET is None:
        _EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(48)
        logger.warning(
            "JWT_SECRET_KEY is not configured; using an ephemeral in-memory key for non-production runtime."
        )
    return _EPHEMERAL_DEV_JWT_SECRET


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = Field(default="MediAssist AI")
    APP_VERSION: str = Field(default="0.1.0")
    APP_ENV: str = Field(default="development")
    API_V1_PREFIX: str = Field(default="/api/v1")
    LOG_LEVEL: str = Field(default="INFO")

    # Database & Supabase
    DATABASE_URL: str = Field(default="")
    SUPABASE_URL: str = Field(default="")
    SUPABASE_SERVICE_ROLE_KEY: str = Field(default="")
    SUPABASE_PROFILE_IMAGES_BUCKET: str = Field(default="profile-images")
    SUPABASE_VERIFICATION_BUCKET: str = Field(default="doctor-verification-documents")
    SUPABASE_FUNDUS_BUCKET: str = Field(default="fundus-images")
    SUPABASE_OCT_BUCKET: str = Field(default="oct-records")
    SUPABASE_MEDICAL_DOCUMENTS_BUCKET: str = Field(default="medical-documents")
    SUPABASE_SIGNED_URL_EXPIRE_SECONDS: int = Field(default=300, ge=30, le=3600)

    # OCR Configuration (Phase 7)
    TESSERACT_CMD: str = Field(default="")
    OCR_DEFAULT_LANGUAGE: str = Field(default="eng")
    OCR_MAX_CONCURRENT_JOBS: int = Field(default=2, ge=1, le=8)
    OCR_MAX_RETRIES: int = Field(default=3, ge=1, le=10)
    OCR_STALE_JOB_MINUTES: int = Field(default=10, ge=1, le=120)

    # AI & Security
    GEMINI_API_KEY: str = Field(default="")
    GEMINI_MODEL: str = Field(default="")
    GEMINI_TIMEOUT_SECONDS: int = Field(default=20, ge=5, le=120)
    GEMINI_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    EMBEDDING_MODEL_NAME: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2"
    )
    EMBEDDING_DIMENSION: int = Field(default=384, ge=384, le=384)
    RAG_CHUNK_SIZE: int = Field(default=700, ge=200, le=2000)
    RAG_CHUNK_OVERLAP: int = Field(default=100, ge=0, le=500)
    RAG_TOP_K: int = Field(default=5, ge=1, le=20)
    AI_RATE_LIMIT_REQUESTS: int = Field(default=15, ge=1, le=120)
    AI_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=10, le=3600)
    AI_EXCLUSIVE_LOCAL_MODEL_MEMORY: bool = Field(default=False)
    AI_CPU_THREADS: int = Field(default=2, ge=1, le=16)

    # Fundus AI Model Configuration (Phase 9)
    FUNDUS_AI_MODEL_NAME: str = Field(
        default="pamixsun/swinv2_tiny_for_glaucoma_classification"
    )
    FUNDUS_AI_MODEL_VERSION: str = Field(
        default="a25a03d9ff23d6fbaf6cd7a329373253f4671c63"
    )
    FUNDUS_AI_MODEL_PATH: str = Field(default="")
    FUNDUS_AI_DEVICE: Literal["auto", "cpu", "cuda"] = Field(default="auto")
    FUNDUS_AI_PREPROCESSING_VERSION: str = Field(default="swinv2-512-rgb-v1")
    FUNDUS_AI_INPUT_SIZE: int = Field(default=512, ge=224, le=1024)
    FUNDUS_AI_MAX_IMAGE_PIXELS: int = Field(default=40_000_000, ge=1_000_000, le=100_000_000)
    FUNDUS_AI_LOCAL_FILES_ONLY: bool = Field(default=False)

    # Appointments & Scheduling Configuration (Phase 10)
    APP_TIMEZONE: str = Field(default="Asia/Kolkata")
    DEFAULT_APPOINTMENT_DURATION_MINUTES: int = Field(default=30, ge=15, le=60)
    APPOINTMENT_BOOKING_RATE_LIMIT_REQUESTS: int = Field(default=20, ge=1, le=200)
    APPOINTMENT_BOOKING_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=10, le=3600)
    APPOINTMENT_CANCELLATION_MIN_NOTICE_HOURS: int = Field(default=0, ge=0, le=168)

    SECRET_KEY: str = Field(default="")
    JWT_SECRET_KEY: str = Field(default="")
    JWT_ALGORITHM: str = Field(default="HS256")
    JWT_ISSUER: str = Field(default="mediassist-ai")
    JWT_AUDIENCE: str = Field(default="mediassist-ai-api")
    TRUST_PROXY_HEADERS: bool = Field(default=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=120)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=90)

    # Cookies & Rate Limiting
    COOKIE_SECURE: bool = Field(default=False)
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = Field(default="lax")
    REFRESH_COOKIE_NAME: str = Field(default="mediassist_refresh_token")
    CSRF_COOKIE_NAME: str = Field(default="mediassist_csrf_token")
    LOGIN_RATE_LIMIT_ATTEMPTS: int = Field(default=5, ge=1, le=100)
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=10, le=3600)

    # CORS / Frontend
    FRONTEND_URL: str = Field(default="http://localhost:3000")

    @field_validator("APP_ENV")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {"development", "staging", "production", "test"}
        if normalized not in allowed:
            return "development"
        return normalized

    @field_validator("COOKIE_SAMESITE", mode="before")
    @classmethod
    def validate_cookie_samesite(cls, value: str) -> str:
        normalized = str(value).strip().lower()
        if normalized not in {"lax", "strict", "none"}:
            return "lax"
        return normalized

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"

    @property
    def is_non_production(self) -> bool:
        return self.APP_ENV in {"development", "test"}

    @property
    def cors_origins(self) -> List[str]:
        origins: List[str] = []
        if self.FRONTEND_URL:
            for item in self.FRONTEND_URL.split(","):
                cleaned = item.strip().rstrip("/")
                if cleaned and cleaned != "*" and cleaned not in origins:
                    origins.append(cleaned)
        if self.is_development:
            for dev_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
                if dev_origin not in origins:
                    origins.append(dev_origin)
        return origins

    @property
    def normalized_database_url(self) -> str:
        """Normalize Postgres URLs for SQLAlchemy + psycopg v3."""
        url = self.DATABASE_URL.strip()
        if not url:
            return ""
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def jwt_signing_key(self) -> str:
        """Return JWT signing secret from environment, refusing empty secrets in production."""
        configured = self.JWT_SECRET_KEY.strip() or self.SECRET_KEY.strip()
        if configured:
            return configured
        if self.is_non_production:
            return _get_ephemeral_dev_jwt_secret()
        raise RuntimeError(
            "JWT_SECRET_KEY must be set in non-development environments."
        )

    @property
    def database_configured(self) -> bool:
        return bool(self.DATABASE_URL.strip())

    @property
    def supabase_configured(self) -> bool:
        return bool(self.SUPABASE_URL.strip())

    @property
    def gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY.strip())

    @property
    def jwt_configured(self) -> bool:
        return bool(self.JWT_SECRET_KEY.strip() or self.SECRET_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
