import numpy as np
import pytest
from PIL import Image

from apps.ml.artifacts import read_json, verify_artifact
from apps.ml.hybrid_matching.config import OUTPUT
from apps.ml.hybrid_matching.experiment import ranking_fingerprint, read_pools
from apps.ml.hybrid_matching.registry import load_version
from apps.ml.hybrid_matching.semantic import LocalEncoder, encode_records
from apps.ml.matching.config import load_config
from apps.ml.matching.data import load_dataset


def test_actual_embeddings_rank_reload_and_stored_evaluation():
    if not (OUTPUT / "manifests/active.json").is_file():
        pytest.skip("Run the frozen local hybrid experiment first.")
    frozen, config = load_version("active")
    verified = verify_artifact(OUTPUT, frozen["validation"])
    validation = read_json(verified)
    result = read_json(OUTPUT / "evaluation/test_results.json")
    data = load_dataset(load_config())
    pools, _ = read_pools(data, config, OUTPUT)
    assert result["version"] == frozen["version"]
    assert result["bootstrap"]["groups"] == 24 and result["bootstrap"]["jobs"] == 236
    assert all(
        model["candidates_per_job"] == 10_000 and model["known_positive_pairs"] == 7_080
        for model in result["results"].values()
    )
    assert all(len(pool[0].ids) == 10_000 and len(pool[1].ids) == 2_500 for pool in pools.values())
    assert result["overlap"] == {key: data.audit[key] for key in result["overlap"]}
    assert validation["selected_semantic"] == frozen["selected_semantic"]
    selected = frozen["selected_semantic"]
    model = LocalEncoder(config, selected)
    new, _ = encode_records(model, data.resumes[:2], "resume", config.batch_sizes[0])
    assert new.values["summary"].shape == (2, 384)
    assert np.allclose(new.values["summary"], pools[selected][0].values["summary"][:2], atol=1e-5)
    job = result["reload"]["job_id"]
    assert (
        ranking_fingerprint(data, config, frozen, pools, OUTPUT, job)
        == result["reload"]["ranking_sha256"]
    )
    figures = list((OUTPUT / "visualizations").glob("*.png"))
    assert len(figures) == 8
    for path in figures:
        with Image.open(path) as image:
            image.verify()
