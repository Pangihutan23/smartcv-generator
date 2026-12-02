"""Inputs for bounded generation and individual approval."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StrictBool, StringConstraints, field_validator, model_validator

from app.schemas.cv import Input, Versioned
from app.schemas.matching import SkillName
from apps.ml.llm_assistant.review import Feature, Text

Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Instruction = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1800)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=12000)]


class Generate(Input):
    cv_id: UUID
    expected_revision: int = Field(ge=1)
    feature: Feature
    item_id: UUID | None = None
    language: Literal["id", "en"] = "id"
    length: Literal["short", "standard", "detailed"] = "standard"
    style: Literal[
        "professional", "concise", "technical", "academic", "entry-level", "experienced"
    ] = "professional"
    message: Instruction = ""
    facts: Instruction = ""
    job_title: Short = ""
    job_description: Description = ""
    required_skills: tuple[SkillName, ...] = Field((), max_length=40)
    optional_skills: tuple[SkillName, ...] = Field((), max_length=40)
    consent: StrictBool = False
    regenerate: bool = False

    @model_validator(mode="after")
    def valid_feature(self):
        if (
            self.feature
            in {
                "grammar",
                "translation",
                "experience",
                "project",
                "organization",
                "internship",
                "volunteer",
                "skills",
                "tailor",
            }
            and not self.item_id
        ):
            raise ValueError("Select a CV item.")
        if self.feature == "tailor" and not self.job_description:
            raise ValueError("Enter the target job description.")
        if self.feature == "chat" and not self.message:
            raise ValueError("Enter a chat message.")
        if self.feature not in {"ats", "tailor"} and self.job_description:
            raise ValueError("Job descriptions are used for job-related features only.")
        if (self.required_skills or self.optional_skills) and not self.job_description:
            raise ValueError("Enter the job description for these skills.")
        return self


class Confirmed(Versioned):
    confirm: StrictBool

    @field_validator("confirm")
    @classmethod
    def must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Confirm this change.")
        return value


class Approval(Confirmed):
    suggestion_id: UUID
    edited_text: Text | None = None


class Restore(Confirmed):
    pass
