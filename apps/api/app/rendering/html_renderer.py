"""Render one escaped HTML document for web preview and Chromium print."""

from pathlib import Path
from typing import NamedTuple

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app.core.cv_templates import TEMPLATES, design_colors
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
GALLERY_CSS = (TEMPLATES_DIRECTORY / "gallery.css").read_text(encoding="utf-8")


def foreground(hex_color: str) -> str:
    channels = [int(hex_color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in channels]
    luminance = sum(x * weight for x, weight in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))
    return "#000000" if luminance > 0.179 else "#ffffff"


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
    design = template.get("design")
    defaults = design_colors(template)
    colors = defaults | {
        key: value
        for key, value in document.design_settings.get("colors", {}).items()
        if key in defaults
    }
    regions = {}
    photo = None
    if design:
        regions = {region: [] for region in design["regions"]}
        for section in document.sections:
            default = design["placements"].get(section.category or section.kind, design["primary"])
            region = section.placement if section.placement in regions else default
            regions[region].append(section)
        if document.personal_visible:
            photo = document.design_settings.get("photo")
    html = HTML.render(
        document=document,
        template=template,
        csp=CSP + ("; img-src data:" if design else ""),
        css=DOCUMENT_CSS + (GALLERY_CSS if design else ""),
        design=design,
        colors=colors,
        foreground=foreground,
        regions=regions,
        photo=photo,
        margins=margins,
        width=width,
        height=height,
        print_background=options.print_background,
        empty_hint="Tambahkan konten yang terlihat untuk menampilkan CV."
        if indonesia
        else "Add visible content to preview your CV.",
    )
    image_size = len(photo.get("image") or "") if photo else 0
    if len(html.encode("utf-8")) > 1024 * 1024 + image_size:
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
