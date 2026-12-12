from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["name"] == "MediAssist AI"
    assert body["data"]["api_prefix"] == "/api/v1"
    assert body["data"]["docs_url"] == "/docs"


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["service"] == "MediAssist AI"
    assert body["data"]["status"] in {"healthy", "degraded"}
    assert "database" in body["data"]


def test_api_v1_health_endpoint() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["api_version"] == "v1"
    assert body["data"]["service"] == "MediAssist AI"


def test_system_info_endpoint_exposes_no_secrets() -> None:
    fake_settings = Settings(
        SECRET_KEY="test-secret-key-do-not-leak",
        SUPABASE_SERVICE_ROLE_KEY="test-service-role-do-not-leak",
        GEMINI_API_KEY="test-gemini-key-do-not-leak",
        DATABASE_URL="postgresql://postgres:db-password-do-not-leak@localhost:5432/mediassist",
    )
    with patch("app.services.system_service.get_settings", return_value=fake_settings):
        response = client.get("/api/v1/system/info")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["app_name"] == "MediAssist AI"
    assert data["api_prefix"] == "/api/v1"
    assert len(data["ai_slots"]) == 4

    serialized = response.text
    for secret_value in (
        "test-secret-key-do-not-leak",
        "test-service-role-do-not-leak",
        "test-gemini-key-do-not-leak",
        "db-password-do-not-leak",
    ):
        assert secret_value not in serialized


def test_docs_endpoint_available() -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_cors_headers_for_frontend_origin() -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_not_found_returns_structured_error() -> None:
    response = client.get("/api/v1/non-existent-route")
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["status_code"] == 404
    assert body["error"]["code"] == "HTTP_404"
