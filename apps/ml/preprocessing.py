"""Materialize normalized texts, content groups, and positive-pair records."""

from collections import Counter, defaultdict
from dataclasses import dataclass

import pyarrow as pa

from apps.ml.artifacts import content_hash
from apps.ml.ingestion import IDS, STRINGS, LoadedTable
from apps.ml.settings import PipelineError, Settings
from apps.ml.skills import Vocabulary, build_vocabulary
from apps.ml.text import clean_text, comparison_key

TEXT_FIELDS = {
    "resumes": ("role", "seniority", "industry", "education", "summary", "experience_bullets"),
    "jobs": (
        "job_title",
        "seniority",
        "industry",
        "description",
        "responsibilities",
        "requirements",
    ),
}
SKILL_FIELDS = {"resumes": ("skills",), "jobs": ("must_have_skills", "nice_to_have_skills")}
PAIR_SCHEMA = pa.schema(
    [
        ("job_id", pa.string(), False),
        ("resume_id", pa.string(), False),
        ("relevance_label", pa.int8(), False),
        ("source", pa.string(), False),
        ("judgment_status", pa.string(), False),
    ]
)
SOURCE = "original_dataset"


@dataclass(frozen=True)
class Processed:
    resumes: pa.Table
    jobs: pa.Table
    positives: pa.Table
    vocabulary: Vocabulary
    duplicates: dict
    statistics: dict


def normalize_fields(
    role: str,
    loaded: LoadedTable,
    vocabulary: Vocabulary,
    settings: Settings,
) -> pa.Table:
    new_fields = {}
    for name in TEXT_FIELDS[role]:
        value_type = loaded.schema.field(name).type
        new_fields[name + "_normalized"] = (
            STRINGS
            if (pa.types.is_list(value_type) or pa.types.is_large_list(value_type))
            else pa.string()
        )
    for name in SKILL_FIELDS[role]:
        new_fields[name + "_normalized"] = STRINGS
        id_name = "skill_ids" if name == "skills" else name.removesuffix("_skills") + "_skill_ids"
        new_fields[id_name] = STRINGS
    if role == "jobs":
        new_fields["job_content_group"] = pa.string()
    if new_fields.keys() & set(loaded.schema.names):
        raise PipelineError(f"Normalized fields would overwrite original fields in {role}.")
    normalized = []
    for row in loaded.rows:
        changes = {}
        for name in TEXT_FIELDS[role]:
            value = row[name]
            changes[name + "_normalized"] = (
                [clean_text(item, settings.text) for item in value]
                if isinstance(value, list)
                else clean_text(value, settings.text)
            )
        for name in SKILL_FIELDS[role]:
            skills, ids = vocabulary.normalize_list(row[name], settings)
            changes[name + "_normalized"] = skills
            id_name = (
                "skill_ids" if name == "skills" else name.removesuffix("_skills") + "_skill_ids"
            )
            changes[id_name] = ids
        if role == "jobs":
            changes["job_content_group"] = content_hash(
                comparison_key(row["description"], settings.text)
            )
        normalized.append(row | changes)
    return pa.Table.from_pylist(
        normalized,
        schema=pa.schema(
            [*loaded.schema, *[pa.field(name, dtype) for name, dtype in new_fields.items()]]
        ),
    )


def positive_pairs(matches: LoadedTable) -> pa.Table:
    return pa.Table.from_pylist(
        [
            {
                "job_id": match["job_id"],
                "resume_id": resume,
                "relevance_label": 1,
                "source": SOURCE,
                "judgment_status": "positive",
            }
            for match in sorted(matches.rows, key=lambda row: row["job_id"])
            for resume in match["relevant_resume_ids"]
        ],
        schema=PAIR_SCHEMA,
    )


def grouped_duplicates(source: dict[str, str], kind: str) -> dict:
    groups = defaultdict(list)
    for identifier, fingerprint in source.items():
        groups[fingerprint].append(identifier)
    duplicate_groups = [
        {"type": kind, "sha256": fingerprint, "identifiers": sorted(ids)}
        for fingerprint, ids in sorted(groups.items())
        if len(ids) > 1
    ]
    return {
        "distinct_groups": len(groups),
        "duplicate_groups": len(duplicate_groups),
        "extra_records": sum(len(group["identifiers"]) - 1 for group in duplicate_groups),
        "largest_group": max(map(len, groups.values()), default=0),
        "groups": duplicate_groups,
    }


def duplicate_report(tables, jobs, validation, settings):
    result = {
        "exact_rows": {
            role: entry["exact_row_groups"] for role, entry in validation["tables"].items()
        },
        "positive_pairs": validation["relationships"]["duplicate_pairs"],
        "job_description_groups": grouped_duplicates(
            dict(
                zip(
                    jobs["job_id"].to_pylist(),
                    jobs["job_content_group"].to_pylist(),
                    strict=True,
                )
            ),
            "normalized_job_description",
        ),
    }
    if settings.report_content_duplicates:
        result["exact_content_different_id"] = {
            role: grouped_duplicates(
                {
                    row[IDS[role]]: content_hash(
                        {key: value for key, value in row.items() if key != IDS[role]}
                    )
                    for row in tables[role].rows
                },
                "exact_content_different_id",
            )
            for role in ("resumes", "jobs")
        }
    return result


def statistics(tables, vocabulary: Vocabulary) -> dict:
    resumes = tables["resumes"].rows
    jobs = tables["jobs"].rows
    experience = Counter(
        row["years_experience"] for row in resumes if row["years_experience"] is not None
    )
    years = sum(experience.values())
    return {
        "resume_rows": len(resumes),
        "job_rows": len(jobs),
        "experience_years": dict(sorted(experience.items())),
        "experience_mean": sum(age * count for age, count in experience.items()) / years
        if years
        else None,
        "resume_roles": len({row["role"] for row in resumes}),
        "job_titles": len({row["job_title"] for row in jobs}),
        "resume_seniority": dict(sorted(Counter(row["seniority"] for row in resumes).items())),
        "job_seniority": dict(sorted(Counter(row["seniority"] for row in jobs).items())),
        "distinct_experience_bullet_lists": len(
            {content_hash(row["experience_bullets"]) for row in resumes}
        ),
        "distinct_responsibility_lists": len(
            {content_hash(row["responsibilities"]) for row in jobs}
        ),
        "distinct_requirement_lists": len({content_hash(row["requirements"]) for row in jobs}),
        "raw_distinct_skills": vocabulary.raw_distinct_counts,
        "canonical_skills": len(vocabulary.rows),
        "reviewed_alias_count": len(vocabulary.aliases),
        "skill_distributions": {
            key: {
                "occurrences": sum(row[key] for row in vocabulary.rows),
                "distinct": sum(row[key] > 0 for row in vocabulary.rows),
            }
            for key in ("resume_frequency", "required_frequency", "optional_frequency")
        },
    }


def preprocess(tables: dict[str, LoadedTable], validation: dict, settings: Settings) -> Processed:
    if validation["status"] != "valid":
        raise PipelineError("Preprocessing requires a valid input snapshot.")
    vocabulary = build_vocabulary(tables, settings)
    resumes = normalize_fields("resumes", tables["resumes"], vocabulary, settings)
    jobs = normalize_fields("jobs", tables["jobs"], vocabulary, settings)
    positives = positive_pairs(tables["matches"])
    if positives.num_rows != validation["relationships"]["valid_unique_pairs"]:
        raise PipelineError("Positive-pair output did not match the validated relationships.")
    return Processed(
        resumes,
        jobs,
        positives,
        vocabulary,
        duplicate_report(tables, jobs, validation, settings),
        statistics(tables, vocabulary),
    )
