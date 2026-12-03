"""Validated visual settings, independent from the content of the CV."""

from base64 import b64decode, b64encode
from io import BytesIO
from typing import Annotated, Literal

from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.exceptions import ApplicationError

Region = Literal["header", "footer", "left", "right", "sidebar", "main"]
ColorName = Literal["paper", "header", "sidebar", "accent", "ink", "muted", "heading", "rule"]
HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$", to_lower=True)]
PhotoData = Annotated[str, StringConstraints(max_length=450_000)]
Position = Annotated[int, Field(ge=0, le=100)]


class InvalidPortrait(ApplicationError):
    status = 422
    code = "cv_invalid_portrait"
    message = "Choose a valid JPEG, PNG, or WebP photo and try again."


class PhotoSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    image: PhotoData | None = None
    x: Position = 50
    y: Position = 50
    zoom: Annotated[int, Field(ge=100, le=300)] = 100


class DesignSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    colors: dict[ColorName, HexColor] = Field(default_factory=dict)
    photo: PhotoSettings | None = None


def normalize_portrait(data: str) -> str:
    if not data.startswith("data:image/jpeg;base64,"):
        raise InvalidPortrait
    try:
        original = b64decode(data.removeprefix("data:image/jpeg;base64,"), validate=True)
        with Image.open(BytesIO(original), formats=["JPEG"]) as image:
            if max(image.size) > 1600:
                raise InvalidPortrait
            photo = ImageOps.exif_transpose(image).convert("RGB")
            photo.thumbnail((768, 768))
            output = BytesIO()
            photo.save(output, "JPEG", quality=84, optimize=True)
    except (ValueError, OSError, Image.DecompressionBombError):
        raise InvalidPortrait from None
    result = "data:image/jpeg;base64," + b64encode(output.getvalue()).decode("ascii")
    if len(result) > 450_000:
        raise InvalidPortrait
    return result


def merge_design(saved: dict, design: DesignSettings, *, remember=False) -> dict:
    changes = design.model_dump(exclude_unset=True)
    merged = saved | changes
    if design.photo is not None and "photo" in changes:
        # Keep an untouched normalized portrait when adjusting only the crop.
        existing = saved.get("photo") or {}
        incoming = design.photo.model_dump(exclude_unset=True)
        if incoming.get("image") and incoming["image"] != existing.get("image"):
            incoming["image"] = normalize_portrait(incoming["image"])
        merged["photo"] = existing | incoming
    if remember and "colors" in changes and changes["colors"] != saved.get("colors", {}):
        merged["previous_colors"] = saved.get("colors", {})
    return merged
