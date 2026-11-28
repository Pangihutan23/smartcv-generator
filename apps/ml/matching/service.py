"""Framework-neutral service functions for a caller-owned candidate pool."""

from dataclasses import dataclass

import numpy as np

from .config import METHODS, MatchingConfig
from .ranking import fusion_scores, order_scores
from .representation import Record
from .skills import Coverage, Dictionary, JobSkills, SkillIndex, calculate_skill_coverage
from .vectorizers import TextIndex, TextModel, cosine_scores


@dataclass(frozen=True)
class Models:
    config: MatchingConfig
    dictionary: Dictionary
    text: dict[str, TextModel]


@dataclass(frozen=True)
class Match:
    resume_id: str
    rank: int
    method: str
    score: float | None
    skills: Coverage
    text_similarity: float
    raw_cosine: float
    text_method: str
    skill_rank: int | None
    tfidf_rank: int | None
    explanation: str


def bounded_cosine(raw: float) -> float:
    return min(1.0, max(0.0, raw))


def explain_match_result(skills: Coverage, similarity: float, method: str, score: float | None):
    required_count = len(skills.matched_required) + len(skills.missing_required)
    optional_count = len(skills.matched_optional) + len(skills.missing_optional)
    required = (
        f"{len(skills.matched_required)}/{required_count}" + f" ({skills.required_coverage:.1%})"
        if skills.required_coverage is not None
        else "unavailable"
    )
    optional = (
        f"{len(skills.matched_optional)}/{optional_count}" + f" ({skills.optional_coverage:.1%})"
        if skills.optional_coverage is not None
        else "unavailable"
    )
    matched = ", ".join(skills.matched) or "none"
    missing = ", ".join(skills.missing_required) or "none"
    method_score = f"{score:.6f}" if score is not None else "unavailable"
    return (
        f"Required skills {required}. Optional skills {optional}. Matched skills {matched}. "
        f"Missing required skills {missing}. Text cosine {similarity:.6f}. "
        f"{method} score {method_score}."
    )


class Ranker:
    """Reusable sparse candidate indices. Construct with records the caller may rank."""

    def __init__(self, resumes: list[Record], models: Models):
        self.resumes = sorted(resumes, key=lambda item: item.id)
        self.ids = [record.id for record in self.resumes]
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("Candidate identifiers must be unique.")
        self.models = models
        self._skills: SkillIndex | None = None
        self._texts: dict[str, TextIndex] = {}

    def skill_index(self) -> SkillIndex:
        if self._skills is None:
            self._skills = SkillIndex(self.resumes, self.models.dictionary)
        return self._skills

    def text_index(self, method: str) -> TextIndex:
        if method not in self._texts:
            self._texts[method] = TextIndex.build(self.models.text[method], self.resumes)
        return self._texts[method]

    def release_text_index(self, method: str) -> None:
        self._texts.pop(method, None)

    def skill_scores(self, jobs: list[Record]) -> np.ndarray:
        cfg = self.models.config
        return self.skill_index().scores(jobs, cfg.required_weight, cfg.optional_weight)

    def scores(self, jobs: list[Record], method: str) -> np.ndarray:
        if method == "skill":
            return self.skill_scores(jobs)
        if method == "rrf":
            return fusion_scores(
                self.skill_scores(jobs),
                self.text_index("tfidf").scores(jobs),
                self.models.config.rrf_k,
            )[0]
        return self.text_index(method).scores(jobs)


def rank_resumes_for_job(ranker: Ranker, job: Record, method: str = "rrf", top_k: int = 10):
    if method not in METHODS:
        raise ValueError("Unknown matching method.")
    if top_k < 1:
        raise ValueError("Top K must be positive.")
    if not ranker.ids:
        return []
    cfg, dictionary = ranker.models.config, ranker.models.dictionary
    text_method = method if method in {"tfidf", "word", "char"} else "tfidf"
    cosine = ranker.text_index(text_method).scores([job])[0]
    skill_ranks, tfidf_ranks = None, None
    if method == "rrf":
        scores, skill_ranks, tfidf_ranks = fusion_scores(
            ranker.skill_scores([job])[0], cosine, cfg.rrf_k
        )
    else:
        scores = ranker.skill_scores([job])[0] if method == "skill" else cosine

    pool = ranker.skill_index()
    job_skills = JobSkills.from_record(job, dictionary)
    results = []
    for rank, index in enumerate(order_scores(scores)[:top_k], 1):
        skills = calculate_skill_coverage(
            pool.skills[index],
            job_skills,
            dictionary,
            cfg.required_weight,
            cfg.optional_weight,
        )
        raw = float(cosine[index])
        similarity = bounded_cosine(raw)
        score = float(scores[index]) if np.isfinite(scores[index]) else None
        if method == text_method:
            score = similarity
        results.append(
            Match(
                ranker.ids[index],
                rank,
                method,
                score,
                skills,
                similarity,
                raw,
                text_method,
                (int(skill_ranks[index]) or None) if skill_ranks is not None else None,
                (int(tfidf_ranks[index]) or None) if tfidf_ranks is not None else None,
                explain_match_result(skills, similarity, method, score),
            )
        )
    return results


def match_resume_to_job(resume: Record, job: Record, models: Models) -> dict:
    dictionary, cfg = models.dictionary, models.config
    skills = calculate_skill_coverage(
        dictionary.resolve(resume.original.get("skills")),
        JobSkills.from_record(job, dictionary),
        dictionary,
        cfg.required_weight,
        cfg.optional_weight,
    )
    text = {}
    for method, model in models.text.items():
        raw = float(
            cosine_scores(model.transform([job], "job"), model.transform([resume], "resume"))[0, 0]
        )
        text[method] = {"raw_cosine": raw, "similarity": bounded_cosine(raw)}
    return {
        "resume_id": resume.id,
        "job_id": job.id,
        "skills": skills,
        "text": text,
        "explanation": explain_match_result(
            skills,
            text["tfidf"]["similarity"],
            "skill",
            skills.score,
        ),
    }
