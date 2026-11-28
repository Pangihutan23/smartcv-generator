from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import (
    BaseSettings,
    EnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parents[4]
ENV_FILE = PROJECT_ROOT / ".env"

AppEnvironment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


def normalize_origin(value: str) -> str:
    url = HttpUrl(value)
    if url.username is not None or url.password is not None or url.query or url.fragment:
        raise ValueError("An origin must contain only its scheme, host, and optional port.")
    if url.path not in ("", "/", None):
        raise ValueError("An origin must not contain a path.")
    return str(url).removesuffix("/")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="SmartCV AI", min_length=1)
    app_env: AppEnvironment = "development"
    app_version: str = Field(default="0.1.0", min_length=1)
    debug: bool = False
    database_url: SecretStr | None = Field(default=None, repr=False)
    app_secret_key: SecretStr | None = Field(default=None, repr=False)
    jwt_secret_key: SecretStr | None = Field(default=None, repr=False)
    frontend_url: str = "http://localhost:3000"
    cors_origins: list[str] = Field(default_factory=list)
    api_v1_prefix: str = Field(default="/api/v1", pattern=r"^/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*$")
    log_level: LogLevel = "INFO"
    resume_upload_mb: int = Field(10, ge=1, le=25)
    resume_pdf_pages: int = Field(20, ge=1, le=60)
    resume_archive_mb: int = Field(32, ge=1, le=64)
    resume_archive_entries: int = Field(400, ge=1, le=1000)
    resume_timeout_seconds: float = Field(15, ge=0.1, le=60)
    assistant_timeout_seconds: float = Field(35, ge=2, le=60)
    llm_existing_config_file: Path | None = Field(default=None, repr=False)
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = Field(default=None, repr=False)
    llm_api_key: SecretStr | None = Field(default=None, repr=False)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Namespaced process variables avoid collisions with tools that also set DEBUG.
        app_env = EnvSettingsSource(settings_cls, env_prefix="SMARTCV_", env_ignore_empty=True)
        return init_settings, app_env, dotenv_settings, file_secret_settings

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET_KEY must contain at least 32 bytes.")
        return value

    @field_validator("frontend_url")
    @classmethod
    def validate_frontend_url(cls, value: str) -> str:
        return normalize_origin(value)

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, values: list[str]) -> list[str]:
        return [normalize_origin(value) for value in values]

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        raw_url = value.get_secret_value()
        try:
            url = make_url(raw_url)
        except (ArgumentError, ValueError):
            raise ValueError("Invalid DATABASE_URL for SmartCV AI.") from None

        if (
            url.drivername != "postgresql+psycopg"
            or url.username != "smartcv_app"
            or url.host != "127.0.0.1"
            or url.port != 5433
            or url.database != "smartcv_ai"
            or url.query
        ):
            raise ValueError("DATABASE_URL must target smartcv_app at 127.0.0.1:5433/smartcv_ai.")
        if not url.password or url.password == "PASSWORD":
            raise ValueError("Set the URL-encoded password for smartcv_app in DATABASE_URL.")
        return value

    @property
    def database_connection_url(self) -> URL | None:
        if self.database_url is None:
            return None
        return make_url(self.database_url.get_secret_value())

    @property
    def allowed_origins(self) -> list[str]:
        return list(dict.fromkeys([self.frontend_url, *self.cors_origins]))

    @property
    def effective_log_level(self) -> LogLevel:
        if self.debug and self.app_env != "production":
            return "DEBUG"
        return self.log_level
