from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import jwt
import pytest
from pydantic import SecretStr, ValidationError
from starlette.responses import Response

from app.api.v1.endpoints.auth import send_tokens
from app.core.config import Settings
from app.core.exceptions import InvalidToken, PasswordPolicyError
from app.core.security import hash_password, validate_password, verify_password
from app.services.auth_service import TokenPair
from app.services.token_service import (
    JWT_ALGORITHM,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    verify_access_token,
)


def test_argon2_password_hash() -> None:
    password = token_urlsafe(18)
    digest = hash_password(password)
    assert digest.startswith("$argon2id$")
    assert password not in digest
    assert verify_password(password, digest)
    assert not verify_password(password + "x", digest)


@pytest.mark.parametrize("value", ["", "a" * 9, "a" * 129])
def test_password_length_limits(value: str) -> None:
    with pytest.raises(PasswordPolicyError):
        validate_password(value)


def test_access_claims_and_lifetime() -> None:
    user_id, session_id = uuid4(), uuid4()
    key = token_urlsafe(48)
    token = create_access_token(user_id, session_id, key)
    claims = verify_access_token(token, key)
    assert (claims.user_id, claims.session_id) == (user_id, session_id)
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload["exp"] - payload["iat"] == 900
    another = create_access_token(user_id, session_id, key)
    assert jwt.decode(another, options={"verify_signature": False})["jti"] != payload["jti"]


def test_expired_access_token() -> None:
    key = token_urlsafe(48)
    issued = datetime.now(UTC) - timedelta(minutes=16)
    with pytest.raises(InvalidToken):
        verify_access_token(create_access_token(uuid4(), uuid4(), key, now=issued), key)


@pytest.mark.parametrize(
    ("claim", "value"), [("iss", "other-issuer"), ("aud", "other-api"), ("token_type", "refresh")]
)
def test_rejects_wrong_access_claims(claim: str, value: str) -> None:
    key = token_urlsafe(48)
    token = create_access_token(uuid4(), uuid4(), key)
    claims = jwt.decode(token, options={"verify_signature": False})
    claims[claim] = value
    with pytest.raises(InvalidToken):
        verify_access_token(jwt.encode(claims, key, algorithm=JWT_ALGORITHM), key)


def test_rejects_invalid_signature_and_algorithm() -> None:
    key = token_urlsafe(48)
    token = create_access_token(uuid4(), uuid4(), key)
    with pytest.raises(InvalidToken):
        verify_access_token(token, token_urlsafe(48))
    claims = jwt.decode(token, options={"verify_signature": False})
    with pytest.raises(InvalidToken):
        verify_access_token(jwt.encode(claims, key, algorithm="HS384"), key)


def test_refresh_token_entropy_and_hash() -> None:
    one, two = generate_refresh_token(), generate_refresh_token()
    assert len(one) == len(two) == 64 and one != two
    assert len(hash_refresh_token(one)) == 64
    assert hash_refresh_token(one) != one


def test_short_jwt_secret_is_rejected(test_settings: Settings) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key=SecretStr("short"), app_env=test_settings.app_env)


def test_production_cookie_flags(test_settings: Settings) -> None:
    settings = test_settings.model_copy(update={"app_env": "production"})
    response = Response()
    refresh = generate_refresh_token()
    body = send_tokens(
        response,
        settings,
        TokenPair(token_urlsafe(32), refresh, datetime.now(UTC) + timedelta(days=30)),
    )
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie
    assert "Path=/api/v1/auth" in cookie and "Max-Age=2592000" in cookie
    assert refresh not in body.model_dump_json()
