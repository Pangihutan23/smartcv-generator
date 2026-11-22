from importlib import import_module

from alembic.util import CommandError
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from alembic import context
from app.core.config import Settings
from app.db.base import Base

# Future models are registered when the package imports their mapped classes.
import_module("app.models")
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        dialect_name="postgresql",
        target_metadata=target_metadata,
        compare_type=True,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_migrations(connection)
        return

    url = Settings().database_connection_url
    if url is None:
        raise CommandError("Set DATABASE_URL in the project .env before using Alembic online.")

    engine = create_engine(
        url, poolclass=NullPool, connect_args={"connect_timeout": 3}, hide_parameters=True
    )
    try:
        with engine.connect() as connection:
            run_migrations(connection)
    except SQLAlchemyError as exc:
        raise CommandError(f"Alembic database operation failed ({type(exc).__name__}).") from None
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
