from functools import cache
from secrets import token_urlsafe

from pwdlib import PasswordHash

from app.core.exceptions import PasswordPolicyError

PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128
password_hasher = PasswordHash.recommended()


def validate_password(password: str) -> None:
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise PasswordPolicyError


def hash_password(password: str) -> str:
    validate_password(password)
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


@cache
def dummy_password_hash() -> str:
    """Provide an Argon2 hash for verification when the email does not exist."""
    return hash_password(token_urlsafe(32))
