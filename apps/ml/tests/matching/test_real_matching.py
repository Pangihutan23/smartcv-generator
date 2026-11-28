from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from apps.ml.matching.config import METHODS, ROOT, load_config
from apps.ml.matching.data import load_dataset
from apps.ml.matching.experiment import test_frozen as evaluate_frozen
from apps.ml.matching.experiment import validate
from apps.ml.matching.registry import open_frozen
from apps.ml.matching.reporting import publish_report
from apps.ml.matching.service import Ranker, rank_resumes_for_job
from apps.ml.settings import PipelineError


def test_end_to_end_with_real_data(tmp_path: Path) -> None:
    cfg = load_config()
    if not (ROOT / cfg.dataset_manifest).is_file():
        pytest.skip("Run the synthetic dataset pipeline to enable the integration test.")
    cfg = cfg.model_copy(
        update={
            "word_grid": (cfg.word_grid[0],),
            "char_grid": (cfg.char_grid[0],),
            "bootstrap_samples": 100,
        }
    )
    data = load_dataset(cfg)
    assert len(data.resumes) == 10_000 and len(data.jobs) == 2_500
    assert sum(map(len, data.positives.values())) == 75_000
    assert data.training_lineage()["text_documents"] == 11_933
    assert not any(data.audit["job_content_overlap"].values())
    assert data.audit["resume_overlap"]["train__test"] == 4_575
    sliced = replace(
        data,
        split_jobs={
            "train": data.split_jobs["train"],
            "validation": data.split_jobs["validation"][:6],
            "test": data.split_jobs["test"][:6],
        },
    )
    with pytest.raises(PipelineError, match="Missing or invalid frozen_model"):
        evaluate_frozen(sliced, cfg, tmp_path)
    _, saved = validate(sliced, cfg, tmp_path)
    evaluated = evaluate_frozen(sliced, cfg, tmp_path)
    assert evaluated["freeze_id"] == saved["freeze_id"]
    assert all(
        result["known_positive_pairs"] == 180 and result["candidates_per_job"] == 10_000
        for result in evaluated["models"].values()
    )
    assert all(
        result["metrics"]["100"]["macro"]["recall"] > 0 for result in evaluated["models"].values()
    )
    model, frozen = open_frozen(tmp_path, sliced, cfg)
    report, figures = publish_report(sliced, frozen, tmp_path, tmp_path / "results.md")
    assert "Ketidakpastian test" in report.read_text(encoding="utf-8") and len(figures) == 7
    for png in figures:
        with Image.open(png) as item:
            item.verify()
    ranker = Ranker(data.resumes, model)
    job = data.jobs[evaluated["reload_check"]["job_id"]]
    for method in METHODS:
        expected = [record["resume_id"] for record in evaluated["top10_example"][method]]
        assert [
            record.resume_id for record in rank_resumes_for_job(ranker, job, method)
        ] == expected
    validation = tmp_path / "validation_results.json"
    with validation.open("ab") as handle:
        handle.write(b"\n")
    with pytest.raises(PipelineError, match="Artifact integrity mismatch"):
        open_frozen(tmp_path, sliced, cfg)
