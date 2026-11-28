"""Selected model revisions and validated research settings."""

from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.ml.matching.config import ROOT
from apps.ml.settings import PipelineError

OUTPUT = ROOT / "models/hybrid_matching"
CONFIG_PATH = ROOT / "configs/hybrid_matching.yaml"
REPRESENTATION = "field-chunk-average-v1"

RESUME_FIELDS = ("role", "summary", "experience_bullets", "skills")
JOB_FIELDS = ("job_title", "description", "responsibilities", "requirements", "job_skills")
PAIRS = {
    "title_role": ("job_title", "role"),
    "description_summary": ("description", "summary"),
    "responsibilities_experience": ("responsibilities", "experience_bullets"),
    "requirements_experience": ("requirements", "experience_bullets"),
    "job_candidate_skills": ("job_skills", "skills"),
}
COMPONENTS = ("semantic", "skill", "lexical", "structured")
Weight = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SemanticSpec(ConfigModel):
    repository: str
    revision: str = Field(pattern=r"^[a-f0-9]{40}$")
    weights_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    license: Literal["mit", "apache-2.0"]
    languages: str
    dimension: int = Field(ge=1)
    prefix: bool

    def directory(self, name: str, output: Path = OUTPUT) -> Path:
        return output / "semantic" / f"{name}-{self.revision[:12]}"


class HybridConfig(ConfigModel):
    models: dict[str, SemanticSpec]
    batch_sizes: tuple[Annotated[int, Field(ge=1, le=128)], ...]
    max_tokens: int = Field(192, ge=32, le=256)
    torch_threads: int = Field(4, ge=1, le=16)
    score_batch_size: int = Field(24, ge=1, le=64)
    seed: int = 42
    bootstrap_samples: int = Field(2000, ge=100, le=10000)
    required_weight: Weight = 0.8
    optional_weight: Weight = 0.2
    rrf_k: int = Field(60, ge=1, le=10000)
    field_weights: tuple[dict[str, Weight], ...]
    fusion_weights: tuple[dict[str, Weight], ...]
    structured_weights: dict[str, Weight]

    @model_validator(mode="after")
    def check_grids(self) -> Self:
        if set(self.models) != {"e5", "minilm"} or not self.batch_sizes:
            raise ValueError("Configure both model candidates and at least one batch size.")
        grids = (
            (self.field_weights, set(PAIRS)),
            (self.fusion_weights, set(COMPONENTS)),
            ((self.structured_weights,), {"seniority", "industry", "role", "years"}),
        )
        for options, fields in grids:
            if not options or any(
                set(weights) != fields or any(value <= 0 for value in weights.values())
                for weights in options
            ):
                raise ValueError("Grids require a positive weight for every named field.")
        if not self.required_weight + self.optional_weight > 0:
            raise ValueError("At least one skill weight must be positive.")
        return self


def load_config(path: Path = CONFIG_PATH) -> HybridConfig:
    try:
        return HybridConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, yaml.YAMLError) as error:
        raise PipelineError(f"Invalid hybrid configuration: {error}") from error
