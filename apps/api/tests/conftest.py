from collections.abc import Iterator
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from pydantic_settings import SettingsError
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import Settings
from app.db.session import create_db_engine
from app.main import create_app


@pytest.fixture
def test_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    for field in Settings.model_fields:
        monkeypatch.delenv(f"SMARTCV_{field.upper()}", raising=False)
        monkeypatch.delenv(f"smartcv_{field}", raising=False)
    return Settings(_env_file=None, app_env="test")


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(test_settings)) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def postgres_settings() -> Settings:
    try:
        settings = Settings()
    except (SettingsError, ValidationError):
        pytest.fail("Review the invalid project environment configuration locally.", pytrace=False)
    if settings.database_connection_url is None:
        pytest.skip(
            "DATABASE_URL is missing from the project .env and SMARTCV_DATABASE_URL is unset."
        )
    return settings


@pytest.fixture
def isolated_db(postgres_settings: Settings) -> Iterator[Connection]:
    url = postgres_settings.database_connection_url
    assert url is not None
    engine = create_db_engine(url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                yield connection
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


@pytest.fixture
def auth_client(postgres_settings: Settings, isolated_db: Connection) -> Iterator[TestClient]:
    settings = postgres_settings.model_copy(
        update={
            "jwt_secret_key": SecretStr(token_urlsafe(48)),
            "frontend_url": "http://localhost:3000",
            "app_env": "test",
        }
    )
    app = create_app(settings)

    def database() -> Iterator[Session]:
        with Session(
            bind=isolated_db, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as db:
            yield db

    app.dependency_overrides[get_db] = database
    with TestClient(app) as client:
        yield client
