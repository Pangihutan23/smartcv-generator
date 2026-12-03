"""Request contracts for the CV builder."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StringConstraints,
    model_validator,
)

from app.core.cv_templates import CV_TYPES, LANGUAGES, SECTION_PRESETS, SOURCE_CATEGORIES, TEMPLATES
from app.schemas.cv_design import DesignSettings, Region

Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Title = Annotated[Short, StringConstraints(min_length=1)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, max_length=12000)]
Revision = Annotated[int, Field(ge=1)]
Status = Literal["draft", "archived"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CVCreate(Input):
    title: Title
    cv_type: Short = "general"
    target_position: Short | None = None
    target_company: Short | None = None
    description: Long | None = None
    language: Short = "en"
    template_key: Short = "modern-professional"
    template_version: Revision = 1
    use_account_details: bool = False

    @model_validator(mode="after")
    def valid_options(self):
        if self.cv_type not in CV_TYPES or self.language not in LANGUAGES:
            raise ValueError("Unknown CV type or language.")
        if (self.template_key, self.template_version) not in TEMPLATES:
            raise ValueError("Unknown template version.")
        return self


class Versioned(Input):
    expected_revision: Revision


class CVUpdate(Versioned):
    title: Title | None = None
    cv_type: Short | None = None
    target_position: Short | None = None
    target_company: Short | None = None
    description: Long | None = None
    language: Short | None = None
    template_key: Short | None = None
    template_version: Revision | None = None
    status: Status | None = None
    design_settings: DesignSettings | None = None


class Duplicate(Versioned):
    title: Title | None = None


class PersonalDetails(Versioned):
    full_name: Short | None = None
    professional_title: Short | None = None
    email: EmailStr | None = None
    phone: Short | None = None
    location: Short | None = None
    linkedin_url: HttpUrl | None = None
    github_url: HttpUrl | None = None
    portfolio_url: HttpUrl | None = None
    website: HttpUrl | None = None


class SectionCreate(Versioned):
    preset: Short
    title: Title | None = None

    @model_validator(mode="after")
    def valid_preset(self):
        if self.preset not in SECTION_PRESETS:
            raise ValueError("Unknown section preset.")
        return self


class SectionUpdate(Versioned):
    title: Title | None = None
    is_visible: bool | None = None
    placement: Region | Literal["default"] | None = None


class Reorder(Versioned):
    ids: Annotated[list[UUID], Field(max_length=200)]


class Source(Input):
    category: Short
    id: UUID

    @model_validator(mode="after")
    def valid_category(self):
        if self.category not in SOURCE_CATEGORIES:
            raise ValueError("Unknown content category.")
        return self


class ManualContent(Input):
    title: Short = ""
    subtitle: Short = ""
    text: Long = ""

    @model_validator(mode="after")
    def has_content(self):
        if not (self.title or self.subtitle or self.text):
            raise ValueError("Add some content.")
        return self


class DisplayOverride(Input):
    title: Short | None = None
    subtitle: Short | None = None
    text: Long | None = None
    hidden_fields: Annotated[list[Short], Field(max_length=50)] = []


class ItemCreate(Versioned):
    sources: Annotated[list[Source], Field(max_length=50)] = []
    manual: ManualContent | None = None

    @model_validator(mode="after")
    def one_input(self):
        if bool(self.sources) == (self.manual is not None):
            raise ValueError("Supply selected sources or one manual item.")
        return self


class ItemVisibility(Versioned):
    is_visible: bool


class ItemUpdate(Versioned):
    manual: ManualContent | None = None
    display_override: DisplayOverride | None = None

    @model_validator(mode="after")
    def one_input(self):
        if (self.manual is None) == (self.display_override is None):
            raise ValueError("Supply one item update.")
        return self


class Refresh(Input):
    confirm: bool = False
    expected_revision: Revision | None = None
    source_digest: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None

    @model_validator(mode="after")
    def confirmed_version(self):
        if self.confirm and (self.expected_revision is None or self.source_digest is None):
            raise ValueError("Confirm the compared snapshot and CV revision.")
        return self


class PickerOptions(Input):
    category: Annotated[Short, StringConstraints(max_length=40)] | None = None
    search: Short = ""
    limit: Annotated[int, Field(ge=1, le=100)] = 12
    offset: Annotated[int, Field(ge=0)] = 0


class ListOptions(Input):
    status: Status | None = None
    search: Short = ""
