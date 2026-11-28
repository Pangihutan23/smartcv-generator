from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anyio import CapacityLimiter
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.endpoints.health import DEPENDENCY_RESPONSES, ready_health
from app.api.v1.router import router
from app.core.config import Settings
from app.core.exceptions import configure_error_handling
from app.core.logging import configure_logging, logger
from app.core.security import dummy_password_hash
from app.db.session import create_db_engine, create_session_factory
from app.schemas.health import AppInfo, HealthResponse
from app.services.assistant_state import AssistantState


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = Settings() if settings is None else settings

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.effective_log_level)
        if settings.jwt_secret_key is not None:
            dummy_password_hash()
        url = settings.database_connection_url
        engine = create_db_engine(url) if url is not None else None
        application.state.SessionLocal = create_session_factory(engine) if engine else None
        application.state.assistant_state = AssistantState()
        application.state.assistant_slots = CapacityLimiter(2)
        logger.info(
            "API startup env=%s database_configured=%s", settings.app_env, engine is not None
        )
        try:
            yield
        finally:
            application.state.SessionLocal = None
            if engine is not None:
                engine.dispose()
            logger.info("API shutdown")

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        debug=False,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    application.state.settings = settings
    configure_error_handling(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Accept", "Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )

    @application.get("/", tags=["health"])
    def root() -> AppInfo:
        return AppInfo(name=settings.app_name, version=settings.app_version)

    @application.get("/health/live", tags=["health"])
    def live() -> HealthResponse:
        return HealthResponse()

    application.add_api_route(
        "/health/ready",
        ready_health,
        methods=["GET"],
        tags=["health"],
        responses=DEPENDENCY_RESPONSES,
    )
    application.include_router(router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
