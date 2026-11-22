from datetime import datetime
from typing import Annotated, Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.auth import FullName

Headline = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Locale = Annotated[
    str, StringConstraints(max_length=35, pattern=r"^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$")
]
TimeZone = Annotated[str, StringConstraints(min_length=1, max_length=64)]


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    is_active: bool
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ProfileView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str
    headline: str | None
    avatar_url: str | None
    locale: str
    timezone: str
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: FullName | None = None
    headline: Headline | None = None
    avatar_url: HttpUrl | None = None
    locale: Locale | None = None
    timezone: TimeZone | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                ZoneInfo(value)
            except (ValueError, ZoneInfoNotFoundError):
                raise ValueError("Use a valid IANA timezone.") from None
        return value

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is not None and (value.username is not None or value.password is not None):
            raise ValueError("Avatar URL must not contain credentials.")
        return value

    @model_validator(mode="after")
    def validate_required_values(self) -> Self:
        for name in ("display_name", "locale", "timezone"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError("Display name, locale, and timezone may not be null.")
        return self
