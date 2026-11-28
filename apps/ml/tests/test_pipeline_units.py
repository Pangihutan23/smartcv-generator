from dataclasses import replace
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from apps.ml.artifacts import verify_artifact, write_json
from apps.ml.ingestion import SCHEMAS, LoadedTable, SourceBundle, checked_file, load_parquet
from apps.ml.preprocessing import PAIR_SCHEMA, SOURCE, preprocess
from apps.ml.settings import PARTITIONS, PipelineError, TextSettings, load_settings, parse_settings
from apps.ml.skills import build_vocabulary
from apps.ml.splitting import partition
from apps.ml.text import clean_text, comparison_key
from apps.ml.validation import validation_report

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def settings():
    return load_settings(ROOT, Path("configs/dataset_pipeline.yaml"))


def row_tables(resumes=None, jobs=None, matches=None):
    rows = {
        "resumes": resumes
        if resumes is not None
        else [
            {
                "resume_id": "R_000001",
                "role": "Engineer",
                "seniority": "Junior",
                "years_experience": 4,
                "skills": ["C++", " CI/CD ", "c++"],
                "summary": "  Engineer.  ",
                "experience_bullets": ["  Built Node.js tooling with 2 teams.  "],
            },
            {
                "resume_id": "R_000002",
                "role": "Engineer",
                "seniority": "Junior",
                "years_experience": 5,
                "skills": ["JavaScript", "JS", ".NET"],
            },
        ],
        "jobs": jobs
        if jobs is not None
        else [
            {
                "job_id": f"J_{index:06}",
                "job_title": "Engineer",
                "seniority": "Junior",
                "description": description,
                "must_have_skills": ["C++"],
                "nice_to_have_skills": ["Node.js"],
            }
            for index, description in enumerate(
                ["Same opening", " SAME   opening ", "Another", "Different", "Last role"], start=1
            )
        ],
        "matches": matches
        if matches is not None
        else [
            {"job_id": f"J_{index:06}", "relevant_resume_ids": ["R_000001", "R_000002"]}
            for index in range(1, 6)
        ],
    }
    output = {}
    for role, data in rows.items():
        schema = SCHEMAS[role]
        table = pa.Table.from_pylist(data, schema=schema)
        output[role] = LoadedTable(
            table.to_pylist(),
            schema,
            {
                "rows": table.num_rows,
                "columns": [
                    {"name": field.name, "null_count": table[field.name].null_count}
                    for field in schema
                ],
            },
        )
    return output


def report_for(tables, settings):
    return validation_report(tables, SourceBundle({}, {}), settings)


def test_ingestion_preserves_nested_values_and_optionals(tmp_path):
    tables = row_tables()
    path = tmp_path / "resumes.parquet"
    original = tables["resumes"]
    pq.write_table(pa.Table.from_pylist(original.rows, schema=original.schema), path)
    reloaded = load_parquet(path, "resumes")
    assert reloaded.rows == original.rows
    assert reloaded.inspection["rows"] == 2
    assert reloaded.rows[1]["experience_bullets"] is None
    assert reloaded.rows[0]["skills"] == ["C++", " CI/CD ", "c++"]


@pytest.mark.parametrize(
    "kind,error",
    [
        ("missing", "not found"),
        ("corrupt", "Cannot read Parquet"),
        ("schema", "Incompatible type"),
    ],
)
def test_ingestion_rejects_missing_corrupt_and_mistyped_sources(tmp_path, kind, error):
    path = tmp_path / "resumes.parquet"
    if kind == "corrupt":
        path.write_bytes(b"not parquet")
    if kind == "schema":
        schema = SCHEMAS["resumes"].set(0, pa.field("resume_id", pa.int64()))
        pq.write_table(pa.Table.from_pylist([{"resume_id": 123}], schema=schema), path)
    with pytest.raises(PipelineError, match=error):
        load_parquet(path, "resumes")


def test_validation_reports_every_problem_before_transforming(settings):
    data = row_tables()
    invalid = {
        "resume_id": "R_000001",
        "role": None,
        "seniority": "Junior",
        "years_experience": -2,
        "skills": [None, " "],
        "summary": None,
    }
    tables = row_tables(
        resumes=[invalid, invalid.copy(), {"resume_id": None, "role": "Engineer", "skills": []}],
        jobs=data["jobs"].rows,
        matches=[
            {"job_id": "J_000001", "relevant_resume_ids": ["R_000001", "R_000001", "R_000099"]},
            {"job_id": "J_999999", "relevant_resume_ids": []},
        ],
    )
    report = report_for(tables, settings)
    assert report["status"] == "invalid"
    assert report["excluded_records"] == []
    expected_codes = {
        "duplicate_id",
        "missing_id",
        "missing_required_value",
        "invalid_years_experience",
        "null_list_item",
        "empty_list_item",
        "empty_required_list",
        "orphan_job",
        "orphan_resume",
        "duplicate_positive_pair",
    }
    assert expected_codes <= report["issue_counts"].keys()
    assert report["tables"]["resumes"]["duplicate_rows"] == 1
    assert report["tables"]["resumes"]["lists"]["skills"]["null_items"] == 2
    assert report["relationships"]["duplicate_pairs"][0]["occurrences"] == 2
    assert report["relationships"]["valid_unique_pairs"] == 1
    with pytest.raises(PipelineError, match="valid input"):
        preprocess(tables, report, settings)


def test_normalization_keeps_meaningful_symbols_and_preserves_multiline_text():
    rules = TextSettings()
    raw = "  Re\u0301sume\u0301\t  with C++, C#, .NET, Node.js, CI/CD and SQL 2.\r\n\x00Done. "
    assert clean_text(raw, rules) == "Résumé with C++, C#, .NET, Node.js, CI/CD and SQL 2.\nDone."
    assert comparison_key("  CI/CD ", rules) == "ci/cd"
    assert clean_text("   \r\n ", rules) == ""
    assert clean_text(None, rules) is None
    assert clean_text("two\r\n lines", TextSettings(preserve_line_breaks=False)) == "two lines"


def test_skills_keep_originals_and_apply_only_reviewed_aliases(tmp_path, settings):
    tables = row_tables()
    ordinary = build_vocabulary(tables, settings)
    assert "javascript" in ordinary.canonical_ids and "js" in ordinary.canonical_ids
    assert ordinary.normalize_list(["C++", "c++", "CI/CD"], settings)[0] == ["c++", "ci/cd"]
    assert ordinary.normalize_list(None, settings) == (None, None)
    path = tmp_path / "reviewed.csv"
    path.write_text("alias,canonical_name\nJS,JavaScript\n", encoding="utf-8")
    reviewed = replace(settings, aliases=path)
    vocabulary = build_vocabulary(tables, reviewed)
    target = next(row for row in vocabulary.rows if row["normalized_name"] == "javascript")
    assert target["mapping_status"] == "reviewed_alias"
    assert target["original_variants"] == '["JS", "JavaScript"]'
    assert target["resume_frequency"] == target["frequency"] == 2
    assert vocabulary.normalize_list(["JS", "JavaScript"], reviewed)[0] == ["javascript"]
    data = preprocess(tables, report_for(tables, reviewed), reviewed)
    assert data.resumes["skills"].to_pylist()[0] == ["C++", " CI/CD ", "c++"]
    assert data.resumes["skills_normalized"].to_pylist()[0] == ["c++", "ci/cd"]
    assert data.resumes["summary_normalized"].to_pylist() == ["Engineer.", None]
    assert data.jobs["description"].to_pylist()[1] == " SAME   opening "
    path.write_text("alias,canonical_name\nJS,Unknown\n", encoding="utf-8")
    with pytest.raises(PipelineError, match="Invalid reviewed alias"):
        build_vocabulary(tables, reviewed)


def test_positive_pairs_are_unique_and_grouped_reproducibly(settings):
    tables = row_tables()
    result = preprocess(tables, report_for(tables, settings), settings)
    assert result.positives.num_rows == 10
    assert set(result.positives["relevance_label"].to_pylist()) == {1}
    assert set(result.positives["source"].to_pylist()) == {SOURCE}
    assert set(result.positives["judgment_status"].to_pylist()) == {"positive"}
    split = partition(result.jobs, result.positives, settings)
    repeated = partition(result.jobs, result.positives, settings)
    assert split.positives.equals(repeated.positives)
    assert split.metrics == repeated.metrics
    assert set(split.splits) == set(PARTITIONS)
    assert all(table.num_rows for table in split.splits.values())
    assignments = {row["job_id"]: row for row in split.job_assignments.to_pylist()}
    assert assignments["J_000001"]["split"] == assignments["J_000002"]["split"]
    assert not any(split.metrics["job_content_overlap"].values())
    assert split.metrics["resume_overlap"]["all_three"] == 2


def test_unjudged_records_cannot_be_included_in_positive_artifact(settings):
    tables = row_tables()
    data = preprocess(tables, report_for(tables, settings), settings)
    rows = data.positives.to_pylist()
    rows[0] = {**rows[0], "judgment_status": "unjudged", "relevance_label": None}
    with pytest.raises(PipelineError, match="unjudged"):
        partition(data.jobs, pa.Table.from_pylist(rows, schema=PAIR_SCHEMA), settings)


def test_manifest_rejects_bad_hash_and_configuration_cannot_write_raw(tmp_path, settings):
    file = tmp_path / "sample.json"
    write_json(file, {"rows": 2})
    with pytest.raises(PipelineError, match="integrity mismatch"):
        verify_artifact(
            tmp_path, {"path": "sample.json", "sha256": "bad", "size_bytes": file.stat().st_size}
        )
    with pytest.raises(PipelineError, match="Source integrity mismatch"):
        checked_file(tmp_path, file, "bad", file.stat().st_size)
    config = settings.config | {"output": settings.config["output"] | {"processed": "datasets/raw"}}
    with pytest.raises(PipelineError, match="outside"):
        parse_settings(tmp_path, tmp_path, config)
