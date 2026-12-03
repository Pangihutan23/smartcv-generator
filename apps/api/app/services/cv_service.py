"""Owned CV operations. All document mutations acquire the same parent row lock."""

from collections import defaultdict
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from app.core.cv_templates import CV_TYPES, LANGUAGES, SECTION_PRESETS, TEMPLATES
from app.core.exceptions import ApplicationError, ResourceNotFound
from app.models.cv import cvs, items, sections
from app.models.user import User
from app.schemas.cv import (
    CVCreate,
    CVUpdate,
    Duplicate,
    ListOptions,
    PersonalDetails,
    SectionCreate,
)
from app.schemas.cv_design import merge_design


class InvalidCV(ApplicationError):
    status = 422
    code = "invalid_cv"
    message = "This operation is not valid for the CV."


class CVConflict(ApplicationError):
    status = 409
    code = "cv_conflict"
    message = "This CV changed. Review the latest version before saving again."


class DuplicateContent(ApplicationError):
    status = 409
    code = "duplicate_cv_content"
    message = "This section already contains one or more of the selected entries."


class ConfirmCV(ApplicationError):
    status = 400
    code = "cv_confirmation_required"
    message = "Confirm permanent removal to continue."


def owned(table, user_id, cv_id):
    cv_column = table.c.id if table is cvs else table.c.cv_id
    return (table.c.user_id == user_id, cv_column == cv_id)


def get_cv(db: Session, user_id: UUID, cv_id: UUID, revision: int | None = None) -> dict:
    statement = select(cvs).where(*owned(cvs, user_id, cv_id))
    row = db.execute(statement.with_for_update(read=revision is None)).mappings().one_or_none()
    if row is None:
        raise ResourceNotFound
    if revision is not None and row["revision"] != revision:
        raise CVConflict
    return dict(row)


def child(db, table, cv, child_id):
    row = (
        db.execute(
            select(table).where(*owned(table, cv["user_id"], cv["id"]), table.c.id == child_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ResourceNotFound
    return dict(row)


def children(db, table, cv, section_id=None, *, section_ids=None):
    statement = select(table).where(*owned(table, cv["user_id"], cv["id"]))
    if section_id is not None:
        statement = statement.where(table.c.section_id == section_id)
    if section_ids is not None:
        statement = statement.where(table.c.section_id.in_(section_ids))
    return [dict(row) for row in db.execute(statement.order_by(table.c.display_order)).mappings()]


def item_visible(item: dict) -> bool:
    return item["display_override"].get("is_hidden") is not True


def detail(db, cv, *, visible_only=False):
    results = children(db, sections, cv)
    if visible_only:
        results = [section for section in results if section["is_visible"]]
    grouped = defaultdict(list)
    if results:
        visible_ids = [section["id"] for section in results] if visible_only else None
        for item in children(db, items, cv, section_ids=visible_ids):
            if visible_only and not item_visible(item):
                continue
            item.pop("user_id")
            grouped[item["section_id"]].append(item)
    for section in results:
        section.pop("user_id")
        section["items"] = grouped[section["id"]]
    personal_visible = any(section["section_type"] == "personal" for section in results)
    if visible_only and not personal_visible:
        cv = {
            **cv,
            "personal_details_snapshot": {},
            "design_settings": {**cv.get("design_settings", {}), "photo": None},
        }
    return {
        **cv,
        "sections": results,
        "template": TEMPLATES[(cv["template_key"], cv["template_version"])],
    }


def list_cvs(db: Session, user_id: UUID, opts: ListOptions) -> list[dict]:
    statement = select(
        *[
            column
            for column in cvs.c
            if column.name not in {"personal_details_snapshot", "design_settings"}
        ]
    ).where(cvs.c.user_id == user_id)
    if opts.status:
        statement = statement.where(cvs.c.status == opts.status)
    if opts.search:
        statement = statement.where(cvs.c.title.icontains(opts.search, autoescape=True))
    return [
        dict(row)
        for row in db.execute(statement.order_by(cvs.c.updated_at.desc(), cvs.c.id)).mappings()
    ]


def create(db: Session, user_id: UUID, data: CVCreate):
    details = {}
    if data.use_account_details:
        user = db.execute(select(User.full_name, User.email).where(User.id == user_id)).one()
        details = {"full_name": user.full_name, "email": user.email}
    row = (
        db.execute(
            insert(cvs)
            .values(
                id=uuid4(),
                user_id=user_id,
                personal_details_snapshot=details,
                **data.model_dump(exclude={"use_account_details"}),
            )
            .returning(cvs)
        )
        .mappings()
        .one()
    )
    result = detail(db, dict(row))
    db.commit()
    return result


def finish(db, cv, **changes):
    now = datetime.now(UTC)
    row = (
        db.execute(
            update(cvs)
            .where(*owned(cvs, cv["user_id"], cv["id"]))
            .values(
                **changes,
                updated_at=now,
                last_saved_at=now,
                revision=cv["revision"] + 1,
            )
            .returning(cvs)
        )
        .mappings()
        .one()
    )
    result = detail(db, dict(row))
    db.commit()
    return result


def update_cv(db: Session, cv: dict, data: CVUpdate):
    changes = data.model_dump(exclude_unset=True, exclude={"expected_revision", "design_settings"})
    for key in ("title", "cv_type", "language", "template_key", "template_version", "status"):
        if key in changes and changes[key] is None:
            raise InvalidCV
    updated = {**cv, **changes}
    if (
        updated["cv_type"] not in CV_TYPES
        or updated["language"] not in LANGUAGES
        or (updated["template_key"], updated["template_version"]) not in TEMPLATES
    ):
        raise InvalidCV
    if data.design_settings is not None:
        changes["design_settings"] = merge_design(
            cv["design_settings"],
            data.design_settings,
            remember=True,
        )
    return finish(db, cv, **changes)


def save_personal(db: Session, cv: dict, data: PersonalDetails):
    changes = data.model_dump(mode="json", exclude_unset=True, exclude={"expected_revision"})
    values = {
        key: value for key, value in (cv["personal_details_snapshot"] | changes).items() if value
    }
    return finish(db, cv, personal_details_snapshot=values)


def duplicate(db: Session, cv: dict, data: Duplicate):
    new_id = uuid4()
    values = {
        key: cv[key]
        for key in (
            "user_id",
            "title",
            "cv_type",
            "target_position",
            "target_company",
            "description",
            "language",
            "template_key",
            "template_version",
            "personal_details_snapshot",
            "design_settings",
        )
    }
    if data.title is not None:
        values["title"] = data.title
    row = db.execute(insert(cvs).values(id=new_id, **values).returning(cvs)).mappings().one()
    id_map = {}
    for section in children(db, sections, cv):
        id_map[section["id"]] = new_section_id = uuid4()
        section.update(id=new_section_id, cv_id=new_id)
        db.execute(
            insert(sections).values(
                **{
                    key: value
                    for key, value in section.items()
                    if key not in {"created_at", "updated_at"}
                }
            )
        )
    for item in children(db, items, cv):
        item.update(id=uuid4(), cv_id=new_id, section_id=id_map[item["section_id"]])
        db.execute(
            insert(items).values(
                **{
                    key: value
                    for key, value in item.items()
                    if key not in {"created_at", "updated_at"}
                }
            )
        )
    result = detail(db, dict(row))
    db.commit()
    return result


def next_order(db, table, cv, section_id=None):
    statement = select(func.max(table.c.display_order)).where(
        *owned(table, cv["user_id"], cv["id"])
    )
    if section_id is not None:
        statement = statement.where(table.c.section_id == section_id)
    maximum = db.scalar(statement)
    return 0 if maximum is None else maximum + 1


def add_section(db: Session, cv: dict, data: SectionCreate):
    preset = SECTION_PRESETS[data.preset]
    fixed = data.preset not in {"custom", "manual"}
    if (
        fixed
        and db.scalar(
            select(sections.c.id).where(
                *owned(sections, cv["user_id"], cv["id"]),
                sections.c.section_key == data.preset,
            )
        )
        is not None
    ):
        raise DuplicateContent
    order = next_order(db, sections, cv)
    if len(children(db, sections, cv)) >= 200:
        raise InvalidCV
    db.execute(
        insert(sections).values(
            id=uuid4(),
            user_id=cv["user_id"],
            cv_id=cv["id"],
            title=data.title or preset["titles"][cv["language"]],
            section_key=data.preset if fixed else str(uuid4()),
            section_type=preset["type"],
            settings={"category": data.preset} if preset["type"] == "repository" else {},
            display_order=order,
        )
    )
    return finish(db, cv)


def update_child(db, table, cv, child_id, **changes):
    db.execute(
        update(table)
        .where(
            *owned(table, cv["user_id"], cv["id"]),
            table.c.id == child_id,
        )
        .values(**changes, updated_at=datetime.now(UTC))
    )


def delete_child(db, table, cv, child_id):
    db.execute(
        delete(table).where(
            *owned(table, cv["user_id"], cv["id"]),
            table.c.id == child_id,
        )
    )


def reorder(db, table, cv, ids, section_id=None):
    current = {row["id"]: row["display_order"] for row in children(db, table, cv, section_id)}
    if len(ids) != len(current) or set(ids) != current.keys():
        raise InvalidCV
    for order, item_id in enumerate(ids):
        if current[item_id] != order:
            update_child(db, table, cv, item_id, display_order=order)
    return finish(db, cv)
