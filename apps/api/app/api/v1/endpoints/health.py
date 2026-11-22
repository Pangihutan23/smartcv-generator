from fastapi import APIRouter

from app.api.deps import DatabaseSession
from app.db.session import check_database
from app.db.vector import check_vector
from app.schemas.health import DependencyStatus, ErrorResponse, HealthResponse, VectorHealth

router = APIRouter(prefix="/health", tags=["health"])
DEPENDENCY_RESPONSES = {503: {"model": ErrorResponse, "description": "Dependency unavailable"}}


@router.get("")
def api_health() -> HealthResponse:
    return HealthResponse()


@router.get("/database", responses=DEPENDENCY_RESPONSES)
def database_health(session: DatabaseSession) -> HealthResponse:
    check_database(session)
    return HealthResponse()


@router.get("/vector", responses=DEPENDENCY_RESPONSES)
def vector_health(session: DatabaseSession) -> VectorHealth:
    check_database(session)
    version, distance = check_vector(session)
    return VectorHealth(version=version, cosine_distance=distance)


def ready_health(session: DatabaseSession) -> DependencyStatus:
    check_database(session)
    check_vector(session)
    return DependencyStatus()
