from datetime import UTC, datetime
from math import ceil
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import (
    AppSettings,
    Claims,
    CurrentActiveUser,
    DatabaseSession,
    JWTSecret,
    require_frontend_origin,
)
from app.core.config import Settings
from app.repositories.auth_session_repository import list_active_sessions
from app.schemas.auth import AccessTokenResponse, ChangePassword, Login, Registration, SessionView
from app.schemas.user import UserView
from app.services import auth_service, user_service
from app.services.auth_service import TokenPair
from app.services.token_service import ACCESS_TOKEN_SECONDS

router = APIRouter(prefix="/auth", tags=["auth"])
REFRESH_COOKIE = "smartcv_refresh"


def cookie_flags(settings: Settings) -> dict:
    origin = urlsplit(settings.frontend_url)
    local_http = origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1", "::1"}
    return {
        "path": f"{settings.api_v1_prefix}/auth",
        "httponly": True,
        "samesite": "lax",
        "secure": settings.app_env == "production" or not local_http,
    }


def clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(REFRESH_COOKIE, **cookie_flags(settings))


def send_tokens(response: Response, settings: Settings, tokens: TokenPair) -> AccessTokenResponse:
    max_age = max(0, ceil((tokens.expires_at - datetime.now(UTC)).total_seconds()))
    response.set_cookie(
        REFRESH_COOKIE, tokens.refresh_token, max_age=max_age, **cookie_flags(settings)
    )
    response.headers["Cache-Control"] = "no-store"
    return AccessTokenResponse(access_token=tokens.access_token, expires_in=ACCESS_TOKEN_SECONDS)


@router.post("/register", status_code=201)
def register(data: Registration, db: DatabaseSession) -> UserView:
    return UserView.model_validate(auth_service.register_user(db, data))


@router.post("/login")
def login(
    data: Login,
    request: Request,
    response: Response,
    db: DatabaseSession,
    settings: AppSettings,
    secret: JWTSecret,
) -> AccessTokenResponse:
    tokens = auth_service.login_user(
        db, data.email, data.password, secret, request.headers.get("user-agent")
    )
    return send_tokens(response, settings, tokens)


@router.post("/refresh", dependencies=[Depends(require_frontend_origin)])
def refresh(
    request: Request,
    response: Response,
    db: DatabaseSession,
    settings: AppSettings,
    secret: JWTSecret,
) -> AccessTokenResponse:
    tokens = auth_service.rotate_refresh_token(db, request.cookies.get(REFRESH_COOKIE), secret)
    return send_tokens(response, settings, tokens)


@router.post("/logout", status_code=204, dependencies=[Depends(require_frontend_origin)])
def logout(
    request: Request, response: Response, db: DatabaseSession, settings: AppSettings
) -> None:
    auth_service.logout_user(db, request.cookies.get(REFRESH_COOKIE))
    clear_refresh_cookie(response, settings)


@router.get("/me")
def me(response: Response, user: CurrentActiveUser) -> UserView:
    response.headers["Cache-Control"] = "no-store"
    return UserView.model_validate(user)


@router.post("/change-password", status_code=204)
def change_password(
    data: ChangePassword,
    response: Response,
    db: DatabaseSession,
    claims: Claims,
    settings: AppSettings,
) -> None:
    auth_service.change_password(db, claims, data.current_password, data.new_password)
    clear_refresh_cookie(response, settings)


@router.get("/sessions")
def sessions(
    response: Response, db: DatabaseSession, claims: Claims, user: CurrentActiveUser
) -> list[SessionView]:
    response.headers["Cache-Control"] = "no-store"
    return [
        SessionView(
            id=session.id,
            expires_at=session.expires_at,
            created_at=session.created_at,
            last_used_at=session.last_used_at,
            user_agent=session.user_agent,
            current=session.id == claims.session_id,
        )
        for session in list_active_sessions(db, user.id, datetime.now(UTC))
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(
    session_id: UUID, response: Response, db: DatabaseSession, claims: Claims, settings: AppSettings
) -> None:
    user_service.revoke_owned_session(db, claims, session_id)
    if session_id == claims.session_id:
        clear_refresh_cookie(response, settings)


@router.delete("/sessions", status_code=204)
def revoke_all_sessions(
    response: Response, db: DatabaseSession, claims: Claims, settings: AppSettings
) -> None:
    user_service.revoke_own_sessions(db, claims)
    clear_refresh_cookie(response, settings)
