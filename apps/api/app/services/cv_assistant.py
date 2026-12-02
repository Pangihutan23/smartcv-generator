"""Project one saved CV, validate alternatives, and commit only confirmed text edits."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import insert, select, update

from app.core.exceptions import ApplicationError, ResourceNotFound
from app.models.cv import history, items, sections
from app.schemas.assistant import Approval, Generate, Restore
from app.schemas.cv import DisplayOverride, ItemCreate, ItemUpdate, ManualContent
from app.services import cv_content, cv_service
from app.services.assistant_state import AssistantState, Key, Pending
from app.services.cv_matching import entries
from apps.ml.llm_assistant.review import (
    PLACEHOLDER,
    PRIVATE,
    Draft,
    Redactor,
    grounded,
    matches_language,
)

TARGETS = {
    "experience": {"work-experiences"},
    "project": {"projects"},
    "organization": {"organizations", "committees"},
    "internship": {"internships"},
    "volunteer": {"volunteering"},
    "skills": {"skills"},
}
FIELDS = {
    "activities",
    "responsibilities",
    "achievements",
    "projects",
    "skills",
    "technologies_used",
    "field_of_study",
    "start_date",
    "end_date",
    "issuer",
    "degree",
    "skill_level",
    "level",
}
MAX_CONTEXT = 15_000
NOTICE = {
    "id": "Bukti belum cukup untuk sebagian usulan. Tambahkan fakta yang dapat dikonfirmasi.",
    "en": "Some alternatives lack enough evidence. Provide details you can confirm.",
}


class ConsentRequired(ApplicationError):
    status, code = 403, "assistant_consent_required"
    message = "Confirm external processing for this request before sending selected content."


class InvalidTarget(ApplicationError):
    status, code = 422, "assistant_invalid_target"
    message = "Choose a visible CV item that supports this writing feature."


class Unverified(ApplicationError):
    status, code = 422, "assistant_unverified_text"
    message = "The edit adds or changes claims that could not be verified from the cited evidence."


def current_snapshot(db, owner: UUID, cv_id: UUID, revision: int | None = None) -> dict:
    row = cv_service.get_cv(db, owner, cv_id)
    if revision is not None and row["revision"] != revision:
        raise cv_service.CVConflict
    snapshot = cv_service.detail(db, row, visible_only=True)
    snapshot["redaction_values"] = row["personal_details_snapshot"]
    db.rollback()
    return snapshot


def effective(item: dict) -> dict:
    return item["content_snapshot"] | item["display_override"]


def visible_entries(snapshot: dict):
    for section in snapshot["sections"]:
        if section["section_type"] != "personal":
            for item in section["items"]:
                yield section, item, item["source_category"] or section["settings"].get("category")


def context(snapshot: dict) -> dict:
    return {
        "id": snapshot["id"],
        "title": snapshot["title"],
        "language": snapshot["language"],
        "template_key": snapshot["template_key"],
        "updated_at": snapshot["updated_at"],
        "revision": snapshot["revision"],
        "targets": [
            {
                "id": item["id"],
                "section": section["title"],
                "category": category,
                "title": effective(item).get("title", ""),
                "original": effective(item).get("text", ""),
            }
            for section, item, category in visible_entries(snapshot)
        ],
    }


def personal_values(snapshot: dict, credential: str) -> list[str]:
    account = snapshot.get("redaction_values", snapshot["personal_details_snapshot"])
    return [
        credential,
        *[
            account[key]
            for key in (
                "full_name",
                "location",
                "email",
                "phone",
                "website",
                "linkedin",
                "github",
                "address",
            )
            if isinstance(account.get(key), str)
        ],
    ]


def prepare(snapshot: dict, data: Generate, redactor: Redactor):
    visible = list(visible_entries(snapshot))
    section, selected, category = (None, None, None)
    if data.feature == "summary":
        section = next((s for s in snapshot["sections"] if s["section_type"] == "summary"), None)
        selected = section["items"][0] if section and section["items"] else None
    elif data.item_id:
        section, selected, category = next(
            ((s, item, c) for s, item, c in visible if item["id"] == data.item_id),
            (None, None, None),
        )
        if not selected or (data.feature in TARGETS and category not in TARGETS[data.feature]):
            raise InvalidTarget

    original = effective(selected).get("text", "") if selected else ""
    if data.feature in {"grammar", "translation"} and not original.strip():
        raise InvalidTarget
    if len(original) > 4000:
        raise InvalidTarget
    redacted_original = redactor.redact(original)
    sources, labels, target = {}, {}, None
    total = len(redacted_original)
    if data.facts:
        sources["user"] = redactor.redact(data.facts)
        labels["user"] = "User-provided facts"
        total += len(sources["user"])
    visible.sort(key=lambda entry: entry[1] is not selected)
    for candidate_section, item, _ in visible:
        if selected and data.feature != "summary" and item is not selected:
            continue
        current = effective(item)
        hidden = set(item["display_override"].get("hidden_fields", []))
        fields = [
            part
            for field in current.get("fields", [])
            if field["key"] in FIELDS and field["key"] not in hidden
            for part in entries(field["value"])
        ]
        value = "\n".join(
            part
            for part in (
                current.get("text", ""),
                current.get("title", ""),
                current.get("subtitle", ""),
                *fields,
            )
            if part
        )
        if not value or MAX_CONTEXT - total < 10:
            continue
        id_ = f"s{len(sources) + 1}"
        excerpt = redactor.redact(value)[: min(6000, MAX_CONTEXT - total)]
        if not excerpt:
            continue
        sources[id_] = excerpt
        labels[id_] = redactor.redact(candidate_section["title"])
        if item is selected:
            target = id_
        total += len(excerpt)
    return section, selected, original, redacted_original, target, sources, labels


def feedback(value: str, redactor: Redactor) -> str:
    return PLACEHOLDER.sub("[redacted]", redactor.redact(value))


def process(
    draft: Draft,
    data: Generate,
    prepared: tuple,
    redactor: Redactor,
) -> tuple[dict, dict[UUID, Pending]]:
    section, item, original, redacted_original, target, sources, labels = prepared
    suggestions, pending, blocked, seen = [], {}, 0, set()
    faithful = data.feature in {"grammar", "translation"}
    for rewrite in draft.suggestions:
        if (
            not matches_language(rewrite.text, data.language)
            or not grounded(
                rewrite,
                sources,
                target=target if data.feature != "summary" else None,
                original=redacted_original,
                faithful=faithful,
            )
            or PRIVATE.search(rewrite.text)
        ):
            blocked += 1
            continue
        proposal = redactor.restore(rewrite.text, original)
        if proposal == original or proposal in seen or PLACEHOLDER.search(proposal):
            continue
        seen.add(proposal)
        id_ = uuid4() if section else None
        if id_:
            pending[id_] = Pending(
                data.expected_revision,
                section["id"],
                item["id"] if item else None,
                original,
                proposal,
                rewrite,
                sources,
                target if data.feature != "summary" else None,
                redacted_original,
                faithful,
                data.language,
            )
        suggestions.append(
            {
                "id": id_,
                "original": original,
                "text": proposal,
                "section": section["title"] if section else None,
                "item_id": item["id"] if item else None,
                "changes": [feedback(note, redactor) for note in rewrite.changes],
                "explanation": feedback(rewrite.explanation, redactor),
                "evidence": [
                    {"quote": q.quote, "source": labels[q.source_id]} for q in rewrite.evidence
                ],
            }
        )
    questions = [feedback(q, redactor) for q in draft.questions]
    if blocked or (not sources and not questions):
        questions.append(NOTICE[data.language])
    return {
        "suggestions": suggestions,
        "questions": questions,
        "blocked": blocked,
        "recommendations": [feedback(r, redactor) for r in draft.recommendations],
        "reply": feedback(draft.reply, redactor),
    }, pending


def stored_text(item: dict) -> dict:
    if item["item_type"] == "manual":
        return {"type": "manual", "text": effective(item).get("text", "")}
    return {
        "type": "repository",
        "text": effective(item).get("text", ""),
        "override": item["display_override"].get("text"),
    }


def update_text(db, document, item, value: dict):
    if value["type"] == "manual":
        manual = ManualContent.model_validate(
            {
                name: value["text"] if name == "text" else item["content_snapshot"].get(name, "")
                for name in ("title", "subtitle", "text")
            }
        )
        data = ItemUpdate(expected_revision=document["revision"], manual=manual)
    else:
        fields = {key: data for key, data in item["display_override"].items() if key != "is_hidden"}
        override = DisplayOverride.model_validate(fields | {"text": value["override"]})
        data = ItemUpdate(expected_revision=document["revision"], display_override=override)
    return cv_content.update_item(db, document, item, data, preserve_omitted=True)


def approve(db, key: Key, data: Approval, state: AssistantState) -> dict:
    owner, _, cv_id = key
    document = cv_service.get_cv(db, owner, cv_id, data.expected_revision)
    pending = state.pending(key, data.suggestion_id)
    if pending is None:
        raise ResourceNotFound
    if pending.revision != document["revision"]:
        raise cv_service.CVConflict
    section = cv_service.child(db, sections, document, pending.section_id)
    if not section["is_visible"] or section["section_type"] == "personal":
        raise cv_service.CVConflict
    item = cv_service.child(db, items, document, pending.item_id) if pending.item_id else None
    if item and (
        item["section_id"] != section["id"]
        or not cv_service.item_visible(item)
        or stored_text(item)["text"] != pending.original
    ):
        raise cv_service.CVConflict
    text = data.edited_text or pending.text
    if text != pending.text:
        # Contact placeholders are request-specific. Applying the original alternative is safe;
        # editing it is only supported if there are no protected redactions to reconstruct.
        if (
            PLACEHOLDER.search(pending.redacted_original)
            or not grounded(
                pending.rewrite.model_copy(update={"text": text}),
                pending.sources,
                target=pending.target,
                original=pending.redacted_original,
                faithful=pending.faithful,
            )
            or PRIVATE.search(text)
            or not matches_language(text, pending.language)
        ):
            raise Unverified
    if text == pending.original:
        raise Unverified
    before = stored_text(item) if item else None
    after = {"type": before["type"] if before else "manual", "text": text}
    if after["type"] == "repository":
        after["override"] = text
    id_, item_id = uuid4(), item["id"] if item else uuid4()
    db.execute(
        insert(history).values(
            id=id_,
            user_id=owner,
            cv_id=cv_id,
            item_id=item_id,
            section_id=section["id"],
            before=before,
            after=after,
            revision=document["revision"] + 1,
        )
    )
    if item:
        saved = update_text(db, document, item, after)
    else:
        saved = cv_content.add_items(
            db,
            document,
            section,
            ItemCreate(expected_revision=document["revision"], manual=ManualContent(text=text)),
            manual_item_id=item_id,
        )
    state.discard(key, data.suggestion_id)
    return {"cv": saved, "history_id": id_}


def list_history(db, owner: UUID, cv_id: UUID, *, offset: int, limit: int):
    cv_service.get_cv(db, owner, cv_id)
    return [
        dict(row)
        for row in db.execute(
            select(history)
            .where(*cv_service.owned(history, owner, cv_id))
            .order_by(history.c.revision.desc())
            .offset(offset)
            .limit(limit)
        ).mappings()
    ]


def restore(db, owner: UUID, cv_id: UUID, id_: UUID, data: Restore) -> dict:
    document = cv_service.get_cv(db, owner, cv_id, data.expected_revision)
    row = (
        db.execute(
            select(history).where(
                *cv_service.owned(history, owner, cv_id),
                history.c.id == id_,
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ResourceNotFound
    item = cv_service.child(db, items, document, row["item_id"])
    if (
        row["restored_at"]
        or item["section_id"] != row["section_id"]
        or stored_text(item) != row["after"]
    ):
        raise cv_service.CVConflict
    if row["before"] is None and any(
        item["content_snapshot"].get(k) for k in ("title", "subtitle")
    ):
        raise cv_service.CVConflict
    db.execute(update(history).where(history.c.id == id_).values(restored_at=datetime.now(UTC)))
    if row["before"] is None:
        cv_service.delete_child(db, items, document, item["id"])
        return {"cv": cv_service.finish(db, document)}
    return {"cv": update_text(db, document, item, row["before"])}
