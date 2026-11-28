from uuid import uuid4

import pytest
from test_cv_builder import Account, cv_path, section_path

from apps.ml.hybrid_matching.config import OUTPUT

API = "/api/v1"
MATCH = "/ai/matching"
pytestmark = pytest.mark.integration


def filled_cv(account: Account, title: str) -> dict:
    cv = account.create(title)
    cv = account.add_section(cv, "custom", title="Selected work")
    cv = account.save(
        cv,
        "POST",
        section_path(cv["sections"][0]) + "/items",
        201,
        manual={
            "title": "Visible project",
            "text": "Built a Python and SQL reporting pipeline.",
        },
    )
    cv = account.add_section(cv, "skills")
    skill = account.call("POST", "/skills", 201, {"name": "Python", "category": "technical"})
    cv = account.save(
        cv,
        "POST",
        section_path(cv["sections"][1]) + "/items",
        201,
        sources=[
            {"category": "skills", "id": skill["id"]},
        ],
    )
    return cv


def test_matching_input_status_and_authentication(auth_client):
    assert auth_client.get(API + MATCH + "/models").status_code == 401
    assert auth_client.post(API + MATCH + "/analyze", json={}).status_code == 401
    owner = Account(auth_client)
    cv = owner.create()
    request = {"job_description": "Python developer"}
    owner.call("POST", MATCH + "/analyze", 422, request | {"cv_id": "invalid"})
    owner.call("POST", MATCH + "/analyze", 404, request | {"cv_id": str(uuid4())})
    owner.call("POST", MATCH + "/analyze", 422, {"cv_id": cv["id"], "job_description": " "})
    owner.call("POST", MATCH + "/analyze", 422, {"cv_id": cv["id"], "job_description": "a" * 12001})
    owner.call(
        "POST", MATCH + "/analyze", 413, {"cv_id": cv["id"], "job_description": "a" * 140000}
    )
    owner.call(
        "POST",
        MATCH + "/compare-cvs",
        422,
        request
        | {
            "selected_cv_ids": [cv["id"], cv["id"]],
        },
    )
    other = Account(auth_client)
    foreign = other.create("Foreign CV")
    owner.call("POST", MATCH + "/analyze", 404, request | {"cv_id": foreign["id"]})
    owner.call(
        "POST",
        MATCH + "/compare-cvs",
        404,
        request
        | {
            "selected_cv_ids": [cv["id"], foreign["id"]],
        },
    )


@pytest.mark.skipif(
    not (OUTPUT / "manifests/active.json").is_file(), reason="Run hybrid evaluation."
)
def test_owned_matching_excludes_hidden_and_repository_contents(auth_client):
    owner = Account(auth_client)
    cv = filled_cv(owner, "Selected CV")
    other = owner.create("Other owned CV")
    owner.call("POST", "/skills", 201, {"name": "SQL", "category": "technical"})
    cv = owner.add_section(cv, "manual", title="Hidden content")
    cv = owner.save(
        cv,
        "POST",
        section_path(cv["sections"][-1]) + "/items",
        201,
        manual={"text": "Secret hidden example"},
    )
    cv = owner.save(cv, "PATCH", section_path(cv["sections"][-1]), is_visible=False)
    metadata = owner.call("GET", MATCH + "/models")
    assert metadata["available"] and metadata["semantic_model"]["dimension"] == 384
    request = {
        "job_description": "Required skills: Python, SQL",
        "required_skills": ["Python", "SQL"],
        "job_title": "Developer",
    }
    payload = owner.call("POST", MATCH + "/analyze", 200, request | {"cv_id": cv["id"]})
    match = payload["results"][0]
    assert match["cv_id"] == cv["id"] and 0 <= match["index"] <= 100
    assert match["skills"]["matched_required"] == ["Python"]
    assert "SQL" in match["skills"]["missing_required"]
    assert match["experience"][0]["quote"] == "Built a Python and SQL reporting pipeline."
    assert "Secret hidden example" not in str(payload)
    assert match["skill_evidence"][0]["quote"] == "Python"
    comparison = owner.call(
        "POST",
        MATCH + "/compare-cvs",
        200,
        request
        | {
            "selected_cv_ids": [other["id"], cv["id"]],
        },
    )
    assert [item["cv_id"] for item in comparison["results"]] == [other["id"], cv["id"]]
    assert owner.call("GET", cv_path(cv)) == cv
