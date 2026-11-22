"""Register the mapped models for Alembic and SQLAlchemy."""

from app.models.auth_session import AuthSession
from app.models.cv import metadata as cv_metadata
from app.models.password_reset_token import PasswordResetToken
from app.models.repository import metadata as repository_metadata
from app.models.user import User
from app.models.user_profile import UserProfile

__all__ = [
    "AuthSession",
    "PasswordResetToken",
    "User",
    "UserProfile",
    "cv_metadata",
    "repository_metadata",
]
