"""Test the production UI and real local inference in Edge, using rollback-only CV fixtures."""

import re
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright
from test_cv_builder import Account
from test_hybrid_matching import filled_cv
from test_resume_browser import WEB_URL, browser_api  # noqa: F401

from apps.ml.hybrid_matching.config import OUTPUT

pytestmark = pytest.mark.integration


def seed(api: str) -> tuple[dict, str, str]:
    with httpx.Client(base_url=api, timeout=15) as client:
        login = {"email": f"{uuid4().hex}@example.org", "password": token_urlsafe(25)}
        registration = client.post(
            "/api/v1/auth/register",
            json={
                **login,
                "full_name": "Synthetic Browser Account",
            },
        )
        assert registration.status_code == 201
        session = client.post("/api/v1/auth/login", json=login)
        assert session.status_code == 200
        owner = Account.__new__(Account)
        owner.client, owner.email, owner.id = client, login["email"], registration.json()["id"]
        owner.headers = {"Authorization": "Bearer " + session.json()["access_token"]}
        return login, filled_cv(owner, "Reporting CV")["id"], owner.create("Short CV")["id"]


@pytest.mark.skipif(
    not WEB_URL or not (OUTPUT / "manifests/active.json").is_file(),
    reason="Set the local frontend URL and generate active hybrid artifacts.",
)
@pytest.mark.parametrize(("width", "height", "compare"), [(1440, 900, False), (390, 844, True)])
def test_matching_browser(browser_api: str, width: int, height: int, compare: bool) -> None:  # noqa: F811
    login, first, second = seed(browser_api)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()

        def redirect(route):
            url = urlsplit(route.request.url)
            target = browser_api + url.path + ("?" + url.query if url.query else "")
            route.fulfill(response=route.fetch(url=target, timeout=45000))

        context.route("http://localhost:8000/api/**", redirect)
        try:
            page.goto(f"{WEB_URL}/dashboard/ai/job-matching", wait_until="domcontentloaded")
            page.get_by_label("Email").fill(login["email"])
            page.get_by_label("Password", exact=True).fill(login["password"])
            page.get_by_role("button", name="Sign in").click()
            expect(page.get_by_role("heading", name="Job Matching")).to_be_visible(timeout=15000)
            if compare:
                page.get_by_role("radio", name="Compare CVs").check()
                page.get_by_role("checkbox", name="Short CV").check()
                page.get_by_role("checkbox", name="Reporting CV").check()
            else:
                page.get_by_label("Saved CV").select_option(first)
            page.get_by_label("Job description").fill(
                "Build data reports.\nRequired skills: Python"
            )
            page.get_by_role("textbox", name=re.compile("^Required skills")).fill("SQL")
            button = "Compare selected CVs" if compare else "Analyze CV"
            page.get_by_role("button", name=button).click()
            expect(page.get_by_role("heading", name="Matching results")).to_be_visible(
                timeout=45000
            )
            expect(
                page.get_by_text("Built a Python and SQL reporting pipeline.", exact=True).first
            ).to_be_visible()
            expect(page.get_by_role("heading", name="Skill gap").first).to_be_visible()
            expect(page.get_by_role("link", name="Open CV editor").last).to_have_attribute(
                "href", f"/dashboard/cvs/{first}/edit"
            )
            if compare:
                grid = page.get_by_role("region", name="CV comparison")
                expect(grid.get_by_role("rowheader", name="Short CV")).to_be_visible()
                expect(grid.get_by_role("rowheader", name="Reporting CV")).to_be_visible()
                expect(page.get_by_role("link", name="Open CV editor").first).to_have_attribute(
                    "href", f"/dashboard/cvs/{second}/edit"
                )
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            if not compare:
                page.get_by_role("link", name="Tailor this CV").click()
                assistant_page = page.locator(".ca-page")
                expect(assistant_page.get_by_role("heading", name="CV Assistant")).to_be_visible()
                expect(assistant_page.get_by_label("Saved CV")).to_have_value(first)
                expect(assistant_page.get_by_label("Feature")).to_have_value("tailor")
                expect(assistant_page.get_by_label("Job description")).to_have_value(
                    "Build data reports.\nRequired skills: Python"
                )
                carried = assistant_page.get_by_text("From Job Matching.", exact=False)
                expect(carried).to_contain_text("SQL")
                generate = assistant_page.get_by_role("button", name="Generate suggestions")
                expect(generate).to_be_disabled()
        finally:
            context.unroute_all(behavior="wait")
            context.close()
            browser.close()
