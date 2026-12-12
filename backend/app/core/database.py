import logging
from typing import Any, Generator, Optional

from fastapi import status
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker[Session]] = None


def create_db_engine(settings: Optional[Settings] = None) -> Optional[Engine]:
    """Create a SQLAlchemy engine for Supabase PostgreSQL when DATABASE_URL is configured."""
    resolved = settings or get_settings()
    db_url = resolved.normalized_database_url
    if not db_url:
        logger.info("DATABASE_URL is not configured; skipping database engine creation.")
        return None

    engine_kwargs: dict[str, Any] = {"pool_pre_ping": True}
    connect_args: dict[str, object] = {}

    if db_url.startswith("postgresql"):
        # Fail fast on unreachable DB hosts and use SSL for remote Supabase connections
        connect_args["connect_timeout"] = 5
        if "localhost" not in db_url and "127.0.0.1" not in db_url and "sslmode=" not in db_url:
            connect_args["sslmode"] = "require"
        engine_kwargs.update(
            {
                "pool_size": 5,
                "max_overflow": 10,
                "pool_recycle": 1800,
                "connect_args": connect_args,
            }
        )
    elif db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        engine_kwargs["connect_args"] = connect_args

    return create_engine(db_url, **engine_kwargs)


def get_engine() -> Optional[Engine]:
    """Return the lazily initialized SQLAlchemy engine, or None if unconfigured."""
    global _engine
    if _engine is None:
        _engine = create_db_engine()
    return _engine


def get_session_factory() -> Optional[sessionmaker[Session]]:
    """Return the lazily initialized SQLAlchemy sessionmaker, or None if unconfigured."""
    global _session_factory
    engine = get_engine()
    if engine is None:
        return None
    if _session_factory is None:
        _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _session_factory


def reset_database_state() -> None:
    """Dispose cached engine/session factory (useful for configuration reload or tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy database session."""
    session_factory = get_session_factory()
    if session_factory is None:
        raise AppError(
            message="Database is not configured. Set DATABASE_URL in backend/.env to enable database access.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="DATABASE_NOT_CONFIGURED",
        )
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
