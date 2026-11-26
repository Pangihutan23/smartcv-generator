"""Render one escaped HTML document for web preview and Chromium print."""

from pathlib import Path
from typing import NamedTuple

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app.core.cv_templates import TEMPLATES
from app.core.exceptions import ApplicationError
from app.rendering.render_schemas import PAPER, CVRenderDocument, ExportSettings

TEMPLATES_DIRECTORY = Path(__file__).parent / "templates"
ENVIRONMENT = Environment(
    loader=FileSystemLoader(TEMPLATES_DIRECTORY),
    autoescape=select_autoescape(("html",)),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
HTML = ENVIRONMENT.get_template("document.html")
DOCUMENT_CSS = (TEMPLATES_DIRECTORY / "document.css").read_text(encoding="utf-8")
CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"


class RenderTooLarge(ApplicationError):
    status = 413
    code = "cv_render_too_large"
    message = "This CV exceeds the local document size limit."


class UnknownTemplate(ApplicationError):
    status = 422
    code = "cv_template_unavailable"
    message = "The selected CV template version is unavailable."


class UnsupportedPrintSetting(ApplicationError):
    status = 422
    code = "cv_invalid_print_setting"
    message = "The selected template does not support a repeated header."


class PrintHTML(NamedTuple):
    html: str
    header: str
    footer: str


def render_html(document: CVRenderDocument, options: ExportSettings) -> PrintHTML:
    template = TEMPLATES.get((document.template_key, document.template_version))
    if template is None:
        raise UnknownTemplate
    printing = template["print"]
    if options.include_header and not printing["supports_header"]:
        raise UnsupportedPrintSetting
    margins = printing["margins_mm"] | options.margins.model_dump(exclude_none=True)
    width, height = PAPER[options.page_size]
    indonesia = document.language == "id"
    html = HTML.render(
        document=document,
        template=template,
        csp=CSP,
        css=DOCUMENT_CSS,
        margins=margins,
        width=width,
        height=height,
        print_background=options.print_background,
        empty_hint="Tambahkan konten yang terlihat untuk menampilkan CV."
        if indonesia
        else "Add visible content to preview your CV.",
    )
    if len(html.encode("utf-8")) > 1024 * 1024:
        raise RenderTooLarge
    header = (
        ENVIRONMENT.get_template("print-header.html").render(title=document.title)
        if options.include_header
        else "<span></span>"
    )
    footer = (
        ENVIRONMENT.get_template("print-footer.html").render(
            page_label="Halaman" if indonesia else "Page",
            of_label="dari" if indonesia else "of",
        )
        if options.include_page_numbers and printing["supports_page_numbers"]
        else "<span></span>"
    )
    return PrintHTML(html, header, footer)
