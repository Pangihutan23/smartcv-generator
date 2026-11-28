import unicodedata
from collections import defaultdict
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ValidationError
from sqlalchemy import delete, func, insert, literal, or_, select, union_all, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ApplicationError, ResourceNotFound
from app.core.repository_catalog import BY_PATH, CATALOG_NAMES, CATEGORIES, Category
from app.models.repository import catalogs, links, tables
from app.schemas.repository import ListOptions, SearchOptions, schemas


class InvalidEntry(ApplicationError):
    status = 422
    code = "invalid_repository_entry"
    message = "Check the entry fields and references."


class InvalidDates(InvalidEntry):
    code = "invalid_dates"
    message = "End dates must follow start dates. Current entries cannot have an end date."


class InvalidGPA(InvalidEntry):
    code = "invalid_gpa"
    message = "GPA must be within the selected scale."


class ConfirmationRequired(ApplicationError):
    status = 400
    code = "confirmation_required"
    message = "Confirm this deletion before continuing."


class EntryConflict(ApplicationError):
    status = 409
    code = "repository_conflict"
    message = "The name already exists or a related entry changed. Review your data and retry."


class EntryInUse(EntryConflict):
    code = "entry_in_use"
    message = "This entry is still in use. Remove its links or entries before deleting it."


def normalized_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def search_pattern(value: str) -> str:
    return "%" + value.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def selected_columns(category: Category) -> tuple:
    table = tables[category.path]
    catalog = catalogs.get(category.path)
    names = CATALOG_NAMES.get(category.path, ())
    columns = [table.c.id, table.c.created_at, table.c.updated_at]
    columns.extend(
        catalog.c[field.name] if field.name in names else table.c[field.name]
        for field in category.fields
    )
    if catalog is None:
        return select(*columns).select_from(table), table.c[category.title], None, table
    statement = select(*columns, table.c.catalog_id).select_from(
        table.join(
            catalog,
            (catalog.c.id == table.c.catalog_id) & (catalog.c.user_id == table.c.user_id),
        )
    )
    return statement, catalog.c[category.title], catalog, table


def search_condition(category: Category, table: Any, catalog: Any, query: str) -> Any:
    pattern = search_pattern(query)
    names = CATALOG_NAMES.get(category.path, ())
    columns = [
        catalog.c[field.name] if field.name in names else table.c[field.name]
        for field in category.fields
        if field.kind in {"text", "long", "choice"}
    ]
    conditions = [column.ilike(pattern, escape="\\") for column in columns]
    if catalog is not None or category.path == "custom-sections":
        source = catalog if catalog is not None else table
        conditions.append(
            source.c.normalized_name.ilike(search_pattern(normalized_name(query)), escape="\\")
        )
    return or_(*conditions)


def checked_references(db: Session, user_id: UUID, category: Category, record: dict) -> None:
    section_id = record.get("section_id")
    if section_id is not None:
        table = tables["custom-sections"]
        if (
            db.scalar(
                select(table.c.id).where(table.c.user_id == user_id, table.c.id == section_id)
            )
            is None
        ):
            raise InvalidEntry
    skill_ids = record.get("skill_ids", [])
    if skill_ids:
        table = tables["skills"]
        owned = set(
            db.scalars(
                select(table.c.id).where(table.c.user_id == user_id, table.c.id.in_(skill_ids))
            )
        )
        if owned != set(skill_ids):
            raise InvalidEntry
    for start_key, end_key in (("start_date", "end_date"), ("issue_date", "expiration_date")):
        start, end = record.get(start_key), record.get(end_key)
        if start and end and end < start:
            raise InvalidDates
    if category.active_field and record[category.active_field] and record.get("end_date"):
        raise InvalidDates
    if record.get("gpa") is not None and record["gpa"] > record["gpa_scale"]:
        raise InvalidGPA


def attach_skill_ids(db: Session, user_id: UUID, category: Category, rows: list[dict]) -> None:
    link = links.get(category.path)
    if link is None or not rows:
        return
    indexed = defaultdict(list)
    ids = [row["id"] for row in rows]
    for entry_id, skill_id in db.execute(
        select(link.c.entry_id, link.c.skill_id)
        .where(link.c.user_id == user_id, link.c.entry_id.in_(ids))
        .order_by(link.c.id)
    ):
        indexed[entry_id].append(skill_id)
    for row in rows:
        row["skill_ids"] = indexed[row["id"]]


def get_item(
    db: Session, user_id: UUID, category: Category, item_id: UUID, *, lock: bool = False
) -> dict:
    statement, _, _, table = selected_columns(category)
    statement = statement.where(table.c.user_id == user_id, table.c.id == item_id)
    if lock:
        statement = statement.with_for_update(of=table)
    raw = db.execute(statement).mappings().one_or_none()
    if raw is None:
        raise ResourceNotFound
    row = dict(raw)
    attach_skill_ids(db, user_id, category, [row])
    return row


def list_items(db: Session, user_id: UUID, category: Category, opts: ListOptions) -> dict:
    statement, title, catalog, table = selected_columns(category)
    statement = statement.where(table.c.user_id == user_id)
    if opts.q.strip():
        statement = statement.where(search_condition(category, table, catalog, opts.q))
    if opts.active is not None:
        if not category.active_field:
            raise InvalidEntry
        statement = statement.where(table.c[category.active_field] == opts.active)
    if opts.section_id is not None:
        if category.path != "custom-entries":
            raise InvalidEntry
        statement = statement.where(table.c.section_id == opts.section_id)
    if opts.kind is not None:
        field = next((item for item in category.fields if item.choices), None)
        if field is None or opts.kind not in field.choices:
            raise InvalidEntry
        source = catalog if category.path == "skills" else table
        statement = statement.where(source.c[field.name] == opts.kind)
    ordered = {
        "updated_desc": table.c.updated_at.desc(),
        "created_desc": table.c.created_at.desc(),
        "title_asc": func.lower(title).asc(),
    }[opts.sort]
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    rows = [
        dict(row)
        for row in db.execute(
            statement.order_by(ordered, table.c.id).offset(opts.offset).limit(opts.limit)
        ).mappings()
    ]
    attach_skill_ids(db, user_id, category, rows)
    return {"items": rows, "total": total, "limit": opts.limit, "offset": opts.offset}


def save_item(
    db: Session, user_id: UUID, category: Category, payload: BaseModel, item_id: UUID | None = None,
    *, commit: bool = True,
) -> dict:
    table = tables[category.path]
    current = get_item(db, user_id, category, item_id, lock=True) if item_id is not None else {}
    submitted = payload.model_dump(exclude_unset=True)
    existing = {
        key: value
        for key, value in current.items()
        if key not in {"id", "created_at", "updated_at", "catalog_id"}
    }
    try:
        record = (
            schemas[category.path].create.model_validate({**existing, **submitted}).model_dump()
        )
    except ValidationError:
        raise InvalidEntry from None
    checked_references(db, user_id, category, record)
    skill_ids = record.pop("skill_ids", [])
    catalog = catalogs.get(category.path)
    catalog_id = current.get("catalog_id")
    try:
        if catalog is not None:
            catalog_values = {field: record.pop(field) for field in CATALOG_NAMES[category.path]}
            catalog_values["normalized_name"] = normalized_name(catalog_values["name"])
            if catalog_id is None:
                catalog_id = db.scalar(
                    insert(catalog)
                    .values(user_id=user_id, **catalog_values)
                    .returning(catalog.c.id)
                )
            elif submitted.keys() & catalog_values.keys():
                db.execute(
                    update(catalog)
                    .where(catalog.c.id == catalog_id, catalog.c.user_id == user_id)
                    .values(**catalog_values, updated_at=func.clock_timestamp())
                )
            record["catalog_id"] = catalog_id
        if category.path == "custom-sections":
            record["normalized_name"] = normalized_name(record["section_name"])
        if item_id is None:
            item_id = db.scalar(
                insert(table).values(user_id=user_id, **record).returning(table.c.id)
            )
        elif submitted:
            db.execute(
                update(table)
                .where(table.c.id == item_id, table.c.user_id == user_id)
                .values(**record, updated_at=func.clock_timestamp())
            )
        link = links.get(category.path)
        if link is not None and (not current or "skill_ids" in submitted):
            if current:
                db.execute(
                    delete(link).where(link.c.user_id == user_id, link.c.entry_id == item_id)
                )
            if skill_ids:
                db.execute(
                    insert(link),
                    [
                        {"user_id": user_id, "entry_id": item_id, "skill_id": skill_id}
                        for skill_id in skill_ids
                    ],
                )
        row = get_item(db, user_id, category, item_id)
        if commit:
            db.commit()
        return row
    except IntegrityError:
        if commit:
            db.rollback()
        raise EntryConflict from None


def delete_item(
    db: Session, user_id: UUID, category: Category, item_id: UUID, *, confirm: bool
) -> None:
    if not confirm:
        raise ConfirmationRequired
    existing = get_item(db, user_id, category, item_id, lock=True)
    table = tables[category.path]
    try:
        db.execute(delete(table).where(table.c.user_id == user_id, table.c.id == item_id))
        catalog = catalogs.get(category.path)
        if catalog is not None:
            db.execute(
                delete(catalog).where(
                    catalog.c.user_id == user_id, catalog.c.id == existing["catalog_id"]
                )
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise EntryInUse from None


def summary(db: Session, user_id: UUID) -> dict[str, int]:
    statement = union_all(
        *(
            select(literal(category.key), func.count())
            .select_from(tables[category.path])
            .where(tables[category.path].c.user_id == user_id)
            for category in CATEGORIES
        )
    )
    return dict(db.execute(statement).all())


def search_index(
    db: Session, user_id: UUID, opts: SearchOptions, *, excluded: frozenset[str] = frozenset()
) -> dict:
    categories = tuple(category for category in CATEGORIES if category.path not in excluded)
    if opts.category is not None:
        if opts.category not in BY_PATH or opts.category in excluded:
            raise InvalidEntry
        categories = (BY_PATH[opts.category],)
    queries = []
    for category in categories:
        statement, title, catalog, table = selected_columns(category)
        subtitle = literal(None)
        if category.subtitle:
            source = catalog if category.subtitle in CATALOG_NAMES.get(category.path, ()) else table
            subtitle = source.c[category.subtitle]
        statement = statement.with_only_columns(
            table.c.id,
            table.c.created_at,
            table.c.updated_at,
            literal(category.path).label("category"),
            title.label("title"),
            subtitle.label("subtitle"),
        )
        statement = statement.where(table.c.user_id == user_id)
        if opts.q.strip():
            statement = statement.where(search_condition(category, table, catalog, opts.q))
        queries.append(statement)
    combined = union_all(*queries).subquery()
    total = db.scalar(select(func.count()).select_from(combined))
    rows = db.execute(
        select(combined)
        .order_by(combined.c.updated_at.desc(), combined.c.category, combined.c.id)
        .offset(opts.offset)
        .limit(opts.limit)
    ).mappings()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "limit": opts.limit,
        "offset": opts.offset,
    }
