from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from uuid import UUID, uuid4

import jwt

from app.core.exceptions import InvalidToken

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "smartcv-ai"
JWT_AUDIENCE = "smartcv-ai-api"
ACCESS_TOKEN_SECONDS = 15 * 60
REFRESH_LIFETIME = timedelta(days=30)


@dataclass(frozen=True)
class AccessClaims:
    user_id: UUID
    session_id: UUID


def create_access_token(
    user_id: UUID, session_id: UUID, secret: str, *, now: datetime | None = None
) -> str:
    issued = now or datetime.now(UTC)
    return jwt.encode(
        {
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "sub": str(user_id),
            "sid": str(session_id),
            "jti": str(uuid4()),
            "iat": issued,
            "exp": issued + timedelta(seconds=ACCESS_TOKEN_SECONDS),
            "token_type": "access",
        },
        secret,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str, secret: str) -> AccessClaims:
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={
                "require": ["iss", "aud", "sub", "sid", "jti", "iat", "exp", "token_type"],
                "strict_aud": True,
            },
        )
        if payload["token_type"] != "access":
            raise InvalidToken
        UUID(payload["jti"])
        return AccessClaims(UUID(payload["sub"]), UUID(payload["sid"]))
    except (jwt.InvalidTokenError, TypeError, ValueError, AttributeError):
        raise InvalidToken from None


def verify_access_token(token: str, secret: str) -> AccessClaims:
    if not token or len(token) > 4096:
        raise InvalidToken
    return decode_access_token(token, secret)


def generate_refresh_token() -> str:
    return token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()
