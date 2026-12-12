from unittest.mock import MagicMock, patch

from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.database import create_db_engine
from app.services.database_health import check_database_health


def test_database_url_normalization() -> None:
    settings_postgres = Settings(DATABASE_URL="postgres://user:pass@db.example.com:5432/postgres")
    assert settings_postgres.normalized_database_url == (
        "postgresql+psycopg://user:pass@db.example.com:5432/postgres"
    )

    settings_postgresql = Settings(
        DATABASE_URL="postgresql://user:pass@db.example.com:5432/postgres"
    )
    assert settings_postgresql.normalized_database_url == (
        "postgresql+psycopg://user:pass@db.example.com:5432/postgres"
    )


def test_database_health_when_unconfigured() -> None:
    settings = Settings(DATABASE_URL="")
    assert create_db_engine(settings) is None

    status = check_database_health(settings)
    assert status.configured is False
    assert status.connected is False
    assert status.status == "not_configured"


def test_database_health_when_connected_mocked() -> None:
    settings = Settings(DATABASE_URL="postgresql://user:pass@localhost:5432/mediassist")
    mock_conn = MagicMock()
    mock_conn.__enter__.return_value = mock_conn
    mock_conn.__exit__.return_value = False
    mock_conn.execute.side_effect = [
        MagicMock(scalar=lambda: 1),
        MagicMock(scalar=lambda: True),
    ]

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"
    mock_engine.connect.return_value = mock_conn

    with patch("app.services.database_health.get_engine", return_value=mock_engine):
        status = check_database_health(settings)

    assert status.configured is True
    assert status.connected is True
    assert status.status == "healthy"
    assert status.pgvector_available is True


def test_database_health_handles_connection_error_without_leaking_credentials() -> None:
    secret_url = "postgresql://postgres:super_secret_password@db.example.supabase.co:5432/postgres"
    settings = Settings(DATABASE_URL=secret_url)

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"
    mock_engine.connect.side_effect = OperationalError("SELECT 1", {}, Exception("super_secret_password"))

    with patch("app.services.database_health.get_engine", return_value=mock_engine):
        status = check_database_health(settings)

    assert status.configured is True
    assert status.connected is False
    assert status.status == "unhealthy"
    assert "super_secret_password" not in status.detail
