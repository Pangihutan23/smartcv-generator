"""Canonical skill identities, overlap scoring and sparse retrieval."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

from apps.ml.artifacts import read_csv
from apps.ml.settings import PipelineError, TextSettings
from apps.ml.text import comparison_key

from .representation import Record

TEXT = TextSettings()


@dataclass(frozen=True)
class Dictionary:
    aliases: dict[str, str]
    names: dict[str, str]

    @classmethod
    def load(cls, path: Path) -> "Dictionary":
        columns = {"skill_id", "canonical_name", "normalized_name", "original_variants"}
        rows = read_csv(path, columns)
        aliases, names = {}, {}
        try:
            for row in rows:
                skill = row["skill_id"]
                if not skill or not row["canonical_name"] or skill in names:
                    raise ValueError("Empty or repeated canonical skill ID.")
                names[skill] = row["canonical_name"]
                variants = json.loads(row["original_variants"])
                if not isinstance(variants, list) or not all(isinstance(v, str) for v in variants):
                    raise ValueError("Invalid skill original_variants.")
                for value in [row["normalized_name"], row["canonical_name"], *variants]:
                    key = comparison_key(value, TEXT)
                    if key and aliases.setdefault(key, skill) != skill:
                        raise ValueError("Ambiguous canonical skill alias.")
            if not names:
                raise ValueError("Empty canonical skill dictionary.")
        except (ValueError, TypeError) as error:
            raise PipelineError(f"Invalid matching skill vocabulary: {error}") from error
        return cls(aliases, names)

    def resolve(self, values: tuple[str, ...] | list[str] | None) -> "Skills":
        known, unknown = set(), {}
        for value in values or ():
            if value is None or not (key := comparison_key(value, TEXT)):
                continue
            if skill := self.aliases.get(key):
                known.add(skill)
            else:
                unknown.setdefault(key, value)
        return Skills(frozenset(known), unknown)


@dataclass(frozen=True)
class Skills:
    ids: frozenset[str]
    unknown: dict[str, str]

    def __len__(self) -> int:
        return len(self.ids) + len(self.unknown)


@dataclass(frozen=True)
class JobSkills:
    required: Skills
    optional: Skills

    @classmethod
    def from_record(cls, record: Record, dictionary: Dictionary) -> "JobSkills":
        return cls(
            dictionary.resolve(record.original.get("must_have_skills")),
            dictionary.resolve(record.original.get("nice_to_have_skills")),
        )


@dataclass(frozen=True)
class Coverage:
    matched_required: tuple[str, ...]
    missing_required: tuple[str, ...]
    matched_optional: tuple[str, ...]
    missing_optional: tuple[str, ...]
    total_matching: int
    jaccard: float | None
    required_coverage: float | None
    optional_coverage: float | None
    score: float | None

    @property
    def matched(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(self.matched_required + self.matched_optional))


def available_weights(job: JobSkills, required: float, optional: float) -> tuple[float, float]:
    active = required * bool(len(job.required)), optional * bool(len(job.optional))
    total = sum(active)
    return (active[0] / total, active[1] / total) if total else (0, 0)


def calculate_skill_coverage(
    resume: Skills,
    job: JobSkills,
    dictionary: Dictionary,
    required_weight: float = 0.8,
    optional_weight: float = 0.2,
) -> Coverage:
    req, opt = resume.ids & job.required.ids, resume.ids & job.optional.ids
    req_score = len(req) / len(job.required) if len(job.required) else None
    opt_score = len(opt) / len(job.optional) if len(job.optional) else None
    w_req, w_opt = available_weights(job, required_weight, optional_weight)
    score = w_req * (req_score or 0) + w_opt * (opt_score or 0) if w_req or w_opt else None
    union = (
        len(resume.ids | job.required.ids | job.optional.ids)
        + len(resume.unknown)
        + len(job.required.unknown.keys() | job.optional.unknown.keys())
    )

    def names(ids: frozenset[str], unknown=()) -> tuple[str, ...]:
        return tuple(
            sorted([*(dictionary.names[item] for item in ids), *unknown], key=str.casefold)
        )

    return Coverage(
        names(req),
        names(job.required.ids - req, job.required.unknown.values()),
        names(opt),
        names(job.optional.ids - opt, job.optional.unknown.values()),
        len(req | opt),
        len(req | opt) / union if union else None,
        req_score,
        opt_score,
        score,
    )


class SkillIndex:
    def __init__(self, resumes: list[Record], dictionary: Dictionary):
        self.dictionary = dictionary
        self.positions = {skill: i for i, skill in enumerate(sorted(dictionary.names))}
        self.skills = [dictionary.resolve(rec.original.get("skills")) for rec in resumes]
        self.matrix = self.encode(self.skills)

    def encode(self, sets: list[Skills]) -> csr_matrix:
        indices, offsets = [], [0]
        for skills in sets:
            indices.extend(sorted(self.positions[key] for key in skills.ids))
            offsets.append(len(indices))
        return csr_matrix(
            (np.ones(len(indices), dtype=np.float64), indices, offsets),
            shape=(len(sets), len(self.positions)),
        )

    def scores(self, jobs: list[Record], required: float, optional: float) -> np.ndarray:
        requirements = [JobSkills.from_record(job, self.dictionary) for job in jobs]
        req_sets = [job.required for job in requirements]
        opt_sets = [job.optional for job in requirements]
        req = (self.encode(req_sets) @ self.matrix.T).toarray()
        opt = (self.encode(opt_sets) @ self.matrix.T).toarray()
        weights = [available_weights(job, required, optional) for job in requirements]
        for i, (w_req, w_opt) in enumerate(weights):
            if w_req or w_opt:
                # Divide before weighting, matching the explainable scalar score exactly.
                req[i] /= len(req_sets[i]) or 1
                opt[i] /= len(opt_sets[i]) or 1
                req[i] = w_req * req[i] + w_opt * opt[i]
            else:
                req[i] = -np.inf
        return req
