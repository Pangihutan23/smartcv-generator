from typing import Annotated, Self
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from app.schemas.cv import Input

SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class MatchingJob(Input):
    job_title: str = Field("", max_length=255)
    job_description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)
    ]
    required_skills: tuple[SkillName, ...] = Field((), max_length=40)
    optional_skills: tuple[SkillName, ...] = Field((), max_length=40)


class AnalyzeCV(MatchingJob):
    cv_id: UUID


class CompareCVs(MatchingJob):
    selected_cv_ids: tuple[UUID, ...] = Field(min_length=2, max_length=5)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len(set(self.selected_cv_ids)) != len(self.selected_cv_ids):
            raise ValueError("Select each CV once.")
        return self
