"""Tune on validation, freeze a version, then evaluate held-out jobs and ablations."""

from datetime import UTC, datetime
from importlib.metadata import version as package_version
from pathlib import Path

import numpy as np

from apps.ml.artifacts import (
    content_hash,
    describe_artifact,
    digest,
    read_json,
    verify_artifact,
    write_json,
)
from apps.ml.matching.config import ROOT, MatchingConfig
from apps.ml.matching.data import Dataset
from apps.ml.matching.ranking import order_scores
from apps.ml.matching.registry import environment, open_frozen
from apps.ml.settings import PipelineError

from .config import COMPONENTS, OUTPUT, REPRESENTATION, HybridConfig
from .evaluation import (
    Comparison,
    Evaluator,
    SemanticPools,
    collect_channels,
    paired_bootstrap,
    quality,
)
from .registry import load_lexical, load_version, publish_lexical
from .semantic import load_research_embeddings

WEIGHTED_GROUPS = {
    "semantic_skill": ("semantic", "skill"),
    "semantic_lexical": ("semantic", "lexical"),
    "semantic_skill_lexical": ("semantic", "skill", "lexical"),
    "full_hybrid": COMPONENTS,
}
RRF_PAIRS = {
    "rrf_skill_tfidf": ("skill", "tfidf"),
    "rrf_skill_semantic": ("skill", "semantic"),
    "rrf_tfidf_semantic": ("tfidf", "semantic"),
    "hybrid_rrf": ("skill", "tfidf", "semantic"),
}


def read_pools(data: Dataset, config: HybridConfig, output: Path) -> tuple[SemanticPools, dict]:
    result, unavailable = {}, {}
    resume_ids = tuple(row.id for row in data.resumes)
    job_ids = tuple(sorted(data.jobs))
    for name in config.models:
        try:
            result[name] = load_research_embeddings(
                name,
                config,
                data.provenance,
                resume_ids,
                job_ids,
                output,
            )
        except (PipelineError, ValueError, KeyError, OSError) as error:
            unavailable[name] = str(error)
            print(f"{name} unavailable: {error}", flush=True)
    if not result:
        raise PipelineError("No verified research embeddings are available. Run embed first.")
    return result, unavailable


def single(model: str, channel: str) -> dict:
    return {"name": f"semantic_{model}", "strategy": "single", "channels": {"semantic": channel}}


def rrf_plans() -> dict[str, dict]:
    return {
        name: {"name": name, "strategy": "rrf", "channels": {key: key for key in channels}}
        for name, channels in RRF_PAIRS.items()
    }


def weighted_options(config: HybridConfig, name: str, keys: tuple[str, ...]):
    lexical_options = ("tfidf", "word") if "lexical" in keys else ("tfidf",)
    for strategy in ("minmax", "rank"):
        for i, weights in enumerate(config.fusion_weights):
            for lexical in lexical_options:
                yield {
                    "name": f"{name}/{strategy}/{i}/{lexical}",
                    "strategy": strategy,
                    "channels": {key: lexical if key == "lexical" else key for key in keys},
                    "weights": {key: weights[key] for key in keys},
                    "grid_index": i,
                }


def ablations(full: dict) -> dict:
    return {
        f"without_{key}": {
            **full,
            "name": f"without_{key}",
            "channels": {k: value for k, value in full["channels"].items() if k != key},
            "weights": {k: value for k, value in full["weights"].items() if k != key},
        }
        for key in COMPONENTS
    }


def write_version(output: Path, core: dict) -> tuple[dict, dict]:
    version = content_hash(core)
    path = output / "configurations" / f"{version}.json"
    value = core | {"version": version, "created_utc": datetime.now(UTC).isoformat()}
    if not path.exists():
        write_json(path, value)
    else:
        value = read_json(path)
    pointer = {"version": version, "configuration": describe_artifact(output, path)}
    return value, pointer


def validation(
    data: Dataset,
    config: HybridConfig,
    baseline_config: MatchingConfig,
    output: Path,
) -> None:
    baseline_dir = baseline_config.output_dir()
    models, frozen_baseline = open_frozen(baseline_dir, data, baseline_config)
    baseline_test = baseline_dir / "test_results.json"
    if read_json(baseline_test)["freeze_id"] != frozen_baseline["freeze_id"]:
        raise PipelineError("The baseline test artifact no longer matches its frozen model.")
    lexical = publish_lexical(models, frozen_baseline["model"]["sha256"], output)
    pools, unavailable = read_pools(data, config, output)
    queries = data.split_jobs["validation"]
    options = {name: list(config.field_weights) for name in pools}
    channels, profiles = collect_channels(data, queries, config, models, pools, options)
    comparison = Comparison(channels, config.rrf_k)
    evaluate = Evaluator(data, queries, comparison)
    semantic_trials = {}
    fields, semantic_rows, indexes = {}, {}, {}
    for name in pools:
        trials = [
            evaluate.run(single(name, f"{name}_{i}")) for i in range(len(config.field_weights))
        ]
        winner = max(range(len(trials)), key=lambda i: quality(trials[i]))
        fields[name] = config.field_weights[winner]
        indexes[name] = winner
        semantic_rows[name] = trials[winner]
        semantic_trials[name] = [
            row | {"field_weights": config.field_weights[i], "selected": i == winner}
            for i, row in enumerate(trials)
        ]
    semantic = max(semantic_rows, key=lambda name: quality(semantic_rows[name]))
    channels["semantic"] = channels[f"{semantic}_{indexes[semantic]}"]
    plans = {f"semantic_{name}": single(name, f"{name}_0") for name in pools}
    winners = {f"semantic_{name}": row for name, row in semantic_rows.items()}
    weight_trials = {}
    for group, keys in WEIGHTED_GROUPS.items():
        trials = [evaluate.run(plan) for plan in weighted_options(config, group, keys)]
        selected = max(range(len(trials)), key=lambda i: quality(trials[i]))
        plans[group] = trials[selected]["plan"] | {"name": group}
        winners[group] = trials[selected]
        weight_trials[group] = [row | {"selected": i == selected} for i, row in enumerate(trials)]
    plans.update(rrf_plans())
    winners.update({name: evaluate.run(plan) for name, plan in rrf_plans().items()})
    plans.update(ablations(plans["full_hybrid"]))
    for name in ablations(plans["full_hybrid"]):
        winners[name] = evaluate.run(plans[name])

    validation_path = output / "evaluation" / "validation_results.json"
    write_json(
        validation_path,
        {
            "protocol": "observed-positive grouped validation",
            "rule": "maximize macro Recall@20, then MRR@20, then config order",
            "selected_semantic": semantic,
            "semantic_trials": semantic_trials,
            "weight_trials": weight_trials,
            "selected": winners,
            "profiles": profiles,
            "unavailable": unavailable,
        },
    )
    core = {
        "format": 1,
        "representation": REPRESENTATION,
        "config": config.model_dump(mode="json"),
        "selected_semantic": semantic,
        "fields": fields,
        "plans": plans,
        "provenance": data.provenance,
        "lexical": lexical,
        "baseline_freeze": frozen_baseline["freeze_id"],
        "baseline_test_sha256": digest(baseline_test),
        "embeddings": {
            name: describe_artifact(output, output / f"embeddings/{name}/manifest.json")
            for name in pools
        },
        "validation": describe_artifact(output, validation_path),
        "versions": environment()
        | {
            package: package_version(package)
            for package in ("torch", "transformers", "sentence-transformers", "safetensors")
        },
    }
    value, pointer = write_version(output, core)
    write_json(output / "manifests" / "frozen.json", pointer)
    print(f"Frozen hybrid version {value['version']} with {semantic}.", flush=True)


def baseline_results(path: Path, frozen: dict, data: Dataset) -> dict:
    if digest(path) != frozen["baseline_test_sha256"]:
        raise PipelineError("The original baseline evaluation changed.")
    report = read_json(path)
    if report["freeze_id"] != frozen["baseline_freeze"] or report["provenance"] != data.provenance:
        raise PipelineError("Baseline and hybrid provenance disagree.")
    return {f"baseline_{name}": row for name, row in report["models"].items()}


def ranking_fingerprint(
    data: Dataset,
    config: HybridConfig,
    frozen: dict,
    pools: SemanticPools,
    output: Path,
    job: str,
) -> str:
    weights = {name: [value] for name, value in frozen["fields"].items()}
    channels, _ = collect_channels(
        data, (job,), config, load_lexical(frozen["lexical"], output), pools, weights
    )
    channels["semantic"] = channels[f"{frozen['selected_semantic']}_0"]
    comparison = Comparison(channels, config.rrf_k)
    result = {}
    for name, plan in frozen["plans"].items():
        scores = comparison.score(plan)[0]
        ids = order_scores(np.where(np.isfinite(scores), scores, -np.inf))[:100]
        result[name] = [
            [data.resumes[i].id, float(scores[i]) if np.isfinite(scores[i]) else None] for i in ids
        ]
    return content_hash(result)


def evaluate_test(
    data: Dataset,
    config: HybridConfig,
    baseline_config: MatchingConfig,
    output: Path,
) -> None:
    frozen, _ = load_version("frozen", config, output)
    if frozen["provenance"] != data.provenance:
        raise PipelineError("Hybrid test dataset provenance changed.")
    verify_artifact(output, frozen["validation"])
    for entry in frozen["embeddings"].values():
        verify_artifact(output, entry)
    pools, _ = read_pools(data, config, output)
    if set(frozen["fields"]) - pools.keys():
        raise PipelineError("A frozen semantic model is unavailable.")
    pools = {name: pools[name] for name in frozen["fields"]}
    models = load_lexical(frozen["lexical"], output)
    queries = data.split_jobs["test"]
    channels, profiles = collect_channels(
        data,
        queries,
        config,
        models,
        pools,
        {name: [weights] for name, weights in frozen["fields"].items()},
    )
    channels["semantic"] = channels[f"{frozen['selected_semantic']}_0"]
    evaluate = Evaluator(data, queries, Comparison(channels, config.rrf_k))
    print(f"Testing frozen hybrid version {frozen['version']}.", flush=True)
    results = {name: evaluate.run(plan, details=True) for name, plan in frozen["plans"].items()}
    baseline = baseline_results(
        baseline_config.output_dir() / "test_results.json",
        frozen,
        data,
    )
    encoder_pair = (
        {"e5_minus_minilm": ("semantic_e5", "semantic_minilm")}
        if {"semantic_e5", "semantic_minilm"} <= results.keys()
        else {}
    )
    stats = paired_bootstrap(
        results | baseline,
        {
            **{
                f"full_hybrid_minus_{name}": ("full_hybrid", f"baseline_{name}")
                for name in ("skill", "tfidf", "word", "rrf")
            },
            "hybrid_rrf_minus_baseline_rrf": ("hybrid_rrf", "baseline_rrf"),
            "hybrid_rrf_minus_baseline_word": ("hybrid_rrf", "baseline_word"),
            "selected_semantic_minus_baseline_tfidf": (
                f"semantic_{frozen['selected_semantic']}", "baseline_tfidf",
            ),
            **encoder_pair,
            **{
                f"full_minus_without_{key}": ("full_hybrid", f"without_{key}") for key in COMPONENTS
            },
        },
        config.bootstrap_samples,
        config.seed,
    )
    job = queries[0]
    first = ranking_fingerprint(data, config, frozen, pools, output, job)
    reloaded, _ = load_version("frozen", config, output)
    repeat_pools, _ = read_pools(data, config, output)
    second = ranking_fingerprint(data, config, reloaded, repeat_pools, output, job)
    if first != second:
        raise PipelineError("Reloading changed the fixed hybrid ranking.")
    all_results = results | baseline
    best = {
        f"{metric}@{k}": max(
            all_results,
            key=lambda name: all_results[name]["metrics"][str(k)]["macro"][metric],
        )
        for metric in ("recall", "hit_rate", "mrr", "map", "ndcg")
        for k in (5, 10, 20, 50, 100)
    }
    write_json(
        output / "evaluation" / "test_results.json",
        {
            "version": frozen["version"],
            "provenance": data.provenance,
            "results": results,
            "baseline": baseline,
            "profiles": profiles,
            "bootstrap": stats,
            "best": best,
            "embedding_profiles": {name: pools[name][2] for name in frozen["fields"]},
            "reload": {"job_id": job, "top_k": 100, "ranking_sha256": first},
            "distributions": {key: row_maxima(channels[key]) for key in ("semantic", "skill")},
            "overlap": {
                key: data.audit[key]
                for key in ("job_content_overlap", "job_id_overlap", "resume_overlap")
            },
        },
    )
    write_json(
        output / "manifests" / "active.json", read_json(output / "manifests" / "frozen.json")
    )
    print("Frozen test and reproducibility checks complete.", flush=True)


def row_maxima(matrix: np.ndarray) -> list[float]:
    values = np.where(np.isfinite(matrix), matrix, -np.inf).max(axis=1)
    return values[np.isfinite(values)].tolist()


def run_experiment(
    command: str,
    data: Dataset,
    baseline_config: MatchingConfig,
    config: HybridConfig,
    output: Path = OUTPUT,
) -> None:
    if command in {"validation", "compare"}:
        validation(data, config, baseline_config, output)
    if command in {"test", "compare"}:
        evaluate_test(data, config, baseline_config, output)
    if command in {"report", "compare"}:
        from .reporting import publish_report

        publish_report(output, ROOT / "docs/HYBRID_EXPERIMENT_RESULTS.md")
