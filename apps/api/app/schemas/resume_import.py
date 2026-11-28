from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, JsonValue, StringConstraints

from app.schemas.repository import Input

ShortToken = Annotated[str, StringConstraints(min_length=20, max_length=1024)]


class ApprovedItem(Input):
    id: UUID
    approval_token: ShortToken
    category: str = Field(max_length=40)
    values: dict[str, JsonValue] = Field(max_length=22)
    selected: Literal[True]
    review_status: Literal["confirmed"]


class ImportRequest(Input):
    items: list[ApprovedItem] = Field(min_length=1, max_length=250)


class ImportSummary(Input):
    imported: int
    categories: dict[str, int]
    skipped_duplicates: list[UUID]
