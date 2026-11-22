from math import isclose

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import cast, literal, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import VectorUnavailable

EXTENSION_VERSION_SQL = text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")


def check_vector(session: Session) -> tuple[str, float]:
    """Verify the extension and the SQLAlchemy vector type via read-only queries."""
    try:
        version = session.execute(EXTENSION_VERSION_SQL).scalar_one_or_none()
        if not version:
            raise VectorUnavailable

        vector_type = VECTOR(3)
        left = cast(literal([1, 2, 3], type_=vector_type), vector_type)
        right = cast(literal([1, 2, 4], type_=vector_type), vector_type)
        values, distance = session.execute(select(left, left.cosine_distance(right))).one()
    except SQLAlchemyError as exc:
        raise VectorUnavailable from exc

    if (
        values != [1, 2, 3]
        or distance is None
        or not isclose(distance, 0.008539866016, abs_tol=1e-8)
    ):
        raise VectorUnavailable
    return version, float(distance)
