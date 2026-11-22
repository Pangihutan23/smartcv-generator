from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidToken, PasswordResetUnavailable
from app.models.auth_session import AuthSession
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.models.user_profile import UserProfile
from app.services.password_reset_service import (
    complete_password_reset,
    generate_reset_token,
    hash_reset_token,
    request_password_reset,
    validate_reset_token,
)
from app.services.token_service import hash_refresh_token

pytestmark = pytest.mark.integration

AUTH = "/api/v1/auth"
PROFILE = "/api/v1/users/me"
ORIGIN = {"Origin": "http://localhost:3000"}
COOKIE = "smartcv_refresh"


@pytest.fixture
def credentials() -> dict[str, str]:
    return {
        "email": f"{uuid4().hex}@example.org",
        "password": token_urlsafe(18),
        "full_name": "Rina O'Connor",
    }


def register(client: TestClient, data: dict[str, str]) -> UUID:
    result = client.post(f"{AUTH}/register", json=data)
    assert result.status_code == 201, result.text
    assert "password_hash" not in result.json()
    return UUID(result.json()["id"])


def login(client: TestClient, data: dict[str, str]) -> tuple[str, str]:
    result = client.post(f"{AUTH}/login", json={k: data[k] for k in ("email", "password")})
    assert result.status_code == 200, result.text
    assert result.json()["expires_in"] == 900
    assert set(result.json()) == {"access_token", "token_type", "expires_in"}
    cookie = result.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Secure" not in cookie
    assert f"Path={AUTH}" in cookie and "Max-Age=2592000" in cookie
    assert result.headers["cache-control"] == "no-store"
    refresh = result.cookies[COOKIE]
    assert refresh not in result.text
    return result.json()["access_token"], refresh


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def cookie_header(token: str) -> dict[str, str]:
    return {**ORIGIN, "Cookie": f"{COOKIE}={token}"}


def test_registration_normalized_argon2_and_atomic_profile(
    auth_client: TestClient, isolated_db: Connection, credentials: dict[str, str]
) -> None:
    user_id = register(auth_client, {**credentials, "email": credentials["email"].upper()})
    stored = isolated_db.execute(
        select(User.email, User.password_hash).where(User.id == user_id)
    ).one()
    assert stored.email == credentials["email"]
    assert stored.password_hash.startswith("$argon2id$")
    assert credentials["password"] not in stored.password_hash
    assert (
        isolated_db.scalar(select(UserProfile.display_name).where(UserProfile.user_id == user_id))
        == credentials["full_name"]
    )
    duplicate = auth_client.post(f"{AUTH}/register", json=credentials)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "email_already_registered"
    assert (
        isolated_db.scalar(
            select(func.count()).select_from(UserProfile).where(UserProfile.user_id == user_id)
        )
        == 1
    )


@pytest.mark.parametrize(
    ("name", "value"), [("email", "invalid"), ("password", "short"), ("password", "")]
)
def test_invalid_registration(
    auth_client: TestClient, credentials: dict[str, str], name: str, value: str
) -> None:
    response = auth_client.post(f"{AUTH}/register", json={**credentials, name: value})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_login_success_and_generic_failures(
    auth_client: TestClient, isolated_db: Connection, credentials: dict[str, str]
) -> None:
    user_id = register(auth_client, credentials)
    wrong = auth_client.post(
        f"{AUTH}/login", json={"email": credentials["email"], "password": token_urlsafe(18)}
    )
    unknown = auth_client.post(
        f"{AUTH}/login",
        json={"email": f"{uuid4().hex}@example.org", "password": credentials["password"]},
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    access, refresh = login(auth_client, credentials)
    result = auth_client.get(f"{AUTH}/me", headers=bearer(access))
    assert result.status_code == 200
    assert result.json()["last_login_at"]
    assert "password_hash" not in result.json()
    digest = isolated_db.scalar(
        select(AuthSession.refresh_token_hash).where(AuthSession.user_id == user_id)
    )
    assert digest == hash_refresh_token(refresh) and digest != refresh


def test_refresh_rotates_and_reuse_revokes_all_sessions(
    auth_client: TestClient, credentials: dict[str, str]
) -> None:
    register(auth_client, credentials)
    second_access, _ = login(auth_client, credentials)
    original_access, original_refresh = login(auth_client, credentials)
    response = auth_client.post(f"{AUTH}/refresh", headers=cookie_header(original_refresh))
    assert response.status_code == 200
    new_refresh = response.cookies[COOKIE]
    new_access = response.json()["access_token"]
    assert new_refresh != original_refresh
    assert auth_client.get(f"{AUTH}/me", headers=bearer(original_access)).status_code == 401
    assert auth_client.get(f"{AUTH}/me", headers=bearer(new_access)).status_code == 200
    duplicate = auth_client.post(f"{AUTH}/refresh", headers=cookie_header(original_refresh))
    assert duplicate.status_code == 401
    assert (
        auth_client.post(f"{AUTH}/refresh", headers=cookie_header(new_refresh)).status_code == 401
    )
    assert auth_client.get(f"{AUTH}/me", headers=bearer(new_access)).status_code == 401
    assert auth_client.get(f"{AUTH}/me", headers=bearer(second_access)).status_code == 401
    fresh_access, _ = login(auth_client, credentials)
    assert (
        auth_client.post(f"{AUTH}/refresh", headers=cookie_header(original_refresh)).status_code
        == 401
    )
    assert auth_client.get(f"{AUTH}/me", headers=bearer(fresh_access)).status_code == 200


@pytest.mark.parametrize("field", ["expires_at", "revoked_at"])
def test_expired_or_revoked_refresh(
    auth_client: TestClient, isolated_db: Connection, credentials: dict[str, str], field: str
) -> None:
    register(auth_client, credentials)
    access, refresh = login(auth_client, credentials)
    isolated_db.execute(
        update(AuthSession)
        .where(AuthSession.refresh_token_hash == hash_refresh_token(refresh))
        .values({field: datetime.now(UTC) - timedelta(seconds=1)})
    )
    response = auth_client.post(f"{AUTH}/refresh", headers=cookie_header(refresh))
    assert response.status_code == 401
    assert auth_client.get(f"{AUTH}/me", headers=bearer(access)).status_code == 401


def test_origin_cors_and_logout(auth_client: TestClient, credentials: dict[str, str]) -> None:
    register(auth_client, credentials)
    access, refresh = login(auth_client, credentials)
    for endpoint in ("refresh", "logout"):
        for origin in ({}, {"Origin": "http://localhost:3001"}):
            assert auth_client.post(f"{AUTH}/{endpoint}", headers=origin).status_code == 403
    preflight = auth_client.options(
        f"{AUTH}/refresh",
        headers={
            **ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == ORIGIN["Origin"]
    assert preflight.headers["access-control-allow-credentials"] == "true"
    result = auth_client.post(f"{AUTH}/logout", headers=cookie_header(refresh))
    assert result.status_code == 204
    assert "Max-Age=0" in result.headers["set-cookie"]
    assert auth_client.post(f"{AUTH}/refresh", headers=cookie_header(refresh)).status_code == 401
    assert auth_client.get(f"{AUTH}/me", headers=bearer(access)).status_code == 401


def test_profile_ownership_and_session_controls(
    auth_client: TestClient, credentials: dict[str, str]
) -> None:
    user_one = register(auth_client, credentials)
    one, _ = login(auth_client, credentials)
    other_details = {
        **credentials,
        "email": f"{uuid4().hex}@example.org",
        "full_name": "Second User",
    }
    register(auth_client, other_details)
    two, _ = login(auth_client, other_details)
    assert auth_client.get(PROFILE).status_code == 401
    values = {
        "display_name": "Rina",
        "headline": "Engineer",
        "locale": "id-ID",
        "timezone": "Asia/Jakarta",
        "avatar_url": "https://example.org/avatar.png",
    }
    edit = auth_client.patch(PROFILE, headers=bearer(one), json=values)
    assert edit.status_code == 200
    assert all(edit.json()[key] == value for key, value in values.items())
    assert (
        auth_client.patch(PROFILE, headers=bearer(two), json={"user_id": str(user_one)}).status_code
        == 422
    )
    assert (
        auth_client.patch(PROFILE, headers=bearer(one), json={"timezone": "Not/AZone"}).status_code
        == 422
    )
    assert (
        auth_client.patch(
            PROFILE, headers=bearer(one), json={"avatar_url": "file:///image.png"}
        ).status_code
        == 422
    )
    assert auth_client.get(PROFILE, headers=bearer(two)).json()["display_name"] == "Second User"
    token, _ = login(auth_client, credentials)
    sessions = auth_client.get(f"{AUTH}/sessions", headers=bearer(token)).json()
    assert len(sessions) == 2
    old = next(s["id"] for s in sessions if not s["current"])
    assert auth_client.delete(f"{AUTH}/sessions/{old}", headers=bearer(two)).status_code == 404
    assert auth_client.delete(f"{AUTH}/sessions/{old}", headers=bearer(token)).status_code == 204
    assert auth_client.get(f"{AUTH}/me", headers=bearer(one)).status_code == 401
    assert auth_client.delete(f"{AUTH}/sessions", headers=bearer(token)).status_code == 204
    assert auth_client.get(f"{AUTH}/me", headers=bearer(token)).status_code == 401
    assert auth_client.get(f"{AUTH}/me", headers=bearer(two)).status_code == 200


def test_password_change_invalidates_access_and_refresh(
    auth_client: TestClient, credentials: dict[str, str]
) -> None:
    register(auth_client, credentials)
    first, first_refresh = login(auth_client, credentials)
    second, second_refresh = login(auth_client, credentials)
    changed_password = token_urlsafe(18)
    wrong = auth_client.post(
        f"{AUTH}/change-password",
        headers=bearer(second),
        json={"current_password": token_urlsafe(18), "new_password": changed_password},
    )
    assert wrong.status_code == 401
    changed = auth_client.post(
        f"{AUTH}/change-password",
        headers=bearer(second),
        json={"current_password": credentials["password"], "new_password": changed_password},
    )
    assert changed.status_code == 204
    for access, refresh in ((first, first_refresh), (second, second_refresh)):
        assert auth_client.get(f"{AUTH}/me", headers=bearer(access)).status_code == 401
        assert (
            auth_client.post(f"{AUTH}/refresh", headers=cookie_header(refresh)).status_code == 401
        )
    assert (
        auth_client.post(
            f"{AUTH}/login",
            json={"email": credentials["email"], "password": credentials["password"]},
        ).status_code
        == 401
    )
    login(auth_client, {**credentials, "password": changed_password})


def test_deactivation_blocks_login_access_and_refresh(
    auth_client: TestClient, isolated_db: Connection, credentials: dict[str, str]
) -> None:
    user_id = register(auth_client, credentials)
    access, refresh = login(auth_client, credentials)
    result = auth_client.post(
        f"{PROFILE}/deactivate",
        headers=bearer(access),
        json={"current_password": credentials["password"]},
    )
    assert result.status_code == 204
    assert isolated_db.scalar(select(User.is_active).where(User.id == user_id)) is False
    inactive = auth_client.post(
        f"{AUTH}/login", json={"email": credentials["email"], "password": credentials["password"]}
    )
    assert inactive.status_code == 401
    assert inactive.json()["error"]["code"] == "invalid_credentials"
    assert auth_client.get(f"{AUTH}/me", headers=bearer(access)).status_code == 401
    assert auth_client.post(f"{AUTH}/refresh", headers=cookie_header(refresh)).status_code == 401


def test_password_reset_storage_is_hashed_one_time_and_publicly_disabled(
    auth_client: TestClient, isolated_db: Connection, credentials: dict[str, str]
) -> None:
    user_id = register(auth_client, credentials)
    old_access, _ = login(auth_client, credentials)
    with Session(bind=isolated_db, join_transaction_mode="create_savepoint") as db:
        with pytest.raises(PasswordResetUnavailable):
            request_password_reset(db, credentials["email"])
        token = generate_reset_token()
        expired = generate_reset_token()
        db.add_all(
            [
                PasswordResetToken(
                    user_id=user_id,
                    token_hash=hash_reset_token(token),
                    expires_at=datetime.now(UTC) + timedelta(minutes=5),
                ),
                PasswordResetToken(
                    user_id=user_id,
                    token_hash=hash_reset_token(expired),
                    expires_at=datetime.now(UTC) - timedelta(minutes=1),
                ),
            ]
        )
        db.commit()
        with pytest.raises(InvalidToken):
            validate_reset_token(db, expired)
        replacement = token_urlsafe(18)
        complete_password_reset(db, token, replacement)
        with pytest.raises(InvalidToken):
            complete_password_reset(db, token, token_urlsafe(18))
    assert (
        auth_client.post(f"{AUTH}/password-reset", json={"email": credentials["email"]}).status_code
        == 404
    )
    assert auth_client.get(f"{AUTH}/me", headers=bearer(old_access)).status_code == 401
    login(auth_client, {**credentials, "password": replacement})
