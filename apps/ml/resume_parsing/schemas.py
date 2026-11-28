from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, JsonValue

Method = Literal["dictionary", "regex", "rule_based", "llm"]
Status = Literal["pending_review", "confirmed", "rejected", "needs_clarification"]
SkillKind = Literal[
    "programming_language",
    "framework",
    "library",
    "database",
    "tool",
    "platform",
    "methodology",
    "soft",
    "other",
    "unknown",
]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Limits(Model):
    upload_bytes: int = 10 * 1024 * 1024
    pdf_pages: int = 20
    archive_bytes: int = 32 * 1024 * 1024
    archive_entries: int = 400
    max_chars: int = 120_000
    max_blocks: int = 800


@dataclass
class ParseError(Exception):
    code: str
    message: str
    status: int = 422


class Block(Model):
    id: int
    text: str
    page: int | None = None
    paragraph: str | None = None
    bounds: tuple[float, float, float, float] | None = None
    kind: Literal["text", "heading", "list", "table"] = "text"


class Document(Model):
    format: Literal["pdf", "docx"]
    pages: int | None = None
    blocks: list[Block]
    warnings: list[str] = Field(default_factory=list)


class Evidence(Model):
    section: str
    quote: str = Field(min_length=1, max_length=2000)
    block: int
    page: int | None = None
    paragraph: str | None = None
    bounds: tuple[float, float, float, float] | None = None
    start: int
    end: int
    method: Method


class Skill(Model):
    original_name: str
    normalized_name: str
    canonical_id: str | None = None
    type: SkillKind = "unknown"
    recognition: Literal["recognized", "contextual", "unresolved"]
    possible_aliases: list[str] = Field(default_factory=list)


class Item(Model):
    id: UUID = Field(default_factory=uuid4)
    category: str
    group: str
    values: dict[str, JsonValue]
    evidence: list[Evidence] = Field(min_length=1)
    method: Method
    status: Status = "pending_review"
    notes: list[str] = Field(default_factory=list)
    raw_dates: list[str] = Field(default_factory=list)
    skill: Skill | None = None
    approval_token: str | None = None
    can_remap: bool = False


class ExtractionResult(Model):
    format: Literal["pdf", "docx"]
    pages: int | None
    block_count: int
    detected_language: Literal["id", "en", "mixed", "undetermined"]
    sections: list[str]
    items: list[Item]
    warnings: list[str]
    llm_status: Literal["disabled", "unavailable", "used", "invalid"] = "disabled"
