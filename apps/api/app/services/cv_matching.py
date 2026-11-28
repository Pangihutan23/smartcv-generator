"""Project only visible, saved CV selections into ephemeral matching inputs."""

import re
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import ApplicationError
from app.services import cv_service
from apps.ml.hybrid_matching.service import Candidate, Evidence, key
from apps.ml.matching.representation import represent

EXPERIENCE = {
    "work-experiences",
    "internships",
    "projects",
    "volunteering",
    "organizations",
    "committees",
}
EXPERIENCE_FIELDS = {"responsibilities", "achievements", "projects", "activities"}
SKILL_FIELDS = {"skills", "technologies_used"}
MAX_CV_TEXT = 64_000
MAX_ITEMS = 300


class CVTooLarge(ApplicationError):
    status = 422
    code = "matching_cv_size"
    message = "The saved CV exceeds the analysis limit. Choose a shorter CV."


def entries(value):
    for item in value if isinstance(value, (list, tuple)) else [value]:
        if isinstance(item, str) and item.strip():
            yield item.strip()


def from_snapshot(cv: dict) -> Candidate:
    values, skill_evidence, experience = {}, [], []
    summaries, bullets, education = [], [], []
    total_size = total_items = 0
    for section in cv["sections"]:
        if not section["is_visible"]:
            continue
        title = section["title"]
        if section["section_type"] == "personal":
            values["role"] = cv["personal_details_snapshot"].get("professional_title", "")
        for row in section["items"]:
            total_items += 1
            source = row.get("source_category") or section["settings"].get("category")
            item = str(row["id"])
            snapshot = row["content_snapshot"]
            override = row["display_override"]
            effective = snapshot | override
            heading = effective.get("title", "").strip()
            text = effective.get("text", "").strip()
            hidden = set(override.get("hidden_fields", ()))
            fields = {
                field["key"]: field["value"]
                for field in snapshot.get("fields", ())
                if field["key"] not in hidden
            }
            total_size += (
                len(heading)
                + len(text)
                + sum(len(part) for value in fields.values() for part in entries(value))
            )
            if total_size > MAX_CV_TEXT or total_items > MAX_ITEMS:
                raise CVTooLarge
            if section["section_type"] == "summary":
                summaries.extend(entries(text))
            if source == "education" and heading:
                education.append(heading)
            if source == "work-experiences" and heading and not values.get("role"):
                values["role"] = heading
            if source in EXPERIENCE or (
                source is None and section["section_type"] in {"manual", "custom"}
            ):
                passages = tuple(entries(text)) + tuple(
                    phrase
                    for field, value in fields.items()
                    if field in EXPERIENCE_FIELDS
                    for phrase in entries(value)
                )
                for quote in passages or tuple(entries(heading)):
                    bullets.append(quote)
                    experience.append(Evidence(title, item, quote[:360]))
            for field in SKILL_FIELDS:
                for name in entries(fields.get(field)):
                    if len(name) <= 100:
                        skill_evidence.append(Evidence(title, item, name, name))
            if source == "skills":
                names = (
                    [heading]
                    if row["item_type"] == "repository"
                    else re.split(
                        r"[,;\n]",
                        "\n".join(entries(heading) if not text else (*entries(heading), text)),
                    )
                )
                for name in names:
                    name = name.strip()
                    if 0 < len(name) <= 100:
                        skill_evidence.append(Evidence(title, item, name, name))
            for field in ("seniority", "industry"):
                value = fields.get(field)
                if isinstance(value, str) and value.strip():
                    values.setdefault(field, value.strip())
            years = fields.get("years_experience")
            if (
                source in EXPERIENCE
                and isinstance(years, (int, float))
                and not isinstance(years, bool)
            ):
                if 0 <= years <= 80:
                    values.setdefault("years_experience", years)
    skills = {}
    for evidence in skill_evidence:
        skills.setdefault(key(evidence.skill), evidence.skill)
    record = represent(
        {
            "resume_id": str(cv["id"]),
            **values,
            "summary": "\n".join(summaries),
            "education": "; ".join(education),
            "experience_bullets": bullets,
            "skills": list(skills.values()),
        },
        "resume",
    )
    return Candidate(cv["title"], record, tuple(experience), tuple(skill_evidence))


def load_candidates(db: Session, owner: UUID, ids: tuple[UUID, ...]) -> list[Candidate]:
    # Read whole saved snapshots under the normal CV Builder ownership and revision behavior.
    rows = [
        cv_service.detail(db, cv_service.get_cv(db, owner, id_), visible_only=True) for id_ in ids
    ]
    db.rollback()  # Read-only transaction. Do not hold the CV locks during CPU inference.
    return [from_snapshot(row) for row in rows]
