from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.api.deps import CurrentUserID, DatabaseSession
from app.core.repository_catalog import CATEGORIES, Category
from app.schemas.repository import (
    CategoryInfo,
    IndexPage,
    ListOptions,
    SearchOptions,
    category_info,
    schemas,
)
from app.services import repository_service as service

router = APIRouter(tags=["personal repository"])


@router.get("/repository/categories")
def categories(_: CurrentUserID) -> list[CategoryInfo]:
    return [category_info(category) for category in CATEGORIES]


@router.get("/repository/summary")
def summary(db: DatabaseSession, user_id: CurrentUserID) -> dict[str, int]:
    return service.summary(db, user_id)


@router.get("/repository/search")
def search(
    db: DatabaseSession, user_id: CurrentUserID, opts: Annotated[SearchOptions, Query()]
) -> IndexPage:
    return IndexPage.model_validate(service.search_index(db, user_id, opts))


@router.get("/repository/recent")
def recent(
    db: DatabaseSession,
    user_id: CurrentUserID,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> IndexPage:
    return IndexPage.model_validate(
        service.search_index(db, user_id, SearchOptions(limit=limit, offset=offset))
    )


def category_router(category: Category) -> APIRouter:
    routes = APIRouter(prefix=f"/{category.path}", tags=[category.label])
    models = schemas[category.path]

    @routes.get("", response_model=models.page)
    def list_entries(
        db: DatabaseSession, user_id: CurrentUserID, opts: Annotated[ListOptions, Query()]
    ) -> dict:
        return service.list_items(db, user_id, category, opts)

    @routes.post("", response_model=models.item, status_code=201)
    def create_entry(data: models.create, db: DatabaseSession, user_id: CurrentUserID) -> dict:
        return service.save_item(db, user_id, category, data)

    @routes.get("/{item_id}", response_model=models.item)
    def read_entry(item_id: UUID, db: DatabaseSession, user_id: CurrentUserID) -> dict:
        return service.get_item(db, user_id, category, item_id)

    @routes.patch("/{item_id}", response_model=models.item)
    def update_entry(
        item_id: UUID, data: models.patch, db: DatabaseSession, user_id: CurrentUserID
    ) -> dict:
        return service.save_item(db, user_id, category, data, item_id)

    @routes.delete("/{item_id}", status_code=204)
    def delete_entry(
        item_id: UUID, db: DatabaseSession, user_id: CurrentUserID, confirm: bool = False
    ) -> Response:
        service.delete_item(db, user_id, category, item_id, confirm=confirm)
        return Response(status_code=204)

    return routes


for category in CATEGORIES:
    router.include_router(category_router(category))
