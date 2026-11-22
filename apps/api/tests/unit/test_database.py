from secrets import token_urlsafe
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.exceptions import DatabaseUnavailable, VectorUnavailable
from app.db.base import Base
from app.db.session import check_database, create_db_engine, create_session_factory
from app.db.vector import check_vector


def test_engine_pool_and_session_factory() -> None:
    url = URL.create(
        "postgresql+psycopg",
        username="smartcv_app",
        password=token_urlsafe(12),
        host="127.0.0.1",
        port=5433,
        database="smartcv_ai",
    )
    engine = create_db_engine(url)
    try:
        assert engine.dialect.driver == "psycopg"
        assert engine.pool.size() == 5
        assert engine.pool.timeout() == 5
        assert engine.hide_parameters
        assert {"users", "auth_sessions", "user_profiles"} <= set(Base.metadata.tables)
        with create_session_factory(engine)() as session:
            assert session.bind is engine
            assert not session.autoflush
            assert not session.in_transaction()
        assert engine.pool.checkedout() == 0
    finally:
        engine.dispose()


def test_database_probe_does_not_hide_disconnection() -> None:
    session = MagicMock(spec=Session)
    session.execute.side_effect = OperationalError(None, None, OSError())
    with pytest.raises(DatabaseUnavailable):
        check_database(session)


def test_vector_probe_requires_extension() -> None:
    session = MagicMock(spec=Session)
    session.execute.return_value.scalar_one_or_none.return_value = None
    with pytest.raises(VectorUnavailable):
        check_vector(session)
    assert session.execute.call_count == 1
