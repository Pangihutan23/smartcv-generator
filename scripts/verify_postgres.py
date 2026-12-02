"""Verify the local SmartCV AI database without modifying it."""

import math
import sys
import warnings
from getpass import GetPassWarning, getpass

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from pgvector.sqlalchemy import VECTOR
from sqlalchemy import URL, cast, create_engine, literal, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

HOST = "127.0.0.1"
PORT = 5433
DATABASE = "smartcv_ai"
USER = "smartcv_app"
CONNECT_ARGS = {"connect_timeout": 5, "options": "-c default_transaction_read_only=on"}
HEALTH_SQL = """
    SELECT 1, current_database(), current_user, host(inet_server_addr()),
           inet_server_port(), current_setting('server_version_num')::int,
           current_setting('server_encoding'), current_setting('password_encryption'),
           current_setting('transaction_read_only'),
           (SELECT extversion FROM pg_extension WHERE extname = 'vector'),
           (SELECT pg_get_userbyid(datdba) = current_user
            FROM pg_database WHERE datname = current_database()),
           (SELECT rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole
                    OR rolreplication OR rolbypassrls)
            FROM pg_roles WHERE rolname = current_user)
"""
VECTOR_SQL = "SELECT '[1,2,3]'::vector, '[1,2,3]'::vector <=> '[1,2,4]'::vector"


class VerificationError(Exception):
    """A failed expectation whose message can be displayed safely."""


def check_health(row):
    expected = (
        1,
        DATABASE,
        USER,
        HOST,
        PORT,
        170011,
        "UTF8",
        "scram-sha-256",
        "on",
        "0.8.6",
        True,
        True,
    )
    if tuple(row) != expected:
        raise VerificationError(
            "Identitas, versi, pengodean, hak role, atau ekstensi tidak sesuai konfigurasi."
        )


def check_vector(values, distance):
    expected_distance = 1 - 17 / math.sqrt(14 * 21)
    if values != [1, 2, 3] or not math.isclose(float(distance), expected_distance, abs_tol=1e-6):
        raise VerificationError(
            "Tipe vector atau jarak kosinus tidak menghasilkan nilai yang diharapkan."
        )
    return float(distance)


def verify_psycopg(password):
    with psycopg.connect(
        host=HOST,
        port=PORT,
        dbname=DATABASE,
        user=USER,
        password=password,
        autocommit=True,
        **CONNECT_ARGS,
    ) as connection:
        check_health(connection.execute(HEALTH_SQL).fetchone())
        register_vector(connection)
        vector, distance = connection.execute(VECTOR_SQL).fetchone()
        if not isinstance(vector, Vector):
            raise VerificationError("Adaptor Psycopg tidak mengembalikan objek pgvector.Vector.")
        return check_vector(vector.to_list(), distance)


def verify_sqlalchemy(password):
    url = URL.create(
        "postgresql+psycopg",
        username=USER,
        password=password,
        host=HOST,
        port=PORT,
        database=DATABASE,
    )
    engine = create_engine(url, connect_args=CONNECT_ARGS, poolclass=NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            check_health(connection.execute(text(HEALTH_SQL)).one())
            left = cast(literal([1, 2, 3], type_=VECTOR(3)), VECTOR(3))
            right = cast(literal([1, 2, 4], type_=VECTOR(3)), VECTOR(3))
            values, distance = connection.execute(select(left, left.cosine_distance(right))).one()
            return check_vector(values, distance)
    finally:
        engine.dispose()


def main():
    stage = "prompt"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Password smartcv_app: ")
        if not password:
            raise VerificationError("Password kosong.")
        stage = "Psycopg"
        psycopg_distance = verify_psycopg(password)
        print(f"Psycopg dan adaptor pgvector lulus. Jarak kosinus {psycopg_distance:.12f}.")
        stage = "SQLAlchemy"
        sqlalchemy_distance = verify_sqlalchemy(password)
        print(f"SQLAlchemy dan tipe VECTOR lulus. Jarak kosinus {sqlalchemy_distance:.12f}.")
        print(
            "SELECT 1, identitas instance, kepemilikan, hak role, dan pgvector 0.8.6 terverifikasi."
        )
        return 0
    except VerificationError as error:
        print(f"{stage}: {error}", file=sys.stderr)
    except (KeyboardInterrupt, EOFError, GetPassWarning):
        print("Gunakan terminal interaktif yang mendukung input tanpa gema.", file=sys.stderr)
    except (psycopg.Error, SQLAlchemyError, OSError, TypeError, ValueError) as error:
        # Database exception details can contain connection parameters.
        print(
            f"{stage} gagal ({type(error).__name__}). "
            "Periksa status server, kredensial, dan log lokal.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    sys.exit(main())
