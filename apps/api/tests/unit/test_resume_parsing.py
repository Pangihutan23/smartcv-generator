import json
from io import BytesIO
from zipfile import ZipFile

import httpx
import pymupdf
import pytest
from docx import Document
from pydantic import SecretStr

from app.core.config import Settings
from app.services.resume_provider import provider
from apps.ml.resume_parsing.documents import extract_document, validate_upload
from apps.ml.resume_parsing.entities import extract_entities
from apps.ml.resume_parsing.evidence import merge_results, valid_evidence
from apps.ml.resume_parsing.llm import extract_with_llm
from apps.ml.resume_parsing.parser import subprocess_extract
from apps.ml.resume_parsing.schemas import Block, Limits, ParseError
from apps.ml.resume_parsing.schemas import Document as ExtractedDocument
from apps.ml.resume_parsing.sections import detect_sections
from apps.ml.resume_parsing.skills import extract_skills, load_vocabulary


def minimal_docx() -> bytes:
    document = Document()
    document.add_paragraph("Ayu Pratama")
    document.add_paragraph("ayu@example.org | +62 812 3456 7890")
    document.add_heading("Pendidikan", level=1)
    document.add_paragraph("Universitas Élan")
    table = document.add_table(1, 2)
    table.cell(0, 0).text = "S1 Teknik Informatika"
    table.cell(0, 1).text = "IPK 3,75 / 4"
    document.add_paragraph("2019 – 2023")
    document.add_heading("Work Experience", level=1)
    document.add_paragraph("Engineer at Sample Company")
    document.add_paragraph("Developed a report using Python and scikit-learn.", style="List Bullet")
    document.add_paragraph("Analyst at Demo Company")
    document.add_paragraph("Responsibilities from the source.", style="List Bullet")
    document.add_heading("Organisasi", level=1)
    document.add_paragraph("Himpunan Mahasiswa")
    document.add_paragraph("Posisi: Sekretaris")
    document.add_heading("Projects", level=1)
    document.add_paragraph("Project Alpha: Built an analysis tool.")
    document.add_paragraph("Technologies: Python, DuckDB")
    document.add_heading("Sertifikasi", level=1)
    document.add_paragraph("Sample Certification")
    document.add_paragraph("Penerbit: Demo Institute")
    document.add_heading("Keahlian Teknis", level=1)
    document.add_paragraph("C++, C#, .NET, Node.js, CI/CD, SQL, python, DuckDB")
    document.add_heading("Bahasa", level=1)
    document.add_paragraph("Indonesia – Bahasa ibu")
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def test_docx_entities_and_evidence() -> None:
    document = extract_document("docx", minimal_docx(), Limits())
    lines, sections, language = detect_sections(document)
    assert language == "mixed" and "Pendidikan" in sections
    items = extract_entities(lines)
    by_kind = {item.category: item for item in items}
    assert any(item.values.get("description") == "ayu@example.org" for item in items)
    assert any(item.values.get("description") == "+62 812 3456 7890" for item in items)
    education = by_kind["education"]
    assert education.values["institution_name"] == "Universitas Élan"
    assert education.values["field_of_study"] == "Teknik Informatika"
    assert education.values["gpa"] == 3.75 and education.raw_dates == ["2019", "2023"]
    assert education.status == "needs_clarification"
    assert any("r1c" in (ref.paragraph or "") for ref in education.evidence)
    companies = {
        item.values["company_name"] for item in items if item.category == "work-experiences"
    }
    assert companies == {"Sample Company", "Demo Company"}
    assert by_kind["organizations"].values["position"] == "Sekretaris"
    assert by_kind["projects"].values["technologies_used"] == ["Python", "DuckDB"]
    assert by_kind["certifications"].values["issuing_organization"] == "Demo Institute"
    assert by_kind["languages"].values["proficiency"] == "native"
    assert all(valid_evidence(document, ref) for item in items for ref in item.evidence)


def test_pdf_multipage_and_wrong_reference() -> None:
    with pymupdf.open() as source:
        source.new_page().insert_text((50, 50), "Professional Summary\nData engineer with Python.")
        source.new_page()
        source.new_page().insert_text((50, 50), "Education\nUniversit\xe9 de Test")
        data = source.tobytes()
    document = extract_document("pdf", data, Limits())
    assert document.pages == 3
    assert {block.page for block in document.blocks} == {1, 3}
    items = extract_entities(detect_sections(document)[0])
    ref = items[-1].evidence[0]
    assert ref.page == 3 and ref.bounds and valid_evidence(document, ref)
    assert not valid_evidence(document, ref.model_copy(update={"page": 2}))
    assert not valid_evidence(document, ref.model_copy(update={"quote": "invented evidence"}))
    bad = items[-1].model_copy(update={"evidence": [ref.model_copy(update={"page": 2})]})
    missing = items[-1].model_copy(update={"evidence": []})
    assert merge_results(document, [bad, missing]) == ([], 2)
    with pytest.raises(ParseError, match="page limit"):
        extract_document("pdf", data, Limits(pdf_pages=2))


@pytest.mark.parametrize("dual_column", [False, True])
def test_pdf_column_text_and_page_evidence(dual_column):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((45, 66), "Keahlian Teknis\nPython, SQL")
        page.insert_text((307, 66 if dual_column else 132), "Pendidikan\nUniversitas Demo")
        page.insert_text((45, 210), "Keahlian Teknis\nC++")
        document = extract_document("pdf", pdf.tobytes(), Limits())
    lines, _, _ = detect_sections(document)
    found = extract_skills(lines, load_vocabulary())
    assert {skill.values.get("name") for skill in found} >= {"Python", "SQL", "C++"}
    assert all(
        ref.page == 1 and valid_evidence(document, ref) for skill in found for ref in skill.evidence
    )


@pytest.mark.parametrize("kind,data", [("pdf", b"%PDF-1.7\nbroken"), ("docx", b"PK\x03\x04broken")])
def test_corrupt_documents(kind: str, data: bytes) -> None:
    with pytest.raises(ParseError) as caught:
        extract_document(kind, data, Limits())
    assert caught.value.code == "corrupt_" + kind


def test_pdf_empty_scanned_encrypted_and_worker_timeout() -> None:
    with pymupdf.open() as source:
        page = source.new_page()
        with pytest.raises(ParseError, match="readable text"):
            extract_document("pdf", source.tobytes(), Limits())
        pixmap = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 20, 20))
        pixmap.clear_with(230)
        page.insert_image(pymupdf.Rect(10, 10, 300, 300), pixmap=pixmap)
        with pytest.raises(ParseError, match="needs OCR"):
            extract_document("pdf", source.tobytes(), Limits())
        encrypted = source.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="test")
        with pytest.raises(ParseError, match="Unlock the PDF"):
            extract_document("pdf", encrypted, Limits())
    with pytest.raises(ParseError) as caught:
        subprocess_extract("docx", minimal_docx(), Limits(), timeout=0.001)
    assert caught.value.code == "extraction_timeout"


def test_docx_archive_and_upload_validation() -> None:
    data = minimal_docx()
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert validate_upload("sample.DOCX", mime, data, Limits()) == "docx"
    for options in ({"archive_bytes": 10}, {"archive_entries": 2}):
        with pytest.raises(ParseError, match="archive exceeds"):
            extract_document("docx", data, Limits(**options))
    invalid = BytesIO(data)
    with ZipFile(invalid, "a") as archive:
        archive.writestr("../fixture.txt", "synthetic fixture")
    with pytest.raises(ParseError, match="unsafe entry"):
        extract_document("docx", invalid.getvalue(), Limits())
    with pytest.raises(ParseError, match="does not match"):
        validate_upload("sample.pdf", "application/pdf", data, Limits())


def test_skills_exact_boundaries_and_unresolved() -> None:
    document = ExtractedDocument(
        format="docx",
        blocks=[
            Block(
                id=1,
                paragraph="1",
                text=(
                    "Technical Skills\nC++, C#, .NET, Node.js, CI/CD, SQL, PYTHON, python, DuckDB\n"
                    "Work Experience\nBuilt the demo using scikit-learn and Python.\n"
                    "No experience with Excel. I did not use MySQL.\n"
                    "Node.jsx and NoSQL were compared."
                ),
            )
        ],
    )
    items = extract_skills(detect_sections(document)[0], load_vocabulary())
    names = {item.skill.normalized_name: item for item in items}
    assert {
        "c++",
        "c#",
        ".net",
        "node.js",
        "ci/cd",
        "sql",
        "python",
        "duckdb",
        "scikit-learn",
    } == set(names)
    assert names["python"].skill.canonical_id
    assert names["duckdb"].skill.recognition == "unresolved"
    assert names["scikit-learn"].skill.recognition == "contextual"
    assert all(valid_evidence(document, ref) for item in items for ref in item.evidence)


def test_llm_schema_evidence_and_fallback() -> None:
    document = ExtractedDocument(
        format="pdf",
        blocks=[
            Block(
                id=1,
                page=1,
                text="Work Experience\nBuilt search with DuckDB.",
            )
        ],
    )
    lines = detect_sections(document)[0]
    vocabulary = load_vocabulary()
    content = (
        '{"items":['
        '{"line":1,"quote":"Built search with DuckDB.","category":"skills",'
        '"values":{"name":"DuckDB"},"skill_type":"database"},'
        '{"line":2,"quote":"Built search with DuckDB.","category":"skills",'
        '"values":{"name":"Snowflake"}},'
        '{"line":1,"quote":"Built search with DuckDB.","category":"skills",'
        '"values":{"name":"SQL"}}]}'
    )
    items, status, warnings = extract_with_llm(lines, vocabulary, lambda _: content)
    assert status == "used" and warnings and len(items) == 1
    assert items[0].skill.normalized_name == "duckdb"
    assert valid_evidence(document, items[0].evidence[0])
    assert extract_with_llm(lines, vocabulary, lambda _: '{"items":[{}]}')[1] == "invalid"


def test_labeled_dates_and_contextual_skills() -> None:
    text = (
        "Project Aurora: Built a report using DuckDB.\n"
        "Work Experience\nPosition: Analyst\nCompany: Example Studio\nEnd date: 2023-07-09\n"
        "Responsibilities: Supported reporting.\n"
        "Magang\nPosition: Intern\nCompany: Example Labs\n"
        "Kepanitiaan\nEvent: Open Workshop\nPeran: Koordinator\n"
        "Volunteering\nOrganization: Sample Community\nRole: Organizer\n"
        "Training\nCourse: Data Foundations\nProvider: Example Academy\n"
        "Publications\nTitle: Synthetic Article\nPublisher: Demo Press\n"
        "Awards\nAward: Sample Award\n"
    )
    doc = ExtractedDocument(format="pdf", blocks=[Block(id=1, page=1, text=text)])
    lines = detect_sections(doc)[0]
    items = {item.category: item for item in extract_entities(lines)}
    assert items["projects"].values["project_name"] == "Aurora"
    assert items["work-experiences"].values["end_date"] == "2023-07-09"
    assert "start_date" not in items["work-experiences"].values
    assert items["work-experiences"].values["responsibilities"] == ["Supported reporting."]
    assert items["internships"].values["company"] == "Example Labs"
    assert items["committees"].values["committee_position"] == "Koordinator"
    assert items["volunteering"].values["role"] == "Organizer"
    assert items["courses"].values["provider"] == "Example Academy"
    assert items["publications"].values["publisher"] == "Demo Press"
    assert items["achievements"].values["title"] == "Sample Award"
    skills = extract_skills(lines, load_vocabulary())
    duckdb = next(skill for skill in skills if skill.values["name"] == "DuckDB")
    assert duckdb.skill.recognition == "contextual"
    assert valid_evidence(doc, duckdb.evidence[0])


def test_shared_provider_configuration_and_response(monkeypatch) -> None:
    settings = Settings(
        _env_file=None,
        llm_provider="compatible",
        llm_model="test",
        llm_base_url="https://example.org/v1",
        llm_api_key=SecretStr("synthetic-not-a-key"),
    )
    assert provider(settings.model_copy(update={"llm_base_url": "bad url"})) is None
    assert provider(settings.model_copy(update={"llm_api_key": None})) is None
    original = httpx.AsyncClient

    def response(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer synthetic-not-a-key"
        payload = json.loads(request.content)
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["messages"][-1]["content"] == "synthetic lines"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"items":[]}'}}],
            },
        )

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(response), **kwargs),
    )
    request = provider(settings)
    assert request is not None and request("synthetic lines") == '{"items":[]}'
