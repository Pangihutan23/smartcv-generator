"""Build field-preserving representations from processed or supplied records."""

from dataclasses import dataclass
from typing import Any

from apps.ml.settings import TextSettings
from apps.ml.text import clean_text

from .config import JOB_FIELDS, RESUME_FIELDS

BOUNDARY = "\x1e"
DEFAULT_TEXT = TextSettings()


@dataclass(frozen=True)
class Record:
    id: str
    original: dict[str, Any]
    fields: dict[str, tuple[str, ...]]

    def text(self) -> str:
        return BOUNDARY.join(piece for segments in self.fields.values() for piece in segments)


def pieces(value: Any, settings: TextSettings | None) -> tuple[str, ...]:
    if value is None:
        return ()
    sequence = value if isinstance(value, (list, tuple)) else (value,)
    output = []
    for part in sequence:
        if part is None:
            continue
        s = str(part).replace(BOUNDARY, " ")
        if settings is not None:
            s = clean_text(s, settings)
        if s and s.strip():
            output.append(s)
    return tuple(output)


def represent(row: dict, kind: str, settings: TextSettings = DEFAULT_TEXT) -> Record:
    fields = {"resume": RESUME_FIELDS, "job": JOB_FIELDS}[kind]
    identifier = row[kind + "_id"]
    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError(f"{kind} identifier must be a nonempty string.")
    values = {}
    for field in fields:
        normalized_field = field + "_normalized"
        value = row.get(field)
        if field == "years_experience" and value is not None:
            values[field] = (f"{value} years",)
        elif normalized_field in row:
            values[field] = pieces(row[normalized_field], None)
        else:
            values[field] = pieces(value, settings)
    original = {field: tuple(v) if isinstance(v := row.get(field), list) else v for field in fields}
    return Record(identifier, original, values)
