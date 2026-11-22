from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import quote

import pytest
from pydantic import ValidationError

from app.core.config import ENV_FILE, Settings


def test_root_environment_file(
    test_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert ENV_FILE == Path(__file__).resolve().parents[4] / ".env"
    env_file = tmp_path / ".env"
    env_file.write_text(
        'APP_NAME=Test App\nCORS_ORIGINS=["http://127.0.0.1:3000/"]\n', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=env_file, app_env=test_settings.app_env)
    assert settings.app_name == "Test App"
    assert settings.allowed_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]


def test_encoded_password_is_parsed_and_hidden(test_settings: Settings) -> None:
    value = token_urlsafe(12) + "@:% #+"
    dsn = f"postgresql+psycopg://smartcv_app:{quote(value, safe='')}@127.0.0.1:5433/smartcv_ai"
    validated = Settings(_env_file=None, app_env=test_settings.app_env, database_url=dsn)
    url = validated.database_connection_url
    assert url is not None
    assert url.password == value
    assert value not in repr(validated)
    assert value not in str(url)


@pytest.mark.parametrize(
    ("user", "host", "port", "database", "query"),
    [
        ("postgres", "127.0.0.1", 5433, "smartcv_ai", ""),
        ("smartcv_app", "127.0.0.1", 5432, "smartcv_ai", ""),
        ("smartcv_app", "example.test", 5433, "smartcv_ai", ""),
        ("smartcv_app", "127.0.0.1", 5433, "postgres", ""),
        ("smartcv_app", "127.0.0.1", 5433, "smartcv_ai", "?port=5432"),
    ],
)
def test_rejects_connections_outside_smartcv_cluster(
    test_settings: Settings, user: str, host: str, port: int, database: str, query: str
) -> None:
    value = token_urlsafe(12)
    url = f"postgresql+psycopg://{user}:{value}@{host}:{port}/{database}{query}"
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, app_env=test_settings.app_env, database_url=url)
    assert value not in str(error.value)


@pytest.mark.parametrize(
    "overrides",
    [
        {"cors_origins": ["*"]},
        {"frontend_url": "http://localhost:3000/path"},
        {"api_v1_prefix": "/"},
    ],
)
def test_rejects_invalid_http_configuration(
    test_settings: Settings, overrides: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env=test_settings.app_env, **overrides)


def test_namespaced_process_settings(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEBUG", "tool-release-channel")
    assert not Settings(_env_file=None, app_env=test_settings.app_env).debug
    monkeypatch.setenv("SMARTCV_DEBUG", "true")
    assert Settings(_env_file=None, app_env=test_settings.app_env).debug
