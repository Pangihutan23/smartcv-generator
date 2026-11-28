"""Observed-positive retrieval metrics, batch evaluation and group bootstrap."""

import math
from collections import defaultdict
from collections.abc import Hashable, Iterator, Sequence, Set
from contextlib import contextmanager
from threading import Event, Thread
from time import perf_counter

import numpy as np
import psutil

from apps.ml.settings import PipelineError

from .config import CUTOFFS
from .data import Dataset
from .ranking import order_scores
from .service import Ranker
from .skills import JobSkills
from .vectorizers import sparse_bytes

METRICS = ("recall", "hit_rate", "mrr", "map", "ndcg")
MIB = 1024 * 1024


def observed_metrics(
    ranking: Sequence[Hashable],
    positives: Set[Hashable],
    cutoffs: Sequence[int] = CUTOFFS,
) -> dict[str, dict] | None:
    if not positives:
        return None
    hits = [index for index, value in enumerate(dict.fromkeys(ranking), 1) if value in positives]
    discounts = [1 / math.log2(rank + 1) for rank in range(1, max(cutoffs) + 1)]
    result = {}
    for k in cutoffs:
        visible = [rank for rank in hits if rank <= k]
        ideal = min(k, len(positives))
        result[str(k)] = {
            "hits": len(visible),
            "recall": len(visible) / len(positives),
            "hit_rate": float(bool(visible)),
            "mrr": 1 / visible[0] if visible else 0.0,
            "map": sum(index / rank for index, rank in enumerate(visible, 1)) / ideal,
            "ndcg": sum(discounts[rank - 1] for rank in visible) / sum(discounts[:ideal]),
        }
    return result


def summarize(rows: list[dict], cutoffs: Sequence[int] = CUTOFFS) -> dict:
    if not rows:
        raise PipelineError("This set has no evaluated jobs with positive judgments.")
    positives = sum(row["positives"] for row in rows)
    result = {}
    for k in map(str, cutoffs):
        counts = [row["scores"][k] for row in rows]
        macro = {key: sum(item[key] for item in counts) / len(rows) for key in METRICS}
        found = sum(entry["hits"] for entry in counts)
        result[k] = {
            "macro": macro,
            "pooled_recall": found / positives,
            "positives_retrieved": found,
        }
    return result


@contextmanager
def resources() -> Iterator[dict]:
    """Sample process RSS, including NumPy, SciPy and Arrow native allocations."""
    process = psutil.Process()
    start = process.memory_info().rss
    peak = [start]
    stop = Event()
    began = perf_counter()

    def sample() -> None:
        while not stop.wait(0.005):
            peak[0] = max(peak[0], process.memory_info().rss)

    thread = Thread(target=sample, daemon=True)
    thread.start()
    result: dict = {}
    try:
        yield result
    finally:
        stop.set()
        elapsed = perf_counter() - began
        thread.join()
        ending = process.memory_info().rss
        result.update(
            seconds=elapsed,
            rss_start_bytes=start,
            rss_end_bytes=ending,
            rss_peak_sampled_bytes=max(ending, peak[0]),
            rss_peak_delta_bytes=max(ending, peak[0]) - start,
            sampling_interval_ms=5,
        )


def index_bytes(ranker: Ranker, method: str) -> int:
    skill_bytes = sparse_bytes(ranker.skill_index().matrix) if method in {"skill", "rrf"} else 0
    text_method = "tfidf" if method == "rrf" else method
    text_bytes = sparse_bytes(ranker.text_index(text_method).resumes) if method != "skill" else 0
    return skill_bytes + text_bytes


def required_coverage(
    ranker: Ranker,
    candidate: int,
    requirements: JobSkills,
) -> float | None:
    if not len(requirements.required):
        return None
    required = requirements.required.ids
    return len(required & ranker.skill_index().skills[candidate].ids) / len(requirements.required)


def evaluate_model(data: Dataset, ranker: Ranker, split: str, method: str, *, report=None) -> dict:
    job_ids = data.split_jobs[split]
    candidate_lookup = {id_: index for index, id_ in enumerate(ranker.ids)}
    if candidate_lookup.keys() != {resume.id for resume in data.resumes}:
        raise PipelineError("All models must use the same complete candidate pool.")
    positives = {job: {candidate_lookup[id_] for id_ in data.positives[job]} for job in job_ids}
    with resources() as prep:
        retained = index_bytes(ranker, method)
    rows, top_coverage, scores_at_1 = [], [], []
    kernel_seconds = 0.0
    max_score_bytes = 0
    size = ranker.models.config.batch_size
    ranker.skill_index()  # Evidence index is shared by coverage diagnostics.
    with resources() as query:
        for start in range(0, len(job_ids), size):
            batch = job_ids[start : start + size]
            jobs = [data.jobs[id_] for id_ in batch]
            began = perf_counter()
            scores = ranker.scores(jobs, method)
            top = order_scores(scores)[:, : max(CUTOFFS)]
            kernel_seconds += perf_counter() - began
            max_score_bytes = max(max_score_bytes, scores.nbytes)
            for i, (job_id, job, ranked) in enumerate(zip(batch, jobs, top, strict=True)):
                known = positives[job_id]
                if metrics := observed_metrics(ranked.tolist(), known):
                    rows.append(
                        {
                            "job_id": job_id,
                            "group": data.groups[job_id],
                            "positives": len(known),
                            "scores": metrics,
                        }
                    )
                top_score = float(scores[i, ranked[0]])
                if math.isfinite(top_score):
                    scores_at_1.append(top_score)
                coverage = required_coverage(
                    ranker, int(ranked[0]), JobSkills.from_record(job, data.dictionary)
                )
                if coverage is not None:
                    top_coverage.append(coverage)
            if report is not None:
                report(start + len(batch), len(job_ids))
    return {
        "evaluated_jobs": len(rows),
        "skipped_no_positives": len(job_ids) - len(rows),
        "known_positive_pairs": sum(row["positives"] for row in rows),
        "candidates_per_job": len(ranker.ids),
        "metrics": summarize(rows),
        "job_groups": len({row["group"] for row in rows}),
        "runtime": {
            "prepare_index": prep,
            "query": query,
            "scoring_and_sorting_seconds": kernel_seconds,
            "retained_csr_bytes": retained,
            "peak_single_score_matrix_bytes": max_score_bytes,
            "batch_size": size,
        },
        "distributions": {
            "top1_required_coverage": top_coverage,
            "top1_scores": scores_at_1,
        },
        "per_job": rows,
    }


def group_bootstrap(
    results: dict[str, dict],
    samples: int,
    seed: int,
) -> dict:
    """Resample job-description groups jointly, then average over jobs in each sample."""
    first = next(iter(results.values()))["per_job"]
    groups = sorted({row["group"] for row in first})
    order = {group: index for index, group in enumerate(groups)}
    counts = np.zeros(len(groups), dtype=np.int64)
    for row in first:
        counts[order[row["group"]]] += 1
    draws = np.random.default_rng(seed).integers(len(groups), size=(samples, len(groups)))
    sizes = counts[draws].sum(axis=1)
    result = {"samples": samples, "seed": seed, "groups": len(groups), "ci": {}, "paired": {}}
    methods = tuple(results)
    alignment = [(row["job_id"], row["group"]) for row in first]
    for metric in ("recall", "mrr"):
        simulated = {}
        for method, evaluation in results.items():
            rows = evaluation["per_job"]
            if [(row["job_id"], row["group"]) for row in rows] != alignment:
                raise PipelineError("Bootstrap requires the same evaluated jobs for every model.")
            sums: dict[str, float] = defaultdict(float)
            for row in rows:
                sums[row["group"]] += row["scores"]["20"][metric]
            values = np.array([sums[group] for group in groups], dtype=float)
            simulated[method] = values[draws].sum(axis=1) / sizes
        tag = f"{metric}@20"
        result["ci"][tag] = {method: percentile(draw) for method, draw in simulated.items()}
        comparisons = {
            "rrf_minus_skill": ("rrf", "skill"),
            "rrf_minus_tfidf": ("rrf", "tfidf"),
            "char_minus_word": ("char", "word"),
        }
        if "skill" in methods and "rrf" in methods:
            result["paired"][tag] = {
                label: percentile(simulated[left] - simulated[right])
                for label, (left, right) in comparisons.items()
            }
    return result


def percentile(draws: np.ndarray) -> list[float]:
    return np.quantile(draws, [0.025, 0.975]).tolist()
