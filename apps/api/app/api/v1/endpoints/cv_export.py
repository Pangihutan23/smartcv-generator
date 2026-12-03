"""Private HTML and PDF responses from the shared CV renderer."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response
from fastapi.responses import HTMLResponse

from app.api.deps import CurrentUserID, DatabaseSession
from app.rendering.html_renderer import CSP
from app.rendering.render_schemas import DraftHTMLSettings, ExportSettings, HTMLSettings
from app.services import pdf_export_service as service

router = APIRouter(prefix="/cvs", tags=["CV export"])
PRIVATE_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def private_html(html: str) -> HTMLResponse:
    return HTMLResponse(
        content=html,
        headers={
            **PRIVATE_HEADERS,
            "Content-Security-Policy": CSP + "; img-src data:; frame-ancestors 'none'; sandbox",
        },
    )


@router.get("/{cv_id}/render/html", response_class=HTMLResponse)
def render_cv(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    settings: Annotated[HTMLSettings, Query()],
) -> HTMLResponse:
    document = service.load_document(db, user_id, cv_id, settings.expected_revision)
    return private_html(service.template_preview(document, settings))


@router.post("/{cv_id}/render/html", response_class=HTMLResponse)
def preview_design(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    settings: DraftHTMLSettings,
) -> HTMLResponse:
    document = service.load_document(db, user_id, cv_id, settings.expected_revision)
    return private_html(service.template_preview(document, settings))


@router.post(
    "/{cv_id}/export/pdf",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def export_cv(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    settings: ExportSettings | None = None,
) -> Response:
    pdf, disposition = service.generate_cv_pdf(db, user_id, cv_id, settings or ExportSettings())
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={**PRIVATE_HEADERS, "Content-Disposition": disposition},
    )
