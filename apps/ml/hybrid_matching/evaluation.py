"""Paired, observed-positive evaluation on the existing fixed candidate pool."""

from collections.abc import Callable
from typing import Any

import numpy as np
from threadpoolctl import threadpool_limits

from apps.ml.matching.config import CUTOFFS
from apps.ml.matching.data import Dataset
from apps.ml.matching.evaluation import observed_metrics, percentile, resources, summarize
from apps.ml.matching.ranking import order_scores
from apps.ml.matching.service import Models, Ranker
from apps.ml.settings import PipelineError

from .config import HybridConfig
from .scoring import StructuredIndex, normalize_scores, reciprocal_signals, weighted_score
from .semantic import FieldEmbeddings, field_cosines, subset

SemanticPools = dict[str, tuple[FieldEmbeddings, FieldEmbeddings, dict]]


def collect_channels(
    data: Dataset,
    job_ids: tuple[str, ...],
    config: HybridConfig,
    lexical: Models,
    pools: SemanticPools,
    weights: dict[str, list[dict[str, float]]],
) -> tuple[dict[str, np.ndarray], dict]:
    scores: dict[str, np.ndarray] = {}
    profiles: dict[str, Any] = {}
    jobs = [data.jobs[job] for job in job_ids]
    ranker = Ranker(data.resumes, lexical)
    size = config.score_batch_size
    shape = len(jobs), len(data.resumes)

    def execute(task: Callable) -> np.ndarray:
        result = np.empty(shape, dtype=np.float64)
        for offset in range(0, len(jobs), size):
            batch = jobs[offset : offset + size]
            result[offset : offset + len(batch)] = task(batch)
        result[~np.isfinite(result)] = np.nan
        return result

    with resources() as skill_profile:
        scores["skill"] = execute(
            lambda batch: ranker.skill_index().scores(
                batch, config.required_weight, config.optional_weight
            )
        )
    profiles["skill"] = skill_profile
    for method in ("tfidf", "word"):
        with resources() as profile:
            index = ranker.text_index(method)
            scores[method] = execute(index.scores)
        profiles[method] = profile
    with resources() as structured:
        categories = StructuredIndex(data.resumes)
        scores["structured"] = execute(
            lambda batch: weighted_score(categories.fields(batch), config.structured_weights)
        )
    profiles["structured"] = structured
    for name, options in weights.items():
        with (
            resources() as profile,
            threadpool_limits(limits=config.torch_threads, user_api="blas"),
        ):
            resumes, queries, _ = pools[name]
            positions = {id_: i for i, id_ in enumerate(queries.ids)}
            fields = [np.empty(shape, dtype=np.float32) for _ in options]
            for offset in range(0, len(jobs), size):
                indices = [positions[job] for job in job_ids[offset : offset + size]]
                components = field_cosines(subset(queries, indices), resumes)
                for matrix, option in zip(fields, options, strict=True):
                    matrix[offset : offset + len(indices)] = weighted_score(components, option)
            for index, matrix in enumerate(fields):
                scores[f"{name}_{index}"] = matrix
        profiles[name] = profile
    return scores, profiles


class Comparison:
    def __init__(self, channels: dict[str, np.ndarray], k: int):
        self.channels = channels
        self.k = k
        self.normalized: dict[tuple[str, str], np.ndarray] = {}
        self.reciprocals: dict[str, np.ndarray] = {}

    def score(self, plan: dict) -> np.ndarray:
        if plan["strategy"] == "single":
            return self.channels[next(iter(plan["channels"].values()))]
        if plan["strategy"] == "rrf":
            names = tuple(plan["channels"].values())
            for name in names:
                if name not in self.reciprocals:
                    self.reciprocals[name] = reciprocal_signals(self.channels[name], self.k)
            values = sum(self.reciprocals[name] for name in names)
            valid = np.logical_or.reduce([np.isfinite(self.channels[name]) for name in names])
            return np.where(valid, values, np.nan)
        normalized = {}
        for name, key in plan["channels"].items():
            cache_key = key, plan["strategy"]
            if cache_key not in self.normalized:
                self.normalized[cache_key] = normalize_scores(self.channels[key], plan["strategy"])
            normalized[name] = self.normalized[cache_key]
        return weighted_score(normalized, plan["weights"])


class Evaluator:
    def __init__(self, data: Dataset, job_ids: tuple[str, ...], comparison: Comparison):
        self.data = data
        self.job_ids = job_ids
        self.comparison = comparison
        lookup = {resume.id: i for i, resume in enumerate(data.resumes)}
        self.positive_ids = [{lookup[id_] for id_ in data.positives[job]} for job in job_ids]

    def run(self, plan: dict, *, details: bool = False) -> dict:
        with resources() as profile:
            scores = self.comparison.score(plan)
            ranks = order_scores(np.where(np.isfinite(scores), scores, -np.inf))[:, : max(CUTOFFS)]
            rows = []
            top1 = []
            for index, (job, ids, positive) in enumerate(
                zip(self.job_ids, ranks, self.positive_ids, strict=True)
            ):
                metrics = observed_metrics(ids.tolist(), positive)
                if metrics is not None:
                    rows.append(
                        {
                            "job_id": job,
                            "group": self.data.groups[job],
                            "positives": len(positive),
                            "scores": metrics,
                        }
                    )
                score = float(scores[index, ids[0]])
                if np.isfinite(score):
                    top1.append(score)
            ranked_metrics = summarize(rows)
        points = ranked_metrics["20"]["macro"]
        result = {
            "plan": plan,
            "metrics": ranked_metrics,
            "evaluated_jobs": len(rows),
            "candidates_per_job": scores.shape[1],
            "job_groups": len({row["group"] for row in rows}),
            "known_positive_pairs": sum(row["positives"] for row in rows),
            "runtime": profile,
        }
        if details:
            result.update(per_job=rows, score_at_1=top1)
        print(
            f"{plan['name']}: recall@20={points['recall']:.5f}, MRR@20={points['mrr']:.5f}",
            flush=True,
        )
        return result


def quality(row: dict) -> tuple[float, float]:
    values = row["metrics"]["20"]["macro"]
    return values["recall"], values["mrr"]


def paired_bootstrap(
    results: dict[str, dict],
    pairs: dict[str, tuple[str, str]],
    samples: int,
    seed: int,
) -> dict:
    reference = next(iter(results.values()))["per_job"]
    jobs = [(row["job_id"], row["group"]) for row in reference]
    groups = sorted({row["group"] for row in reference})
    positions = {group: index for index, group in enumerate(groups)}
    indices = np.array([positions[group] for _, group in jobs])
    counts = np.bincount(indices)
    draws = np.random.default_rng(seed).integers(len(groups), size=(samples, len(groups)))
    n = counts[draws].sum(axis=1)
    payload: dict[str, Any] = {
        "samples": samples,
        "seed": seed,
        "groups": len(groups),
        "jobs": len(jobs),
        "methods": {},
        "paired": {},
    }
    for metric in ("recall", "mrr"):
        simulations = {}
        points = {}
        for name, row in results.items():
            observations = row["per_job"]
            if [(item["job_id"], item["group"]) for item in observations] != jobs:
                raise PipelineError("Bootstrap inputs do not share identical job groups and order.")
            values = np.array([item["scores"]["20"][metric] for item in observations])
            sums = np.bincount(indices, weights=values)
            simulations[name] = sums[draws].sum(axis=1) / n
            points[name] = float(values.mean())
        payload["methods"][metric] = {
            name: {"estimate": points[name], "ci": percentile(draws_)}
            for name, draws_ in simulations.items()
        }
        payload["paired"][metric] = {
            label: {
                "estimate": points[left] - points[right],
                "ci": percentile(simulations[left] - simulations[right]),
            }
            for label, (left, right) in pairs.items()
        }
    return payload
