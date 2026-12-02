"""Test assistant API revision and privacy boundaries with a rollback-only database."""

import json

import pytest
from test_cv_builder import Account, cv_path, project, section_path, source

from app.api.v1.endpoints import assistant
from app.services.assistant_provider import AssistantQuota, AssistantTimeout

pytestmark = pytest.mark.integration
ROOT = "/ai/assistant"
OLD = "Built a Python and SQL reporting pipeline."
NEW = "Developed a Python and SQL reporting pipeline."


class FixtureProvider:
    name, model, external, streaming = "Fixture", "test-model", True, True
    credential = "fixture-key-never-transmit"
    timeout = False
    omit = False
    quota = False

    def __init__(self):
        self.requests = []

    async def generate(self, system, content):
        payload = json.loads(content)
        self.requests.append(payload)
        if self.quota:
            raise AssistantQuota("requests_per_minute", 90)
        if self.timeout:
            raise AssistantTimeout
        source_id = payload["target"] or next(
            (id_ for id_, text in payload["sources"].items() if OLD in text),
            None,
        )
        suggestions = [
            {
                "text": text,
                "changes": ["Changed the verb."],
                "explanation": "Clearer action.",
                "evidence": [{"source_id": source_id or "s1", "quote": OLD}],
            }
            for text in (NEW, "Developed a Python and SQL reporting pipeline for 300 users.")
        ]
        if self.omit or not source_id:
            suggestions = []
        raw = json.dumps(
            {
                "reply": "Review the wording.",
                "suggestions": suggestions,
                "questions": [],
                "recommendations": ["Check the original wording."],
            }
        )
        yield raw[:40]
        yield raw[40:]


@pytest.fixture
def provider(monkeypatch):
    fake = FixtureProvider()
    monkeypatch.setattr(assistant, "configured_provider", lambda _: fake)
    return fake


def fixture_cv(owner):
    document = owner.create("Writing fixture", language="en")
    document = owner.save(document, "PATCH", "/personal-details", full_name="Hidden Contact")
    document = owner.add_section(document, "personal")
    document = owner.add_section(document, "summary")
    document = owner.add_section(document, "projects")
    projects = document["sections"][-1]
    entry = project(owner, "Reporting pipeline", description=OLD)
    document = owner.save(
        document,
        "POST",
        section_path(projects) + "/items",
        201,
        sources=[source(entry)],
    )
    return document, document["sections"][-1]["items"][0]


def run(owner, cv, item=None, **values):
    return owner.call(
        "POST",
        ROOT + "/generate",
        values.pop("code", 200),
        {
            "cv_id": cv["id"],
            "expected_revision": cv["revision"],
            "language": "en",
            "feature": "project" if item else "summary",
            "item_id": item["id"] if item else None,
            "consent": True,
            **values,
        },
    )


def choose(owner, cv, id_, code=200, **values):
    return owner.call(
        "POST",
        ROOT + cv_path(cv) + "/apply-suggestion",
        code,
        {
            "suggestion_id": id_,
            "expected_revision": cv["revision"],
            "confirm": True,
            **values,
        },
    )


def test_provider_quota_returns_retry_after_and_blocks_duplicate_requests(auth_client, provider):
    owner = Account(auth_client)
    document, item = fixture_cv(owner)
    request = {
        "cv_id": document["id"],
        "expected_revision": document["revision"],
        "feature": "project",
        "item_id": item["id"],
        "language": "en",
        "consent": True,
    }
    provider.quota = True
    path = "/api/v1" + ROOT + "/generate"
    response = auth_client.post(path, headers=owner.headers, json=request)
    assert response.status_code == 429 and response.headers["retry-after"] == "90"
    response = auth_client.post(
        path, headers=owner.headers | {"Accept": "application/x-ndjson"}, json=request
    )
    error = json.loads(response.text.splitlines()[-1])["error"]
    assert error["retry_after"] in {89, 90}
    assert error["code"] == "assistant_provider_quota"
    assert len(provider.requests) == 1


def test_draft_privacy_approval_conflict_and_recovery(auth_client, provider, caplog):
    owner, other = Account(auth_client), Account(auth_client)
    cv, item = fixture_cv(owner)
    owner.add_section(owner.create("Private unrelated CV"), "summary")
    projects = cv["sections"][-1]
    route = ROOT + cv_path(cv)
    assert auth_client.get("/api/v1" + ROOT + "/config").status_code == 401
    assert owner.call("GET", ROOT + "/config")["streaming"] is True
    other.call("GET", route, 404)
    other.call("GET", route + "/history", 404)
    run(other, cv, item, code=404)
    run(owner, cv, item, consent=False, code=403)
    assert provider.requests == []
    result = run(
        owner, cv, item, message="Hidden Contact fake@example.org fixture-key-never-transmit"
    )
    sent = json.dumps(provider.requests[-1])
    for private in (
        "Hidden Contact",
        "fake@example.org",
        provider.credential,
        cv["id"],
        item["id"],
    ):
        assert private not in sent
        assert private not in caplog.text
    assert OLD not in caplog.text
    assert result["blocked"] == 1
    proposal = result["suggestions"][0]
    assert (proposal["original"], proposal["text"]) == (OLD, NEW)
    assert owner.call("GET", cv_path(cv)) == cv
    assert owner.call("GET", route + "/history") == []
    choose(owner, cv, proposal["id"], 422, confirm=False)
    choose(owner, cv, proposal["id"], 422, edited_text="Led 100 people.")
    choose(other, cv, proposal["id"], 404)
    saved = choose(owner, cv, proposal["id"])
    current = saved["cv"]
    assert current["revision"] == cv["revision"] + 1
    new_item = current["sections"][-1]["items"][0]
    assert current["sections"][-1]["id"] == projects["id"]
    assert new_item["content_snapshot"] == item["content_snapshot"]
    assert new_item["display_override"] == {"text": NEW}
    choose(owner, cv, proposal["id"], 409)
    history = owner.call("GET", route + "/history")
    assert history[0]["before"]["text"] == OLD and history[0]["after"]["text"] == NEW
    restored = owner.call(
        "POST",
        route + "/history/" + saved["history_id"] + "/restore",
        200,
        {
            "expected_revision": current["revision"],
            "confirm": True,
        },
    )["cv"]
    assert restored["sections"][-1]["items"][0]["display_override"].get("text") is None
    assert restored["revision"] == cv["revision"] + 2
    assert owner.call("GET", route + "/history")[0]["restored_at"]


def test_empty_summary_rejection_and_revision_conflict(auth_client, provider):
    owner = Account(auth_client)
    cv, _ = fixture_cv(owner)
    route = ROOT + cv_path(cv)
    discarded = run(owner, cv)["suggestions"][0]["id"]
    owner.call("DELETE", route + "/suggestions/" + discarded, 204)
    choose(owner, cv, discarded, 404)
    suggestion = run(owner, cv)["suggestions"][0]
    saved = choose(owner, cv, suggestion["id"])
    current = saved["cv"]
    assert current["sections"][1]["items"][0]["content_snapshot"]["text"] == NEW
    restored = owner.call(
        "POST",
        route + "/history/" + saved["history_id"] + "/restore",
        200,
        {
            "expected_revision": current["revision"],
            "confirm": True,
        },
    )["cv"]
    assert restored["sections"][1]["items"] == []
    suggestion = run(owner, restored)["suggestions"][0]
    changed = owner.save(restored, "PATCH", title="Changed meanwhile")
    choose(owner, restored, suggestion["id"], 409)
    choose(owner, changed, suggestion["id"], 409)


def test_chat_scoping_hidden_target_clearing_and_timeout(auth_client, provider):
    owner = Account(auth_client)
    cv, item = fixture_cv(owner)
    other = owner.create("Another CV")
    provider.omit = True
    route = ROOT + cv_path(cv)
    first = run(owner, cv, feature="chat", message="First question")
    assert len(first["conversation"]) == 2
    run(owner, other, feature="chat", message="Only this CV")
    assert provider.requests[-1]["conversation"] == []
    run(owner, cv, feature="chat", message="Another question")
    assert provider.requests[-1]["conversation"][0]["content"] == "First question"
    owner.call("DELETE", route + "/conversation", 204)
    run(owner, cv, feature="chat", message="After clear")
    assert provider.requests[-1]["conversation"] == []
    section = cv["sections"][-1]
    hidden = owner.save(cv, "PATCH", section_path(section), is_visible=False)
    run(owner, hidden, item, code=422)
    assert owner.call("GET", route)["targets"] == []
    provider.timeout = True
    run(owner, hidden, code=504)


def test_real_matching_supplies_local_skill_gap(auth_client, provider):
    owner = Account(auth_client)
    cv, item = fixture_cv(owner)
    cv = owner.add_section(cv, "skills")
    section = cv["sections"][-1]
    cv = owner.save(cv, "POST", section_path(section) + "/items", 201, manual={"title": "Python"})
    result = run(
        owner,
        cv,
        item,
        feature="tailor",
        job_title="Analyst",
        job_description="Build reports.\nRequired skills: Python, Docker.",
    )
    assert result["matching"]["available"]
    assert "Python" in result["matching"]["matched"]
    assert "Docker" in result["matching"]["missing"]
    assert result["matching"] == provider.requests[-1]["matching"]
    assert all("Docker" not in alt["text"] for alt in result["suggestions"])


@pytest.mark.parametrize(
    ("feature", "section_key"),
    [
        ("experience", "work-experiences"),
        ("organization", "committees"),
        ("internship", "internships"),
        ("volunteer", "volunteering"),
        ("skills", "skills"),
        ("grammar", "projects"),
        ("translation", "projects"),
        ("ats", "projects"),
        ("review", "projects"),
    ],
)
def test_writing_options_use_visible_items(auth_client, provider, feature, section_key):
    owner = Account(auth_client)
    cv = owner.add_section(owner.create(), section_key)
    section = cv["sections"][0]
    cv = owner.save(
        cv,
        "POST",
        section_path(section) + "/items",
        201,
        manual={"text": OLD},
    )
    item = cv["sections"][0]["items"][0]
    assert run(owner, cv, item, feature=feature)["suggestions"][0]["original"] == OLD


def test_browser_transport_input_and_scope_errors(auth_client, provider):
    owner = Account(auth_client)
    cv, item = fixture_cv(owner)
    route = "/api/v1" + ROOT + "/generate"
    payload = {
        "cv_id": cv["id"],
        "expected_revision": cv["revision"],
        "feature": "project",
        "item_id": item["id"],
        "language": "en",
        "consent": True,
    }
    headers = owner.headers | {"Accept": "application/x-ndjson"}
    result = auth_client.post(route, json=payload, headers=headers)
    assert result.status_code == 200
    events = [json.loads(line) for line in result.text.splitlines()]
    assert [item["stage"] for item in events[:-1]] == ["preparing", "provider_streaming"]
    assert events[-1]["result"]["suggestions"][0]["item_id"] == item["id"]
    assert auth_client.post(route, headers=headers, content=b" " * 48_001).status_code == 413
    run(owner, cv, item, language="fr", code=422)
    run(owner, cv, item, consent="true", code=422)
    run(owner, cv, item, cv_id="invalid", code=422)
