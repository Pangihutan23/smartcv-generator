"""Contracts for the template engine and export settings."""

from dataclasses import dataclass, field
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.cv_design import DesignSettings

Millimeters = Annotated[int, Field(ge=12, le=28)]
PageSize = Literal["A4", "Letter"]
PAPER = {"A4": (210, 297), "Letter": (215.9, 279.4)}


class Margins(BaseModel):
    model_config = ConfigDict(extra="forbid")
    top: Millimeters | None = None
    right: Millimeters | None = None
    bottom: Millimeters | None = None
    left: Millimeters | None = None


class ExportSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page_size: PageSize = "A4"
    include_page_numbers: bool = True
    include_header: bool = False
    margins: Margins = Field(default_factory=Margins)
    print_background: bool = True
    expected_revision: Annotated[int, Field(ge=1)] | None = None


class HTMLSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_key: Annotated[str, Field(max_length=64)] | None = None
    template_version: Annotated[int, Field(ge=1)] | None = None
    expected_revision: Annotated[int, Field(ge=1)] | None = None
    page_size: PageSize = "A4"

    @model_validator(mode="after")
    def template_pair(self):
        if (self.template_key is None) != (self.template_version is None):
            raise ValueError("Specify a template key and version together.")
        return self


class DraftHTMLSettings(HTMLSettings):
    design: DesignSettings


@dataclass(frozen=True)
class RenderValue:
    text: str
    link: str | None = None


@dataclass(frozen=True)
class RenderField:
    label: str
    values: tuple[RenderValue, ...]
    is_list: bool = False
    key: str = ""


@dataclass(frozen=True)
class RenderItem:
    title: str
    subtitle: str
    text: str
    fields: tuple[RenderField, ...]
    display_order: int
    level: int | None = None


@dataclass(frozen=True)
class RenderSection:
    title: str
    kind: str
    display_order: int
    items: tuple[RenderItem, ...]
    personal: tuple[RenderField, ...] = ()
    category: str = ""
    placement: str = ""


@dataclass(frozen=True)
class CVRenderDocument:
    cv_id: UUID
    revision: int
    title: str
    language: str
    cv_type: str
    template_key: str
    template_version: int
    sections: tuple[RenderSection, ...]
    author: str = ""
    professional_title: str = ""
    design_settings: dict = field(default_factory=dict)
    personal_visible: bool = False
