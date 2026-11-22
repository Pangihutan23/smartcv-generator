from secrets import token_urlsafe
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from app.core.repository_catalog import CATEGORIES
from app.models.repository import links

pytestmark = pytest.mark.integration
API = "/api/v1"


def account(client: TestClient) -> tuple[UUID, dict[str, str]]:
    login = {"email": f"{uuid4().hex}@example.org", "password": token_urlsafe(22)}
    result = client.post(API + "/auth/register", json={**login, "full_name": "Repository Test"})
    assert result.status_code == 201, result.text
    session = client.post(API + "/auth/login", json=login)
    assert session.status_code == 200
    return UUID(result.json()["id"]), {"Authorization": "Bearer " + session.json()["access_token"]}


@pytest.fixture
def owner(auth_client: TestClient) -> dict[str, str]:
    return account(auth_client)[1]


def create(client: TestClient, header: dict[str, str], path: str, values: dict) -> dict:
    result = client.post(f"{API}/{path}", headers=header, json=values)
    assert result.status_code == 201, result.text
    row = result.json()
    assert "user_id" not in row and "catalog_id" not in row
    return row


def remove(client: TestClient, header: dict[str, str], path: str, item_id: str) -> int:
    return client.delete(f"{API}/{path}/{item_id}?confirm=true", headers=header).status_code


@pytest.mark.parametrize("category", CATEGORIES, ids=lambda category: category.path)
def test_category_crud(auth_client: TestClient, owner: dict[str, str], category) -> None:
    values = {category.title: "Original title"}
    if category.path == "work-experiences":
        values["company_name"] = "Company"
    if category.path == "internships":
        values["company"] = "Company"
    if category.path == "skills":
        values["category"] = "technical"
    if category.path == "languages":
        values["proficiency"] = "professional"
    if category.path == "custom-entries":
        section = create(auth_client, owner, "custom-sections", {"section_name": "Awards"})
        values["section_id"] = section["id"]
        values["additional_fields"] = {"rank": 2, "notes": ["Example"]}
    row = create(auth_client, owner, category.path, values)
    path = f"{API}/{category.path}"
    entry = path + "/" + row["id"]
    saved = auth_client.get(entry, headers=owner)
    assert saved.status_code == 200 and saved.json()[category.title] == "Original title"
    if category.path == "custom-entries":
        assert saved.json()["additional_fields"] == values["additional_fields"]
    patched = auth_client.patch(entry, headers=owner, json={category.title: "Updated title"})
    assert patched.status_code == 200 and patched.json()[category.title] == "Updated title"
    assert patched.json()["id"] == row["id"]
    page = auth_client.get(path, headers=owner).json()
    assert page["total"] == 1 and page["items"][0]["id"] == row["id"]
    summary = auth_client.get(f"{API}/repository/summary", headers=owner)
    assert summary.status_code == 200 and summary.json()[category.key] == 1
    assert auth_client.delete(entry, headers=owner).status_code == 400
    assert auth_client.get(entry, headers=owner).status_code == 200
    assert remove(auth_client, owner, category.path, row["id"]) == 204
    assert auth_client.get(entry, headers=owner).status_code == 404


@pytest.mark.parametrize(
    ("path", "values"),
    [
        ("education", {"institution_name": "   "}),
        ("education", {"institution_name": "School", "gpa": 5}),
        ("education", {"institution_name": "School", "gpa_scale": -1}),
        (
            "projects",
            {"project_name": "Demo", "start_date": "2025-01-02", "end_date": "2025-01-01"},
        ),
        ("projects", {"project_name": "Demo", "is_ongoing": True, "end_date": "2025-01-01"}),
        ("projects", {"project_name": "Demo", "project_url": "file:///test"}),
        ("projects", {"project_name": "Demo", "repository_url": "https://name:secret@example.org"}),
        (
            "certifications",
            {
                "certification_name": "A",
                "issue_date": "2025-04-30",
                "expiration_date": "2024-12-01",
            },
        ),
        ("languages", {"name": "English", "proficiency": "unrecognized"}),
        ("skills", {"name": "SQL", "category": "technical", "years_of_experience": -1}),
        ("projects", {"project_name": "Demo", "user_id": str(uuid4())}),
    ],
)
def test_invalid_data(
    auth_client: TestClient, owner: dict[str, str], path: str, values: dict
) -> None:
    response = auth_client.post(f"{API}/{path}", headers=owner, json=values)
    assert response.status_code == 422


def test_search_filter_sort_and_pagination(auth_client: TestClient, owner: dict[str, str]) -> None:
    for title, current in [("Alpha test", True), ("Zeta test", False), ("Beta other", False)]:
        create(auth_client, owner, "projects", {"project_name": title, "is_ongoing": current})
    create(
        auth_client,
        owner,
        "courses",
        {"course_name": "Alpha course", "description": "100% complete"},
    )
    projects = f"{API}/projects"
    params = {"sort": "title_asc", "limit": 1, "offset": 1, "q": "test"}
    paged = auth_client.get(projects, headers=owner, params=params).json()
    assert paged["total"] == 2 and paged["items"][0]["project_name"] == "Zeta test"
    current = auth_client.get(projects, headers=owner, params={"active": True}).json()
    assert current["total"] == 1 and current["items"][0]["project_name"] == "Alpha test"
    recent = auth_client.get(f"{API}/repository/recent", headers=owner, params={"limit": 2}).json()
    assert recent["total"] == 4 and len(recent["items"]) == 2
    for query, total in [("Alpha", 2), ("%", 1), ("' OR '1'='1", 0)]:
        body = auth_client.get(
            f"{API}/repository/search", headers=owner, params={"q": query}
        ).json()
        assert body["total"] == total


def test_ownership_and_database_composite_constraints(
    auth_client: TestClient, isolated_db: Connection
) -> None:
    user_id, first = account(auth_client)
    _, second = account(auth_client)
    project = create(auth_client, first, "projects", {"project_name": "Private project"})
    skill = create(
        auth_client, second, "skills", {"name": "Private skill", "category": "technical"}
    )
    section = create(auth_client, second, "custom-sections", {"section_name": "Private section"})
    url = f"{API}/projects/{project['id']}"
    assert auth_client.get(url).status_code == 401
    assert auth_client.get(url, headers=second).status_code == 404
    assert auth_client.patch(url, headers=second, json={"project_name": "Other"}).status_code == 404
    assert remove(auth_client, second, "projects", project["id"]) == 404
    assert (
        auth_client.patch(url, headers=first, json={"skill_ids": [skill["id"]]}).status_code == 422
    )
    assert auth_client.get(url, headers=first).json()["skill_ids"] == []
    assert (
        auth_client.post(
            f"{API}/custom-entries",
            headers=first,
            json={"section_id": section["id"], "entry_title": "No access"},
        ).status_code
        == 422
    )
    assert (
        auth_client.get(f"{API}/repository/search", headers=second, params={"q": "project"}).json()[
            "total"
        ]
        == 0
    )
    assert auth_client.get(f"{API}/repository/summary", headers=second).json()["projects"] == 0
    with pytest.raises(IntegrityError), isolated_db.begin_nested():
        isolated_db.execute(
            insert(links["projects"]).values(
                user_id=user_id, entry_id=UUID(project["id"]), skill_id=UUID(skill["id"])
            )
        )


def test_skill_links_and_restricted_deletes(auth_client: TestClient, owner: dict[str, str]) -> None:
    skill = create(auth_client, owner, "skills", {"name": "SQL", "category": "technical"})
    duplicate = auth_client.post(
        f"{API}/skills", headers=owner, json={"name": "ｓｑｌ", "category": "technical"}
    )
    assert duplicate.status_code == 409
    project = create(
        auth_client, owner, "projects", {"project_name": "Demo", "skill_ids": [skill["id"]]}
    )
    assert project["skill_ids"] == [skill["id"]]
    assert remove(auth_client, owner, "skills", skill["id"]) == 409
    changed = auth_client.patch(
        f"{API}/projects/{project['id']}", headers=owner, json={"skill_ids": []}
    )
    assert changed.status_code == 200 and not changed.json()["skill_ids"]
    assert remove(auth_client, owner, "skills", skill["id"]) == 204
    section = create(auth_client, owner, "custom-sections", {"section_name": "Custom"})
    child = create(
        auth_client, owner, "custom-entries", {"section_id": section["id"], "entry_title": "Child"}
    )
    assert remove(auth_client, owner, "custom-sections", section["id"]) == 409
    assert remove(auth_client, owner, "custom-entries", child["id"]) == 204
    assert remove(auth_client, owner, "custom-sections", section["id"]) == 204


def test_invalid_partial_dates_rollback(auth_client: TestClient, owner: dict[str, str]) -> None:
    entry = create(
        auth_client,
        owner,
        "education",
        {"institution_name": "School", "start_date": "2025-01-01", "end_date": "2025-02-01"},
    )
    path = f"{API}/education/{entry['id']}"
    result = auth_client.patch(path, headers=owner, json={"is_currently_studying": True})
    assert result.status_code == 422
    assert auth_client.get(path, headers=owner).json()["end_date"] == "2025-02-01"
    result = auth_client.patch(
        path, headers=owner, json={"is_currently_studying": True, "end_date": None}
    )
    assert result.status_code == 200 and result.json()["end_date"] is None
