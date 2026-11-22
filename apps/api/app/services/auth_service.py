from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import EmailAlreadyRegistered, InvalidCredentials, InvalidToken
from app.core.security import dummy_password_hash, hash_password, verify_password
from app.models.auth_session import AuthSession
from app.models.user import User
from app.models.user_profile import UserProfile
from app.repositories.auth_session_repository import (
    find_by_refresh_hash,
    get_owned_session,
    is_valid,
    revoke_all_user_sessions,
    revoke_session,
)
from app.repositories.password_reset_repository import invalidate_reset_tokens
from app.repositories.user_repository import get_user_by_email, lock_user
from app.schemas.auth import Registration
from app.services.token_service import (
    REFRESH_LIFETIME,
    AccessClaims,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)


@dataclass(frozen=True)
class TokenPair:
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: datetime


def normalize_email(email: str) -> str:
    return email.casefold()


def register_user(db: Session, data: Registration) -> User:
    email = normalize_email(data.email)
    if get_user_by_email(db, email) is not None:
        raise EmailAlreadyRegistered
    user = User(email=email, full_name=data.full_name, password_hash=hash_password(data.password))
    try:
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id, display_name=user.full_name))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        diag = getattr(exc.orig, "diag", None)
        if getattr(diag, "constraint_name", None) == "uq_users_email":
            raise EmailAlreadyRegistered from None
        raise
    return user


def issue_session(
    db: Session,
    user_id: UUID,
    secret: str,
    now: datetime,
    expiration: datetime,
    user_agent: str | None,
) -> TokenPair:
    refresh = generate_refresh_token()
    session = AuthSession(
        user_id=user_id,
        refresh_token_hash=hash_refresh_token(refresh),
        expires_at=expiration,
        last_used_at=now,
        user_agent=user_agent[:256] if user_agent else None,
    )
    db.add(session)
    db.flush()
    return TokenPair(create_access_token(user_id, session.id, secret, now=now), refresh, expiration)


def login_user(
    db: Session, email: str, password: str, secret: str, user_agent: str | None
) -> TokenPair:
    user = get_user_by_email(db, normalize_email(email), lock=True)
    stored_hash = user.password_hash if user is not None else dummy_password_hash()
    valid_password = verify_password(password, stored_hash)
    if not valid_password or user is None or not user.is_active:
        raise InvalidCredentials
    now = datetime.now(UTC)
    user.last_login_at = now
    tokens = issue_session(db, user.id, secret, now, now + REFRESH_LIFETIME, user_agent)
    db.commit()
    return tokens


def rotate_refresh_token(db: Session, token: str | None, secret: str) -> TokenPair:
    candidate = (
        find_by_refresh_hash(db, hash_refresh_token(token)) if token and len(token) == 64 else None
    )
    if candidate is None:
        raise InvalidToken

    # Login, rotation, logout and credential changes all lock the same user row.
    user = lock_user(db, candidate.user_id)
    session = get_owned_session(db, candidate.user_id, candidate.id)
    now = datetime.now(UTC)
    if user is None or not user.is_active or session is None or session.expires_at <= now:
        raise InvalidToken
    if session.rotated_at is not None:
        revoke_all_user_sessions(db, user.id, now)
        db.commit()
        raise InvalidToken
    if not is_valid(session, now):
        raise InvalidToken
    revoke_session(session, now)
    session.rotated_at = now
    session.last_used_at = now
    tokens = issue_session(db, user.id, secret, now, session.expires_at, session.user_agent)
    db.commit()
    return tokens


def logout_user(db: Session, token: str | None) -> None:
    candidate = (
        find_by_refresh_hash(db, hash_refresh_token(token)) if token and len(token) == 64 else None
    )
    if candidate is None or lock_user(db, candidate.user_id) is None:
        return
    session = get_owned_session(db, candidate.user_id, candidate.id)
    if session is not None:
        revoke_session(session, datetime.now(UTC))
        db.commit()


def lock_authenticated_user(db: Session, claims: AccessClaims) -> User:
    user = lock_user(db, claims.user_id)
    session = get_owned_session(db, claims.user_id, claims.session_id)
    if (
        user is None
        or not user.is_active
        or session is None
        or not is_valid(session, datetime.now(UTC))
    ):
        raise InvalidToken
    return user


def change_password(
    db: Session, claims: AccessClaims, current_password: str, new_password: str
) -> None:
    user = lock_authenticated_user(db, claims)
    if not verify_password(current_password, user.password_hash):
        raise InvalidCredentials
    user.password_hash = hash_password(new_password)
    now = datetime.now(UTC)
    revoke_all_user_sessions(db, user.id, now)
    invalidate_reset_tokens(db, user.id, now)
    db.commit()
