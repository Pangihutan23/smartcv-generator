from secrets import token_urlsafe
from uuid import uuid4

import pymupdf
import pytest
from sqlalchemy import update

from app.models.cv import cvs
from app.rendering.pdf_renderer import RendererUnavailable

pytestmark = pytest.mark.integration
API = "/api/v1"


def sign_in(client):
    login = {"email": f"pdf-{uuid4().hex}@example.org", "password": token_urlsafe(24)}
    assert (
        client.post(
            API + "/auth/register", json={**login, "full_name": "Synthetic Account"}
        ).status_code
        == 201
    )
    session = client.post(API + "/auth/login", json=login)
    assert session.status_code == 200
    return {"Authorization": "Bearer " + session.json()["access_token"]}


def call(client, headers, method, path, status=200, **kwargs):
    response = client.request(method, API + path, headers=headers, **kwargs)
    assert response.status_code == status, (method, path, response.status_code)
    return response


def test_saved_cv_snapshot_from_postgresql_shared_by_html_and_pdf(auth_client):
    client = auth_client
    owner = sign_in(client)
    create = call(
        client,
        owner,
        "POST",
        "/cvs",
        201,
        json={
            "title": "../Riset Café: ekspor",
            "cv_type": "research",
            "language": "id",
            "template_key": "modern-professional",
        },
    ).json()
    path = "/cvs/" + create["id"]

    def save(cv, method, suffix, status=200, **data):
        return call(
            client,
            owner,
            method,
            path + suffix,
            status,
            json={**data, "expected_revision": cv["revision"]},
        ).json()

    cv = save(create, "POST", "/sections", 201, preset="projects", title="Karya yang dipilih")
    project = call(
        client,
        owner,
        "POST",
        "/projects",
        201,
        json={
            "project_name": "Data beku Café",
            "description": "Résumé — penelitian.",
            "repository_url": "https://example.org/snapshot",
        },
    ).json()
    unused = call(
        client, owner, "POST", "/projects", 201, json={"project_name": "Unused repository record"}
    ).json()
    assert project["id"] != unused["id"]
    target = "/sections/" + cv["sections"][0]["id"] + "/items"
    cv = save(cv, "POST", target, 201, sources=[{"category": "projects", "id": project["id"]}])
    call(
        client,
        owner,
        "PATCH",
        "/projects/" + project["id"],
        json={"project_name": "Updated repository record"},
    )
    call(client, owner, "DELETE", "/projects/" + project["id"], 204, params={"confirm": "true"})
    params = {"expected_revision": cv["revision"]}
    view = call(client, owner, "GET", path + "/render/html", params=params)
    assert "text/html" in view.headers["Content-Type"]
    assert "frame-ancestors 'none'" in view.headers["Content-Security-Policy"]
    assert view.headers["Cache-Control"] == "no-store"
    assert 'data-template="modern-professional"' in view.text
    assert 'data-version="1"' in view.text
    preview_template = call(
        client,
        owner,
        "GET",
        path + "/render/html",
        params={
            **params,
            "template_key": "minimalist-ats",
            "template_version": 1,
        },
    )
    assert 'data-template="minimalist-ats"' in preview_template.text
    response = call(
        client,
        {**owner, "Origin": "http://localhost:3000"},
        "POST",
        path + "/export/pdf",
        json={"page_size": "Letter", "include_page_numbers": False, **params},
    )
    assert response.headers["Content-Type"] == "application/pdf"
    assert response.headers["Content-Disposition"].startswith(
        'attachment; filename="Riset_Cafe_ekspor.pdf"'
    )
    assert "Riset_Caf%C3%A9_ekspor.pdf" in response.headers["Content-Disposition"]
    assert response.headers["Access-Control-Expose-Headers"] == "Content-Disposition"
    assert response.headers["Cache-Control"] == "no-store"
    with pymupdf.open(stream=response.content, filetype="pdf") as pdf:
        assert len(pdf) == 1 and abs(pdf[0].rect.width - 612) < 2
        text = pdf[0].get_text()
        for retained in ("Data beku Café", "Résumé — penelitian.", "Karya yang dipilih"):
            assert retained in view.text and retained in text
        for hidden in ("Updated repository record", "Unused repository record", "Halaman"):
            assert hidden not in view.text and hidden not in text
        assert pdf[0].get_links()[0]["uri"] == "https://example.org/snapshot"
        assert not pdf.metadata["author"]
    assert call(client, owner, "GET", path).json() == cv


def test_export_errors_and_ownership(auth_client, isolated_db, monkeypatch):
    client = auth_client
    owner, other = sign_in(client), sign_in(client)
    cv = call(client, owner, "POST", "/cvs", 201, json={"title": "Private CV"}).json()
    path = "/cvs/" + cv["id"]
    html, export = path + "/render/html", path + "/export/pdf"
    for method, endpoint in [("POST", export), ("GET", html)]:
        call(client, {}, method, endpoint, 401)
        call(client, other, method, endpoint, 404)
    call(client, owner, "POST", "/cvs/invalid/export/pdf", 422)
    call(client, owner, "POST", f"/cvs/{uuid4()}/export/pdf", 404)
    call(client, owner, "POST", export, 422, json={"page_size": "A3"})
    call(client, owner, "POST", export, 422, json={"margins": {"top": 0}})
    call(client, owner, "POST", export, 409, json={"expected_revision": cv["revision"] + 1})
    call(client, owner, "GET", html, 409, params={"expected_revision": cv["revision"] + 1})
    call(client, owner, "GET", html, 422, params={"template_key": "modern-professional"})
    assert call(client, owner, "POST", export, 422).json()["error"]["code"] == "cv_render_empty"
    cv = call(
        client,
        owner,
        "POST",
        path + "/sections",
        201,
        json={"preset": "summary", "expected_revision": cv["revision"]},
    ).json()
    call(
        client,
        owner,
        "POST",
        path + "/sections/" + cv["sections"][0]["id"] + "/items",
        201,
        json={"manual": {"text": "Technical summary"}, "expected_revision": cv["revision"]},
    )

    def unavailable(*_args):
        raise RendererUnavailable

    monkeypatch.setattr("app.services.pdf_export_service.render_pdf", unavailable)
    assert (
        call(client, owner, "POST", export, 503).json()["error"]["code"]
        == "cv_pdf_browser_unavailable"
    )
    isolated_db.execute(
        update(cvs).where(cvs.c.id == cv["id"]).values(template_key="removed-template")
    )
    for method, endpoint in [("POST", export), ("GET", html)]:
        assert (
            call(client, owner, method, endpoint, 422).json()["error"]["code"]
            == "cv_template_unavailable"
        )
