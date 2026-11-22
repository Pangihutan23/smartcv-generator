from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import InvalidCredentials, ResourceNotFound
from app.core.security import verify_password
from app.models.user_profile import UserProfile
from app.repositories.auth_session_repository import (
    get_owned_session,
    revoke_all_user_sessions,
    revoke_session,
)
from app.repositories.password_reset_repository import invalidate_reset_tokens
from app.repositories.user_repository import get_user_profile
from app.schemas.user import ProfileUpdate
from app.services.auth_service import lock_authenticated_user
from app.services.token_service import AccessClaims


def read_profile(db: Session, user_id: UUID) -> UserProfile:
    profile = get_user_profile(db, user_id)
    if profile is None:
        raise ResourceNotFound
    return profile


def update_profile(db: Session, claims: AccessClaims, changes: ProfileUpdate) -> UserProfile:
    user = lock_authenticated_user(db, claims)
    profile = read_profile(db, user.id)
    for name, value in changes.model_dump(mode="json", exclude_unset=True).items():
        setattr(profile, name, value)
    db.commit()
    return profile


def deactivate_account(db: Session, claims: AccessClaims, current_password: str) -> None:
    user = lock_authenticated_user(db, claims)
    if not verify_password(current_password, user.password_hash):
        raise InvalidCredentials
    user.is_active = False
    now = datetime.now(UTC)
    revoke_all_user_sessions(db, user.id, now)
    invalidate_reset_tokens(db, user.id, now)
    db.commit()


def revoke_owned_session(db: Session, claims: AccessClaims, session_id: UUID) -> None:
    user = lock_authenticated_user(db, claims)
    session = get_owned_session(db, user.id, session_id)
    if session is None:
        raise ResourceNotFound
    revoke_session(session, datetime.now(UTC))
    db.commit()


def revoke_own_sessions(db: Session, claims: AccessClaims) -> None:
    user = lock_authenticated_user(db, claims)
    revoke_all_user_sessions(db, user.id, datetime.now(UTC))
    db.commit()
