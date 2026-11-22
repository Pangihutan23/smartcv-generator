from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidToken, PasswordResetUnavailable
from app.core.security import hash_password, validate_password
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.repositories.auth_session_repository import revoke_all_user_sessions
from app.repositories.password_reset_repository import (
    get_reset_token_by_hash,
    invalidate_reset_tokens,
)
from app.repositories.user_repository import get_user_by_email, lock_user
from app.services.auth_service import normalize_email

RESET_LIFETIME = timedelta(minutes=15)


class PasswordResetSender(Protocol):
    def send_password_reset(self, email: str, token: str) -> None: ...


def generate_reset_token() -> str:
    return token_urlsafe(48)


def hash_reset_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def request_password_reset(
    db: Session, email: str, sender: PasswordResetSender | None = None
) -> None:
    if sender is None:
        raise PasswordResetUnavailable
    user = get_user_by_email(db, normalize_email(email), lock=True)
    if user is None or not user.is_active:
        return
    now = datetime.now(UTC)
    invalidate_reset_tokens(db, user.id, now)
    token = generate_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id, token_hash=hash_reset_token(token), expires_at=now + RESET_LIFETIME
        )
    )
    db.commit()
    sender.send_password_reset(user.email, token)


def validate_reset_token(db: Session, token: str) -> tuple[User, PasswordResetToken]:
    candidate = get_reset_token_by_hash(db, hash_reset_token(token)) if len(token) == 64 else None
    if candidate is None:
        raise InvalidToken
    user = lock_user(db, candidate.user_id)
    record = db.get(PasswordResetToken, candidate.id, populate_existing=True)
    if (
        user is None
        or not user.is_active
        or record is None
        or record.used_at is not None
        or record.expires_at <= datetime.now(UTC)
    ):
        raise InvalidToken
    return user, record


def complete_password_reset(db: Session, token: str, new_password: str) -> None:
    validate_password(new_password)
    user, _ = validate_reset_token(db, token)
    user.password_hash = hash_password(new_password)
    now = datetime.now(UTC)
    invalidate_reset_tokens(db, user.id, now)
    revoke_all_user_sessions(db, user.id, now)
    db.commit()
