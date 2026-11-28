"""Publish and reload frozen matching artifacts from trusted local output."""

import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import joblib

from apps.ml.artifacts import (
    atomic_path,
    content_hash,
    describe_artifact,
    read_json,
    verify_artifact,
)
from apps.ml.settings import PipelineError

from .config import MatchingConfig
from .data import Dataset
from .service import Models

FORMAT = 1


def environment() -> dict:
    return {
        "python": platform.python_version(),
        **{
            package: version(package)
            for package in (
                "scikit-learn",
                "scipy",
                "numpy",
                "joblib",
                "pyarrow",
                "psutil",
                "matplotlib",
            )
        },
    }


def configuration(config: MatchingConfig) -> dict:
    return config.model_dump(mode="json")


def write_models(output: Path, models: Models) -> dict:
    path = output / "baseline.joblib"
    with atomic_path(path) as temp:
        joblib.dump(models, temp, compress=3)
    return describe_artifact(output, path)


def read_models(output: Path, artifact: dict) -> Models:
    path = verify_artifact(output, artifact)
    if path != output / "baseline.joblib":
        raise PipelineError("Unexpected model artifact path.")
    models = joblib.load(path)
    if not isinstance(models, Models) or set(models.text) != {"tfidf", "word", "char"}:
        raise PipelineError("Matching model file uses an unsupported representation.")
    return models


def frozen_metadata(
    data: Dataset,
    models: Models,
    model_file: dict,
    validation_file: dict,
    reload_check: dict,
) -> dict:
    core = {
        "format_version": FORMAT,
        "configuration": configuration(models.config),
        "provenance": data.provenance,
        "training_corpus": data.training_lineage(),
        "selected": {
            method: fitted.variant.model_dump(mode="json") for method, fitted in models.text.items()
        },
        "feature_counts": {
            method: len(fitted.vectorizer.vocabulary_) for method, fitted in models.text.items()
        },
        "feature_representation": {
            "tfidf": "weighted_l2_combination_of_segmented_word_tfidf",
            "word": "segmented_word_tfidf",
            "char": "character_within_word_boundaries_tfidf",
            "skill": "canonical_id_overlap",
            "rrf": "reciprocal_rank_of_skill_and_field_aware_tfidf",
        },
        "environment": environment(),
        "model": model_file,
        "validation_results": validation_file,
    }
    return {
        **core,
        "freeze_id": content_hash(core),
        "frozen_at_utc": datetime.now(UTC).isoformat(),
        "reload_check": reload_check,
    }


def open_frozen(output: Path, data: Dataset, config: MatchingConfig) -> tuple[Models, dict]:
    frozen = read_json(output / "frozen_model.json")
    core = {
        key: value
        for key, value in frozen.items()
        if key not in {"frozen_at_utc", "freeze_id", "reload_check"}
    }
    observed = environment()
    if (
        frozen["format_version"] != FORMAT
        or content_hash(core) != frozen["freeze_id"]
        or frozen["configuration"] != configuration(config)
        or frozen["provenance"] != data.provenance
        or frozen["training_corpus"] != data.training_lineage()
        or any(
            frozen["environment"][key] != observed[key]
            for key in (
                "python",
                "scikit-learn",
                "numpy",
                "scipy",
                "joblib",
            )
        )
    ):
        raise PipelineError("Frozen configuration, environment or input changed. Rerun validation.")
    verify_artifact(output, frozen["validation_results"])
    models = read_models(output, frozen["model"])
    if (
        configuration(models.config) != frozen["configuration"]
        or models.dictionary != data.dictionary
        or {name: model.variant.model_dump(mode="json") for name, model in models.text.items()}
        != frozen["selected"]
    ):
        raise PipelineError("Saved models disagree with the frozen metadata.")
    return models, frozen
