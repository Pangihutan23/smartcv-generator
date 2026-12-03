"""Verify the gallery, draft design, portrait and exported PDF in Microsoft Edge."""

import os
import re
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

import pymupdf
import pytest
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from test_resume_browser import WEB_URL, browser_api  # noqa: F401

pytestmark = pytest.mark.integration


def fixture_photo(color):
    with Image.new("RGB", (72, 96), color) as image:
        output = BytesIO()
        image.save(output, "PNG")
    return {"name": "synthetic.png", "mimeType": "image/png", "buffer": output.getvalue()}


@pytest.mark.skipif(not WEB_URL, reason="Set SMARTCV_RESUME_BROWSER_URL to a running frontend.")
@pytest.mark.parametrize("width", [1440, 390])
def test_cv_gallery_browser(browser_api, width):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        context = browser.new_context(viewport={"width": width, "height": 900})
        page = context.new_page()

        def route_api(route):
            url = urlsplit(route.request.url)
            target = browser_api + url.path + ("?" + url.query if url.query else "")
            route.fulfill(response=route.fetch(url=target, timeout=45000))

        context.route("http://localhost:8000/api/**", route_api)
        try:
            page.goto(f"{WEB_URL}/dashboard/cvs", wait_until="domcontentloaded")
            page.get_by_role("button", name="Create account").click()
            page.get_by_label("Full name").fill("Synthetic Gallery User")
            page.get_by_label("Email").fill(f"{uuid4().hex}@example.org")
            page.get_by_label("Password", exact=True).fill(token_urlsafe(24))
            page.get_by_role("button", name="Create account").click()
            expect(page.get_by_role("heading", name="Your CVs")).to_be_visible(timeout=15000)
            page.get_by_role("button", name="Create CV").click()
            create = page.get_by_role("dialog", name="Create CV")
            create.get_by_label("CV title").fill("Gallery fixture CV")
            create.get_by_label("Copy my account name and email into this CV").check()
            expect(create.locator(".cv-gallery-thumb")).to_have_count(13)
            if width == 1440:
                page.set_viewport_size({"width": 768, "height": 900})
                page.wait_for_function(
                    """() => {
                      const cards = [...document.querySelectorAll(".cv-gallery-card")];
                      const first = cards[0].getBoundingClientRect().top;
                      const inFirstRow = cards.filter(
                        card => Math.abs(card.getBoundingClientRect().top - first) < 1
                      );
                      return inFirstRow.length === 2;
                    }""",
                    timeout=5000,
                )
                page.set_viewport_size({"width": width, "height": 900})
            leading_thumb = create.locator(".cv-gallery-thumb").first
            leading_thumb.scroll_into_view_if_needed()
            expect(leading_thumb).to_be_visible()
            leading_thumb.evaluate("image => image.decode()")
            assert leading_thumb.evaluate("image => image.naturalWidth === 360")
            assert create.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
            if output := os.environ.get("SMARTCV_AUDIT_OUTPUT"):
                create.screenshot(path=Path(output) / f"template-gallery-{width}.png")
            create.get_by_role("button", name="Preview Premium Yellow Timeline").press("Enter")
            preview = page.get_by_role("dialog", name="Preview Premium Yellow Timeline")
            expect(preview.get_by_role("button", name="Full page")).to_have_attribute(
                "aria-pressed",
                "true",
            )
            frame = preview.frame_locator("iframe")
            expect(frame.get_by_role("heading", name="Nara Santoso")).to_be_visible()
            preview.get_by_label("Paper").select_option("Letter")
            expect(frame.locator("main")).to_have_attribute(
                "data-template", "premium-yellow-timeline"
            )
            preview.get_by_label("Zoom").select_option("125")
            expect(preview.get_by_role("button", name="Full page")).to_have_attribute(
                "aria-pressed",
                "false",
            )
            preview.get_by_role("button", name="Next template").click()
            preview = page.get_by_role("dialog", name="Preview Modern Professional")
            preview.get_by_role("button", name="Previous template").click()
            preview = page.get_by_role("dialog", name="Preview Premium Yellow Timeline")
            preview.get_by_role("button", name="Select this template").click()
            expect(
                create.get_by_role("radio", name="Select Premium Yellow Timeline")
            ).to_be_checked()
            create.get_by_role("button", name="Create CV").click()
            expect(page.get_by_role("heading", name="Gallery fixture CV")).to_be_visible()
            page.get_by_role("button", name="Add section").click()
            add = page.get_by_role("dialog")
            add.get_by_label("Section type").select_option("personal")
            add.get_by_role("button", name="Add section").click()
            if width == 390:
                page.get_by_role("button", name=re.compile("^content$", re.I)).click()
            expect(page.get_by_text("Synthetic Gallery User", exact=True).last).to_be_visible()
            placement = page.get_by_label("Section placement")
            expect(placement).to_be_enabled()
            placement.select_option("footer")
            expect(page.get_by_text("Section placement saved.")).to_be_visible()
            if width == 390:
                page.get_by_role("button", name=re.compile("^sections$", re.I)).click()
            page.get_by_role("button", name="Design settings").click()
            design = page.get_by_role("dialog", name="CV design")
            design.get_by_label("Color palette").select_option("Forest Green")
            design.get_by_label("Page background", exact=True).fill("rgb(248, 248, 248)")
            design.get_by_label("Primary text", exact=True).fill("#f8f8f8")
            expect(design.get_by_text(re.compile("Text contrast below"))).to_be_visible()
            design.get_by_label("Primary text", exact=True).fill("#202122")
            design.get_by_text("Profile photo", exact=True).click()
            design.get_by_label("Upload photo").set_input_files(fixture_photo("#547ea8"))
            photo_zoom = design.get_by_role("slider", name=re.compile("Photo zoom"))
            expect(photo_zoom).to_be_visible()
            photo_zoom.press("End")
            design.get_by_role("slider", name=re.compile("Horizontal crop")).press("End")
            portrait = design.frame_locator("iframe").get_by_role("img", name="Profile photograph")
            expect(portrait).to_have_attribute("style", re.compile(r"--photo-zoom:3"))
            expect(portrait).to_have_attribute("style", re.compile(r"--photo-x:100%"))
            expect(portrait.locator("..")).to_have_attribute("data-shape", "d")
            if output:
                design.screenshot(path=Path(output) / f"cv-design-{width}.png")
            design.get_by_role("button", name="Save design").click()
            expect(design).to_be_hidden()
            page.reload(wait_until="domcontentloaded")
            expect(page.get_by_role("heading", name="Gallery fixture CV")).to_be_visible()
            page.get_by_role("button", name="Download PDF").click()
            export = page.get_by_role("dialog", name="Download PDF")
            export.get_by_label("Paper size").select_option("Letter")
            with page.expect_download(timeout=45000) as download:
                export.get_by_role("button", name="Download PDF").click()
            with pymupdf.open(download.value.path()) as pdf:
                assert abs(pdf[0].rect.width - 612) < 2
                assert "SYNTHETIC GALLERY USER" in " ".join(pdf[0].get_text().split())
                assert pdf[0].get_images()
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Design settings").click()
            design = page.get_by_role("dialog", name="CV design")
            expect(design.get_by_label("Page background", exact=True)).to_have_value("#f8f8f8")
            design.get_by_role("button", name="Restore previous colors").click()
            expect(design.get_by_label("Page background", exact=True)).to_have_value("#ffffff")
            design.get_by_text("Profile photo", exact=True).click()
            design.get_by_label("Change photo").set_input_files(fixture_photo("#db7652"))
            expect(design.get_by_role("slider", name=re.compile("Photo zoom"))).to_have_value("100")
            design.get_by_role("button", name="Remove photo").click()
            expect(design.frame_locator("iframe").locator(".portrait-placeholder")).to_be_visible()
            design.get_by_role("button", name="Save design").click()
            expect(design).to_be_hidden()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        finally:
            context.unroute_all(behavior="wait")
            context.close()
            browser.close()
