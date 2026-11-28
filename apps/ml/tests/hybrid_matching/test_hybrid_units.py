import numpy as np
import pytest

from apps.ml.hybrid_matching.config import PAIRS, load_config
from apps.ml.hybrid_matching.evaluation import paired_bootstrap
from apps.ml.hybrid_matching.scoring import (
    StructuredIndex,
    experience_requirement,
    normalize_scores,
    rank_fusion,
    weighted_score,
)
from apps.ml.hybrid_matching.semantic import encode_records, field_cosines
from apps.ml.hybrid_matching.service import Candidate, Evidence, HybridService, make_job
from apps.ml.matching.representation import represent
from apps.ml.matching.service import Models
from apps.ml.matching.skills import Dictionary


class FixtureEncoder:
    dimension = 3

    def encode(self, texts, kind, batch_size):
        result = np.array(
            [[int("python" in text.lower()), int("c++" in text.lower()), 1] for text in texts],
            dtype=np.float32,
        ).reshape(len(texts), 3)
        return result / np.linalg.norm(result, axis=1, keepdims=True)


def resume(id_="r", **values):
    return represent({"resume_id": id_, **values}, "resume")


def job(**values):
    return represent({"job_id": "j", **values}, "job")


def dictionary():
    return Dictionary(
        {"python": "a", "sql": "b", "c++": "c"}, {"a": "Python", "b": "SQL", "c": "C++"}
    )


def test_field_embeddings_mapping_norms_empty_and_terms():
    original = resume("a", role="Python", summary="C++", skills=["Python", "Python"])
    pool, unique = encode_records(FixtureEncoder(), [original, resume("b")], "resume", 8)
    assert pool.ids == ("a", "b") and unique == 2
    assert pool.values["role"].shape == (2, 3)
    assert np.linalg.norm(pool.values["summary"][0]) == pytest.approx(1)
    assert np.array_equal(pool.values["skills"][0], pool.values["role"][0])
    query, _ = encode_records(FixtureEncoder(), [job(job_title="Python")], "job", 8)
    scores = field_cosines(query, pool)
    assert set(scores) == set(PAIRS)
    assert scores["title_role"][0, 0] == pytest.approx(1)
    assert np.isnan(scores["title_role"][0, 1]) and np.isnan(scores["description_summary"]).all()


def test_structured_missing_categories_and_explicit_years():
    candidates = [
        resume(role="Engineer", years_experience=4, seniority="Senior", industry="IT"),
        resume("b", years_experience=7, seniority="Junior"),
    ]
    query = job(
        job_title="engineer",
        description="At least 3 years of experience.",
        seniority="senior",
        industry="Finance",
    )
    requirement = experience_requirement(query)
    assert requirement.minimum == 3 and requirement.maximum is None
    fields = StructuredIndex(candidates).fields([query])
    assert fields["years"].tolist() == [[1, 1]]
    assert fields["seniority"].tolist() == [[1, 0]]
    assert fields["industry"][0, 0] == 0 and np.isnan(fields["industry"][0, 1])
    assert fields["role"][0, 0] == 1 and np.isnan(fields["role"][0, 1])
    assert experience_requirement(job(description="Experienced applicants preferred.")) is None
    range_job = job(description="Candidates need 3–5 years of experience.")
    assert StructuredIndex(candidates).fields([range_job])["years"].tolist() == [[1, 0]]
    conflicting = job(description="At least 2 years experience. At least 5 years experience.")
    assert experience_requirement(conflicting) is None


def test_normalization_with_constants_missing_weights_and_rrf_ties():
    values = np.array([[0.7, 0.7, np.nan], [0.2, 0.6, 0.8], [np.nan, np.nan, np.nan]])
    for method in ("rank", "minmax"):
        result = normalize_scores(values, method)
        assert result[0, :2].tolist() == [0.5, 0.5] and np.isnan(result[0, 2])
        assert result[1, 0] == 0 and result[1, 2] == 1 and np.isnan(result[2]).all()
    weighted = weighted_score(
        {"semantic": np.array([[np.nan, 0.8]]), "skill": np.array([[1.0, 0.2]])},
        {"semantic": 0.6, "skill": 0.4},
    )
    assert weighted[0].tolist() == pytest.approx([1.0, 0.56])
    ranking = rank_fusion(
        {"a": np.array([[0.7, 0.7, np.nan]]), "b": np.array([[np.nan, 1.0, np.nan]])},
        ("a", "b"),
        60,
    )
    assert ranking[0, :2].tolist() == pytest.approx([1 / 61, 1 / 62 + 1 / 61])
    assert np.isnan(ranking[0, 2])


def test_skill_inputs_distinguish_manual_detected_and_negated():
    draft = make_job(
        "Engineer",
        "Industry: Finance\nRequired skills:\nPython, SQL\nNo C++ required.\n"
        "Preferred skills: Python",
        ("Python", "PYTHON"),
        ("Custom library",),
        dictionary(),
    )
    assert draft.manual_required == ("Python",) and draft.automatic_required == ("SQL",)
    assert draft.manual_optional == ("Custom library",) and not draft.automatic_optional
    assert draft.record.original["industry"] == "Finance"
    assert "C++" not in draft.record.original["must_have_skills"]


def test_explanations_use_original_selected_evidence():
    from scipy.sparse import csr_matrix

    class LexicalFixture:
        def transform(self, records, kind):
            return csr_matrix(np.ones((len(records), 1)))

    config = load_config()
    model = Models(None, dictionary(), {"tfidf": LexicalFixture(), "word": LexicalFixture()})
    version = {
        "selected_semantic": "minilm",
        "fields": {"minilm": config.field_weights[0]},
        "plans": {
            "full_hybrid": {"channels": {"lexical": "tfidf"}, "weights": config.fusion_weights[0]}
        },
        "version": "fixture",
    }
    quote = "Built the Python data pipeline."
    person = Candidate(
        "CV",
        resume(experience_bullets=[quote], skills=["Python"]),
        (Evidence("Projects", "p1", quote),),
        (Evidence("Skills", "s1", "Python", "Python"),),
    )
    result = list(
        HybridService(FixtureEncoder(), config, model, version).analyze(
            [person],
            "",
            "Maintain pipelines.",
            ("Python", "SQL"),
            ("C++",),
        )
    )[-1]
    entry = result["results"][0]
    assert 0 <= entry["index"] <= 100 and sum(entry["effective_weights"].values()) == pytest.approx(
        1
    )
    assert entry["skills"]["matched_required"] == ("Python",)
    assert entry["skills"]["missing_required"] == ("SQL",)
    assert entry["skills"]["missing_optional"] == ("C++",)
    assert entry["semantic_fields"]["description_summary"] is None
    assert entry["semantic_fields"]["description_experience_fallback"] is not None
    assert entry["experience"][0]["quote"] == quote
    assert entry["skill_evidence"][0]["quote"] == "Python"


def test_bootstrap_resamples_paired_groups():
    items = [
        {"job_id": "a", "group": "g1", "scores": {"20": {"recall": 0.1, "mrr": 0.2}}},
        {"job_id": "b", "group": "g2", "scores": {"20": {"recall": 0.3, "mrr": 0.4}}},
    ]
    result = paired_bootstrap(
        {"a": {"per_job": items}, "b": {"per_job": items}},
        {"a-b": ("a", "b")},
        100,
        42,
    )
    assert result["groups"] == 2 and result["jobs"] == 2
    assert result["paired"]["recall"]["a-b"] == {"estimate": 0.0, "ci": [0.0, 0.0]}
