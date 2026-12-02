"""Final cross-module checks with synthetic records in the rollback-only SmartCV fixture."""

import json
from collections import defaultdict
from secrets import token_urlsafe
from time import perf_counter
from uuid import uuid4

import pymupdf
import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session
from test_cv_builder import Account, cv_path, item_path, project, section_path, source
from test_hybrid_matching import filled_cv
from test_resume_browser import fixture_document

from app.api.v1.endpoints.matching import engine
from app.services.cv_matching import load_candidates

pytestmark = pytest.mark.integration
TEXT = "Synthetic private report used SQL."


@pytest.mark.parametrize(
    "route", ["/assistant/generate", "/matching/analyze", "/matching/compare-cvs"]
)
def test_ai_json_endpoints_reject_explicit_non_json(auth_client, route):
    owner = Account(auth_client)
    response = auth_client.post(
        "/api/v1/ai" + route,
        headers=owner.headers | {"Content-Type": "text/plain"},
        content="{}",
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "unsupported_media_type"


def test_visibility_is_owned_and_shared_by_preview_matching_and_assistant(auth_client, isolated_db):
    first, second = Account(auth_client), Account(auth_client)
    cv = first.add_section(first.create(), "projects")
    entry = project(first, "Synthetic private report", description=TEXT)
    cv = first.save(
        cv, "POST", section_path(cv["sections"][0]) + "/items", 201, sources=[source(entry)]
    )
    item = cv["sections"][0]["items"][0]
    route = item_path(item) + "/visibility"
    second.save(cv, "PATCH", route, 404, is_visible=False)
    hidden = first.save(cv, "PATCH", route, is_visible=False)
    first.save(cv, "PATCH", route, 409, is_visible=True)
    assert hidden["revision"] == cv["revision"] + 1
    assert hidden["sections"][0]["items"][0]["display_override"]["is_hidden"]
    assert first.call("GET", cv_path(cv) + "/preview")["sections"][0]["items"] == []
    assert first.call("GET", "/ai/assistant" + cv_path(cv))["targets"] == []
    with Session(bind=isolated_db, join_transaction_mode="create_savepoint") as db:
        candidate = load_candidates(db, first.id, (cv["id"],))[0]
        assert candidate.experience == ()
    saved = first.save(hidden, "PATCH", item_path(item), display_override={"text": "Edited."})
    assert saved["sections"][0]["items"][0]["display_override"]["is_hidden"]
    visible = first.save(saved, "PATCH", route, is_visible=True)
    assert (
        first.call("GET", cv_path(visible) + "/preview")["sections"][0]["items"][0][
            "display_override"
        ]["text"]
        == "Edited."
    )


@pytest.mark.parametrize(
    ("template", "language", "size"),
    [
        ("modern-professional", "en", "A4"),
        ("modern-professional", "id", "Letter"),
        ("minimalist-ats", "id", "A4"),
        ("minimalist-ats", "en", "Letter"),
        ("classic-professional", "id", "A4"),
        ("classic-professional", "en", "Letter"),
        ("academic", "en", "A4"),
        ("academic", "id", "Letter"),
        ("creative-modern", "id", "A4"),
        ("creative-modern", "en", "Letter"),
    ],
)
def test_pdf_template_language_and_paper(auth_client, template, language, size):
    owner = Account(auth_client)
    cv = owner.create("Synthetic report", template_key=template, language=language)
    cv = owner.save(
        cv,
        "PATCH",
        "/personal-details",
        full_name="Riset Café",
        website="https://example.org/portfolio",
    )
    cv = owner.add_section(cv, "personal")
    cv = owner.add_section(cv, "projects")
    primary = (
        "Riset Café — laporan · Python / C++"
        if language == "id"
        else "Riset Café — report · Python / C++"
    )
    report = project(owner, "Selected report", description=primary)
    cv = owner.save(
        cv, "POST", section_path(cv["sections"][-1]) + "/items", 201, sources=[source(report)]
    )
    start = perf_counter()
    result = auth_client.post(
        "/api/v1" + cv_path(cv) + "/export/pdf",
        headers=owner.headers,
        json={"page_size": size, "expected_revision": cv["revision"], "include_page_numbers": True},
    )
    seconds = perf_counter() - start
    assert result.status_code == 200
    assert result.headers["Content-Type"] == "application/pdf"
    with pymupdf.open(stream=result.content, filetype="pdf") as pdf:
        assert len(pdf) == 1
        width, height = {"A4": (595, 842), "Letter": (612, 792)}[size]
        assert abs(pdf[0].rect.width - width) < 2 and abs(pdf[0].rect.height - height) < 2
        assert primary in " ".join(pdf[0].get_text().split())
        assert any(
            link.get("uri") == "https://example.org/portfolio" for link in pdf[0].get_links()
        )
        assert all(pdf[0].rect.contains(block[:4]) for block in pdf[0].get_text("blocks"))
    print(f"PDF_SAMPLE {template} {language} {size} {seconds:.3f}")


def test_controlled_local_latency_samples(auth_client, isolated_db):
    login = {"email": f"audit-{uuid4().hex}@example.org", "password": token_urlsafe(24)}
    assert (
        auth_client.post(
            "/api/v1/auth/register",
            json={
                **login,
                "full_name": "Synthetic latency audit",
            },
        ).status_code
        == 201
    )
    owner = Account(auth_client)
    first, second = filled_cv(owner, "First audit CV"), owner.create("Second audit CV")
    samples = defaultdict(list)
    timings = []

    def before(_conn, _cursor, _statement, _parameters, context, _many):
        context.audit_started = perf_counter()

    def after(_conn, _cursor, _statement, _parameters, context, _many):
        if hasattr(context, "audit_started"):
            timings.append(perf_counter() - context.audit_started)

    def measure(label, method, path, expected=200, **kwargs):
        timings.clear()
        start = perf_counter()
        response = auth_client.request(method, "/api/v1" + path, headers=owner.headers, **kwargs)
        samples[label].append(
            {
                "ms": round((perf_counter() - start) * 1000, 2),
                "status": response.status_code,
                "sql_ms": round(sum(timings) * 1000, 2),
                "sql_count": len(timings),
            }
        )
        assert response.status_code == expected, (label, response.status_code)
        return response

    event.listen(isolated_db, "before_cursor_execute", before)
    event.listen(isolated_db, "after_cursor_execute", after)
    upload = fixture_document("pdf")
    job = {"job_description": "Build data reports.\nRequired skills: Python, SQL"}
    try:
        engine.cache_clear()
        start = perf_counter()
        engine()
        print(f"MATCH_LOAD_MS {(perf_counter() - start) * 1000:.2f}")
        for index in range(5):
            measure("login", "POST", "/auth/login", json=login)
            entry = measure(
                "repository_create",
                "POST",
                "/projects",
                201,
                json={
                    "project_name": f"Synthetic entry {index}",
                },
            ).json()
            path = "/projects/" + entry["id"]
            measure("repository_read", "GET", path)
            measure("repository_update", "PATCH", path, json={"description": "Synthetic edit"})
            measure("repository_delete", "DELETE", path, 204, params={"confirm": "true"})
            cv = measure("cv_create", "POST", "/cvs", 201, json={"title": "Synthetic CV"}).json()
            measure(
                "cv_update",
                "PATCH",
                cv_path(cv),
                json={
                    "title": "Updated synthetic CV",
                    "expected_revision": cv["revision"],
                },
            )
            measure("cv_preview", "GET", cv_path(first) + "/render/html")
            measure(
                "resume_parse_pdf",
                "POST",
                "/ai/resume/parse",
                files={"file": (upload["name"], upload["buffer"], upload["mimeType"])},
            )
            measure("matching", "POST", "/ai/matching/analyze", json={**job, "cv_id": first["id"]})
            measure(
                "compare",
                "POST",
                "/ai/matching/compare-cvs",
                json={
                    **job,
                    "selected_cv_ids": [first["id"], second["id"]],
                },
            )
    finally:
        event.remove(isolated_db, "before_cursor_execute", before)
        event.remove(isolated_db, "after_cursor_execute", after)
        print("API_SAMPLES " + json.dumps(samples))
