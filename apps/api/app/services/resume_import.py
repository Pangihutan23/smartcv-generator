"""Apply explicitly approved suggestions to the owner's existing repository."""

import hashlib
import hmac
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import jwt
from pydantic import BaseModel, TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import ApplicationError
from app.core.repository_catalog import BY_PATH
from app.models.repository import tables
from app.schemas.repository import ShortText, schemas
from app.schemas.resume_import import ApprovedItem, ImportRequest, ImportSummary
from app.services.repository_service import (
    EntryConflict,
    InvalidEntry,
    checked_references,
    normalized_name,
    save_item,
    selected_columns,
)
from apps.ml.resume_parsing.schemas import ExtractionResult, Item

SHORT_TEXT = TypeAdapter(ShortText)
AUDIENCE = "smartcv-resume-review"


class InvalidApproval(ApplicationError):
    status = 403
    code = "invalid_resume_approval"
    message = "This suggestion is expired or belongs to a different session. Parse the CV again."


class InvalidSelection(ApplicationError):
    status = 422
    code = "invalid_resume_selection"

    def __init__(self, index: int):
        self.message = f"Selected item {index} has invalid or incomplete repository fields."


def signing_key(secret: str) -> bytes:
    return hmac.digest(secret.encode(), AUDIENCE.encode(), hashlib.sha256)


def bind_preview(
    result: ExtractionResult, owner: UUID, session: UUID, secret: str
) -> ExtractionResult:
    expiration = datetime.now(UTC) + timedelta(hours=1)
    key = signing_key(secret)
    for item in result.items:
        item.can_remap = is_unclassified(item)
        item.approval_token = jwt.encode(
            {
                "sub": str(owner),
                "sid": str(session),
                "item": str(item.id),
                "category": item.category,
                "remap": item.can_remap,
                "exp": expiration,
                "aud": AUDIENCE,
            },
            key,
            algorithm="HS256",
        )
    return result


def is_unclassified(item: Item) -> bool:
    return item.category == "custom-entries" and item.group == "other"


def verify_selection(item: ApprovedItem, owner: UUID, session: UUID, key: bytes) -> None:
    try:
        claims = jwt.decode(
            item.approval_token,
            key,
            algorithms=["HS256"],
            audience=AUDIENCE,
            options={"require": ["sub", "sid", "item", "category", "remap", "exp", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise InvalidApproval from None
    if (claims["sub"], claims["sid"], claims["item"]) != (str(owner), str(session), str(item.id)):
        raise InvalidApproval
    if item.category != claims["category"] and claims["remap"] is not True:
        raise InvalidApproval


def value_key(value):
    if isinstance(value, str):
        return normalized_name(value)
    if isinstance(value, list):
        return tuple(map(value_key, value))
    if isinstance(value, dict):
        return tuple(sorted((key, value_key(item)) for key, item in value.items()))
    if isinstance(value, date):
        return value.isoformat()
    return value


def duplicate(db: Session, owner: UUID, category: str, candidate: BaseModel) -> bool:
    spec = BY_PATH[category]
    table = tables[category]
    values = candidate.model_dump()
    if category == "custom-sections":
        return find_section(db, owner, values["section_name"]) is not None
    statement, title, catalog, _ = selected_columns(spec)
    if catalog is not None:
        named = normalized_name(values[spec.title])
        return (
            db.scalar(
                select(table.c.id)
                .join(catalog, table.c.catalog_id == catalog.c.id)
                .where(
                    table.c.user_id == owner,
                    catalog.c.user_id == owner,
                    catalog.c.normalized_name == named,
                )
                .limit(1)
            )
            is not None
        )
    selected = statement.where(
        table.c.user_id == owner, func.lower(title) == values[spec.title].lower()
    )
    if category == "custom-entries":
        selected = selected.where(table.c.section_id == values["section_id"])
    fields = {field.name for field in spec.fields}
    key = {field: value_key(values[field]) for field in fields}
    return any(
        all(value_key(row[field]) == key[field] for field in fields)
        for row in db.execute(selected).mappings()
    )


def find_section(db: Session, owner: UUID, name: str) -> UUID | None:
    table = tables["custom-sections"]
    return db.scalar(
        select(table.c.id).where(
            table.c.user_id == owner, table.c.normalized_name == normalized_name(name)
        )
    )


def get_section(db: Session, owner: UUID, name: str) -> UUID:
    if existing := find_section(db, owner, name):
        return existing
    try:
        with db.begin_nested():
            payload = schemas["custom-sections"].create(section_name=name)
            return save_item(db, owner, BY_PATH["custom-sections"], payload, commit=False)["id"]
    except EntryConflict:
        if existing := find_section(db, owner, name):
            return existing
        raise


def candidate(db: Session, owner: UUID, item: ApprovedItem) -> BaseModel:
    values = dict(item.values)
    if item.category == "custom-entries" and "section_name" in values:
        if "section_id" in values:
            raise InvalidEntry
        values["section_id"] = get_section(
            db, owner, SHORT_TEXT.validate_python(values.pop("section_name"))
        )
    return schemas[item.category].create.model_validate(values)


def import_approved(
    db: Session,
    owner: UUID,
    session: UUID,
    secret: str,
    request: ImportRequest,
) -> ImportSummary:
    key = signing_key(secret)
    seen: set[UUID] = set()
    for index, item in enumerate(request.items, 1):
        verify_selection(item, owner, session, key)
        if item.id in seen or item.category not in BY_PATH:
            raise InvalidSelection(index)
        seen.add(item.id)

    counts: dict[str, int] = {}
    skipped = []
    # Serialize imports by owner. A scoped lock also protects repeated requests.
    lock = int.from_bytes(
        hashlib.sha256(b"resume-import" + owner.bytes).digest()[:8], byteorder="big", signed=True
    )
    try:
        db.execute(select(func.pg_advisory_xact_lock(lock)))
        for index, item in enumerate(request.items, 1):
            payload = None
            try:
                payload = candidate(db, owner, item)
                checked_references(db, owner, BY_PATH[item.category], payload.model_dump())
                if duplicate(db, owner, item.category, payload):
                    skipped.append(item.id)
                    continue
                with db.begin_nested():
                    save_item(db, owner, BY_PATH[item.category], payload, commit=False)
            except (ValidationError, InvalidEntry):
                raise InvalidSelection(index) from None
            except EntryConflict:
                if payload is not None and duplicate(db, owner, item.category, payload):
                    skipped.append(item.id)
                    continue
                raise
            counts[item.category] = counts.get(item.category, 0) + 1
        db.commit()
    except (ApplicationError, SQLAlchemyError):
        db.rollback()
        raise
    return ImportSummary(
        imported=sum(counts.values()), categories=counts, skipped_duplicates=skipped
    )
