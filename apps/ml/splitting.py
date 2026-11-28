"""Create deterministic, job-description-grouped internal partitions."""

import math
import random
from collections import defaultdict
from dataclasses import dataclass

import pyarrow as pa
import pyarrow.compute as pc

from apps.ml.preprocessing import PAIR_SCHEMA, SOURCE
from apps.ml.settings import PARTITIONS, PipelineError, Settings
from apps.ml.validation import overlapping_ids

GROUPING = "SHA-256 of the JSON string containing the normalized, casefolded job description"
STRATEGY = "seeded shuffle of sorted job content groups, apportioned by number of groups"


@dataclass(frozen=True)
class Partitioned:
    positives: pa.Table
    job_assignments: pa.Table
    splits: dict[str, pa.Table]
    metrics: dict


def group_counts(size: int, proportions: dict[str, float]) -> dict[str, int]:
    if size < len(PARTITIONS):
        raise PipelineError("At least three distinct job description groups are needed.")
    quotas = {name: size * proportions[name] for name in PARTITIONS}
    counts = {name: math.floor(quotas[name]) for name in PARTITIONS}
    order = sorted(PARTITIONS, key=lambda name: quotas[name] - counts[name], reverse=True)
    for name in order[: size - sum(counts.values())]:
        counts[name] += 1
    for name in PARTITIONS:
        if counts[name] == 0:
            donor = max(PARTITIONS, key=counts.__getitem__)
            counts[donor] -= 1
            counts[name] = 1
    return counts


def validate_positive_input(positives: pa.Table, job_groups: dict[str, str]) -> tuple[set, set]:
    if not positives.schema.equals(PAIR_SCHEMA, check_metadata=False):
        raise PipelineError("Unexpected positive-pair schema.")
    pairs = set()
    matched_groups = set()
    for row in positives.to_pylist():
        job, resume = row["job_id"], row["resume_id"]
        if (
            row["relevance_label"] != 1
            or row["judgment_status"] != "positive"
            or row["source"] != SOURCE
        ):
            raise PipelineError("The positive-pair input contains a non-positive or unjudged row.")
        if job not in job_groups or not resume:
            raise PipelineError("The positive-pair input contains an invalid identifier.")
        if (job, resume) in pairs:
            raise PipelineError("The positive-pair input contains duplicate pairs.")
        pairs.add((job, resume))
        matched_groups.add(job_groups[job])
    return pairs, matched_groups


def assign_groups(groups: set[str], matched: set[str], settings: Settings) -> dict[str, str]:
    counts = group_counts(len(groups), settings.proportions)
    ordered = sorted(groups)
    random.Random(settings.seed).shuffle(ordered)
    if len(matched) < len(PARTITIONS):
        raise PipelineError("At least three job groups with positive pairs are needed.")
    # Guarantee one positive group per partition even if some jobs have no judgment.
    reserved = [group for group in ordered if group in matched][: len(PARTITIONS)]
    assignments = dict(zip(reserved, PARTITIONS, strict=True))
    reserved_set = set(reserved)
    rest = iter(group for group in ordered if group not in reserved_set)
    for name in PARTITIONS:
        for _ in range(counts[name] - 1):
            assignments[next(rest)] = name
    return assignments


def partition(jobs: pa.Table, positives: pa.Table, settings: Settings) -> Partitioned:
    job_groups = dict(
        zip(jobs["job_id"].to_pylist(), jobs["job_content_group"].to_pylist(), strict=True)
    )
    if len(job_groups) != jobs.num_rows or not all(job_groups) or not all(job_groups.values()):
        raise PipelineError(
            "Job split input has missing or duplicate identifiers or missing groups."
        )
    pairs, matched_groups = validate_positive_input(positives, job_groups)
    mapping = assign_groups(set(job_groups.values()), matched_groups, settings)
    job_splits = {job: mapping[group] for job, group in job_groups.items()}
    split_array = pa.array(
        [job_splits[job] for job in positives["job_id"].to_pylist()], pa.string()
    )
    final = positives.append_column(pa.field("split", pa.string(), nullable=False), split_array)
    splits = {name: final.filter(pc.equal(final["split"], name)) for name in PARTITIONS}
    assignments = pa.Table.from_pylist(
        [
            {"job_id": job, "job_content_group": job_groups[job], "split": job_splits[job]}
            for job in sorted(job_splits)
        ],
        schema=pa.schema(
            [
                ("job_id", pa.string(), False),
                ("job_content_group", pa.string(), False),
                ("split", pa.string(), False),
            ]
        ),
    )
    metrics = split_metrics(mapping, job_splits, splits, len(pairs), settings)
    return Partitioned(final, assignments, splits, metrics)


def split_metrics(mapping, job_splits, splits, pairs, settings):
    groups_by_split = defaultdict(set)
    jobs_by_split = defaultdict(set)
    resumes = {}
    results = {}
    for group, name in mapping.items():
        groups_by_split[name].add(group)
    for job, name in job_splits.items():
        jobs_by_split[name].add(job)
    for name, table in splits.items():
        refs = set(table["job_id"].to_pylist())
        resumes[name] = set(table["resume_id"].to_pylist())
        if not refs or not refs.issubset(jobs_by_split[name]):
            raise PipelineError(f"The {name} partition has missing or incorrectly assigned pairs.")
        results[name] = {
            "job_groups": len(groups_by_split[name]),
            "jobs": len(jobs_by_split[name]),
            "jobs_with_positives": len(refs),
            "positive_pairs": table.num_rows,
            "unique_resumes": len(resumes[name]),
            "actual_job_share": len(jobs_by_split[name]) / len(job_splits),
        }
    job_overlap = overlapping_ids({name: jobs_by_split[name] for name in PARTITIONS})
    content_overlap = overlapping_ids({name: groups_by_split[name] for name in PARTITIONS})
    if any(job_overlap.values()) or any(content_overlap.values()):
        raise PipelineError("Job or content-group leakage detected.")
    if sum(row["positive_pairs"] for row in results.values()) != pairs:
        raise PipelineError("Split pair counts do not match the validated dataset.")
    return {
        "random_seed": settings.seed,
        "partition_type": "internally_derived",
        "strategy": STRATEGY,
        "grouping_method": GROUPING,
        "requested_group_proportions": settings.proportions,
        "counts": results,
        "resume_overlap": overlapping_ids(resumes),
        "job_id_overlap": job_overlap,
        "job_content_overlap": content_overlap,
        "total_jobs": len(job_splits),
        "total_job_groups": len(mapping),
        "total_positive_pairs": pairs,
    }
