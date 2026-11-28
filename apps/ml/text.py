"""Text normalization that preserves content, punctuation, and source values."""

import re
import unicodedata

from apps.ml.settings import TextSettings


def clean_text(value: str | None, settings: TextSettings) -> str | None:
    if value is None:
        return None
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    if settings.unicode_nfc:
        value = unicodedata.normalize("NFC", value)
    if settings.remove_controls:
        value = "".join(
            character
            for character in value
            if character in "\t\n" or unicodedata.category(character) != "Cc"
        )
    if not settings.preserve_line_breaks:
        return " ".join(value.split())
    return "\n".join(re.sub(r"[^\S\n]+", " ", line).strip() for line in value.split("\n")).strip()


def comparison_key(value: str, settings: TextSettings) -> str:
    normalized = " ".join((clean_text(value, settings) or "").split()).casefold()
    return unicodedata.normalize("NFC", normalized) if settings.unicode_nfc else normalized
