"""Check workspace navigation, focus, responsive geometry and screenshots in real Edge."""

import os
import re
from pathlib import Path
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

import pymupdf
import pytest
from playwright.sync_api import expect, sync_playwright
from test_resume_browser import WEB_URL, browser_api  # noqa: F401

pytestmark = pytest.mark.integration

WIDTHS = (360, 390, 430, 768, 1024, 1280, 1440, 1920)
CONTRAST = """(element, options) => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const context = canvas.getContext('2d', {willReadFrequently: true});
  const style = getComputedStyle(element, options.pseudo);
  const paint = (color) => {
    context.fillStyle = color;
    context.fillRect(0, 0, 1, 1);
  };
  const rgb = () => Array.from(context.getImageData(0, 0, 1, 1).data).slice(0, 3);
  const luminance = (color, backdrop, alpha) => {
    const linear = color.map((v, i) => (v * alpha + backdrop[i] * (1 - alpha)) / 255)
      .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
  };
  const path = [];
  for (let node = element.parentElement; node; node = node.parentElement)
    path.unshift(node);
  paint('white');
  for (const node of path) paint(getComputedStyle(node).backgroundColor);
  const backdrop = rgb();
  const opacity = Number(getComputedStyle(element).opacity);
  if (!options.outer) paint(getComputedStyle(element).backgroundColor);
  const background = luminance(rgb(), backdrop, opacity);
  paint(style[options.property]);
  const foreground = luminance(rgb(), backdrop, opacity);
  return (Math.max(background, foreground) + .05) / (Math.min(background, foreground) + .05);
}"""


def measure(locator, name, *, property_="color", pseudo=None, outer=False, threshold=4.5):
    ratio = locator.evaluate(CONTRAST, {"property": property_, "pseudo": pseudo, "outer": outer})
    print(f"A11Y_SAMPLE {name} {ratio:.2f}:1")
    if threshold:
        assert ratio >= threshold, name


@pytest.mark.skipif(not WEB_URL, reason="Set SMARTCV_RESUME_BROWSER_URL to a running frontend.")
def test_workspace_navigation_accessibility(browser_api):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        context = browser.new_context(viewport={"width": 1440, "height": 920})
        page = context.new_page()

        def redirect(route):
            url = urlsplit(route.request.url)
            target = browser_api + url.path + ("?" + url.query if url.query else "")
            route.fulfill(response=route.fetch(url=target, timeout=45000))

        context.route("http://localhost:8000/api/**", redirect)
        email = f"audit-{uuid4().hex}@example.org"
        password = token_urlsafe(22)
        try:
            page.goto(f"{WEB_URL}/dashboard", wait_until="domcontentloaded")
            email_field = page.get_by_label("Email")
            expect(email_field).to_be_visible()
            measure(
                email_field,
                "login input boundary",
                property_="borderTopColor",
                outer=True,
                threshold=3,
            )
            measure(page.get_by_role("button", name="Sign in"), "primary action")
            measure(page.locator('label[for="repo-email"]'), "login form label")
            page.get_by_role("button", name="Sign in").press("Enter")
            error = page.locator("#repo-email-error")
            expect(error).to_have_attribute("role", "alert")
            expect(email_field).to_have_accessible_description(re.compile(".+"))
            measure(error, "login error")
            assert "textbox" in page.locator("form").aria_snapshot()
            page.get_by_role("button", name="Create account").click()
            page.get_by_label("Full name").fill("Synthetic workspace")
            page.get_by_label("Email").fill(email)
            page.get_by_label("Password", exact=True).fill(password)
            page.get_by_role("button", name="Create account").click()
            expect(page.get_by_role("heading", name=re.compile("^Welcome back"))).to_be_visible(
                timeout=15000
            )
            page.reload(wait_until="domcontentloaded")
            skip = page.get_by_role("link", name="Skip to content")
            expect(page.get_by_role("heading", name=re.compile("^Welcome back"))).to_be_visible()
            page.keyboard.press("Tab")
            expect(skip).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.locator("#workspace-content")).to_be_focused()
            measure(page.get_by_role("heading", level=1), "page heading")
            navigation = page.get_by_role("navigation").first
            assert "link" in navigation.aria_snapshot()
            measure(navigation.get_by_role("link").first, "sidebar link")
            account = page.get_by_role("button", name="Account menu")
            account.press("Enter")
            profile = page.get_by_role("menuitem", name="My Profile")
            expect(profile).to_be_focused()
            measure(profile, "account menu link")
            page.keyboard.press("Escape")
            expect(account).to_be_focused()
            perf = page.evaluate(
                """() => {
                  const nav = performance.getEntriesByType("navigation")[0];
                  return {
                    dom_ms: Math.round(nav.domContentLoadedEventEnd),
                    script_encoded_bytes: performance.getEntriesByType("resource")
                      .filter(x => x.name.includes("/_next/static/")
                        && new URL(x.name).pathname.endsWith(".js"))
                      .reduce((sum, x) => sum + x.encodedBodySize, 0)
                  };
                }"""
            )
            print(f"WEB_SAMPLE {perf}")
            page.goto(f"{WEB_URL}/dashboard/profile", wait_until="domcontentloaded")
            page.get_by_label("Display name").fill("Synthetic profile updated")
            page.get_by_role("button", name="Save profile").click()
            expect(page.get_by_role("heading", name="Synthetic profile updated")).to_be_visible()
            toast = page.locator('.ws-toast[data-tone="success"]')
            measure(toast.locator(".ws-toast-message"), "save success text")
            measure(toast.locator("svg").first, "save success icon", threshold=3)
            page.goto(f"{WEB_URL}/dashboard/cvs", wait_until="domcontentloaded")
            page.get_by_role("button", name="Create CV").click()
            dialog = page.get_by_role("dialog")
            dialog.get_by_label("CV title").fill("Synthetic Integration CV")
            dialog.get_by_label("Copy my account name and email into this CV").check()
            dialog.get_by_role("button", name="Create CV").click()
            expect(page.get_by_role("heading", name="Synthetic Integration CV")).to_be_visible()
            expect(
                page.get_by_text("Add the Personal details section", exact=False)
            ).to_be_visible()
            page.get_by_role("button", name="Add section").click()
            dialog.get_by_label("Section type").select_option("personal")
            dialog.get_by_role("button", name="Add section").click()
            preview = page.frame_locator('iframe[title="CV document"]')
            expect(preview.get_by_text("Synthetic workspace", exact=True)).to_be_visible()
            if audit_output := os.environ.get("SMARTCV_AUDIT_OUTPUT"):
                page.screenshot(path=Path(audit_output) / "cv-editor-1440.png", full_page=True)
            page.get_by_role("button", name="Download PDF").click()
            expect(dialog).to_have_accessible_name("Download PDF")
            expect(dialog).to_have_accessible_description(re.compile("^Export the saved version"))
            close = dialog.get_by_role("button", name="Close dialog")
            expect(close).to_be_focused()
            page.keyboard.press("Tab")
            expect(dialog.get_by_label("Paper size")).to_be_focused()
            assert dialog.get_by_label("Paper size").evaluate(
                "el => parseFloat(getComputedStyle(el).outlineWidth) >= 2"
            )
            measure(
                dialog.get_by_label("Paper size"),
                "PDF select border",
                property_="borderTopColor",
                outer=True,
                threshold=3,
            )
            measure(
                dialog.get_by_label("Paper size"),
                "keyboard focus",
                property_="outlineColor",
                outer=True,
                threshold=3,
            )
            measure(dialog.locator(".ws-export-help"), "PDF dialog secondary")
            page.keyboard.press("Shift+Tab")
            expect(close).to_be_focused()
            for _ in range(14):
                page.keyboard.press("Tab")
                assert page.evaluate(
                    "document.activeElement === document.body || "
                    "document.querySelector('dialog[open]').contains(document.activeElement)"
                )
            page.keyboard.press("Escape")
            expect(page.get_by_role("button", name="Download PDF")).to_be_focused()
            page.keyboard.press("Space")
            for size, width in [("A4", 595), ("Letter", 612)]:
                dialog.get_by_label("Paper size").select_option(size)
                with page.expect_download(timeout=25000) as pending:
                    dialog.get_by_role("button", name="Download PDF").click()
                status = dialog.get_by_role("status")
                expect(status).to_have_text("Download ready")
                measure(status, "PDF result announcement")
                with pymupdf.open(pending.value.path()) as pdf:
                    assert abs(pdf[0].rect.width - width) < 2
                    assert "Synthetic workspace" in pdf[0].get_text()
            for route, title in [
                ("repository", "Personal Data Repository"),
                ("cvs", "Your CVs"),
                ("profile", "My Profile"),
                ("settings", "Settings"),
                ("ai/resume-parser", "Resume Parser"),
                ("ai/job-matching", "Job Matching"),
                ("ai/cv-assistant", "CV Assistant"),
            ]:
                page.goto(f"{WEB_URL}/dashboard/{route}", wait_until="domcontentloaded")
                expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible(
                    timeout=15000
                )
                expect(page.get_by_role("main")).to_have_count(1)
                assert f'heading "{title}" [level=1]' in page.get_by_role("main").aria_snapshot()
                if route == "repository":
                    search = page.locator(".repo-search input")
                    measure(search, "repository placeholder", pseudo="::placeholder")
                    measure(
                        page.locator(".repo-search"),
                        "repository search border",
                        property_="borderTopColor",
                        outer=True,
                        threshold=3,
                    )
                if route == "settings":
                    expect(page.get_by_role("columnheader", name="Browser")).to_be_visible()
                    measure(page.get_by_text("Current session", exact=True), "session badge")
                if route == "ai/resume-parser":
                    measure(page.locator(".rp-header p"), "parser secondary")
                    drop = page.locator(".rp-drop")
                    drop.dispatch_event("dragover")
                    expect(drop).to_have_class(re.compile(r"\brp-dragging\b"))
                    measure(
                        drop,
                        "parser dragging outline",
                        property_="outlineColor",
                        outer=True,
                        threshold=3,
                    )
                    drop.dispatch_event("dragleave")
                    measure(
                        page.get_by_role("button", name="Extract information"),
                        "disabled parser action",
                        threshold=None,
                    )
                for width in WIDTHS:
                    page.set_viewport_size({"width": width, "height": 920})
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= window.innerWidth"
                    ), (route, width)

            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 920})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (
                    width
                )
                output = os.environ.get("SMARTCV_AUDIT_OUTPUT")
                if output and width in {390, 1440}:
                    page.screenshot(path=Path(output) / f"assistant-{width}.png", full_page=True)
                if width == 390:
                    navigation = page.get_by_role("button", name="Open navigation")
                    bounds = navigation.bounding_box()
                    assert bounds and min(bounds["width"], bounds["height"]) >= 24
                    navigation.press("Space")
                    expect(page.get_by_role("dialog")).to_be_visible()
                    page.keyboard.press("Escape")
                    expect(navigation).to_be_focused()

            page.set_viewport_size({"width": 320, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.set_viewport_size({"width": 1280, "height": 900})
            page.evaluate("document.documentElement.style.fontSize = '200%'")
            expect(page.get_by_role("heading", name="CV Assistant", exact=True)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.evaluate("document.documentElement.style.removeProperty('font-size')")

            page.get_by_role("button", name="Account menu").click()
            page.get_by_role("menuitem", name="Sign out").click()
            expect(page.get_by_role("button", name="Sign in")).to_be_visible(timeout=15000)
            page.goto(f"{WEB_URL}/dashboard/cvs", wait_until="domcontentloaded")
            expect(page.get_by_role("button", name="Sign in")).to_be_visible(timeout=15000)
            page.get_by_label("Email").fill(email)
            page.get_by_label("Password", exact=True).fill(password)
            page.get_by_role("button", name="Sign in").press("Enter")
            expect(page.get_by_role("heading", name="Your CVs")).to_be_visible(timeout=15000)
            page.get_by_role("button", name="Account menu").press("Enter")
            page.keyboard.press("End")
            expect(page.get_by_role("menuitem", name="Sign out")).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.get_by_role("button", name="Sign in")).to_be_visible(timeout=15000)
        finally:
            context.unroute_all(behavior="wait")
            context.close()
            browser.close()
