import asyncio
import re
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pymupdf
import pytest

from app.core.cv_templates import TEMPLATES
from app.rendering import pdf_renderer
from app.rendering.document_builder import build_document, safe_link
from app.rendering.html_renderer import (
    PrintHTML,
    UnknownTemplate,
    UnsupportedPrintSetting,
    render_html,
)
from app.rendering.render_schemas import ExportSettings
from app.services.pdf_export_service import add_metadata, attachment


def item(title, text="", order=0, fields=None, override=None):
    return {
        "display_order": order,
        "display_override": override or {},
        "content_snapshot": {"title": title, "text": text, "fields": fields or []},
    }


def section(title, rows=(), order=0, kind="custom", visible=True):
    return {
        "title": title,
        "items": rows,
        "section_type": kind,
        "is_visible": visible,
        "display_order": order,
    }


def document_for(key="modern-professional", *, sections=None, lang="id", version=1):
    if sections is None:
        fields = [
            {
                "key": "project_url",
                "label": "Project URL",
                "kind": "url",
                "value": "https://example.org/project",
            },
            {
                "key": "repository_url",
                "label": "Repository URL",
                "kind": "url",
                "value": "javascript:alert(1)",
            },
            {"key": "start_date", "label": "Start date", "kind": "date", "value": "2025-08-15"},
            {"key": "private", "label": "PRIVATE FIELD", "kind": "text", "value": "PRIVATE VALUE"},
        ]
        sections = [
            section("Empty section", order=4),
            section(
                "Visible section",
                [
                    item("Conclusion", "Universitas", 1),
                    item(
                        "Original title",
                        "Pengembangan Aplikasi Berbasis Kecerdasan Buatan\n"
                        "Pengalaman Organisasi dan Kepemimpinan\n"
                        "Machine Learning & Natural Language Processing\n"
                        "Pendidikan dan Penelitian",
                        fields=fields,
                        override={"title": "Selected project", "hidden_fields": ["private"]},
                    ),
                ],
                order=2,
            ),
            section("Hidden section", [item("Hidden record")], order=1, visible=False),
            section("Personal information", kind="personal", order=0),
        ]
    return build_document(
        {
            "id": uuid4(),
            "revision": 3,
            "cv_type": "general",
            "title": "Riset Café — Indonesia",
            "language": lang,
            "template_key": key,
            "template_version": version,
            "sections": sections,
            "personal_details_snapshot": {
                "full_name": "Éléonore Łukasz",
                "email": "cv-test@example.org",
                "linkedin_url": "https://www.linkedin.com/in/sample-user",
                "github_url": "https://github.com/sample-user",
                "portfolio_url": "https://example.org/portfolio",
                "website": "http://example.net/",
            },
        }
    )


def open_pdf(document, options):
    html = render_html(document, options)
    pdf = add_metadata(pdf_renderer.render_pdf(html, options), document)
    return pymupdf.open(stream=pdf, filetype="pdf")


@pytest.mark.parametrize("key,version", TEMPLATES)
def test_all_templates_pdf_quality(key, version):
    options = ExportSettings(page_size="Letter" if key == "classic-professional" else "A4")
    document = document_for(key, version=version)
    with open_pdf(document, options) as pdf:
        assert len(pdf) == 1
        width, height = (612, 792) if options.page_size == "Letter" else (595.28, 841.89)
        page = pdf[0]
        assert abs(page.rect.width - width) < 2 and abs(page.rect.height - height) < 2
        text = page.get_text()
        gallery = "design" in TEMPLATES[(key, version)]
        flat_text = " ".join(text.split())
        for expected in (
            "Éléonore Łukasz",
            "Pengembangan Aplikasi Berbasis Kecerdasan Buatan",
            "Pengalaman Organisasi dan Kepemimpinan",
            "Machine Learning & Natural Language Processing",
            "Pendidikan dan Penelitian",
            "Universitas",
            "15 Agu 2025",
            "Halaman 1 dari 1",
        ):
            if gallery:
                assert expected.casefold() in flat_text.casefold(), (key, expected)
            else:
                assert expected in flat_text, (key, expected)
        for absent in ("Hidden record", "Empty section", "PRIVATE VALUE", "Original title"):
            assert absent not in text
        if gallery:
            assert "personal information" in flat_text.casefold()
            assert "visible section" in flat_text.casefold()
        else:
            assert text.index("Personal information") < text.index("Visible section")
        assert text.index("Selected project") < text.index("Conclusion")
        links = {link.get("uri") for link in page.get_links()}
        assert links == {
            "mailto:cv-test@example.org",
            "https://www.linkedin.com/in/sample-user",
            "https://github.com/sample-user",
            "https://example.org/portfolio",
            "http://example.net/",
            "https://example.org/project",
        }
        assert pdf.metadata["title"] == document.title
        assert pdf.metadata["author"] == "Éléonore Łukasz"
        assert pdf.metadata["subject"] == "General CV"
        assert pdf.metadata["creator"] == "SmartCV AI"
        assert "Chromium" in pdf.metadata["producer"]
        assert page.get_fonts()


def paragraph(entry, lines):
    return "\n".join(
        f"Checkpoint {entry}-{line:03d} — research, review, and preparation."
        for line in range(1, lines + 1)
    )


def test_two_pages_and_footer_margin():
    document = document_for(
        sections=[
            section(
                "Project work",
                [item("Entry one", paragraph(1, 35)), item("Entry two", paragraph(2, 35), 1)],
            )
        ],
        lang="en",
    )
    options = ExportSettings(include_header=True)
    with open_pdf(document, options) as pdf:
        assert len(pdf) == 2
        for index, page in enumerate(pdf, start=1):
            text = page.get_text()
            headline = "Entry one" if index == 1 else "Entry two"
            assert headline in text and f"Checkpoint {index}-035" in text
            footer = page.search_for(f"Page {index} of 2")
            content = page.search_for(f"Checkpoint {index}-035")
            assert footer and content and footer[0].y0 > content[0].y1
            assert "Riset Café" in text


@pytest.mark.parametrize("key", ["minimalist-ats", "creative-modern"])
def test_long_item_fragmentation_never_drops_text(key):
    sections = [section("Long section", [item("Long entry", paragraph(1, 140))])]
    if key == "creative-modern":
        sections.append(section("Adjacent section", [item("Second column marker")], 1))
        sections.append(section("Tail section", [item("After both columns marker")], 2))
    document = document_for(key, sections=sections, lang="en")
    with open_pdf(document, ExportSettings(include_page_numbers=False)) as pdf:
        assert len(pdf) >= 3
        pages = [page.get_text() for page in pdf]
        assert all(text.strip() for text in pages)
        text = "\n".join(pages)
        assert "Page 1 of " not in text
        assert re.findall(r"Checkpoint 1-(\d{3})", text) == [f"{n:03d}" for n in range(1, 141)]
        assert "Long section" in pages[0] and "Long entry" in pages[0]
        if key == "creative-modern":
            assert "Second column marker" in text and "After both columns marker" in text


def test_html_is_escaped_and_uses_only_safe_user_links():
    malicious = '<img src="https://example.org/forbidden"><script>alert("bad")</script>'
    doc = document_for(sections=[section(malicious, [item("Manual", malicious)])])
    html = render_html(doc, ExportSettings()).html
    assert malicious not in html
    assert "&lt;img" in html and "&lt;script&gt;" in html
    assert "default-src &#39;none&#39;" in html
    for rejected in (
        "javascript:alert(1)",
        "file:///private",
        "data:text/html,x",
        "//example.org",
        "https://u:p@example.org",
        "https://",
        "mailto:user%0A@example.org",
    ):
        assert safe_link(rejected) is None
    assert safe_link("mailto:name+cv@example.org") == "mailto:name+cv@example.org"
    assert safe_link("https://example.org/a%20b?foo=1&bar=2")
    assert attachment("CON") == "attachment; filename=\"CV_CON.pdf\"; filename*=UTF-8''CV_CON.pdf"
    name = attachment('../CV Resumé\r\n".pdf')
    assert "\r" not in name and "\n" not in name and "/" not in name and "%C3%A9" in name
    with pytest.raises(UnknownTemplate):
        render_html(document_for(version=999), ExportSettings())
    with pytest.raises(UnsupportedPrintSetting):
        render_html(document_for("minimalist-ats"), ExportSettings(include_header=True))


def test_renderer_blocks_resources_and_cleans_up_on_timeout(monkeypatch):
    browser = MagicMock()
    browser.close = AsyncMock()
    context = MagicMock()
    context.route = AsyncMock()
    browser.new_context = AsyncMock(return_value=context)
    page = MagicMock()
    page.set_content = AsyncMock()
    page.pdf = AsyncMock(side_effect=TimeoutError())
    context.new_page = AsyncMock(return_value=page)
    runtime = MagicMock()
    runtime.chromium.launch = AsyncMock(return_value=browser)
    manager = MagicMock()
    manager.__aenter__ = AsyncMock(return_value=runtime)
    manager.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(pdf_renderer, "async_playwright", lambda: manager)
    monkeypatch.setenv("SMARTCV_TEST_SECRET", "this-is-never-forwarded")
    options = ExportSettings()
    with pytest.raises(pdf_renderer.RenderTimedOut):
        pdf_renderer.render_pdf(render_html(document_for(), options), options)
    browser.close.assert_awaited_once()
    manager.__aexit__.assert_awaited_once()
    browser.new_context.assert_awaited_once_with(
        java_script_enabled=False,
        offline=True,
        service_workers="block",
    )
    assert runtime.chromium.launch.call_args.kwargs["chromium_sandbox"]
    assert "SMARTCV_TEST_SECRET" not in runtime.chromium.launch.call_args.kwargs["env"]
    assert context.route.call_args.args[0] == "**/*"
    outbound = MagicMock()
    outbound.abort = AsyncMock()
    asyncio.run(context.route.call_args.args[1](outbound))
    outbound.abort.assert_awaited_once()
    page.pdf.side_effect = None
    page.pdf.return_value = b"%PDF-retry"
    assert pdf_renderer.render_pdf(render_html(document_for(), options), options) == b"%PDF-retry"


def test_render_does_not_contact_link_or_image_hosts():
    requested = Event()

    class Probe(BaseHTTPRequestHandler):
        def do_GET(self):
            requested.set()
            self.send_response(204)
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Probe) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}/render-probe"
        source = PrintHTML(
            f'<p>Local rendering</p><a href="{url}">Link</a><img src="{url}">'
            f'<script>fetch("{url}");</script>',
            "<span></span>",
            "<span></span>",
        )
        try:
            pdf_bytes = pdf_renderer.render_pdf(source, ExportSettings(include_page_numbers=False))
            with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
                assert "Local rendering" in pdf[0].get_text()
                assert pdf[0].get_links()[0]["uri"] == url
            assert not requested.is_set()
        finally:
            server.shutdown()
            worker.join(timeout=3)


def test_print_background_can_be_disabled():
    document = document_for("creative-modern")
    with (
        open_pdf(document, ExportSettings(print_background=True)) as colored,
        open_pdf(document, ExportSettings(print_background=False)) as plain,
    ):
        marker = tuple(int(channel, 16) / 255 for channel in ("d3", "c4", "e7"))

        def has_heading_fill(page):
            for drawing in page.get_drawings():
                fill = drawing["fill"]
                if fill and all(abs(a - b) < 0.01 for a, b in zip(fill, marker, strict=True)):
                    return True
            return False

        assert has_heading_fill(colored[0])
        assert not has_heading_fill(plain[0])


def test_concurrent_exports_are_bounded(monkeypatch):
    started = Event()
    release = Event()

    async def slow(_document, _options):
        started.set()
        assert release.wait(5)
        return b"%PDF-first"

    monkeypatch.setattr(pdf_renderer, "render_with_chromium", slow)
    options = ExportSettings()
    html = render_html(document_for(), options)
    with ThreadPoolExecutor(max_workers=1) as executor:
        active = executor.submit(pdf_renderer.render_pdf, html, options)
        try:
            assert started.wait(5)
            with pytest.raises(pdf_renderer.RendererBusy):
                pdf_renderer.render_pdf(html, options)
        finally:
            release.set()
        assert active.result(timeout=5) == b"%PDF-first"
