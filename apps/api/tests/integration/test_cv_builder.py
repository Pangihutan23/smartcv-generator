from secrets import token_urlsafe
from uuid import uuid4

import pytest

from app.core.cv_templates import CV_TYPES

pytestmark = pytest.mark.integration
API = "/api/v1"


class Account:
    def __init__(self, client):
        self.client = client
        self.email = f"{uuid4().hex}@example.org"
        login = {"email": self.email, "password": token_urlsafe(24)}
        register = client.post(API + "/auth/register", json={**login, "full_name": "CV Test"})
        assert register.status_code == 201
        self.id = register.json()["id"]
        session = client.post(API + "/auth/login", json=login)
        assert session.status_code == 200
        self.headers = {"Authorization": "Bearer " + session.json()["access_token"]}

    def call(self, method, path, code=200, data=None, **params):
        response = self.client.request(
            method,
            API + path,
            headers=self.headers,
            json=data,
            params=params,
        )
        assert response.status_code == code, (method, path, response.status_code, response.text)
        return response.json() if code != 204 else None

    def create(self, title="Portfolio CV", **data):
        return self.call("POST", "/cvs", 201, {"title": title, **data})

    def save(self, cv, method, path="", code=200, **values):
        return self.call(
            method,
            cv_path(cv) + path,
            code,
            {"expected_revision": cv["revision"], **values},
        )

    def add_section(self, cv, preset, **values):
        return self.save(cv, "POST", "/sections", 201, preset=preset, **values)

    def remove(self, cv, path="", code=200, *, confirm=True):
        return self.call(
            "DELETE",
            cv_path(cv) + path,
            code,
            confirm=str(confirm).lower(),
            expected_revision=cv["revision"],
        )


def cv_path(cv):
    return "/cvs/" + cv["id"]


def section_path(section):
    return "/sections/" + section["id"]


def item_path(item):
    return "/items/" + item["id"]


def project(owner, title, **fields):
    return owner.call("POST", "/projects", 201, {"project_name": title, **fields})


def source(project_data):
    return {"category": "projects", "id": project_data["id"]}


@pytest.fixture
def owner(auth_client):
    return Account(auth_client)


@pytest.mark.parametrize("cv_type", CV_TYPES)
def test_create_and_reload_each_cv_type(owner, cv_type):
    cv = owner.create(cv_type=cv_type)
    assert cv["cv_type"] == owner.call("GET", cv_path(cv))["cv_type"] == cv_type
    assert cv["sections"] == [] and cv["personal_details_snapshot"] == {}


def test_document_lifecycle_and_registry(owner):
    registry = owner.call("GET", "/cv-templates")
    assert len(registry["cv_types"]) == 10
    assert len(registry["templates"]) == 13
    assert {template["key"] for template in registry["templates"][:5]} == {
        "modern-professional",
        "minimalist-ats",
        "classic-professional",
        "academic",
        "creative-modern",
    }
    assert len(registry["source_categories"]) == 14
    assert set(registry["languages"]) == {"id", "en"}
    ats = next(
        template for template in registry["templates"] if template["key"] == "minimalist-ats"
    )
    assert ats["layout"]["columns"] == 1
    assert all(template["version"] == 1 for template in registry["templates"])
    cv = owner.create(
        "Analyst",
        cv_type="ats-friendly",
        template_key="creative-modern",
        language="id",
        target_position="Analyst",
        target_company="Example",
        description="Internal notes",
    )
    assert cv["user_id"] == owner.id and cv["revision"] == 1
    assert cv["sections"] == [] and cv["personal_details_snapshot"] == {}
    assert cv["template"]["key"] == "creative-modern"
    assert owner.call("GET", "/cvs", search="ana", status="draft")[0]["id"] == cv["id"]
    assert owner.call("GET", "/cvs", search="%") == []
    assert owner.call("GET", cv_path(cv)) == cv
    changed = owner.save(
        cv, "PATCH", title="Research", cv_type="research", template_key="minimalist-ats"
    )
    owner.save(cv, "PATCH", code=409, title="Stale")
    owner.save(changed, "PATCH", code=422, template_version=99)
    archived = owner.save(changed, "PATCH", status="archived")
    assert owner.call("GET", "/cvs", status="draft") == []
    assert owner.call("GET", "/cvs", status="archived")[0]["id"] == archived["id"]
    owner.remove(archived, code=400, confirm=False)
    owner.remove(archived, code=204)
    owner.call("GET", cv_path(cv), 404)
    owner.call("GET", "/cvs/invalid", 422)
    owner.call("GET", "/cvs/" + str(uuid4()), 404)


def test_sections_personal_summary_custom_and_preview(owner):
    cv = owner.create(use_account_details=True)
    other = owner.create("Independent")
    assert cv["personal_details_snapshot"] == {"full_name": "CV Test", "email": owner.email}
    assert owner.call("GET", cv_path(cv) + "/preview")["personal_details_snapshot"] == {}
    cv = owner.save(
        cv,
        "PATCH",
        "/personal-details",
        full_name="Only this CV",
        website="https://example.org/portfolio",
    )
    cv = owner.add_section(cv, "personal")
    cv = owner.add_section(cv, "summary")
    cv = owner.add_section(cv, "custom", title="Portfolio Highlights")
    personal, summary, custom = cv["sections"]
    assert {s["section_type"] for s in cv["sections"]} == {"personal", "summary", "custom"}
    owner.save(cv, "POST", "/sections", 409, preset="personal")
    cv = owner.save(
        cv, "POST", section_path(summary) + "/items", 201, manual={"text": "My summary"}
    )
    summary_item = cv["sections"][1]["items"][0]
    owner.save(cv, "POST", section_path(summary) + "/items", 422, manual={"text": "Second summary"})
    cv = owner.save(cv, "PATCH", item_path(summary_item), manual={"text": "Updated summary"})
    cv = owner.save(
        cv, "POST", section_path(custom) + "/items", 201, manual={"title": "Manual project"}
    )
    cv = owner.save(cv, "PATCH", section_path(custom), title="Selected projects")
    cv = owner.save(cv, "PATCH", section_path(summary), is_visible=False)
    order = [custom["id"], summary["id"], personal["id"]]
    owner.save(
        cv, "PUT", "/sections/reorder", 422, ids=[custom["id"], custom["id"], personal["id"]]
    )
    cv = owner.save(cv, "PUT", "/sections/reorder", ids=order)
    assert [section["id"] for section in cv["sections"]] == order
    preview = owner.call("GET", cv_path(cv) + "/preview")
    assert [section["id"] for section in preview["sections"]] == [custom["id"], personal["id"]]
    assert preview["personal_details_snapshot"]["full_name"] == "Only this CV"
    assert owner.call("GET", cv_path(other))["personal_details_snapshot"] == {}
    assert owner.call("GET", "/auth/me")["full_name"] == "CV Test"
    cv = owner.save(cv, "PATCH", section_path(summary), is_visible=True)
    assert cv["sections"][1]["items"][0]["content_snapshot"]["text"] == "Updated summary"
    cv = owner.remove(cv, item_path(summary_item))
    assert cv["sections"][1]["items"] == []
    owner.remove(cv, section_path(custom), code=400, confirm=False)
    cv = owner.remove(cv, section_path(custom))
    assert [section["id"] for section in cv["sections"]] == [summary["id"], personal["id"]]


def test_repository_picker_selection_and_snapshot_refresh(owner):
    first = project(owner, "First project", description="Original text", start_date="2025-02-01")
    second = project(owner, "Second project")
    third = project(owner, "Unselected project")
    owner.call("POST", "/custom-sections", 201, {"section_name": "Container"})
    cv = owner.add_section(owner.create(), "projects")
    section = cv["sections"][0]
    page = owner.call(
        "GET", cv_path(cv) + "/available-content", search="project", limit=1, offset=1
    )
    assert page["total"] == 3 and len(page["items"]) == 1
    assert owner.call("GET", cv_path(cv) + "/available-content", category="projects")["total"] == 3
    assert owner.call("GET", cv_path(cv) + "/available-content")["total"] == 3
    owner.call("GET", cv_path(cv) + "/available-content", 422, category="custom-sections")
    detail = owner.call("GET", cv_path(cv) + "/available-content/projects/" + first["id"])
    assert detail["title"] == "First project"
    assert {
        "key": "start_date",
        "label": "Start date",
        "kind": "date",
        "value": "2025-02-01",
    } in detail["fields"]
    path = section_path(section) + "/items"
    cv = owner.save(cv, "POST", path, 201, sources=[source(first), source(second)])
    items = cv["sections"][0]["items"]
    one, two = items
    assert one["content_snapshot"] == detail
    assert {item["source_id"] for item in items} == {first["id"], second["id"]}
    assert all(item["source_id"] != third["id"] for item in items)
    owner.save(cv, "POST", path, 409, sources=[source(first)])
    cv = owner.save(cv, "PUT", path + "/reorder", ids=[two["id"], one["id"]])
    assert [item["id"] for item in cv["sections"][0]["items"]] == [two["id"], one["id"]]
    cv = owner.save(
        cv,
        "PATCH",
        item_path(one),
        display_override={"title": "Display only", "hidden_fields": ["start_date"]},
    )
    first_url = "/projects/" + first["id"]
    owner.call("PATCH", first_url, data={"project_name": "Repository edit"})

    def get_item():
        return owner.call("GET", cv_path(cv) + "/preview")["sections"][0]["items"][1]

    assert get_item()["content_snapshot"] == detail
    assert get_item()["display_override"]["title"] == "Display only"
    refresh = cv_path(cv) + item_path(one) + "/refresh"
    compared = owner.call("POST", refresh, data={"confirm": False})
    assert compared["status"] == "changed" and compared["latest"]["title"] == "Repository edit"
    assert get_item()["content_snapshot"] == detail
    owner.call("POST", refresh, 422, {"confirm": True})
    owner.call("PATCH", first_url, data={"project_name": "Another repository edit"})
    args = {
        "confirm": True,
        "expected_revision": compared["expected_revision"],
        "source_digest": compared["source_digest"],
    }
    assert owner.call("POST", refresh, 409, args)["error"]["code"] == "cv_source_changed"
    assert get_item()["content_snapshot"] == detail
    compared = owner.call("POST", refresh, data={})
    refreshed = owner.call(
        "POST", refresh, data={**args, "source_digest": compared["source_digest"]}
    )
    assert refreshed["status"] == "refreshed"
    cv = refreshed["cv"]
    assert get_item()["content_snapshot"]["title"] == "Another repository edit"
    assert get_item()["display_override"]["title"] == "Display only"
    owner.call("DELETE", first_url, 204, confirm="true")
    assert owner.call("POST", refresh, data={})["status"] == "missing"
    assert get_item()["content_snapshot"]["title"] == "Another repository edit"
    cv = owner.remove(cv, item_path(two))
    assert len(cv["sections"][0]["items"]) == 1
    assert owner.call("GET", "/projects/" + second["id"])["project_name"] == "Second project"


def test_duplicate_copies_order_content_and_personal_independently(owner):
    row = project(owner, "Selected content")
    cv = owner.create("Original", template_key="academic", description="Notes")
    cv = owner.save(cv, "PATCH", "/personal-details", full_name="Original owner")
    cv = owner.add_section(cv, "custom", title="Research")
    cv = owner.add_section(cv, "summary")
    section, summary = cv["sections"]
    cv = owner.save(cv, "PATCH", section_path(summary), is_visible=False)
    cv = owner.save(cv, "POST", section_path(section) + "/items", 201, sources=[source(row)])
    cv = owner.save(
        cv, "POST", section_path(section) + "/items", 201, manual={"text": "Manual notes"}
    )
    cv = owner.save(cv, "PUT", "/sections/reorder", ids=[summary["id"], section["id"]])
    original = cv["sections"][1]
    cv = owner.save(
        cv,
        "PUT",
        section_path(original) + "/items/reorder",
        ids=[item["id"] for item in reversed(original["items"])],
    )
    cv = owner.save(cv, "PATCH", status="archived")
    duplicate = owner.save(cv, "POST", "/duplicate", 201, title="Copy")
    assert duplicate["id"] != cv["id"] and duplicate["user_id"] == cv["user_id"] == owner.id
    assert duplicate["status"] == "draft" and duplicate["description"] == "Notes"
    assert duplicate["template"] == cv["template"]
    assert duplicate["personal_details_snapshot"] == cv["personal_details_snapshot"]
    for old, new in zip(cv["sections"], duplicate["sections"], strict=True):
        assert old["id"] != new["id"] and old["title"] == new["title"]
        assert (
            old["display_order"] == new["display_order"] and old["is_visible"] == new["is_visible"]
        )
        for before, after in zip(old["items"], new["items"], strict=True):
            assert before["id"] != after["id"] and after["section_id"] == new["id"]
            assert before["content_snapshot"] == after["content_snapshot"]
            assert before["source_id"] == after["source_id"]
            assert before["display_order"] == after["display_order"]
    duplicate = owner.save(duplicate, "PATCH", "/personal-details", full_name="Copy owner")
    cv = owner.remove(cv, section_path(cv["sections"][1]))
    assert cv["personal_details_snapshot"]["full_name"] == "Original owner"
    assert (
        owner.call("GET", cv_path(duplicate))["sections"][1]["items"][0]["content_snapshot"]["text"]
        == "Manual notes"
    )


def test_cv_source_nested_access_and_atomic_batch(owner, auth_client):
    other = Account(auth_client)
    mine = project(owner, "My project")
    theirs = project(other, "Other project")
    cv = owner.add_section(owner.create(), "projects")
    foreign = other.add_section(other.create(), "projects")
    my_section = cv["sections"][0]
    foreign_section = foreign["sections"][0]
    foreign = other.save(
        foreign, "POST", section_path(foreign_section) + "/items", 201, sources=[source(theirs)]
    )
    foreign_item = foreign["sections"][0]["items"][0]
    assert owner.call("GET", "/cvs")[0]["id"] == cv["id"]
    assert len(owner.call("GET", "/cvs")) == 1
    assert auth_client.get(API + cv_path(cv)).status_code == 401
    for path in ("", "/preview", "/available-content"):
        owner.call("GET", cv_path(foreign) + path, 404)
    owner.save(foreign, "PATCH", code=404, title="Forbidden")
    owner.save(foreign, "POST", "/duplicate", 404)
    owner.remove(foreign, code=404)
    owner.save(cv, "PATCH", section_path(foreign_section), 404, title="Forbidden")
    owner.save(cv, "PATCH", item_path(foreign_item), 404, manual={"title": "Forbidden"})
    owner.call("POST", cv_path(cv) + item_path(foreign_item) + "/refresh", 404, {})
    owner.call("GET", cv_path(cv) + "/available-content/projects/" + theirs["id"], 404)
    owner.save(
        cv, "POST", section_path(my_section) + "/items", 404, sources=[source(mine), source(theirs)]
    )
    assert owner.call("GET", cv_path(cv)) == cv
    assert owner.call("GET", cv_path(cv) + "/available-content")["total"] == 1
    assert other.call("GET", cv_path(foreign)) == foreign
