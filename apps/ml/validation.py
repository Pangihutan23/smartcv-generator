"""Validate table content and positive relationships with record-level diagnostics."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations

import pyarrow as pa

from apps.ml.artifacts import content_hash
from apps.ml.ingestion import IDS, SCHEMAS, LoadedTable, SourceBundle
from apps.ml.settings import ROLES, Settings
from apps.ml.text import clean_text, comparison_key

REQUIRED = {
    "resumes": {"resume_id", "role", "seniority", "skills"},
    "jobs": {"job_id", "job_title", "seniority", "description", "must_have_skills"},
    "matches": {"job_id", "relevant_resume_ids"},
}
SKILL_LISTS = {"skills", "must_have_skills", "nice_to_have_skills"}


@dataclass
class Findings:
    issues: list[dict] = field(default_factory=list)

    def add(
        self,
        code: str,
        table: str,
        *,
        row: int | None = None,
        record_id: str | None = None,
        column: str | None = None,
        reference: str | None = None,
        index: int | None = None,
        severity: str = "error",
    ) -> None:
        fields = {
            "row": row,
            "record_id": record_id,
            "column": column,
            "reference": reference,
            "index": index,
        }
        self.issues.append(
            {
                "code": code,
                "severity": severity,
                "table": table,
                **{name: value for name, value in fields.items() if value is not None},
            }
        )


def id_pattern(role: str, settings: Settings) -> re.Pattern:
    return settings.resume_id_pattern if role == "resumes" else settings.job_id_pattern


def validate_rows(role: str, table: LoadedTable, settings: Settings, findings: Findings) -> dict:
    key = IDS[role]
    pattern = id_pattern(role, settings)
    if not table.rows:
        findings.add("empty_table", role)
    seen = set()
    members = defaultdict(list)
    lists = {
        field.name: {
            "null_lists": 0,
            "empty_lists": 0,
            "null_items": 0,
            "empty_items": 0,
            "min_length": None,
            "max_length": None,
        }
        for field in SCHEMAS[role]
        if pa.types.is_list(field.type)
    }
    for row_number, row in enumerate(table.rows, start=1):
        identifier = row[key]
        where = {"row": row_number, "record_id": identifier}
        if not isinstance(identifier, str) or not identifier.strip():
            findings.add("missing_id", role, column=key, **where)
        else:
            if not pattern.fullmatch(identifier):
                findings.add("invalid_id", role, column=key, **where)
            if identifier in seen:
                findings.add("duplicate_id", role, column=key, **where)
            seen.add(identifier)
        members[content_hash(row)].append({"row": row_number, "id": identifier})
        for column in sorted(REQUIRED[role] - {key}):
            value = row[column]
            if value is None or (isinstance(value, str) and not clean_text(value, settings.text)):
                findings.add("missing_required_value", role, column=column, **where)
        if role == "resumes":
            years = row["years_experience"]
            if years is not None and not 0 <= years <= settings.max_years_experience:
                findings.add("invalid_years_experience", role, column="years_experience", **where)
        for column, stats in lists.items():
            check_list(row[column], role, column, stats, findings, where, settings)
    exact = [
        {"type": "exact_row", "sha256": sha256, "records": records}
        for sha256, records in sorted(members.items())
        if len(records) > 1
    ]
    return {
        **table.inspection,
        "id_column": key,
        "unique_ids": len(seen),
        "lists": lists,
        "duplicate_rows": sum(len(group["records"]) - 1 for group in exact),
        "exact_row_groups": exact,
    }


def check_list(value, role, column, stats, findings, where, settings):
    if value is None:
        stats["null_lists"] += 1
        return
    size = len(value)
    minimum = stats["min_length"]
    stats["min_length"] = size if minimum is None else min(size, minimum)
    stats["max_length"] = max(size, stats["max_length"] or 0)
    if not value:
        stats["empty_lists"] += 1
        if column in REQUIRED[role]:
            findings.add("empty_required_list", role, column=column, **where)
    keys = set()
    for index, item in enumerate(value, start=1):
        if item is None:
            stats["null_items"] += 1
            findings.add("null_list_item", role, column=column, index=index, **where)
            continue
        normalized = comparison_key(item, settings.text)
        if not normalized:
            stats["empty_items"] += 1
            findings.add("empty_list_item", role, column=column, index=index, **where)
        if column in SKILL_LISTS and normalized in keys:
            findings.add(
                "duplicate_normalized_skill",
                role,
                column=column,
                index=index,
                severity="warning",
                **where,
            )
        keys.add(normalized)


def validate_matches(
    tables: dict[str, LoadedTable], settings: Settings, findings: Findings
) -> dict:
    jobs = {row["job_id"] for row in tables["jobs"].rows if row["job_id"]}
    resumes = {row["resume_id"] for row in tables["resumes"].rows if row["resume_id"]}
    matched_jobs = set()
    pairs = Counter()
    positive_per_job = Counter(dict.fromkeys(jobs, 0))
    duplicate_pairs = []
    for row_number, row in enumerate(tables["matches"].rows, start=1):
        job = row["job_id"]
        where = {"row": row_number, "record_id": job}
        if job not in jobs:
            findings.add("orphan_job", "matches", column="job_id", **where)
        else:
            matched_jobs.add(job)
        for index, resume in enumerate(row["relevant_resume_ids"] or (), start=1):
            if resume is None or not resume.strip():
                continue
            context = {
                "column": "relevant_resume_ids",
                "reference": resume,
                "index": index,
                **where,
            }
            if not settings.resume_id_pattern.fullmatch(resume):
                findings.add("invalid_resume_reference", "matches", **context)
            if resume not in resumes:
                findings.add("orphan_resume", "matches", **context)
            pair = (job, resume)
            pairs[pair] += 1
            if pairs[pair] > 1:
                findings.add("duplicate_positive_pair", "matches", **context)
            elif job in jobs and resume in resumes:
                positive_per_job[job] += 1
    for (job, resume), count in pairs.items():
        if count > 1:
            duplicate_pairs.append(
                {
                    "job_id": job,
                    "resume_id": resume,
                    "occurrences": count,
                    "sha256": content_hash([job, resume]),
                    "type": "duplicate_positive_pair",
                }
            )
    for job in sorted(jobs - matched_jobs):
        findings.add("job_without_match_record", "jobs", record_id=job, severity="warning")
    referenced = {resume for job, resume in pairs if job in jobs and resume in resumes}
    return {
        "reference_count": sum(pairs.values()),
        "unique_pairs": len(pairs),
        "valid_unique_pairs": sum(positive_per_job.values()),
        "duplicate_pairs": duplicate_pairs,
        "jobs_without_match_record": len(jobs - matched_jobs),
        "unique_resumes_referenced": len(referenced),
        "unreferenced_resumes": len(resumes - referenced),
        "positives_per_job_distribution": dict(sorted(Counter(positive_per_job.values()).items())),
    }


def validation_report(
    tables: dict[str, LoadedTable],
    bundle: SourceBundle,
    settings: Settings,
) -> dict:
    findings = Findings()
    per_table = {role: validate_rows(role, tables[role], settings, findings) for role in ROLES}
    relationships = validate_matches(tables, settings, findings)
    counts = Counter(item["code"] for item in findings.issues)
    errors = sum(item["severity"] == "error" for item in findings.issues)
    return {
        "status": "invalid" if errors else "valid",
        "errors": errors,
        "warnings": len(findings.issues) - errors,
        "issue_counts": dict(sorted(counts.items())),
        "issues": findings.issues,
        "source": bundle.provenance,
        "files": bundle.files,
        "tables": per_table,
        "relationships": relationships,
        "excluded_records": [],
    }


def overlapping_ids(subsets: dict[str, set]) -> dict[str, int]:
    overlaps = {
        f"{left}__{right}": len(subsets[left] & subsets[right])
        for left, right in combinations(subsets, 2)
    }
    return {**overlaps, "all_three": len(set.intersection(*subsets.values()))}
