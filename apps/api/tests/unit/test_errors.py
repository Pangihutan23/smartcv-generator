from secrets import token_urlsafe

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.main import create_app


def test_not_found_and_method_not_allowed(client: TestClient) -> None:
    missing = client.get("/missing")
    assert missing.status_code == 404
    assert missing.json() == {"error": {"code": "http_error", "message": "Not Found"}}
    method_error = client.post("/health/live")
    assert method_error.status_code == 405
    assert method_error.headers["allow"] == "GET"


def test_validation_does_not_echo_input(test_settings: Settings) -> None:
    application = create_app(test_settings)

    @application.get("/value")
    def read_value(value: int) -> int:
        return value

    with TestClient(application) as client:
        marker = token_urlsafe(12)
        response = client.get("/value", params={"value": marker})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert marker not in response.text


def test_production_error_responses_and_logs_are_sanitized(
    test_settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    settings = test_settings.model_copy(update={"app_env": "production", "debug": True})
    application: FastAPI = create_app(settings)
    marker = token_urlsafe(12)

    @application.get("/unexpected-error")
    def fail_unexpectedly() -> None:
        raise RuntimeError(marker)

    @application.get("/connection-error")
    def fail_connection() -> None:
        raise OperationalError(None, None, OSError(marker))

    @application.get("/explicit-error")
    def fail_explicitly() -> None:
        raise HTTPException(status_code=500, detail=marker)

    with TestClient(application) as client:
        for path in ("/unexpected-error", "/explicit-error"):
            result = client.get(path, headers={"Origin": "http://localhost:3000"})
            assert result.status_code == 500
            assert result.json()["error"]["code"] == "internal_error"
            assert result.headers["access-control-allow-origin"] == "http://localhost:3000"
            assert marker not in result.text
        failure = client.get("/connection-error")
        assert failure.status_code == 503
        assert failure.json()["error"]["code"] == "database_unavailable"
        assert marker not in failure.text
    assert "RuntimeError" in caplog.text
    assert marker not in caplog.text
