"""Authenticated Flexible CV Builder endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUserID, DatabaseSession
from app.api.v1.endpoints.cv_export import private_html
from app.core.cv_templates import (
    CV_TYPES,
    LANGUAGES,
    PALETTES,
    SECTION_PRESETS,
    SOURCE_CATEGORIES,
    TEMPLATES,
)
from app.models.cv import cvs, items, sections
from app.rendering.gallery_sample import sample_html
from app.rendering.render_schemas import PageSize
from app.schemas.cv import (
    CVCreate,
    CVUpdate,
    Duplicate,
    ItemCreate,
    ItemUpdate,
    ItemVisibility,
    ListOptions,
    PersonalDetails,
    PickerOptions,
    Refresh,
    Reorder,
    SectionCreate,
    SectionUpdate,
)
from app.schemas.repository import IndexPage, SearchOptions
from app.services import cv_content as content
from app.services import cv_service as service
from app.services.repository_service import search_index

router = APIRouter(tags=["CV builder"])


@router.get("/cv-templates")
def templates(_: CurrentUserID) -> dict:
    return {
        "templates": list(TEMPLATES.values()),
        "cv_types": CV_TYPES,
        "languages": LANGUAGES,
        "section_presets": SECTION_PRESETS,
        "source_categories": {key: value.label for key, value in SOURCE_CATEGORIES.items()},
        "palettes": PALETTES,
    }


@router.get("/cv-templates/{key}/{version}/sample")
def render_template_sample(key: str, version: int, _: CurrentUserID, paper: PageSize = "A4"):
    return private_html(sample_html(key, version, paper))


@router.post("/cvs", status_code=201)
def create(db: DatabaseSession, user_id: CurrentUserID, data: CVCreate) -> dict:
    return service.create(db, user_id, data)


@router.get("/cvs")
def list_documents(
    db: DatabaseSession, user_id: CurrentUserID, opts: Annotated[ListOptions, Query()]
) -> list[dict]:
    return service.list_cvs(db, user_id, opts)


@router.get("/cvs/{cv_id}")
def get_document(cv_id: UUID, db: DatabaseSession, user_id: CurrentUserID) -> dict:
    return service.detail(db, service.get_cv(db, user_id, cv_id))


@router.patch("/cvs/{cv_id}")
def update(cv_id: UUID, db: DatabaseSession, user_id: CurrentUserID, data: CVUpdate) -> dict:
    return service.update_cv(db, service.get_cv(db, user_id, cv_id, data.expected_revision), data)


@router.delete("/cvs/{cv_id}", status_code=204)
def delete(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    expected_revision: Annotated[int, Query(ge=1)],
    confirm: bool = False,
) -> Response:
    cv = service.get_cv(db, user_id, cv_id, expected_revision)
    if not confirm:
        raise service.ConfirmCV
    service.delete_child(db, cvs, cv, cv_id)
    db.commit()
    return Response(status_code=204)


@router.post("/cvs/{cv_id}/duplicate", status_code=201)
def duplicate(cv_id: UUID, db: DatabaseSession, user_id: CurrentUserID, data: Duplicate) -> dict:
    return service.duplicate(db, service.get_cv(db, user_id, cv_id, data.expected_revision), data)


@router.get("/cvs/{cv_id}/preview")
def preview(cv_id: UUID, db: DatabaseSession, user_id: CurrentUserID) -> dict:
    return service.detail(db, service.get_cv(db, user_id, cv_id), visible_only=True)


@router.patch("/cvs/{cv_id}/personal-details")
def personal(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: PersonalDetails,
) -> dict:
    return service.save_personal(
        db, service.get_cv(db, user_id, cv_id, data.expected_revision), data
    )


@router.post("/cvs/{cv_id}/sections", status_code=201)
def add_section(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: SectionCreate,
) -> dict:
    return service.add_section(db, service.get_cv(db, user_id, cv_id, data.expected_revision), data)


@router.put("/cvs/{cv_id}/sections/reorder")
def reorder_sections(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: Reorder,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision)
    return service.reorder(db, sections, cv, data.ids)


@router.patch("/cvs/{cv_id}/sections/{section_id}")
def update_section(
    cv_id: UUID,
    section_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: SectionUpdate,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision)
    section = service.child(db, sections, cv, section_id)
    changes = data.model_dump(exclude_none=True, exclude={"expected_revision"})
    if placement := changes.pop("placement", None):
        design = TEMPLATES[(cv["template_key"], cv["template_version"])].get("design")
        if not design or (placement != "default" and placement not in design["regions"]):
            raise service.InvalidCV
        settings = section["settings"].copy()
        if placement == "default":
            settings.pop("placement", None)
        else:
            settings["placement"] = placement
        changes["settings"] = settings
    service.update_child(db, sections, cv, section["id"], **changes)
    return service.finish(db, cv)


@router.delete("/cvs/{cv_id}/sections/{section_id}")
def remove_section(
    cv_id: UUID,
    section_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    expected_revision: Annotated[int, Query(ge=1)],
    confirm: bool = False,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, expected_revision)
    section = service.child(db, sections, cv, section_id)
    if not confirm:
        raise service.ConfirmCV
    service.delete_child(db, sections, cv, section["id"])
    return service.finish(db, cv)


@router.get("/cvs/{cv_id}/available-content")
def available(
    cv_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    opts: Annotated[PickerOptions, Query()],
) -> IndexPage:
    service.get_cv(db, user_id, cv_id)
    return IndexPage.model_validate(
        search_index(
            db,
            user_id,
            SearchOptions(
                q=opts.search, category=opts.category, limit=opts.limit, offset=opts.offset
            ),
            excluded=frozenset({"custom-sections"}),
        )
    )


@router.get("/cvs/{cv_id}/available-content/{category}/{source_id}")
def available_detail(
    cv_id: UUID,
    category: str,
    source_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
) -> dict:
    service.get_cv(db, user_id, cv_id)
    return content.source_snapshot(db, user_id, category, source_id)


@router.post("/cvs/{cv_id}/sections/{section_id}/items", status_code=201)
def add_items(
    cv_id: UUID,
    section_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: ItemCreate,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision)
    return content.add_items(db, cv, service.child(db, sections, cv, section_id), data)


@router.patch("/cvs/{cv_id}/items/{item_id}")
def update_item(
    cv_id: UUID,
    item_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: ItemUpdate,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision)
    return content.update_item(db, cv, service.child(db, items, cv, item_id), data)


@router.patch("/cvs/{cv_id}/items/{item_id}/visibility")
def item_visibility(
    cv_id: UUID,
    item_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: ItemVisibility,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision)
    item = service.child(db, items, cv, item_id)
    section = service.child(db, sections, cv, item["section_id"])
    if section["section_type"] == "summary":
        raise service.InvalidCV
    if service.item_visible(item) == data.is_visible:
        return service.detail(db, cv)
    override = dict(item["display_override"])
    if data.is_visible:
        override.pop("is_hidden", None)
    else:
        override["is_hidden"] = True
    service.update_child(db, items, cv, item_id, display_override=override)
    return service.finish(db, cv)


@router.delete("/cvs/{cv_id}/items/{item_id}")
def remove_item(
    cv_id: UUID,
    item_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    expected_revision: Annotated[int, Query(ge=1)],
    confirm: bool = False,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, expected_revision)
    item = service.child(db, items, cv, item_id)
    if not confirm:
        raise service.ConfirmCV
    service.delete_child(db, items, cv, item["id"])
    return service.finish(db, cv)


@router.put("/cvs/{cv_id}/sections/{section_id}/items/reorder")
def reorder_items(
    cv_id: UUID,
    section_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: Reorder,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision)
    section = service.child(db, sections, cv, section_id)
    return service.reorder(db, items, cv, data.ids, section["id"])


@router.post("/cvs/{cv_id}/items/{item_id}/refresh")
def refresh(
    cv_id: UUID,
    item_id: UUID,
    db: DatabaseSession,
    user_id: CurrentUserID,
    data: Refresh,
) -> dict:
    cv = service.get_cv(db, user_id, cv_id, data.expected_revision if data.confirm else None)
    return content.refresh(db, cv, service.child(db, items, cv, item_id), data)
