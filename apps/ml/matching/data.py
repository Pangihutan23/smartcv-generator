"""Load the verified Prompt 12 snapshot and audit its retrieval protocol."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from apps.ml.artifacts import content_hash, digest, read_json, verify_artifact
from apps.ml.preprocessing import PAIR_SCHEMA, SOURCE
from apps.ml.settings import PARTITIONS, PipelineError, TextSettings, within
from apps.ml.text import comparison_key
from apps.ml.validation import overlapping_ids

from .config import ROOT, MatchingConfig
from .representation import Record, represent
from .skills import Dictionary

PAIR_FIELDS = PAIR_SCHEMA.append(pa.field("split", pa.string(), nullable=False))
SPLIT_KEYS = tuple(f"{part}_split" for part in PARTITIONS)
TABLES = ("resumes", "jobs", "positive_pairs", "job_assignments", *SPLIT_KEYS)


@dataclass(frozen=True)
class Dataset:
    resumes: list[Record]
    jobs: dict[str, Record]
    dictionary: Dictionary
    split_jobs: dict[str, tuple[str, ...]]
    positives: dict[str, frozenset[str]]
    groups: dict[str, str]
    provenance: dict
    audit: dict

    def training_texts(self) -> Iterator[str]:
        train_resumes = self.training_resume_ids()
        yield from (resume.text() for resume in self.resumes if resume.id in train_resumes)
        yield from (self.jobs[job_id].text() for job_id in self.split_jobs["train"])

    def training_resume_ids(self) -> set[str]:
        return set().union(*(self.positives[job_id] for job_id in self.split_jobs["train"]))

    def training_lineage(self) -> dict:
        resumes = self.training_resume_ids()
        jobs = self.split_jobs["train"]
        return {
            "protocol": "designated_train_resumes_and_jobs",
            "resume_rows": len(resumes),
            "job_rows": len(jobs),
            "text_documents": len(resumes) + len(jobs),
            "resume_ids_sha256": content_hash(sorted(resumes)),
            "job_ids_sha256": content_hash(jobs),
            "content_groups": len({self.groups[job] for job in jobs}),
        }


def audit_assignments(assignments: pa.Table, groups: dict[str, str]) -> dict[str, tuple[str, ...]]:
    jobs: dict[str, str] = {}
    group_splits: dict[str, str] = {}
    split_jobs: dict[str, list[str]] = {name: [] for name in PARTITIONS}
    for row in assignments.to_pylist():
        job, group, split = row["job_id"], row["job_content_group"], row["split"]
        if job in jobs or groups.get(job) != group or split not in PARTITIONS:
            raise PipelineError("Job assignments contain a repeated or inconsistent job.")
        if group_splits.setdefault(group, split) != split:
            raise PipelineError("A normalized job group occurs in more than one partition.")
        jobs[job] = split
        split_jobs[split].append(job)
    if jobs.keys() != groups.keys() or any(not ids for ids in split_jobs.values()):
        raise PipelineError("Assignments must cover all jobs and all three partitions.")
    return {split: tuple(sorted(ids)) for split, ids in split_jobs.items()}


def read_pairs(
    table: pa.Table,
    assignments: dict[str, str],
    resume_ids: set[str],
    split: str | None = None,
) -> set[tuple[str, str]]:
    if not table.schema.equals(PAIR_FIELDS, check_metadata=False):
        raise PipelineError("Unexpected positive-pair schema.")
    pairs = set()
    for row in table.to_pylist():
        job, resume, partition = row["job_id"], row["resume_id"], row["split"]
        if (
            row["relevance_label"] != 1
            or row["judgment_status"] != "positive"
            or (row["source"] != SOURCE)
        ):
            raise PipelineError("The retrieval input must contain only documented positive pairs.")
        if (
            assignments.get(job) != partition
            or resume not in resume_ids
            or (split is not None and partition != split)
            or (job, resume) in pairs
        ):
            raise PipelineError("A pair is repeated, orphaned, or assigned to the wrong split.")
        pairs.add((job, resume))
    return pairs


def check_stats(
    groups: dict[str, str],
    jobs_by_split: dict,
    pairs_by_split: dict,
    manifest: dict,
) -> dict:
    job_sets = {part: set(jobs) for part, jobs in jobs_by_split.items()}
    group_sets = {part: {groups[job] for job in jobs} for part, jobs in job_sets.items()}
    resume_sets = {part: {resume for _, resume in pairs} for part, pairs in pairs_by_split.items()}
    stats = {
        "job_id_overlap": overlapping_ids(job_sets),
        "job_content_overlap": overlapping_ids(group_sets),
        "resume_overlap": overlapping_ids(resume_sets),
        "counts": {
            part: {
                "jobs": len(job_sets[part]),
                "job_groups": len(group_sets[part]),
                "positive_pairs": len(pairs_by_split[part]),
                "unique_resumes": len(resume_sets[part]),
                "jobs_with_positives": len({job for job, _ in pairs_by_split[part]}),
            }
            for part in PARTITIONS
        },
    }
    for key in ("job_id_overlap", "job_content_overlap", "resume_overlap"):
        if stats[key] != manifest[key]:
            raise PipelineError(f"Recomputed {key} differs from the split manifest.")
    for part, counts in stats["counts"].items():
        if any(value != manifest["counts"][part][name] for name, value in counts.items()):
            raise PipelineError(f"Recomputed {part} counts differ from the split manifest.")
    return stats


def read_records(table: pa.Table, kind: str, dictionary: Dictionary) -> dict[str, Record]:
    records = {}
    columns = {
        "resume": (("skills", "skill_ids"),),
        "job": (
            ("must_have_skills", "must_have_skill_ids"),
            ("nice_to_have_skills", "nice_to_have_skill_ids"),
        ),
    }[kind]
    for row in table.to_pylist():
        record = represent(row, kind)
        if record.id in records:
            raise PipelineError(f"Repeated {kind} identifier.")
        for field, id_field in columns:
            resolved = dictionary.resolve(record.original[field])
            if resolved.unknown or resolved.ids != set(row[id_field]):
                raise PipelineError(
                    f"Processed canonical IDs disagree with the vocabulary ({kind})."
                )
        records[record.id] = record
    return records


def schema(table: pa.Table) -> list[dict]:
    return [
        {"column": field.name, "type": str(field.type), "nullable": field.nullable}
        for field in table.schema
    ]


def load_dataset(config: MatchingConfig, root: Path = ROOT) -> Dataset:
    manifest_path = within(root, root / config.dataset_manifest)
    manifest = read_json(manifest_path)
    catalog = manifest["artifacts"]
    split_path = verify_artifact(root, catalog["split_manifest"])
    split_manifest = read_json(split_path)
    if (
        split_manifest["random_seed"] != config.designated_seed
        or manifest["random_seed"] != config.designated_seed
        or split_manifest["source"] != manifest["source"]
    ):
        raise PipelineError("Dataset provenance or split seed differs from the experiment.")
    split_entries = ("job_assignments", "positive_pairs", *SPLIT_KEYS)
    if any(catalog[key] != split_manifest["artifacts"][key] for key in split_entries):
        raise PipelineError("Dataset and split manifests disagree on split artifacts.")
    tables = {key: pq.read_table(verify_artifact(root, catalog[key])) for key in TABLES}
    for name, table in tables.items():
        declared = [
            {**field, "type": field["type"].replace("list<item:", "list<element:")}
            for field in catalog[name]["schema"]
        ]
        if schema(table) != declared:
            raise PipelineError(f"Arrow schema mismatch for {name}.")
    dictionary = Dictionary.load(verify_artifact(root, catalog["skills"]))
    resume_map = read_records(tables["resumes"], "resume", dictionary)
    jobs = read_records(tables["jobs"], "job", dictionary)
    texts = TextSettings(**manifest["transformation_configuration"]["text"])
    groups = {}
    for row in tables["jobs"].select(["job_id", "description", "job_content_group"]).to_pylist():
        group = content_hash(comparison_key(row["description"], texts))
        if group != row["job_content_group"]:
            raise PipelineError(
                "Recomputed normalized description hash differs from its job group."
            )
        groups[row["job_id"]] = group

    by_split = audit_assignments(tables["job_assignments"], groups)
    assignments = {job: part for part, ids in by_split.items() for job in ids}
    resume_ids = set(resume_map)
    full = read_pairs(tables["positive_pairs"], assignments, resume_ids)
    splits = {
        part: read_pairs(tables[f"{part}_split"], assignments, resume_ids, part)
        for part in PARTITIONS
    }
    if set.union(*splits.values()) != full or sum(map(len, splits.values())) != len(full):
        raise PipelineError("The partitions do not reproduce the positive-pair union.")

    relevant = defaultdict(set)
    for job, resume in full:
        relevant[job].add(resume)
    stats = check_stats(groups, by_split, splits, split_manifest)
    stats["schemas"] = {key: schema(table) for key, table in tables.items()}
    stats["rows"] = {key: table.num_rows for key, table in tables.items()}
    stats["skill_vocabulary_rows"] = len(dictionary.names)
    stats["distinct_groups"] = len(set(groups.values()))
    stats["duplicate_job_description_groups"] = sum(
        size > 1 for size in Counter(groups.values()).values()
    )
    stats["same_content_extra_records"] = {
        name: len(records) - len({content_hash(row.original) for row in records.values()})
        for name, records in (("resumes", resume_map), ("jobs", jobs))
    }
    stats["exact_positive_pairs"] = len(full)
    stats["source_skill_rule_audit"] = {
        "note": "Required skill coverage in documented positive pairs",
        "below_60_percent": sum(
            count * 5 < 3 * total
            for count, total in required_coverage_counts(resume_map, jobs, full)
        ),
    }
    provenance = {
        "dataset_manifest_sha256": digest(manifest_path),
        "split_manifest_sha256": digest(split_path),
        "dataset_source": manifest["source"],
        "input_sha256": {name: catalog[name]["sha256"] for name in (*TABLES, "skills")},
        "split_seed": split_manifest["random_seed"],
    }
    return Dataset(
        [resume_map[id_] for id_ in sorted(resume_map)],
        jobs,
        dictionary,
        by_split,
        {job: frozenset(relevant[job]) for job in jobs},
        groups,
        provenance,
        stats,
    )


def required_coverage_counts(resumes: dict, jobs: dict, pairs: set) -> Iterator[tuple[int, int]]:
    """Measure the source relationship structure independently of retrieval."""
    resume_keys = {
        key: {comparison_key(skill, TextSettings()) for skill in r.fields["skills"]}
        for key, r in resumes.items()
    }
    job_keys = {
        key: {comparison_key(skill, TextSettings()) for skill in r.fields["must_have_skills"]}
        for key, r in jobs.items()
    }
    for job, resume in pairs:
        required = job_keys[job]
        if required:
            yield len(required & resume_keys[resume]), len(required)
