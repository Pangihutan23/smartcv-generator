"""Available-component normalization, scoring, and grouped rank fusion."""

import re
from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from apps.ml.matching.ranking import order_scores, rank_values
from apps.ml.matching.representation import Record
from apps.ml.settings import TextSettings
from apps.ml.text import comparison_key

YEARS_RANGE = re.compile(
    r"(?i)\b(\d{1,2})\s*(?:[-–—]|to|sampai)\s*(\d{1,2})\s*"
    r"(?:years?(?:\s+of)?\s+(?:work\s+)?experience|tahun\s+pengalaman)\b"
)
YEARS_MINIMUM = re.compile(
    r"(?i)\b(?:at least|minimum(?: of)?|minimal|minimum|setidaknya)\s+(\d{1,2})\s*"
    r"(?:years?(?:\s+of)?\s+(?:work\s+)?experience|tahun\s+pengalaman)\b"
    r"|\b(\d{1,2})\s*\+\s*(?:years?(?:\s+of)?\s+(?:work\s+)?experience|tahun\s+pengalaman)\b"
)


@dataclass(frozen=True)
class ExperienceRequirement:
    minimum: int
    maximum: int | None
    evidence: str


def experience_requirement(job: Record) -> ExperienceRequirement | None:
    text = "\n".join(job.fields["description"] + job.fields["requirements"])
    found: dict[tuple, str] = {}
    for match in YEARS_RANGE.finditer(text):
        low, high = map(int, match.groups())
        if low <= high <= 80:
            found[low, high] = match.group()
    for match in YEARS_MINIMUM.finditer(text):
        low = int(match[1] or match[2])
        if low <= 80:
            found[low, None] = match.group()
    if len(found) != 1:
        return None
    (minimum, maximum), evidence = next(iter(found.items()))
    return ExperienceRequirement(minimum, maximum, evidence)


def category_values(records: list[Record], field: str) -> np.ndarray:
    return np.array(
        [comparison_key(" ".join(record.fields[field]), TextSettings()) for record in records]
    )


class StructuredIndex:
    def __init__(self, resumes: list[Record]):
        self.categorical = {
            name: category_values(resumes, name) for name in ("seniority", "industry", "role")
        }
        self.years = np.array(
            [
                row.original["years_experience"]
                if row.original["years_experience"] is not None
                else np.nan
                for row in resumes
            ],
            dtype=np.float32,
        )

    def fields(self, jobs: list[Record]) -> dict[str, np.ndarray]:
        fields = {}
        for name, candidates in self.categorical.items():
            query = category_values(jobs, "job_title" if name == "role" else name)
            value = (query[:, None] == candidates[None, :]).astype(np.float32)
            value[(query[:, None] == "") | (candidates[None, :] == "")] = np.nan
            fields[name] = value
        years = np.full((len(jobs), len(self.years)), np.nan, dtype=np.float32)
        for index, job in enumerate(jobs):
            requirement = experience_requirement(job)
            if requirement:
                valid = self.years >= requirement.minimum
                if requirement.maximum is not None:
                    valid &= self.years <= requirement.maximum
                years[index] = np.where(np.isfinite(self.years), valid, np.nan)
        fields["years"] = years
        return fields


def weighted_score(components: dict[str, np.ndarray], weights: dict[str, float]) -> np.ndarray:
    size = next(iter(components.values())).shape
    scores = np.zeros(size, dtype=np.float32)
    available = np.zeros(size, dtype=np.float32)
    for key, weight in weights.items():
        if weight:
            values = components[key]
            valid = np.isfinite(values)
            scores += np.where(valid, values * weight, 0)
            available += valid * weight
    return np.divide(
        scores,
        available,
        out=np.full_like(scores, np.nan),
        where=available > 0,
    )


def normalize_scores(values: np.ndarray, method: str) -> np.ndarray:
    valid = np.isfinite(values)
    if method == "rank":
        order = rankdata(
            np.where(valid, values, np.nan), method="average", axis=1, nan_policy="omit"
        )
        count = valid.sum(axis=1, keepdims=True)
        ranks = (order - 1) / np.maximum(count - 1, 1)
        return np.where(valid, np.where(count <= 1, 0.5, ranks), np.nan).astype(np.float32)
    if method != "minmax":
        raise ValueError("Unknown hybrid normalization.")
    low = np.min(values, axis=1, where=valid, initial=np.inf, keepdims=True)
    high = np.max(values, axis=1, where=valid, initial=-np.inf, keepdims=True)
    spread = high - low
    scalable = valid & (spread > 1e-7)
    result = np.full(values.shape, 0.5, dtype=np.float32)
    np.subtract(values, low, out=result, where=scalable)
    np.divide(result, spread, out=result, where=scalable)
    result[~valid] = np.nan
    return result


def reciprocal_signals(values: np.ndarray, k: int) -> np.ndarray:
    finite = np.isfinite(values)
    ranks = rank_values(order_scores(np.where(finite, values, -np.inf)))
    return np.where(finite, 1 / (k + ranks), 0.0)


def rank_fusion(channels: dict[str, np.ndarray], names: tuple[str, ...], k: int) -> np.ndarray:
    scores = sum(reciprocal_signals(channels[name], k) for name in names)
    valid = np.logical_or.reduce([np.isfinite(channels[name]) for name in names])
    return np.where(valid, scores, np.nan)
