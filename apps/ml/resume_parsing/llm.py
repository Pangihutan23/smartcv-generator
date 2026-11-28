"""Optional structured extraction using an explicitly configured compatible endpoint."""

import json
import re
from collections.abc import Callable
from typing import Literal

import httpx
from pydantic import Field, JsonValue, ValidationError

from .entities import GROUP
from .schemas import Item, Model, SkillKind
from .sections import Line
from .skills import UNSUPPORTED, Vocabulary, boundary, make_skill


class Suggestion(Model):
    line: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=2000)
    category: Literal[
        "work-experiences",
        "internships",
        "education",
        "organizations",
        "committees",
        "volunteering",
        "projects",
        "certifications",
        "skills",
    ]
    values: dict[str, JsonValue] = Field(max_length=15)
    skill_type: SkillKind | None = None


class Suggestions(Model):
    items: list[Suggestion] = Field(max_length=100)


ALLOWED = {
    "work-experiences": {"position", "company_name", "location", "description", "employment_type"},
    "internships": {"position", "company", "location", "responsibilities"},
    "education": {"institution_name", "degree", "field_of_study", "location", "description"},
    "organizations": {"organization_name", "position", "division", "description"},
    "committees": {"event_name", "organization", "committee_position", "event_description"},
    "volunteering": {"organization", "role", "description", "responsibilities"},
    "projects": {"project_name", "role", "organization", "description", "technologies_used"},
    "certifications": {"certification_name", "issuing_organization", "credential_id"},
}


def supported(value: JsonValue, quote: str) -> bool:
    if isinstance(value, str):
        return 0 < len(value) <= 2000 and value.strip() == value and value in quote
    if isinstance(value, list):
        return 0 < len(value) <= 15 and all(
            isinstance(x, str) and supported(x, quote) for x in value
        )
    return False


def interpret(suggestion: Suggestion, lines: list[Line], vocabulary: Vocabulary) -> Item | None:
    if suggestion.line > len(lines):
        return None
    line = lines[suggestion.line - 1]
    quote = suggestion.quote
    values = suggestion.values
    if quote not in line.raw or not values or not all(supported(v, quote) for v in values.values()):
        return None
    category = suggestion.category
    if category == "skills":
        name = values.get("name")
        if values.keys() != {"name"} or not isinstance(name, str) or UNSUPPORTED.search(line.text):
            return None
        if len(name) > 255 or not re.search(boundary(name), quote, re.I):
            return None
        return make_skill(
            name,
            line,
            vocabulary,
            "llm",
            contextual=True,
            kind=suggestion.skill_type,
            quote=quote,
        )
    if not values.keys() <= ALLOWED[category]:
        return None
    list_fields = {"responsibilities", "technologies_used"}
    long_fields = {"description", "event_description"}
    for name, value in values.items():
        if name in list_fields:
            if not isinstance(value, list) or any(len(part) > 500 for part in value):
                return None
        elif not isinstance(value, str) or (name not in long_fields and len(value) > 255):
            return None
    if line.section not in {category, "unclassified", "header", "summary"}:
        return None

    return Item(
        category=category,
        group=GROUP.get(category, category),
        values=values,
        evidence=[line.evidence("llm", quote)],
        method="llm",
        status="needs_clarification",
        notes=["Review this contextual suggestion."],
    )


def extract_with_llm(
    lines: list[Line], vocabulary: Vocabulary, request: Callable[[str], str]
) -> tuple[list[Item], str, list[str]]:
    selected, chars = [], 0
    for number, line in enumerate(lines, 1):
        if len(line.raw) > 2000:
            continue
        chars += len(line.raw)
        if chars > 24_000:
            break
        selected.append({"line": number, "section": line.heading, "text": line.raw})
    if not selected:
        return [], "invalid", ["No bounded text was available for assisted extraction."]
    try:
        suggestions = Suggestions.model_validate_json(
            request(json.dumps(selected, ensure_ascii=False))
        )
    except (httpx.HTTPError, OSError):
        return [], "unavailable", ["Assisted extraction was unavailable. Review the local results."]
    except (ValidationError, ValueError, KeyError, TypeError, IndexError):
        return (
            [],
            "invalid",
            ["The assisted extraction returned invalid data. Review the local results."],
        )
    items = []
    for suggestion in suggestions.items:
        if item := interpret(suggestion, lines, vocabulary):
            items.append(item)
    warnings = []
    if len(items) != len(suggestions.items):
        warnings.append(
            "Some assisted suggestions were rejected because their evidence did not match."
        )
    if len(selected) != len(lines):
        warnings.append("Assisted extraction reviewed only the bounded portion of the document.")
    return items, "used", warnings
