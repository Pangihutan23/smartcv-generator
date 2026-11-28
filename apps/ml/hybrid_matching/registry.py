"""Versioned configuration and the read-only local inference bundle."""

from pathlib import Path

import joblib

from apps.ml.artifacts import (
    atomic_path,
    content_hash,
    describe_artifact,
    read_json,
    verify_artifact,
)
from apps.ml.matching.service import Models
from apps.ml.settings import PipelineError

from .config import OUTPUT, HybridConfig


def publish_lexical(baseline: Models, baseline_sha: str, output: Path = OUTPUT) -> dict:
    path = output / "vectorizers" / f"lexical-{baseline_sha[:16]}.joblib"
    if not path.is_file():
        bundle = Models(
            baseline.config,
            baseline.dictionary,
            {key: baseline.text[key] for key in ("tfidf", "word")},
        )
        with atomic_path(path) as temp:
            joblib.dump(bundle, temp, compress=3)
    return describe_artifact(output, path)


def load_lexical(artifact: dict, output: Path = OUTPUT) -> Models:
    path = verify_artifact(output, artifact)
    if path.parent != output / "vectorizers" or path.suffix != ".joblib":
        raise PipelineError("Unexpected hybrid lexical artifact.")
    models = joblib.load(path)
    if not isinstance(models, Models) or set(models.text) != {"tfidf", "word"}:
        raise PipelineError("Invalid hybrid lexical bundle.")
    return models


def load_version(
    state: str,
    config: HybridConfig | None = None,
    output: Path = OUTPUT,
) -> tuple[dict, HybridConfig]:
    pointer = read_json(output / "manifests" / f"{state}.json")
    path = verify_artifact(output, pointer["configuration"])
    if path.parent != output / "configurations":
        raise PipelineError("Invalid hybrid version path.")
    value = read_json(path)
    core = {name: item for name, item in value.items() if name not in {"version", "created_utc"}}
    if content_hash(core) != value["version"] or pointer["version"] != value["version"]:
        raise PipelineError("Hybrid version hash mismatch.")
    loaded = HybridConfig.model_validate(value["config"])
    if config is not None and config != loaded:
        raise PipelineError("Hybrid settings changed. Run validation to create a new version.")
    return value, loaded
