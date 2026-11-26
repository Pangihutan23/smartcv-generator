"""Bounded, request-scoped Playwright rendering with an offline browser context."""

import asyncio
import os
import sys
from threading import BoundedSemaphore

from playwright.async_api import Browser, Error, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeout

from app.core.exceptions import ApplicationError, DependencyUnavailable
from app.core.logging import log_failure
from app.rendering.html_renderer import PrintHTML
from app.rendering.render_schemas import ExportSettings

RENDER_TIMEOUT = 25
CLEANUP_TIMEOUT = 4
ACTIVE_EXPORT = BoundedSemaphore(1)
BROWSER_ENV_KEYS = {
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "LOCALAPPDATA",
    "APPDATA",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "HOME",
    "LANG",
    "XDG_RUNTIME_DIR",
}
BROWSER_ARGS = [
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--no-proxy-server",
    "--no-pings",
    "--host-resolver-rules=MAP * ~NOTFOUND",
]


class RendererBusy(ApplicationError):
    status = 503
    code = "cv_pdf_busy"
    message = "A PDF is already being generated. Try again in a moment."


class RendererUnavailable(DependencyUnavailable):
    code = "cv_pdf_browser_unavailable"
    message = "The local Chromium renderer could not start. Check the Playwright installation."


class RenderTimedOut(ApplicationError):
    status = 504
    code = "cv_pdf_timeout"
    message = "PDF generation timed out. Try exporting again."


class RenderFailed(ApplicationError):
    status = 500
    code = "cv_pdf_failed"
    message = "The CV PDF could not be generated."


async def close_browser(browser: Browser) -> None:
    try:
        await asyncio.wait_for(browser.close(), timeout=CLEANUP_TIMEOUT)
    except (Error, TimeoutError) as exc:
        log_failure("cv_pdf_browser_cleanup", exc)


async def render_with_chromium(document: PrintHTML, options: ExportSettings) -> bytes:
    browser = None
    try:
        async with asyncio.timeout(RENDER_TIMEOUT), async_playwright() as playwright:
            try:
                try:
                    browser = await playwright.chromium.launch(
                        chromium_sandbox=True,
                        timeout=10_000,
                        args=BROWSER_ARGS,
                        env={k: v for k, v in os.environ.items() if k.upper() in BROWSER_ENV_KEYS},
                    )
                except PlaywrightTimeout:
                    raise
                except Error as exc:
                    raise RendererUnavailable from exc
                context = await browser.new_context(
                    java_script_enabled=False,
                    offline=True,
                    service_workers="block",
                )
                await context.route("**/*", lambda route: route.abort())
                page = await context.new_page()
                await page.set_content(document.html, wait_until="load", timeout=5000)
                return await page.pdf(
                    prefer_css_page_size=True,
                    print_background=options.print_background,
                    display_header_footer=options.include_page_numbers or options.include_header,
                    header_template=document.header,
                    footer_template=document.footer,
                    tagged=True,
                )
            finally:
                if browser is not None:
                    await close_browser(browser)
    except (TimeoutError, PlaywrightTimeout) as exc:
        log_failure(RenderTimedOut.code, exc)
        raise RenderTimedOut from exc
    except Error as exc:
        log_failure(RenderFailed.code, exc)
        raise RenderFailed from exc


def render_pdf(document: PrintHTML, options: ExportSettings) -> bytes:
    if not ACTIVE_EXPORT.acquire(blocking=False):
        raise RendererBusy
    try:
        # The Windows Playwright driver needs subprocess support even if Uvicorn uses a selector.
        loop_factory = asyncio.ProactorEventLoop if sys.platform == "win32" else None
        with asyncio.Runner(loop_factory=loop_factory) as runner:
            return runner.run(render_with_chromium(document, options))
    finally:
        ACTIVE_EXPORT.release()
