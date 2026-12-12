import logging
from typing import Optional

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.core.database import get_engine
from app.schemas.system import DatabaseHealthStatus

logger = logging.getLogger(__name__)


def check_database_health(settings: Optional[Settings] = None) -> DatabaseHealthStatus:
    """Verify database configuration and connectivity without exposing credentials."""
    resolved = settings or get_settings()
    if not resolved.database_configured:
        return DatabaseHealthStatus(
            configured=False,
            connected=False,
            status="not_configured",
            driver="postgresql+psycopg",
            pgvector_available=None,
            detail=(
                "DATABASE_URL is not set. Configure Supabase PostgreSQL credentials "
                "in backend/.env to test live database connectivity."
            ),
        )

    engine = get_engine()
    if engine is None:
        return DatabaseHealthStatus(
            configured=True,
            connected=False,
            status="unavailable",
            driver="postgresql+psycopg",
            pgvector_available=None,
            detail="Database engine could not be initialized from DATABASE_URL.",
        )

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            pgvector_available: Optional[bool] = None
            if engine.dialect.name == "postgresql":
                ext_result = connection.execute(
                    text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
                ).scalar()
                pgvector_available = bool(ext_result)

        return DatabaseHealthStatus(
            configured=True,
            connected=True,
            status="healthy",
            driver=engine.dialect.name,
            pgvector_available=pgvector_available,
            detail="Database connection verified successfully.",
        )
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        return DatabaseHealthStatus(
            configured=True,
            connected=False,
            status="unhealthy",
            driver=engine.dialect.name,
            pgvector_available=None,
            detail=f"Database connection failed ({type(exc).__name__}). Verify host, SSL, and credentials.",
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Unexpected error during database health check: %s", type(exc).__name__)
        return DatabaseHealthStatus(
            configured=True,
            connected=False,
            status="unhealthy",
            driver=None,
            pgvector_available=None,
            detail=f"Unexpected database check error ({type(exc).__name__}).",
        )
