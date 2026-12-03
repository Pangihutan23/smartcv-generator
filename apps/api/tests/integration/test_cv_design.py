"""Exercise private design persistence and the shared HTML/PDF renderer."""

import re
from base64 import b64encode
from dataclasses import replace
from io import BytesIO

import pymupdf
import pytest
from PIL import Image
from test_cv_builder import Account, cv_path, item_path, section_path

from app.core.cv_templates import TEMPLATES
from app.rendering.gallery_sample import sample_document
from app.rendering.html_renderer import render_html
from app.rendering.pdf_renderer import render_pdf
from app.rendering.render_schemas import ExportSettings, Margins, RenderItem, RenderSection

pytestmark = pytest.mark.integration
GALLERY_KEYS = tuple(key for (key, _), config in TEMPLATES.items() if "design" in config)


def portrait(color="#d14b6b"):
    with Image.new("RGB", (48, 64), color) as photo:
        output = BytesIO()
        photo.save(output, "JPEG", exif=Image.Exif())
    return "data:image/jpeg;base64," + b64encode(output.getvalue()).decode("ascii")


def test_private_appearance_draft_save_restore_colors_photo_and_placement(auth_client):
    owner, other = Account(auth_client), Account(auth_client)
    cv = owner.create(template_key="premium-yellow-timeline")
    blank = owner.create("Independent CV")
    cv = owner.save(cv, "PATCH", "/personal-details", full_name="Synthetic Nara")
    cv = owner.add_section(cv, "personal")
    cv = owner.add_section(cv, "projects")
    projects = cv["sections"][-1]
    draft = {
        "colors": {"paper": "#EEEAEA", "accent": "#913153"},
        "photo": {"image": portrait(), "x": 35, "y": 61, "zoom": 160},
    }
    path = "/api/v1" + cv_path(cv) + "/render/html"
    preview = owner.client.post(
        path,
        headers=owner.headers,
        json={"expected_revision": cv["revision"], "design": draft},
    )
    assert preview.status_code == 200
    assert "--paper: #eeeaea" in preview.text
    assert 'data-shape="d"' in preview.text and "--photo-zoom:1.6" in preview.text
    assert "img-src data:" in preview.headers["content-security-policy"]
    assert owner.call("GET", cv_path(cv))["design_settings"] == {}
    other.call("POST", cv_path(cv) + "/render/html", 404, {"design": draft})
    other.call(
        "PATCH",
        cv_path(cv),
        404,
        {"expected_revision": cv["revision"], "design_settings": draft},
    )
    saved = owner.save(cv, "PATCH", design_settings=draft)
    cfg = owner.call("GET", cv_path(cv))["design_settings"]
    assert cfg["colors"] == {"paper": "#eeeaea", "accent": "#913153"}
    assert cfg["photo"]["zoom"] == 160
    assert all("design_settings" not in row for row in owner.call("GET", "/cvs"))
    assert owner.call("GET", cv_path(blank))["design_settings"] == {}
    owner.save(saved, "PATCH", code=422, design_settings={"colors": {"accent": "red"}})
    owner.save(
        saved,
        "PATCH",
        code=422,
        design_settings={"photo": {"image": "data:image/jpeg;base64,not-a-jpeg"}},
    )
    owner.save(cv, "PATCH", code=409, design_settings={"colors": {}})
    saved = owner.save(saved, "PATCH", design_settings={"colors": {}})
    assert saved["design_settings"]["previous_colors"] == cfg["colors"]
    saved = owner.save(
        saved,
        "PATCH",
        design_settings={"colors": saved["design_settings"]["previous_colors"]},
    )
    assert saved["design_settings"]["colors"] == cfg["colors"]
    saved = owner.save(saved, "PATCH", section_path(projects), placement="sidebar")
    assert saved["sections"][-1]["settings"] == {"category": "projects", "placement": "sidebar"}
    owner.save(saved, "PATCH", section_path(projects), code=422, placement="right")
    saved = owner.save(saved, "PATCH", section_path(projects), placement="default")
    assert "placement" not in saved["sections"][-1]["settings"]
    copy = owner.save(saved, "POST", "/duplicate", 201)
    assert copy["design_settings"] == saved["design_settings"]
    assert copy["sections"][0]["id"] != saved["sections"][0]["id"]
    saved = owner.save(saved, "PATCH", design_settings={"photo": {"image": portrait("#346996")}})
    assert saved["design_settings"]["photo"]["image"] != cfg["photo"]["image"]
    saved = owner.save(saved, "PATCH", design_settings={"photo": None})
    assert saved["design_settings"]["photo"] is None
    rendered = owner.client.get(path, headers=owner.headers)
    assert "data:image/jpeg" not in rendered.text and "portrait-placeholder" in rendered.text


@pytest.mark.parametrize("key", GALLERY_KEYS)
def test_hidden_items_and_sections_stay_out_of_new_templates(auth_client, key):
    owner = Account(auth_client)
    cv = owner.create(template_key=key)
    cv = owner.add_section(cv, "manual", title="Public notes")
    public = cv["sections"][0]
    cv = owner.save(
        cv,
        "POST",
        section_path(public) + "/items",
        201,
        manual={"title": "Visible note", "text": "Shown in the CV."},
    )
    cv = owner.save(
        cv,
        "POST",
        section_path(public) + "/items",
        201,
        manual={"title": "Private item", "text": "HIDDEN_ITEM_SAMPLE"},
    )
    hidden = cv["sections"][0]["items"][-1]
    cv = owner.save(
        cv,
        "PATCH",
        item_path(hidden) + "/visibility",
        is_visible=False,
    )
    cv = owner.add_section(cv, "manual", title="HIDDEN_SECTION_SAMPLE")
    extra = cv["sections"][-1]
    cv = owner.save(
        cv,
        "POST",
        section_path(extra) + "/items",
        201,
        manual={"title": "Private section", "text": "Private text."},
    )
    cv = owner.save(cv, "PATCH", section_path(extra), is_visible=False)
    path = "/api/v1" + cv_path(cv)
    html = owner.client.get(path + "/render/html", headers=owner.headers).text
    assert "Visible note" in html
    assert "HIDDEN_SECTION_SAMPLE" not in html and "HIDDEN_ITEM_SAMPLE" not in html
    exported = owner.client.post(
        path + "/export/pdf",
        headers=owner.headers,
        json={"expected_revision": cv["revision"]},
    )
    assert exported.status_code == 200
    with pymupdf.open(stream=exported.content, filetype="pdf") as pdf:
        assert len(pdf) == 1
        text = pdf[0].get_text()
        assert "Visible note" in text
        assert "HIDDEN_SECTION_SAMPLE" not in text and "HIDDEN_ITEM_SAMPLE" not in text
    assert (
        owner.client.get(
            f"/api/v1/cv-templates/{key}/1/sample",
            headers=owner.headers,
        ).status_code
        == 200
    )


@pytest.mark.parametrize("key", GALLERY_KEYS)
@pytest.mark.parametrize(("paper", "language"), [("A4", "en"), ("Letter", "id")])
def test_new_designs_keep_text_and_photos_in_paginated_pdf(key, paper, language):
    sample = sample_document(key, 1)
    photo = {"image": portrait(), "x": 35, "y": 65, "zoom": 150} if language == "en" else None
    body = "Riset layanan untuk pengguna café dan komunitas. " * 13
    long_texts = tuple(
        RenderItem(f"Experience {index:02}", "Synthetic studio", body, (), index)
        for index in range(18)
    )
    experiences = RenderSection(
        "Long experience", "repository", 20, long_texts, category="work-experiences"
    )
    sample = replace(
        sample,
        language=language,
        sections=(*sample.sections, experiences),
        design_settings={"colors": {"paper": "#eeeeed", "heading": "#24426c"}, "photo": photo},
    )
    margins = Margins(top=18, right=21, bottom=16, left=21) if paper == "Letter" else Margins()
    settings = ExportSettings(page_size=paper, margins=margins)
    rendered = render_html(sample, settings)
    assert "--paper: #eeeeed;" in rendered.html
    assert 'data-template="' + key + '"' in rendered.html
    assert ("data:image/jpeg;base64," in rendered.html) == bool(photo)
    with pymupdf.open(stream=render_pdf(rendered, settings), filetype="pdf") as pdf:
        assert len(pdf) > 1
        assert abs(pdf[0].rect.width - (595 if paper == "A4" else 612)) < 2
        assert abs(pdf[0].rect.height - (842 if paper == "A4" else 792)) < 2
        page_texts = [page.get_text() for page in pdf]
        assert all(
            re.sub(r"(?m)^(?:Page|Halaman) \d+ (?:of|dari) \d+\s*$", "", text).strip()
            for text in page_texts
        )
        text = "\n".join(page_texts)
        assert "nara" in text.lower() and "santoso" in text.lower()
        assert "Inclusive Design" in text and "Prototyping" in text and "café" in text
        assert all(f"Experience {index:02}" in text for index in range(18))
        assert any(
            (link.get("uri") or "").rstrip("/") == "https://example.org"
            for page in pdf
            for link in page.get_links()
        )
        assert bool(pdf[0].get_images()) == bool(photo)
