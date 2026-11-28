"""Validated, serializable settings for the matching experiments."""

import math
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from apps.ml.settings import PipelineError, within

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs/baseline_matching.yaml"
METHODS = ("skill", "tfidf", "word", "char", "rrf")
CUTOFFS = (5, 10, 20, 50, 100)
RESUME_FIELDS = (
    "role",
    "summary",
    "skills",
    "experience_bullets",
    "education",
    "seniority",
    "industry",
    "years_experience",
)
JOB_FIELDS = (
    "job_title",
    "description",
    "must_have_skills",
    "responsibilities",
    "requirements",
    "nice_to_have_skills",
    "seniority",
    "industry",
)
Weight = Annotated[float, Field(ge=0, allow_inf_nan=False)]
MinDF = Annotated[int, Field(ge=1)] | Annotated[float, Field(gt=0, le=1)]
Ngrams = tuple[Annotated[int, Field(ge=1, le=8)], Annotated[int, Field(ge=1, le=8)]]


class SettingsModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TextVariant(SettingsModel):
    ngrams: Ngrams
    min_df: MinDF = 1
    max_df: MinDF = 1.0

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.ngrams[0] > self.ngrams[1]:
            raise ValueError("Minimum n-gram size must precede maximum.")
        return self


class MatchingConfig(SettingsModel):
    dataset_manifest: str = "datasets/metadata/dataset_manifest.json"
    output: str = "models/baseline_matching"
    designated_seed: int = Field(42, ge=0)
    batch_size: int = Field(32, ge=1, le=256)
    bootstrap_samples: int = Field(2000, ge=100, le=10000)
    required_weight: Weight = 0.8
    optional_weight: Weight = 0.2
    rrf_k: int = Field(60, ge=1, le=10000)
    field_aware: TextVariant
    word_grid: tuple[TextVariant, ...] = Field(min_length=1, max_length=8)
    char_grid: tuple[TextVariant, ...] = Field(min_length=1, max_length=8)
    resume_weights: dict[str, Weight]
    job_weights: dict[str, Weight]
    selection: Literal["recall_at_20_then_mrr_at_20"] = "recall_at_20_then_mrr_at_20"

    @model_validator(mode="after")
    def check_weights(self) -> Self:
        for fields, weights in (
            (RESUME_FIELDS, self.resume_weights),
            (JOB_FIELDS, self.job_weights),
        ):
            if weights.keys() != set(fields) or not math.isclose(sum(weights.values()), 1):
                raise ValueError("Text weights must cover all fields and sum to one.")
        if not math.isclose(self.required_weight + self.optional_weight, 1):
            raise ValueError("Skill weights must sum to one.")
        return self

    def output_dir(self, root: Path = ROOT) -> Path:
        models = within(root, root / "models")
        output = within(models, root / self.output)
        if output == models:
            raise PipelineError("Place matching artifacts in a dedicated models subdirectory.")
        return output


def load_config(path: Path = CONFIG_PATH) -> MatchingConfig:
    try:
        return MatchingConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, ValidationError, yaml.YAMLError) as error:
        raise PipelineError(f"Invalid matching configuration: {error}") from error
