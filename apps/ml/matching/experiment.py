"""Compare candidates on validation, publish a freeze, and evaluate its held-out test."""

from dataclasses import asdict
from pathlib import Path

from apps.ml.artifacts import content_hash, describe_artifact, write_json
from apps.ml.settings import PipelineError

from .config import METHODS, MatchingConfig, TextVariant
from .data import Dataset
from .evaluation import evaluate_model, group_bootstrap, resources
from .registry import frozen_metadata, open_frozen, read_models, write_models
from .service import Models, Ranker, rank_resumes_for_job
from .vectorizers import Analyzer, TextModel, fit_vectorizer


class Validation:
    def __init__(self, data: Dataset, config: MatchingConfig, progress=print):
        self.data = data
        self.config = config
        self.progress = progress
        self.models = Models(config, data.dictionary, {})
        self.ranker = Ranker(data.resumes, self.models)
        self.fit_cache: dict[tuple, tuple] = {}

    def fit(self, analyzer: Analyzer, variant: TextVariant):
        key = (analyzer, variant.model_dump_json())
        if key not in self.fit_cache:
            self.progress(f"Fitting {analyzer} {variant.ngrams} on the designated train corpus.")
            with resources() as runtime:
                vectorizer = fit_vectorizer(self.data.training_texts(), analyzer, variant)
            self.fit_cache[key] = vectorizer, runtime
        return self.fit_cache[key]

    def evaluate(self, method: str) -> dict:
        return run_evaluation(self.data, self.ranker, "validation", method, self.progress)

    def compare(self, analyzer: Analyzer, options: tuple[TextVariant, ...]) -> tuple:
        experiments = []
        for index, variant in enumerate(options):
            vectorizer, runtime = self.fit(analyzer, variant)
            model = TextModel(vectorizer, analyzer, variant)
            key = f"{analyzer}_grid_{index}"
            self.models.text[key] = model
            result = self.evaluate(key)
            self.ranker.release_text_index(key)
            del self.models.text[key]
            experiments.append((model, result, runtime))
        selected = max(
            range(len(experiments)), key=lambda idx: selection_scores(experiments[idx][1])
        )
        grid = [
            {
                "variant": model.variant.model_dump(mode="json"),
                "selected": i == selected,
                "features": len(model.vectorizer.vocabulary_),
                "metrics": result["metrics"],
                "runtime": result["runtime"],
                "fit": runtime,
            }
            for i, (model, result, runtime) in enumerate(experiments)
        ]
        model, result, _ = experiments[selected]
        return model, result, grid


def selection_scores(result: dict) -> tuple[float, float]:
    values = result["metrics"]["20"]["macro"]
    return values["recall"], values["mrr"]


def run_evaluation(data: Dataset, ranker: Ranker, split: str, method: str, progress) -> dict:
    jobs = len(data.split_jobs[split])
    progress(f"Ranking {jobs:,} {split} jobs against {len(ranker.ids):,} resumes with {method}.")
    result = evaluate_model(data, ranker, split, method)
    recall, mrr = selection_scores(result)
    progress(f"{split}/{method}: observed recall@20={recall:.4f}, MRR@20={mrr:.4f}")
    return result


def ranking_sample(data: Dataset, models: Models, job_id: str) -> dict:
    ranker = Ranker(data.resumes, models)
    return {
        method: [
            asdict(record)
            for record in rank_resumes_for_job(
                ranker,
                data.jobs[job_id],
                method,
                top_k=100,
            )
        ]
        for method in METHODS
    }


def assert_reload(data: Dataset, original: Models, reloaded: Models, job_id: str) -> dict:
    before = content_hash(ranking_sample(data, original, job_id))
    after = content_hash(ranking_sample(data, reloaded, job_id))
    if before != after:
        raise PipelineError("Saving and reloading changed the fixed rankings.")
    return {"job_id": job_id, "methods": list(METHODS), "top_k": 100, "rankings_sha256": before}


def validate(data: Dataset, config: MatchingConfig, output: Path, progress=print) -> tuple:
    validation = Validation(data, config, progress)
    vectorizer, field_runtime = validation.fit("word", config.field_aware)
    field_model = TextModel(
        vectorizer,
        "word",
        config.field_aware,
        config.resume_weights,
        config.job_weights,
    )
    validation.models.text["tfidf"] = field_model
    results = {method: validation.evaluate(method) for method in ("skill", "tfidf")}
    word, results["word"], word_grid = validation.compare("word", config.word_grid)
    char, results["char"], char_grid = validation.compare("char", config.char_grid)
    results["rrf"] = validation.evaluate("rrf")
    models = Models(config, data.dictionary, {"tfidf": field_model, "word": word, "char": char})
    val_output = {
        "split": "validation",
        "selection_rule": config.selection,
        "training_corpus": data.training_lineage(),
        "provenance": data.provenance,
        "models": results,
        "word_grid": word_grid,
        "char_grid": char_grid,
        "field_aware_fit": field_runtime,
    }
    write_json(output / "validation_results.json", val_output)
    model_file = write_models(output, models)
    reload_check = assert_reload(
        data,
        models,
        read_models(output, model_file),
        data.split_jobs["validation"][0],
    )
    freeze = frozen_metadata(
        data,
        models,
        model_file,
        describe_artifact(output, output / "validation_results.json"),
        reload_check,
    )
    write_json(output / "frozen_model.json", freeze)
    progress(f"Validation complete. Frozen configuration {freeze['freeze_id'][:12]}.")
    return val_output, freeze


def test_frozen(data: Dataset, config: MatchingConfig, output: Path, progress=print) -> dict:
    models, freeze = open_frozen(output, data, config)
    progress(f"Using frozen configuration {freeze['freeze_id'][:12]} for test.")
    ranker = Ranker(data.resumes, models)
    results = {method: run_evaluation(data, ranker, "test", method, progress) for method in METHODS}
    sample_id = data.split_jobs["test"][0]
    reload_check = assert_reload(data, models, read_models(output, freeze["model"]), sample_id)
    result = {
        "split": "test",
        "freeze_id": freeze["freeze_id"],
        "provenance": data.provenance,
        "models": results,
        "training_corpus": data.training_lineage(),
        "bootstrap": group_bootstrap(results, config.bootstrap_samples, config.designated_seed),
        "reload_check": reload_check,
        "top10_example": {
            method: [
                asdict(match)
                for match in rank_resumes_for_job(
                    ranker,
                    data.jobs[sample_id],
                    method,
                    top_k=10,
                )
            ]
            for method in METHODS
        },
    }
    write_json(output / "test_results.json", result)
    progress("Frozen test complete. Fixed-test ranking matches after model reload.")
    return result
