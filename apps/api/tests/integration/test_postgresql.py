from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.db.session import create_db_engine
from app.db.vector import EXTENSION_VERSION_SQL
from app.main import create_app

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def connection(postgres_settings: Settings) -> Iterator[Connection]:
    url = postgres_settings.database_connection_url
    assert url is not None
    engine = create_db_engine(url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            yield connection
    except SQLAlchemyError as error:
        pytest.fail(f"SmartCV AI database check failed ({type(error).__name__}).", pytrace=False)
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def postgres_client(postgres_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(postgres_settings)) as test_client:
        yield test_client


def test_connection_identity(connection: Connection) -> None:
    result = connection.execute(
        text(
            "SELECT current_database(), current_user, host(inet_server_addr()), inet_server_port()"
        )
    ).one()
    assert tuple(result) == ("smartcv_ai", "smartcv_app", "127.0.0.1", 5433)


def test_select_one(connection: Connection) -> None:
    assert connection.scalar(text("SELECT 1")) == 1


def test_database_health_and_readiness(postgres_client: TestClient) -> None:
    database = postgres_client.get("/api/v1/health/database")
    assert database.status_code == 200
    assert database.json() == {"status": "ok"}
    ready = postgres_client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ok", "database": "ok", "vector": "ok"}


def test_vector_extension(connection: Connection) -> None:
    assert connection.scalar(EXTENSION_VERSION_SQL) == "0.8.6"


def test_vector_operation(postgres_client: TestClient) -> None:
    response = postgres_client.get("/api/v1/health/vector")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": "0.8.6",
        "cosine_distance": pytest.approx(0.008539866016, abs=1e-8),
    }
