from pathlib import Path

import numpy as np
import pyarrow as pa
import pytest

from apps.ml.matching.config import ROOT, TextVariant, load_config
from apps.ml.matching.data import audit_assignments
from apps.ml.matching.evaluation import group_bootstrap, observed_metrics, summarize
from apps.ml.matching.ranking import fusion_scores, order_scores, reciprocal_rank_fusion
from apps.ml.matching.representation import Record, represent
from apps.ml.matching.service import Models, Ranker, match_resume_to_job, rank_resumes_for_job
from apps.ml.matching.skills import Dictionary, JobSkills, SkillIndex, calculate_skill_coverage
from apps.ml.matching.vectorizers import TextModel, cosine_scores, fit_vectorizer, technical_tokens
from apps.ml.settings import PipelineError


@pytest.fixture
def dictionary(tmp_path: Path) -> Dictionary:
    source = tmp_path / "skills.csv"
    source.write_text(
        "skill_id,canonical_name,normalized_name,original_variants\n"
        'py,Python,python,"[""PYTHON""]"\n'
        "sql,SQL,sql,[]\n"
        "dot,.NET,.net,[]\n",
        encoding="utf-8",
    )
    return Dictionary.load(source)


def make_resume(id_, **fields) -> Record:
    return represent({"resume_id": id_, **fields}, "resume")


def make_job(id_, **fields) -> Record:
    return represent({"job_id": id_, **fields}, "job")


def test_skill_coverage_dedup_missing_and_optional(dictionary: Dictionary) -> None:
    resume = dictionary.resolve(["python", "PYTHON", " SQL ", "Custom"])
    job = JobSkills(dictionary.resolve(["Python", ".NET", "unlisted"]), dictionary.resolve(["SQL"]))
    match = calculate_skill_coverage(resume, job, dictionary)
    assert match.matched_required == ("Python",)
    assert match.missing_required == (".NET", "unlisted")
    assert match.matched_optional == ("SQL",) and match.missing_optional == ()
    assert match.total_matching == 2 and match.jaccard == pytest.approx(2 / 5)
    assert match.required_coverage == pytest.approx(1 / 3) and match.optional_coverage == 1
    assert match.score == pytest.approx(0.8 / 3 + 0.2)


@pytest.mark.parametrize(
    "required,optional,expected",
    [
        (["Python", "SQL"], [], 0.5),
        ([], ["Python"], 1.0),
        ([], [], None),
    ],
)
def test_renormalized_and_unavailable_coverage(dictionary, required, optional, expected) -> None:
    job = JobSkills(dictionary.resolve(required), dictionary.resolve(optional))
    resume = dictionary.resolve(["Python"])
    coverage = calculate_skill_coverage(resume, job, dictionary)
    assert coverage.score == expected
    assert (coverage.required_coverage is None) == (not required)
    assert (coverage.optional_coverage is None) == (not optional)
    assert (
        calculate_skill_coverage(
            dictionary.resolve(None),
            JobSkills(dictionary.resolve(None), dictionary.resolve(None)),
            dictionary,
        ).jaccard
        is None
    )


def test_sparse_skill_scores_are_same_as_explanations(dictionary) -> None:
    resumes = [make_resume("a", skills=["Python"]), make_resume("b", skills=["SQL", ".NET"])]
    job = make_job("j", must_have_skills=["Python", "SQL"], nice_to_have_skills=[".NET"])
    index = SkillIndex(resumes, dictionary)
    sparse = index.scores([job], 0.8, 0.2)[0]
    expected = [
        calculate_skill_coverage(record, JobSkills.from_record(job, dictionary), dictionary).score
        for record in index.skills
    ]
    assert sparse.tolist() == expected
    absent = index.scores([make_job("empty")], 0.8, 0.2)
    assert not np.isfinite(absent).any()


def test_technical_tokens_and_field_boundaries() -> None:
    assert technical_tokens("C++, C#; .NET Node.js CI/CD SQL.") == [
        "C++",
        "C#",
        ".NET",
        "Node.js",
        "CI/CD",
        "SQL",
    ]
    a = make_resume("a", role="Data C++", summary="Engineer using CI/CD", years_experience=4)
    b = make_resume("b", role="SQL engineer", summary="Node.js and .NET")
    vectorizer = fit_vectorizer([a.text(), b.text()], "word", TextVariant(ngrams=(1, 2)))
    vocab = vectorizer.vocabulary_
    assert {"data c++", "c++", "ci/cd", "node.js", ".net", "4 years"} <= vocab.keys()
    assert "c++ engineer" not in vocab
    assert a.original["role"] == "Data C++" and a.fields["summary"] == ("Engineer using CI/CD",)
    assert "heldouttoken" not in vocab
    transformed = vectorizer.transform([make_job("j", description="heldouttoken").text()])
    assert transformed.nnz == 0


def test_cosine_empty_and_character_typo() -> None:
    resumes = [make_resume("a", role="Kubernetes .NET CI/CD"), make_resume("b", role="Accounting")]
    job = make_job("j", job_title="Kubernets")
    scores = {}
    for analyzer, ngrams in (("word", (1, 1)), ("char", (3, 5))):
        spec = TextVariant(ngrams=ngrams)
        model = TextModel(
            fit_vectorizer((record.text() for record in resumes), analyzer, spec),
            analyzer,
            spec,
        )
        rows = model.transform(resumes, "resume")
        result = cosine_scores(model.transform([job, make_job("blank")], "job"), rows)
        assert result[1].tolist() == [0, 0]
        assert cosine_scores(rows, rows)[0, 0] == pytest.approx(1.0)
        scores[analyzer] = result[0]
        if analyzer == "char":
            assert "net" in model.vectorizer.vocabulary_ and "ci/" in model.vectorizer.vocabulary_
    assert scores["word"][0] == 0
    assert scores["char"][0] > scores["char"][1]


def test_descending_ties_top_k_and_missing_candidate_fields(dictionary) -> None:
    cfg = load_config(ROOT / "configs/baseline_matching.yaml")
    people = [
        make_resume("z"),
        make_resume("b", skills=["Python"]),
        make_resume("a", skills=["Python"]),
    ]
    job = make_job("j", must_have_skills=["Python"], description="Python")
    spec = cfg.field_aware
    text = fit_vectorizer((item.text() for item in people), "word", spec)
    models = Models(cfg, dictionary, {"tfidf": TextModel(text, "word", spec)})
    result = rank_resumes_for_job(Ranker(people, models), job, "skill", top_k=2)
    assert [row.resume_id for row in result] == ["a", "b"]
    assert [row.rank for row in result] == [1, 2] and result[0].score == 1.0
    assert result[0].skills.matched_required == ("Python",)
    direct = match_resume_to_job(people[1], job, models)
    assert direct["skills"].score == 1.0
    assert order_scores(np.array([0.1, 0.4, 0.4, 0.0])).tolist() == [1, 2, 0, 3]
    with pytest.raises(ValueError, match="unique"):
        Ranker([people[0], people[0]], models)


def test_rrf_duplicates_missing_and_ties() -> None:
    scores = reciprocal_rank_fusion([["b", "b", "a"], ["a", "c"]], k=60)
    assert scores == [("a", 1 / 61 + 1 / 62), ("b", 1 / 61), ("c", 1 / 62)]
    assert reciprocal_rank_fusion([["b"], ["a"]]) == [("a", 1 / 61), ("b", 1 / 61)]
    fused, skill, text = fusion_scores(np.array([-np.inf, 0.5]), np.array([1.0, 0.5]), 60)
    assert skill.tolist() == [0, 1] and text.tolist() == [1, 2]
    assert fused.tolist() == pytest.approx([1 / 61, 1 / 61 + 1 / 62])


def test_known_positive_metrics_and_empty_relevance() -> None:
    result = observed_metrics(
        ["unknown", "yes1", "unknown2", "yes2"], {"yes1", "yes2", "yes3"}, (1, 2, 4)
    )
    assert result["1"]["recall"] == 0 and result["1"]["hit_rate"] == 0
    assert result["2"]["recall"] == pytest.approx(1 / 3)
    assert result["2"]["hit_rate"] == 1 and result["2"]["mrr"] == 0.5
    assert result["4"]["map"] == pytest.approx((1 / 2 + 2 / 4) / 3)
    expected = (1 / np.log2(3) + 1 / np.log2(5)) / (1 + 1 / np.log2(3) + 1 / np.log2(4))
    assert result["4"]["ndcg"] == pytest.approx(expected)
    assert observed_metrics(["unknown"], set()) is None
    rows = [
        {"positives": 3, "scores": result},
        {"positives": 1, "scores": observed_metrics(["ok"], {"ok"}, (1, 2, 4))},
    ]
    assert summarize(rows, (1, 2, 4))["4"]["pooled_recall"] == 0.75


def test_group_isolation_and_paired_bootstrap() -> None:
    assignments = pa.Table.from_pylist(
        [
            {"job_id": "a", "job_content_group": "same", "split": "train"},
            {"job_id": "b", "job_content_group": "same", "split": "test"},
        ]
    )
    with pytest.raises(PipelineError, match="more than one partition"):
        audit_assignments(assignments, {"a": "same", "b": "same"})
    same = {
        "per_job": [
            {"job_id": job, "group": group, "scores": observed_metrics([job], {job}, (20,))}
            for job, group in (("a", "one"), ("b", "two"), ("c", "one"))
        ]
    }
    result = group_bootstrap(
        {method: same for method in ("rrf", "skill", "word", "char", "tfidf")},
        100,
        42,
    )
    assert result["ci"]["recall@20"]["rrf"] == [1, 1]
    assert result["paired"]["recall@20"]["rrf_minus_skill"] == [0, 0]
