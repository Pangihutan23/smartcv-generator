"""Exercise individual review, save and recovery in Edge on desktop and mobile."""

from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright
from test_assistant_api import NEW, OLD, FixtureProvider, fixture_cv
from test_cv_builder import Account
from test_resume_browser import WEB_URL, browser_api  # noqa: F401

from app.api.v1.endpoints import assistant

pytestmark = pytest.mark.integration


@pytest.mark.skipif(not WEB_URL, reason="Set SMARTCV_RESUME_BROWSER_URL to the local Next.js URL.")
@pytest.mark.parametrize(("width", "height"), [(1440, 900), (390, 844)])
def test_assistant_browser(browser_api, monkeypatch, width, height):  # noqa: F811
    fixture = FixtureProvider()
    monkeypatch.setattr(assistant, "configured_provider", lambda _: fixture)
    login = {"email": f"{uuid4().hex}@example.org", "password": token_urlsafe(25)}
    with httpx.Client(base_url=browser_api, timeout=15) as client:
        user = client.post(
            "/api/v1/auth/register",
            json={
                **login,
                "full_name": "Synthetic Browser Account",
            },
        )
        assert user.status_code == 201
        session = client.post("/api/v1/auth/login", json=login)
        assert session.status_code == 200
        owner = Account.__new__(Account)
        owner.client, owner.email, owner.id = client, login["email"], user.json()["id"]
        owner.headers = {"Authorization": "Bearer " + session.json()["access_token"]}
        document, item = fixture_cv(owner)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()

        def redirect(route):
            url = urlsplit(route.request.url)
            target = browser_api + url.path + ("?" + url.query if url.query else "")
            route.fulfill(response=route.fetch(url=target, timeout=30000))

        context.route("http://localhost:8000/api/**", redirect)
        try:
            page.goto(f"{WEB_URL}/dashboard/ai/cv-assistant", wait_until="domcontentloaded")
            page.get_by_label("Email").fill(login["email"])
            page.get_by_label("Password", exact=True).fill(login["password"])
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_role("heading", name="CV Assistant")).to_be_visible(timeout=15000)
            page.get_by_label("Saved CV").select_option(document["id"])
            page.get_by_label("Feature").select_option("project")
            page.get_by_label("CV item").select_option(item["id"])
            generate = page.get_by_role("button", name="Generate suggestions")
            expect(generate).to_be_disabled()
            page.get_by_role("checkbox", name="I agree to send").check()
            generate.click()
            accept = page.get_by_role("button", name="Accept suggestion")
            expect(accept).to_be_visible(timeout=20000)
            expect(page.locator(".ca-comparison p").filter(has_text=OLD)).to_be_visible()
            expect(page.locator(".ca-comparison p").filter(has_text=NEW)).to_be_visible()
            accept.click()
            dialog = page.get_by_role("dialog")
            expect(dialog).to_be_visible()
            dialog.get_by_role("button", name="Cancel", exact=True).click()
            expect(dialog).to_have_count(0)
            accept.click()
            dialog.get_by_role("button", name="Confirm and save").click()
            expect(
                page.get_by_text(f"Suggestion saved. Revision {document['revision'] + 1}.")
            ).to_be_visible()
            page.get_by_text("Updated CV preview", exact=False).click()
            preview = page.locator(".ca-preview iframe")
            expect(preview).to_be_visible()
            page.get_by_role("button", name="Approved edit history").click()
            page.get_by_text(f"Revision {document['revision'] + 1} ·", exact=False).click()
            page.get_by_role("button", name="Restore original").click()
            page.get_by_role("dialog").get_by_role("button", name="Confirm restore").click()
            expect(
                page.get_by_text(f"Original content restored. Revision {document['revision'] + 2}.")
            ).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        finally:
            context.unroute_all(behavior="wait")
            context.close()
            browser.close()
