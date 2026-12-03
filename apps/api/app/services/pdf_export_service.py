"""Load an owned CV snapshot and return a downloadable PDF without persistence."""

import re
import unicodedata
from dataclasses import replace
from io import BytesIO
from urllib.parse import quote
from uuid import UUID

from jinja2 import TemplateError
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from sqlalchemy import Text, cast, func, select
from sqlalchemy.orm import Session

from app.core.cv_templates import CV_TYPES, TEMPLATES
from app.core.exceptions import ApplicationError
from app.core.logging import log_failure
from app.models.cv import items, sections
from app.rendering.document_builder import build_document
from app.rendering.html_renderer import RenderTooLarge, UnknownTemplate, render_html
from app.rendering.pdf_renderer import RenderFailed, render_pdf
from app.rendering.render_schemas import (
    CVRenderDocument,
    DraftHTMLSettings,
    ExportSettings,
    HTMLSettings,
)
from app.schemas.cv_design import merge_design
from app.services import cv_service

MAX_ITEM_COUNT = 750
MAX_SNAPSHOT_BYTES = 640 * 1024
MAX_PAGES = 60
MAX_PDF_BYTES = 12 * 1024 * 1024


class EmptyDocument(ApplicationError):
    status = 422
    code = "cv_render_empty"
    message = "Add visible CV content before exporting."


def check_render_size(db: Session, cv: dict) -> None:
    payload_size = func.octet_length(cast(items.c.content_snapshot, Text)) + func.octet_length(
        cast(items.c.display_override, Text)
    )
    count, size = db.execute(
        select(func.count(), func.coalesce(func.sum(payload_size), 0))
        .select_from(items.join(sections, items.c.section_id == sections.c.id))
        .where(*cv_service.owned(items, cv["user_id"], cv["id"]), sections.c.is_visible)
    ).one()
    if count > MAX_ITEM_COUNT or size > MAX_SNAPSHOT_BYTES:
        raise RenderTooLarge


def load_document(
    db: Session,
    user_id: UUID,
    cv_id: UUID,
    expected_revision: int | None = None,
) -> CVRenderDocument:
    cv = cv_service.get_cv(db, user_id, cv_id)
    if expected_revision is not None and cv["revision"] != expected_revision:
        raise cv_service.CVConflict
    if (cv["template_key"], cv["template_version"]) not in TEMPLATES:
        raise UnknownTemplate
    check_render_size(db, cv)
    document = build_document(cv_service.detail(db, cv, visible_only=True))
    # The snapshot is now detached. Release the read lock before running the browser.
    db.rollback()
    return document


def template_preview(document: CVRenderDocument, settings: HTMLSettings) -> str:
    if settings.template_key is not None and settings.template_version is not None:
        document = replace(
            document,
            template_key=settings.template_key,
            template_version=settings.template_version,
        )
    if isinstance(settings, DraftHTMLSettings):
        document = replace(
            document,
            design_settings=merge_design(document.design_settings, settings.design),
        )
    try:
        return render_html(document, ExportSettings(page_size=settings.page_size)).html
    except TemplateError as exc:
        log_failure(RenderFailed.code, exc)
        raise RenderFailed from exc


def add_metadata(pdf: bytes, document: CVRenderDocument) -> bytes:
    if len(pdf) > MAX_PDF_BYTES:
        raise RenderTooLarge
    try:
        reader = PdfReader(BytesIO(pdf))
        if not reader.pages:
            raise PdfReadError("Empty PDF")
        if len(reader.pages) > MAX_PAGES:
            raise RenderTooLarge
        writer = PdfWriter(clone_from=reader)
        writer.metadata = None
        metadata = {
            "/Title": document.title,
            "/Subject": CV_TYPES[document.cv_type],
            "/Creator": "SmartCV AI",
            "/Producer": "Chromium / SmartCV AI",
        }
        if document.author:
            metadata["/Author"] = document.author
        writer.add_metadata(metadata)
        result = BytesIO()
        writer.write(result)
        if result.tell() > MAX_PDF_BYTES:
            raise RenderTooLarge
        return result.getvalue()
    except PdfReadError as exc:
        log_failure(RenderFailed.code, exc)
        raise RenderFailed from exc


def generate_cv_pdf(
    db: Session,
    user_id: UUID,
    cv_id: UUID,
    options: ExportSettings,
) -> tuple[bytes, str]:
    document = load_document(db, user_id, cv_id, options.expected_revision)
    photo = document.design_settings.get("photo") or {}
    gallery = TEMPLATES[(document.template_key, document.template_version)].get("design")
    if not document.sections and not (gallery and document.personal_visible and photo.get("image")):
        raise EmptyDocument
    try:
        html = render_html(document, options)
    except TemplateError as exc:
        log_failure(RenderFailed.code, exc)
        raise RenderFailed from exc
    return add_metadata(render_pdf(html, options), document), attachment(document.title)


def sanitized_name(title: str) -> str:
    stem = re.sub(r"[^\w-]+", "_", title).strip("_-")[:100] or "CV"
    if re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[0-9]", stem, flags=re.IGNORECASE):
        stem = "CV_" + stem
    return stem + ".pdf"


def attachment(title: str) -> str:
    normalized = unicodedata.normalize("NFKC", title)
    name = sanitized_name(normalized)
    ascii_title = unicodedata.normalize("NFKD", normalized).encode("ascii", "ignore").decode()
    fallback = sanitized_name(ascii_title)
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(name)}"
