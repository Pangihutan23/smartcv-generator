from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Password = Annotated[
    str, StringConstraints(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)
]
CurrentPassword = Annotated[str, StringConstraints(min_length=1, max_length=PASSWORD_MAX_LENGTH)]


class AuthInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registration(AuthInput):
    email: EmailStr
    password: Password
    full_name: FullName


class Login(AuthInput):
    email: EmailStr
    password: CurrentPassword


class ChangePassword(AuthInput):
    current_password: CurrentPassword
    new_password: Password


class DeactivateAccount(AuthInput):
    current_password: CurrentPassword


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class SessionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    expires_at: datetime
    created_at: datetime
    last_used_at: datetime
    user_agent: str | None
    current: bool
