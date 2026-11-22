import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    JsonValue,
    StringConstraints,
    TypeAdapter,
    create_model,
)

from app.core.repository_catalog import CATEGORIES, Category, FieldSpec, Kind

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
LongText = Annotated[str, StringConstraints(max_length=12000)]
ListItem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
TextList = Annotated[list[ListItem], Field(max_length=100)]
SkillIDs = Annotated[list[UUID], Field(max_length=100)]
URL_ADAPTER = TypeAdapter(HttpUrl)


def validate_url(value: str) -> str:
    parsed = URL_ADAPTER.validate_python(value)
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URL cannot contain credentials.")
    return str(parsed)


def bounded_json(value: dict[str, JsonValue]) -> dict[str, JsonValue]:
    if len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode()) > 16384:
        raise ValueError("Additional fields exceed 16 KiB.")
    return value


def unique_skills(values: list[UUID]) -> list[UUID]:
    if len(set(values)) != len(values):
        raise ValueError("Each skill may be linked once.")
    return values


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Item(BaseModel):
    id: UUID
    created_at: datetime
    updated_at: datetime


class Page(BaseModel):
    total: int
    limit: int
    offset: int


class ListOptions(Input):
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)
    sort: Literal["updated_desc", "created_desc", "title_asc"] = "updated_desc"
    q: str = Field("", max_length=255)
    active: bool | None = None
    section_id: UUID | None = None
    kind: str | None = Field(None, max_length=32)


class SearchOptions(Input):
    q: str = Field("", max_length=255)
    category: str | None = Field(None, max_length=40)
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)


class IndexItem(Item):
    category: str
    title: str
    subtitle: str | None


class IndexPage(Page):
    items: list[IndexItem]


class FieldInfo(BaseModel):
    name: str
    kind: Kind | Literal["skills"]
    label: str
    required: bool
    choices: tuple[str, ...] = ()


class CategoryInfo(BaseModel):
    path: str
    key: str
    label: str
    title: str
    subtitle: str | None
    active_field: str | None
    fields: list[FieldInfo]


@dataclass(frozen=True)
class SchemaSet:
    create: type[BaseModel]
    patch: type[BaseModel]
    item: type[BaseModel]
    page: type[BaseModel]


def annotation(field: FieldSpec) -> Any:
    if field.kind == "choice":
        return Literal[*field.choices]
    if field.kind == "number":
        return Annotated[
            float, Field(ge=1 if field.name == "gpa_scale" else 0, le=100, allow_inf_nan=False)
        ]
    return {
        "text": ShortText,
        "long": LongText,
        "date": date,
        "boolean": bool,
        "url": Annotated[str, StringConstraints(max_length=2083), AfterValidator(validate_url)],
        "list": TextList,
        "section": UUID,
        "json": Annotated[dict[str, JsonValue], AfterValidator(bounded_json)],
    }[field.kind]


def make_schemas(category: Category) -> SchemaSet:
    name = category.key.title().replace("_", "")
    create, patch, item = {}, {}, {}
    for field in category.fields:
        kind = annotation(field)
        if field.required:
            definition = (kind, ...)
        elif field.kind == "boolean":
            definition = (kind, False)
        elif field.kind == "list":
            definition = (kind, Field(default_factory=list))
        elif field.kind == "json":
            definition = (kind, Field(default_factory=dict))
        elif field.name == "gpa_scale":
            definition = (kind, 4.0)
        else:
            definition = (kind | None, None)
        create[field.name] = item[field.name] = definition
        patch[field.name] = (kind | None, None)
    if category.skill_links:
        ids = Annotated[SkillIDs, AfterValidator(unique_skills)]
        create["skill_ids"] = item["skill_ids"] = (ids, Field(default_factory=list))
        patch["skill_ids"] = (ids | None, None)
    model = create_model(f"{name}Item", __base__=Item, **item)
    return SchemaSet(
        create_model(f"{name}Create", __base__=Input, **create),
        create_model(f"{name}Patch", __base__=Input, **patch),
        model,
        create_model(f"{name}Page", __base__=Page, items=(list[model], ...)),
    )


schemas = {category.path: make_schemas(category) for category in CATEGORIES}


def category_info(category: Category) -> CategoryInfo:
    fields = [
        FieldInfo(
            name=field.name,
            kind=field.kind,
            label=field.label,
            required=field.required,
            choices=field.choices,
        )
        for field in category.fields
    ]
    if category.skill_links:
        fields.append(
            FieldInfo(name="skill_ids", kind="skills", label="Skills used", required=False)
        )
    return CategoryInfo(
        path=category.path,
        key=category.key,
        label=category.label,
        title=category.title,
        subtitle=category.subtitle,
        active_field=category.active_field,
        fields=fields,
    )
