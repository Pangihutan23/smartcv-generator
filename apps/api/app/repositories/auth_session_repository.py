from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession
from app.models.user import User


def find_by_refresh_hash(db: Session, digest: str) -> AuthSession | None:
    return db.scalar(select(AuthSession).where(AuthSession.refresh_token_hash == digest))


def is_valid(session: AuthSession, now: datetime) -> bool:
    return session.revoked_at is None and session.expires_at > now


def get_authorized_user(db: Session, user_id: UUID, session_id: UUID, now: datetime) -> User | None:
    return db.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            User.id == user_id,
            User.is_active.is_(True),
            AuthSession.id == session_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    )


def get_owned_session(db: Session, user_id: UUID, session_id: UUID) -> AuthSession | None:
    return db.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.user_id == user_id)
        .execution_options(populate_existing=True)
    )


def list_active_sessions(db: Session, user_id: UUID, now: datetime) -> list[AuthSession]:
    rows = db.scalars(
        select(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
        .order_by(AuthSession.created_at.desc(), AuthSession.id)
    )
    return list(rows)


def revoke_session(session: AuthSession, now: datetime) -> None:
    if session.revoked_at is None:
        session.revoked_at = now


def revoke_all_user_sessions(db: Session, user_id: UUID, now: datetime) -> None:
    db.execute(
        update(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            or_(AuthSession.revoked_at.is_(None), AuthSession.rotated_at.is_not(None)),
        )
        # Retire replay markers once the whole account has been revoked. A stale
        # token still fails authentication, but cannot revoke a future login.
        .values(revoked_at=func.coalesce(AuthSession.revoked_at, now), rotated_at=None)
    )
