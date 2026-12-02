"""Capture authorized repository data as independent CV snapshots."""

from hashlib import sha256
from json import dumps
from uuid import uuid4

from fastapi.encoders import jsonable_encoder
from sqlalchemy import insert

from app.core.cv_templates import SOURCE_CATEGORIES
from app.core.exceptions import ResourceNotFound
from app.models.cv import items
from app.schemas.cv import ItemCreate, ItemUpdate, Refresh
from app.services import cv_service as cv
from app.services import repository_service as repository


class SourceChanged(cv.CVConflict):
    code = "cv_source_changed"
    message = "The repository entry changed again. Compare it before confirming."


def source_snapshot(db, user_id, category_key, source_id):
    category = SOURCE_CATEGORIES.get(category_key)
    if category is None:
        raise ResourceNotFound
    data = repository.get_item(db, user_id, category, source_id)
    omit = {category.title, category.subtitle, "description", "section_id"}
    fields = [
        {"key": field.name, "label": field.label, "kind": field.kind, "value": data[field.name]}
        for field in category.fields
        if field.name not in omit and data.get(field.name) not in (None, "", [], {})
    ]
    skills = []
    for skill_id in data.get("skill_ids", []):
        try:
            skill = repository.get_item(db, user_id, SOURCE_CATEGORIES["skills"], skill_id)
        except ResourceNotFound:
            continue
        skills.append(skill["name"])
    if skills:
        fields.append({"key": "skills", "label": "Skills", "kind": "list", "value": sorted(skills)})
    return jsonable_encoder(
        {
            "title": data.get(category.title) or "",
            "subtitle": data.get(category.subtitle) or "",
            "text": data.get("description") or "",
            "fields": fields,
        }
    )


def add_items(db, document, section, data: ItemCreate, *, manual_item_id=None):
    category = section["settings"].get("category")
    existing = cv.children(db, items, document, section["id"])
    if section["section_type"] == "personal" or len(existing) + max(len(data.sources), 1) > 200:
        raise cv.InvalidCV
    if section["section_type"] == "summary" and (data.sources or existing):
        raise cv.InvalidCV

    records = {}
    if data.manual:
        records[(None, None)] = {
            "item_type": "manual",
            "content_snapshot": {
                **data.manual.model_dump(),
                "fields": [],
            },
        }
    else:
        already = {(item["source_category"], item["source_id"]) for item in existing}
        for source in data.sources:
            pair = (source.category, source.id)
            if pair in already or pair in records:
                raise cv.DuplicateContent
            if category is not None and category != source.category:
                raise cv.InvalidCV
            records[pair] = {
                "item_type": "repository",
                "content_snapshot": source_snapshot(db, document["user_id"], *pair),
            }
    order = cv.next_order(db, items, document, section["id"])
    db.execute(
        insert(items),
        [
            {
                "id": (manual_item_id if data.manual else None) or uuid4(),
                "cv_id": document["id"],
                "user_id": document["user_id"],
                "section_id": section["id"],
                "source_category": source_category,
                "source_id": source_id,
                "display_order": index,
                **record,
            }
            for index, ((source_category, source_id), record) in enumerate(
                records.items(), start=order
            )
        ],
    )
    return cv.finish(db, document)


def update_item(db, document, item, data: ItemUpdate, *, preserve_omitted=False):
    if data.manual is not None and item["item_type"] == "manual":
        changes = {"content_snapshot": {**data.manual.model_dump(), "fields": []}}
    elif data.display_override is not None and item["item_type"] == "repository":
        visibility = {"is_hidden": True} if not cv.item_visible(item) else {}
        changes = {
            "display_override": visibility
            | data.display_override.model_dump(exclude_none=True, exclude_unset=preserve_omitted)
        }
    else:
        raise cv.InvalidCV
    cv.update_child(db, items, document, item["id"], **changes)
    return cv.finish(db, document)


def refresh(db, document, item, data: Refresh):
    if item["item_type"] != "repository":
        raise cv.InvalidCV
    previous = item["content_snapshot"]
    try:
        latest = source_snapshot(
            db, document["user_id"], item["source_category"], item["source_id"]
        )
    except ResourceNotFound:
        return {"status": "missing", "previous": previous}
    digest = sha256(dumps(latest, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    if data.confirm:
        if digest != data.source_digest:
            raise SourceChanged
        if latest != previous:
            cv.update_child(db, items, document, item["id"], content_snapshot=latest)
            return {"status": "refreshed", "cv": cv.finish(db, document)}
    return {
        "status": "changed" if previous != latest else "unchanged",
        "previous": previous,
        "latest": latest,
        "source_digest": digest,
        "expected_revision": document["revision"],
    }
