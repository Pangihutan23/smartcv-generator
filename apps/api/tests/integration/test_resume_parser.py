import json
from io import BytesIO
from secrets import token_urlsafe
from uuid import uuid4

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration
API = "/api/v1"
PARSE = API + "/ai/resume/parse"
IMPORT = API + "/ai/resume/import"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def account(client: TestClient) -> dict[str, str]:
    login = {"email": f"{uuid4().hex}@example.org", "password": token_urlsafe(22)}
    assert (
        client.post(API + "/auth/register", json={**login, "full_name": "Safe Test"}).status_code
        == 201
    )
    response = client.post(API + "/auth/login", json=login)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def docx() -> bytes:
    document = Document()
    document.add_heading("Technical Skills", 1)
    document.add_paragraph("Python, SQL")
    document.add_heading("Education", 1)
    document.add_paragraph("Example University")
    document.add_heading("Contact", 1)
    document.add_paragraph("Email: test@example.org")
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def selected(item: dict) -> dict:
    return {key: item[key] for key in ("id", "category", "values", "approval_token")} | {
        "selected": True,
        "review_status": "confirmed",
    }


def parse(client: TestClient, auth: dict) -> list[dict]:
    response = client.post(PARSE, headers=auth, files={"file": ("sample.docx", docx(), DOCX_MIME)})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()["items"]


def test_upload_security_and_real_stream(auth_client: TestClient) -> None:
    assert auth_client.post(PARSE).status_code == 401
    auth = account(auth_client)
    invalid = auth_client.post(
        PARSE, headers=auth, files={"file": ("invalid.txt", b"abc", "text/plain")}
    )
    assert invalid.status_code == 415 and invalid.json()["error"]["code"] == "unsupported_format"
    fake = auth_client.post(
        PARSE, headers=auth, files={"file": ("invalid.pdf", b"abc", "application/pdf")}
    )
    assert fake.status_code == 415 and fake.json()["error"]["code"] == "invalid_signature"
    big = auth_client.post(
        PARSE,
        headers=auth,
        files={
            "file": (
                "invalid.pdf",
                b"%PDF-1.7\n" + b"a" * (10 * 1024 * 1024),
                "application/pdf",
            )
        },
    )
    assert big.status_code == 413
    with pymupdf.open() as document:
        document.new_page().insert_text((45, 55), "Technical Skills\nPython and SQL")
        pdf = document.tobytes()
    response = auth_client.post(
        PARSE,
        headers={**auth, "Accept": "application/x-ndjson"},
        files={"file": ("sample.pdf", pdf, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    events = [json.loads(line) for line in response.iter_lines()]
    assert [evt["stage"] for evt in events[:-1]] == [
        "extracting_text",
        "detecting_sections",
        "extracting_information",
        "identifying_skills",
        "validating_results",
    ]
    items = events[-1]["result"]["items"]
    assert any(
        item["values"]["name"] == "Python" and item["evidence"][0]["page"] == 1 for item in items
    )


def test_unavailable_llm_preserves_local_results(auth_client: TestClient) -> None:
    owner = account(auth_client)
    settings = auth_client.app.state.settings
    auth_client.app.state.settings = settings.model_copy(update={"llm_provider": None})
    response = auth_client.post(
        PARSE,
        headers=owner,
        files={"file": ("sample.docx", docx(), DOCX_MIME)},
        data={"llm_consent": "true"},
    )
    assert response.status_code == 200
    assert response.json()["llm_status"] == "unavailable"
    assert any(item["values"].get("name") == "Python" for item in response.json()["items"])


def test_selected_import_duplicate_and_cross_user(auth_client: TestClient) -> None:
    owner, other = account(auth_client), account(auth_client)
    items = parse(auth_client, owner)
    assert auth_client.get(API + "/skills", headers=owner).json()["total"] == 0
    skill = selected(next(item for item in items if item["values"].get("name") == "Python"))
    skill["values"]["name"] = "Python Edited"
    assert auth_client.post(IMPORT, headers=other, json={"items": [skill]}).status_code == 403
    assert (
        auth_client.post(
            IMPORT,
            headers=owner,
            json={
                "items": [{**skill, "selected": False}],
            },
        ).status_code
        == 422
    )
    assert (
        auth_client.post(
            IMPORT,
            headers=owner,
            json={
                "items": [{**skill, "id": str(uuid4())}],
            },
        ).status_code
        == 403
    )
    result = auth_client.post(IMPORT, headers=owner, json={"items": [skill]})
    assert result.status_code == 200 and result.json()["imported"] == 1, result.text
    repeated = auth_client.post(IMPORT, headers=owner, json={"items": [skill]})
    assert repeated.json()["skipped_duplicates"] == [skill["id"]]
    assert [
        item["name"] for item in auth_client.get(API + "/skills", headers=owner).json()["items"]
    ] == ["Python Edited"]
    assert auth_client.get(API + "/education", headers=owner).json()["total"] == 0
    assert auth_client.get(API + "/skills", headers=other).json()["total"] == 0
    contact = selected(next(item for item in items if item["group"] == "personal"))
    assert (
        auth_client.post(IMPORT, headers=owner, json={"items": [contact]}).json()["imported"] == 1
    )
    assert auth_client.get(API + "/custom-entries", headers=owner).json()["total"] == 1
    assert auth_client.get(API + "/auth/me", headers=owner).json()["full_name"] == "Safe Test"


def test_import_rolls_back_all_selected_entries(auth_client: TestClient) -> None:
    auth = account(auth_client)
    items = parse(auth_client, auth)
    education = selected(next(item for item in items if item["category"] == "education"))
    contact = selected(next(item for item in items if item["group"] == "personal"))
    skill = selected(next(item for item in items if item["category"] == "skills"))
    education["values"] = {"institution_name": ""}
    result = auth_client.post(IMPORT, headers=auth, json={"items": [contact, skill, education]})
    assert result.status_code == 422 and "item 3" in result.json()["error"]["message"]
    for category in ("custom-entries", "custom-sections", "education", "skills"):
        assert auth_client.get(API + "/" + category, headers=auth).json()["total"] == 0
