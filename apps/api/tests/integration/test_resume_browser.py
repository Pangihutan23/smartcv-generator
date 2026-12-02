"""Real Edge browser tests backed by the rollback-only SmartCV test connection."""

import os
import socket
from collections.abc import Iterator
from io import BytesIO
from secrets import token_urlsafe
from threading import Event, Lock, Thread
from urllib.parse import urlsplit
from uuid import uuid4

import pymupdf
import pytest
import uvicorn
from docx import Document
from playwright.sync_api import expect, sync_playwright
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.main import create_app

pytestmark = pytest.mark.integration
WEB_URL = os.environ.get("SMARTCV_RESUME_BROWSER_URL")


class BrowserFixtureServer(uvicorn.Server):
    def __init__(self, config):
        super().__init__(config)
        self.listening = Event()

    async def startup(self, sockets=None):
        await super().startup(sockets)
        self.listening.set()


@pytest.fixture
def browser_api(postgres_settings, isolated_db) -> Iterator[str]:
    settings = postgres_settings.model_copy(
        update={
            "app_env": "test",
            "frontend_url": WEB_URL,
            "jwt_secret_key": SecretStr(token_urlsafe(48)),
            "llm_provider": None,
        }
    )
    app = create_app(settings)
    lock = Lock()

    def database() -> Iterator[Session]:
        with (
            lock,
            Session(
                bind=isolated_db, join_transaction_mode="create_savepoint", expire_on_commit=False
            ) as db,
        ):
            yield db

    app.dependency_overrides[get_db] = database
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        port = server_socket.getsockname()[1]
        server = BrowserFixtureServer(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [server_socket]}, daemon=True)
        thread.start()
        try:
            assert server.listening.wait(10) and server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()


def fixture_document(kind: str) -> dict:
    title = "Technical Skills"
    values = "Python, SQL"
    if kind == "pdf":
        with pymupdf.open() as doc:
            doc.new_page().insert_text((72, 72), title + "\n" + values)
            data = doc.tobytes()
        mime = "application/pdf"
    else:
        doc = Document()
        doc.add_heading(title, 1)
        doc.add_paragraph(values)
        output = BytesIO()
        doc.save(output)
        data = output.getvalue()
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return {"name": "synthetic." + kind, "mimeType": mime, "buffer": data}


@pytest.mark.skipif(not WEB_URL, reason="Set SMARTCV_RESUME_BROWSER_URL to a running frontend.")
@pytest.mark.parametrize("kind,width,height", [("pdf", 1440, 920), ("docx", 390, 844)])
def test_browser_resume_import(browser_api: str, kind: str, width: int, height: int) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()

        def route_api(route):
            url = urlsplit(route.request.url)
            target = browser_api + url.path + ("?" + url.query if url.query else "")
            route.fulfill(response=route.fetch(url=target))

        context.route("http://localhost:8000/api/**", route_api)
        try:
            page.goto(f"{WEB_URL}/dashboard/ai/resume-parser", wait_until="domcontentloaded")
            page.get_by_role("button", name="Create account").click()
            page.get_by_label("Full name").fill("Synthetic Browser Account")
            page.get_by_label("Email").fill(f"{uuid4().hex}@example.org")
            page.get_by_label("Password", exact=True).fill(token_urlsafe(25))
            page.get_by_role("button", name="Create account").click()
            expect(page.get_by_role("heading", name="Resume Parser")).to_be_visible()
            page.locator("input[type=file]").set_input_files(fixture_document(kind))
            page.get_by_role("button", name="Extract information").click()
            expect(page.get_by_role("heading", name="Recognized skills")).to_be_visible()
            tabs = page.get_by_role("tablist").get_by_role("tab")
            skills = page.get_by_role("tab", name="Skills")
            skills.focus()
            page.keyboard.press("Home")
            expect(tabs.first).to_be_focused()
            expect(tabs.first).to_have_attribute("aria-selected", "true")
            page.keyboard.press("ArrowLeft")
            expect(tabs.last).to_be_focused()
            page.keyboard.press("ArrowRight")
            expect(tabs.first).to_be_focused()
            page.keyboard.press("End")
            expect(tabs.last).to_be_focused()
            expect(page.get_by_role("tabpanel")).to_have_attribute(
                "aria-labelledby", tabs.last.get_attribute("id")
            )
            skills.click()
            expect(
                page.get_by_text(
                    "Technical Skills · " + ("Page 1" if kind == "pdf" else "Block 2"), exact=False
                ).first
            ).to_be_visible()
            card = page.locator("article").filter(has=page.get_by_role("heading", name="Python"))
            card.get_by_role("button", name="Edit").click()
            page.get_by_label("Name").fill("Python Browser")
            page.get_by_role("button", name="Save entry").click()
            page.get_by_role("checkbox", name="Select Python Browser").check()
            expect(page.get_by_role("checkbox", name="Select SQL")).not_to_be_checked()
            page.get_by_role("button", name="Review import (1)").click()
            page.get_by_role("button", name="Confirm import").click()
            expect(page.get_by_text("1 entries imported · 0 duplicates skipped")).to_be_visible()
            page.get_by_role("link", name="Open My Repository").click()
            expect(page.get_by_text("Python Browser", exact=True)).to_be_visible()
            expect(page.get_by_text("SQL", exact=True)).to_have_count(0)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        finally:
            context.unroute_all(behavior="wait")
            context.close()
            browser.close()
