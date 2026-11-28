"""Explainable matching on caller-provided, authorized CV records."""

import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from apps.ml.artifacts import read_json, verify_artifact
from apps.ml.matching.representation import Record, represent
from apps.ml.matching.service import Models
from apps.ml.matching.skills import Dictionary, JobSkills, calculate_skill_coverage
from apps.ml.resume_parsing.skills import UNSUPPORTED, boundary
from apps.ml.settings import TextSettings
from apps.ml.text import comparison_key

from .config import OUTPUT, HybridConfig
from .registry import load_lexical, load_version
from .scoring import StructuredIndex, experience_requirement, weighted_score
from .semantic import Encoder, LocalEncoder, available_cosine, encode_records, field_cosines

SECTION_TAGS = {
    "required": (
        "required skills",
        "requirements",
        "required qualifications",
        "persyaratan",
        "persyaratan wajib",
        "keahlian wajib",
        "kualifikasi wajib",
        "must have",
    ),
    "optional": (
        "optional skills",
        "preferred qualifications",
        "preferred skills",
        "nice to have",
        "nilai tambah",
        "keahlian opsional",
        "kualifikasi tambahan",
    ),
    "responsibility": ("responsibilities", "duties", "tanggung jawab", "tugas"),
}
TECH_SECTIONS = {tag: group for group, tags in SECTION_TAGS.items() for tag in tags}
JOB_ATTRIBUTES = {
    "seniority": "seniority",
    "senioritas": "seniority",
    "industry": "industry",
    "industri": "industry",
}
NEGATED = re.compile(
    r"(?i)\b(?:no .{0,80} required|not required|tidak wajib|tidak diperlukan|tanpa)\b"
)


@dataclass(frozen=True)
class Evidence:
    section: str
    item_id: str
    quote: str
    skill: str | None = None


@dataclass(frozen=True)
class Candidate:
    name: str
    record: Record
    experience: tuple[Evidence, ...]
    skills: tuple[Evidence, ...]


@dataclass(frozen=True)
class JobDraft:
    record: Record
    manual_required: tuple[str, ...]
    manual_optional: tuple[str, ...]
    automatic_required: tuple[str, ...]
    automatic_optional: tuple[str, ...]


def key(text: str) -> str:
    return comparison_key(text, TextSettings())


def unique_names(names) -> tuple[str, ...]:
    distinct = {}
    for name in names:
        if name.strip():
            distinct.setdefault(key(name), name.strip())
    return tuple(distinct.values())


def section_heading(line: str) -> tuple[str | None, str]:
    label, _, body = line.partition(":")
    tag = TECH_SECTIONS.get(key(label).replace("-", " ").strip())
    return tag, body.strip()


def automatic_skills(lines: list[str], dictionary: Dictionary) -> tuple[str, ...]:
    names = sorted(dictionary.aliases, key=lambda value: (-len(value), value))
    matcher = re.compile("|".join(map(boundary, names)), re.IGNORECASE)
    result = []
    for line in lines:
        if UNSUPPORTED.search(line) or NEGATED.search(line):
            continue
        for match in matcher.finditer(line):
            alias = key(match.group())
            identifier = dictionary.aliases.get(alias)
            if identifier and (
                len(alias) > 2 or alias in {"c#", "r"} and key(line.strip("-• ")) == alias
            ):
                result.append(dictionary.names[identifier])
    return unique_names(result)


def make_job(
    title: str,
    description: str,
    required: tuple[str, ...],
    optional: tuple[str, ...],
    dictionary: Dictionary,
) -> JobDraft:
    sections: dict[str, list[str]] = {
        "description": [],
        "required": [],
        "optional": [],
        "responsibility": [],
    }
    current = "description"
    attributes: dict[str, dict[str, str]] = {}
    for line in description.splitlines():
        stripped = line.strip()
        if not stripped:
            current = "description"
            continue
        attr, separator, value = stripped.partition(":")
        field = JOB_ATTRIBUTES.get(key(attr))
        if separator and field and 0 < len(value.strip()) <= 120:
            attributes.setdefault(field, {})[key(value)] = value.strip()
            continue
        tag, rest = section_heading(stripped)
        if tag:
            current = tag
            if rest:
                sections[tag].append(rest)
        else:
            current = "description" if re.fullmatch(r"[^.!?]{2,50}:", stripped) else current
            sections[current].append(stripped)
    manual_required = unique_names(required)
    manual_optional = unique_names(optional)
    all_manual = {key(name) for name in (*manual_required, *manual_optional)}
    auto_required = tuple(
        name
        for name in automatic_skills(sections["required"], dictionary)
        if key(name) not in all_manual
    )
    mandatory = {key(name) for name in (*manual_required, *auto_required)}
    auto_optional = tuple(
        name
        for name in automatic_skills(sections["optional"], dictionary)
        if key(name) not in all_manual | mandatory
    )
    manual_optional = tuple(name for name in manual_optional if key(name) not in mandatory)
    explicit = {
        field: next(iter(values.values()))
        for field, values in attributes.items()
        if len(values) == 1
    }
    row = represent(
        {
            **explicit,
            "job_id": "submitted-job",
            "job_title": title,
            "description": "\n".join(sections["description"]),
            "requirements": sections["required"],
            "responsibilities": sections["responsibility"],
            "must_have_skills": (*manual_required, *auto_required),
            "nice_to_have_skills": (*manual_optional, *auto_optional),
        },
        "job",
    )
    return JobDraft(row, manual_required, manual_optional, auto_required, auto_optional)


def number(values: np.ndarray, i: int) -> float | None:
    value = float(values[0, i])
    return value if np.isfinite(value) else None


class HybridService:
    def __init__(self, encoder: Encoder, config: HybridConfig, lexical: Models, version: dict):
        self.encoder, self.config, self.lexical, self.version = encoder, config, lexical, version
        self.model = version["selected_semantic"]
        self.full = version["plans"]["full_hybrid"]
        self.batch = version.get("inference_batch_size", config.batch_sizes[0])

    @classmethod
    def from_local_artifacts(cls, output: Path = OUTPUT) -> "HybridService":
        version, config = load_version("active", output=output)
        name = version["selected_semantic"]
        manifest = read_json(verify_artifact(output, version["embeddings"][name]))
        for entry in manifest["model_files"]:
            verify_artifact(output, entry)
        version["inference_batch_size"] = manifest["batch_size"]
        lexical = load_lexical(version["lexical"], output)
        return cls(LocalEncoder(config, name, output), config, lexical, version)

    def analyze(
        self,
        candidates: list[Candidate],
        title: str,
        description: str,
        required: tuple[str, ...] = (),
        optional: tuple[str, ...] = (),
    ) -> Iterator[str | dict]:
        yield "preparing_text"
        dictionary = self.lexical.dictionary
        draft = make_job(title, description, required, optional, dictionary)
        resumes = [candidate.record for candidate in candidates]
        job = draft.record
        yield "semantic_similarity"
        embedded, _ = encode_records(self.encoder, resumes, "resume", self.batch)
        query, _ = encode_records(self.encoder, [job], "job", self.batch)
        semantic_fields = field_cosines(query, embedded)
        summary = semantic_fields["description_summary"]
        fallback = available_cosine(
            query.values["description"], embedded.values["experience_bullets"]
        )
        fallback[np.isfinite(summary)] = np.nan
        semantic_fields["description_experience_fallback"] = fallback
        semantic = weighted_score(
            semantic_fields
            | {"description_summary": np.where(np.isfinite(summary), summary, fallback)},
            self.version["fields"][self.model],
        )
        evidence = self.experience_evidence(candidates, query)
        yield "comparing_skills"
        job_skills = JobSkills.from_record(job, dictionary)
        grades = []
        skill_evidence = []
        for candidate in candidates:
            known = dictionary.resolve(candidate.record.original["skills"])
            coverage = calculate_skill_coverage(
                known,
                job_skills,
                dictionary,
                self.config.required_weight,
                self.config.optional_weight,
            )
            grades.append(coverage)
            matches = known.ids & (job_skills.required.ids | job_skills.optional.ids)
            skill_evidence.append(
                [
                    asdict(item)
                    for item in candidate.skills
                    if item.skill is not None and dictionary.resolve([item.skill]).ids & matches
                ][:20]
            )
        yield "lexical_similarity"
        lexical_scores = {}
        for name, model in self.lexical.text.items():
            vector = model.transform([job], "job")
            pool = model.transform(resumes, "resume")
            values = np.clip((vector @ pool.T).toarray(), 0, 1)
            values[0, (pool.getnnz(axis=1) == 0) | (vector.nnz == 0)] = np.nan
            lexical_scores[name] = values
        structured_fields = StructuredIndex(resumes).fields([job])
        structured = weighted_score(structured_fields, self.config.structured_weights)
        yield "generating_results"
        skill_scores = np.array(
            [
                [
                    value.score if value.score is not None and candidate.skills else np.nan
                    for candidate, value in zip(candidates, grades, strict=True)
                ]
            ],
            dtype=np.float32,
        )
        channels = {
            "semantic": (semantic + 1) / 2,
            "skill": skill_scores,
            "lexical": lexical_scores[self.full["channels"]["lexical"]],
            "structured": structured,
        }
        hybrid = weighted_score(channels, self.full["weights"])
        requirement = experience_requirement(job)
        results = []
        for i, candidate in enumerate(candidates):
            values = {name: number(channel, i) for name, channel in channels.items()}
            active = {
                name: self.full["weights"][name]
                for name, value in values.items()
                if value is not None
            }
            total = sum(active.values())
            active = {name: weight / total for name, weight in active.items()} if total else {}
            score = number(hybrid, i)
            coverage = asdict(grades[i])
            results.append(
                {
                    "cv_id": candidate.record.id,
                    "cv_name": candidate.name,
                    "index": round(score * 100, 1) if score is not None else None,
                    "components": values,
                    "effective_weights": active,
                    "semantic_cosine": number(semantic, i),
                    "semantic_fields": {
                        name: number(value, i) for name, value in semantic_fields.items()
                    },
                    "lexical": {name: number(value, i) for name, value in lexical_scores.items()},
                    "structured_fields": {
                        name: number(value, i) for name, value in structured_fields.items()
                    },
                    "skills": coverage,
                    "experience": evidence[i],
                    "skill_evidence": skill_evidence[i],
                    "explanation": generate_match_explanation(coverage, evidence[i], active),
                }
            )
        yield {
            "version": self.version["version"],
            "semantic_model": self.config.models[self.model].repository,
            "score_method": "Fixed component scales, available weights renormalized. Index 0–100.",
            "requirements": {
                "manual_required": draft.manual_required,
                "manual_optional": draft.manual_optional,
                "automatic_required": draft.automatic_required,
                "automatic_optional": draft.automatic_optional,
                "uncertain_required": tuple(job_skills.required.unknown.values()),
                "uncertain_optional": tuple(job_skills.optional.unknown.values()),
                "experience": asdict(requirement) if requirement else None,
            },
            "results": results,
        }

    def experience_evidence(self, candidates: list[Candidate], query) -> list[list[dict]]:
        target = next(
            (
                query.values[field][0]
                for field in (
                    "responsibilities",
                    "description",
                    "requirements",
                    "job_title",
                )
                if np.any(query.values[field])
            ),
            None,
        )
        if target is None:
            return [[] for _ in candidates]
        phrases = list(
            dict.fromkeys(item.quote for candidate in candidates for item in candidate.experience)
        )
        vectors = self.encoder.encode(phrases, "resume", self.batch)
        overlaps = dict(zip(phrases, np.clip(vectors @ target, -1, 1).tolist(), strict=True))
        return [
            [
                asdict(ref) | {"cosine": overlaps[ref.quote]}
                for ref in sorted(candidate.experience, key=lambda item: -overlaps[item.quote])[:3]
            ]
            for candidate in candidates
        ]


def generate_match_explanation(coverage: dict, evidence: list[dict], active: dict) -> list[str]:
    parts = []
    if coverage["matched_required"]:
        parts.append(
            "Required skills in the saved CV: " + ", ".join(coverage["matched_required"]) + "."
        )
    if coverage["missing_required"]:
        parts.append(
            "Required skills without a verified match: "
            + ", ".join(coverage["missing_required"])
            + "."
        )
    if evidence:
        parts.append(
            "Experience excerpts are ordered by cosine similarity to the submitted job text."
        )
    if not active:
        parts.append(
            "The saved CV and job have insufficient comparable fields for a matching index."
        )
    return parts
