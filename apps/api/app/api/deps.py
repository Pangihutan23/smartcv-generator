from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.exceptions import (
    ApplicationError,
    AuthenticationUnavailable,
    DatabaseUnavailable,
    InvalidToken,
    OriginRejected,
)
from app.models.user import User
from app.repositories.auth_session_repository import get_authorized_user
from app.services.token_service import AccessClaims, verify_access_token


def get_db(request: Request) -> Iterator[Session]:
    session_local: sessionmaker[Session] | None = getattr(request.app.state, "SessionLocal", None)
    if session_local is None:
        raise DatabaseUnavailable

    # Session.close rolls back any open transaction and returns the connection to the pool.
    with session_local() as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_db)]


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


AppSettings = Annotated[Settings, Depends(get_settings)]


def get_jwt_secret(settings: AppSettings) -> str:
    if settings.jwt_secret_key is None:
        raise AuthenticationUnavailable
    return settings.jwt_secret_key.get_secret_value()


JWTSecret = Annotated[str, Depends(get_jwt_secret)]
BearerToken = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def get_access_claims(credentials: BearerToken, secret: JWTSecret) -> AccessClaims:
    if credentials is None:
        raise InvalidToken
    return verify_access_token(credentials.credentials, secret)


Claims = Annotated[AccessClaims, Depends(get_access_claims)]


def get_current_user(db: DatabaseSession, claims: Claims) -> User:
    user = get_authorized_user(db, claims.user_id, claims.session_id, datetime.now(UTC))
    if user is None:
        raise InvalidToken
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_active_user(user: CurrentUser) -> User:
    if not user.is_active:
        raise InvalidToken
    return user


CurrentActiveUser = Annotated[User, Depends(get_current_active_user)]


def get_current_user_id(user: CurrentActiveUser) -> UUID:
    return user.id


CurrentUserID = Annotated[UUID, Depends(get_current_user_id)]


def require_frontend_origin(request: Request, settings: AppSettings) -> None:
    if request.headers.getlist("origin") != [settings.frontend_url]:
        raise OriginRejected


class UnsupportedJSONType(ApplicationError):
    status = 415
    code = "unsupported_media_type"
    message = "Send this request as application/json."


def require_json_content(request: Request) -> None:
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if (
        media_type
        and media_type != "application/json"
        and not (media_type.startswith("application/") and media_type.endswith("+json"))
    ):
        raise UnsupportedJSONType
