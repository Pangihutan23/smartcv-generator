"""Structured repository fields and the public category catalog."""

from dataclasses import dataclass
from typing import Literal

Kind = Literal[
    "text", "long", "date", "boolean", "number", "url", "list", "choice", "section", "json"
]


@dataclass(frozen=True)
class FieldSpec:
    name: str
    kind: Kind = "text"
    required: bool = False
    choices: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        if self.name == "section_id":
            return "Section"
        return self.name.replace("_", " ").capitalize().replace(" url", " URL")


@dataclass(frozen=True)
class Category:
    path: str
    key: str
    label: str
    table: str
    title: str
    fields: tuple[FieldSpec, ...]
    active_field: str | None = None
    skill_links: bool = False
    subtitle: str | None = None


def words(names: str, kind: Kind = "text") -> tuple[FieldSpec, ...]:
    return tuple(FieldSpec(name, kind) for name in names.split())


def required(name: str) -> FieldSpec:
    return FieldSpec(name, required=True)


DATES = words("start_date end_date", "date")
DESCRIPTION = words("description", "long")

CATEGORIES = (
    Category(
        "education",
        "education",
        "Education",
        "educations",
        "institution_name",
        (
            required("institution_name"),
            *words("degree field_of_study location"),
            *DATES,
            FieldSpec("is_currently_studying", "boolean"),
            *words("gpa gpa_scale", "number"),
            *DESCRIPTION,
            *words("relevant_coursework activities achievements", "list"),
        ),
        "is_currently_studying",
        True,
        "degree",
    ),
    Category(
        "work-experiences",
        "work_experience",
        "Work experience",
        "work_experiences",
        "position",
        (
            required("company_name"),
            required("position"),
            *words("employment_type location"),
            *DATES,
            FieldSpec("is_currently_working", "boolean"),
            *DESCRIPTION,
            *words("responsibilities achievements", "list"),
            *words("company_website", "url"),
        ),
        "is_currently_working",
        True,
        "company_name",
    ),
    Category(
        "internships",
        "internship",
        "Internships",
        "internships",
        "position",
        (
            required("company"),
            required("position"),
            *words("location"),
            *DATES,
            *words("responsibilities projects achievements", "list"),
        ),
        skill_links=True,
        subtitle="company",
    ),
    Category(
        "projects",
        "projects",
        "Projects",
        "projects",
        "project_name",
        (
            required("project_name"),
            FieldSpec(
                "project_type",
                "choice",
                choices=(
                    "individual",
                    "team",
                    "academic",
                    "personal",
                    "professional",
                    "research",
                    "open_source",
                ),
            ),
            *words("role organization"),
            *DATES,
            FieldSpec("is_ongoing", "boolean"),
            *words("description problem_statement solution", "long"),
            *words("responsibilities technologies_used achievements", "list"),
            *words("project_url repository_url demo_url", "url"),
        ),
        "is_ongoing",
        True,
        "organization",
    ),
    Category(
        "organizations",
        "organizations",
        "Organizations",
        "organizations",
        "organization_name",
        (
            required("organization_name"),
            *words("organization_type position division location"),
            *DATES,
            FieldSpec("is_active", "boolean"),
            *DESCRIPTION,
            *words("responsibilities achievements", "list"),
        ),
        "is_active",
        subtitle="position",
    ),
    Category(
        "committees",
        "committees",
        "Committees",
        "committees",
        "event_name",
        (
            required("event_name"),
            *words("organization committee_position division"),
            *DATES,
            *words("responsibilities achievements", "list"),
            *words("event_description", "long"),
        ),
        subtitle="organization",
    ),
    Category(
        "certifications",
        "certifications",
        "Certifications",
        "certifications",
        "certification_name",
        (
            required("certification_name"),
            *words("issuing_organization credential_id"),
            *words("issue_date expiration_date", "date"),
            *words("credential_url", "url"),
            *DESCRIPTION,
        ),
        skill_links=True,
        subtitle="issuing_organization",
    ),
    Category(
        "achievements",
        "achievements",
        "Achievements",
        "achievements",
        "title",
        (
            required("title"),
            *words("issuing_organization achievement_type"),
            *words("date", "date"),
            *DESCRIPTION,
            *words("supporting_url", "url"),
        ),
        subtitle="issuing_organization",
    ),
    Category(
        "publications",
        "publications",
        "Publications",
        "publications",
        "title",
        (
            required("title"),
            *words("publication_type publisher doi"),
            *words("authors", "list"),
            *words("publication_date", "date"),
            *words("url", "url"),
            *DESCRIPTION,
        ),
        subtitle="publisher",
    ),
    Category(
        "volunteering",
        "volunteering",
        "Volunteering",
        "volunteering",
        "organization",
        (
            required("organization"),
            *words("role"),
            *DATES,
            *DESCRIPTION,
            *words("responsibilities achievements", "list"),
        ),
        subtitle="role",
    ),
    Category(
        "courses",
        "courses",
        "Courses",
        "courses",
        "course_name",
        (
            required("course_name"),
            *words("provider duration"),
            *words("completion_date", "date"),
            *words("certificate_url", "url"),
            *DESCRIPTION,
        ),
        subtitle="provider",
    ),
    Category(
        "skills",
        "skills",
        "Skills",
        "user_skills",
        "name",
        (
            required("name"),
            FieldSpec("category", "choice", True, ("technical", "soft")),
            FieldSpec(
                "proficiency", "choice", choices=("beginner", "intermediate", "advanced", "expert")
            ),
            *words("years_of_experience", "number"),
            *DESCRIPTION,
            *words("related_evidence", "list"),
        ),
        subtitle="category",
    ),
    Category(
        "languages",
        "languages",
        "Languages",
        "user_languages",
        "name",
        (
            required("name"),
            FieldSpec(
                "proficiency",
                "choice",
                True,
                ("native", "fluent", "professional", "intermediate", "basic"),
            ),
            *words("certification"),
        ),
        subtitle="proficiency",
    ),
    Category(
        "custom-sections",
        "custom_sections",
        "Custom sections",
        "custom_sections",
        "section_name",
        (required("section_name"),),
    ),
    Category(
        "custom-entries",
        "custom_entries",
        "Custom entries",
        "custom_entries",
        "entry_title",
        (
            FieldSpec("section_id", "section", True),
            required("entry_title"),
            *words("organization"),
            *words("date", "date"),
            *DESCRIPTION,
            *words("url", "url"),
            FieldSpec("additional_fields", "json"),
        ),
        subtitle="organization",
    ),
)

BY_PATH = {category.path: category for category in CATEGORIES}
CATALOG_NAMES = {"skills": ("name", "category"), "languages": ("name",)}
