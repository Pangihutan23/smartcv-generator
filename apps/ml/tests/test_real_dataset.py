from pathlib import Path

import pyarrow.parquet as pq

from apps.ml.artifacts import digest, read_csv, read_json, verify_artifact
from apps.ml.ingestion import verify_source_files
from apps.ml.runner import run
from apps.ml.settings import PARTITIONS, load_settings
from apps.ml.skills import VOCABULARY_COLUMNS

ROOT = Path(__file__).resolve().parents[3]


def test_real_pipeline_uses_read_only_sources_and_reproduces_standalone_outputs(tmp_path):
    settings = load_settings(ROOT, Path("configs/dataset_pipeline.yaml"), output_root=tmp_path)
    original = verify_source_files(settings)
    before = {
        path: (path.stat().st_mtime_ns, digest(path)) for path in settings.source_files.values()
    }
    for command in ("inspect", "validate", "preprocess", "split", "report"):
        run(command, settings)
    path = settings.output("metadata", "dataset_manifest.json")
    manifest = read_json(path)
    assert manifest["configuration_sha256"]
    assert manifest["transformation_configuration"] == settings.config
    assert manifest["source_files"] == original.files
    assert manifest["source"]["license"] == "MIT"
    locations = {
        name: verify_artifact(tmp_path, entry) for name, entry in manifest["artifacts"].items()
    }
    assert locations["validation"].name == "validation_report.json"
    assert locations["validation_split"].name == "validation.parquet"
    skills = read_csv(locations["skills"], set(VOCABULARY_COLUMNS))
    assert len(skills) == manifest["artifacts"]["skills"]["rows"] == 73
    assert len({row["skill_id"] for row in skills}) == len(skills)
    assert all(row["mapping_status"] == "exact" for row in skills)
    for name in ("resumes", "jobs"):
        raw = pq.read_table(settings.source_files[name]).replace_schema_metadata(None)
        processed = pq.read_table(locations[name])
        assert raw.equals(processed.select(raw.column_names))
        assert processed.num_rows == original.files[name]["rows"]
    all_pairs = pq.read_table(locations["positive_pairs"])
    assert all_pairs.num_rows == 75_000
    assert set(all_pairs["relevance_label"].to_pylist()) == {1}
    assert set(all_pairs["judgment_status"].to_pylist()) == {"positive"}
    groups = {}
    pair_keys = set()
    for name in PARTITIONS:
        table = pq.read_table(locations[name + "_split"])
        assert table.num_rows > 0
        for row in table.to_pylist():
            pair = (row["job_id"], row["resume_id"])
            assert pair not in pair_keys
            pair_keys.add(pair)
            assert row["split"] == name
    for row in pq.read_table(locations["job_assignments"]).to_pylist():
        assert groups.setdefault(row["job_content_group"], row["split"]) == row["split"]
    assert len(groups) == 240
    original_matches = pq.read_table(settings.source_files["matches"]).to_pylist()
    assert pair_keys == {
        (row["job_id"], resume) for row in original_matches for resume in row["relevant_resume_ids"]
    }
    assert len(pair_keys) == all_pairs.num_rows
    split = read_json(locations["split_manifest"])
    assert not any(split["job_content_overlap"].values())
    assert split["resume_overlap"]["all_three"] > 0
    assert len([artifact for artifact in locations.values() if artifact.suffix == ".png"]) == 6
    run("run-all", settings)
    assert read_json(path) == manifest
    assert verify_source_files(settings) == original
    assert before == {item: (item.stat().st_mtime_ns, digest(item)) for item in before}
