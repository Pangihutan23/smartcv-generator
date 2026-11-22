from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_create_app_and_openapi(test_settings: Settings, client: TestClient) -> None:
    application = create_app(test_settings)
    assert not application.debug
    expected_routes = {
        "/",
        "/health/live",
        "/health/ready",
        "/api/v1/health",
        "/api/v1/health/database",
        "/api/v1/health/vector",
    }
    schema = client.get("/openapi.json").json()
    assert expected_routes <= set(schema["paths"])
    assert "/api/v1/auth/login" in schema["paths"]
    assert "/api/v1/users/me" in schema["paths"]
    assert "503" in schema["paths"]["/health/ready"]["get"]["responses"]
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_root(client: TestClient) -> None:
    result = client.get("/")
    assert result.status_code == 200
    assert result.json() == {"status": "ok", "name": "SmartCV AI", "version": "0.1.0"}


def test_live(client: TestClient) -> None:
    result = client.get("/health/live")
    assert result.status_code == 200
    assert result.json() == {"status": "ok"}


def test_api_health(client: TestClient) -> None:
    result = client.get("/api/v1/health")
    assert result.status_code == 200
    assert result.json() == {"status": "ok"}


def test_database_checks_report_unconfigured_service(client: TestClient) -> None:
    for path in ("/health/ready", "/api/v1/health/database", "/api/v1/health/vector"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "database_unavailable"


def test_cors(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    rejected = client.get("/api/v1/health", headers={"Origin": "https://other.example"})
    assert "access-control-allow-origin" not in rejected.headers
