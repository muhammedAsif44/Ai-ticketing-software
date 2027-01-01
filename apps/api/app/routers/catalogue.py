"""Category, service and issue type routes. Rules: app/services/catalogue.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import CatalogueEntry, Category, IssueType, Service, Subcategory, User
from app.routers.deps import CurrentUserDep, DbSession, require
from app.schemas.catalogue import (
    CatalogueEntryCreate,
    CatalogueEntryOut,
    CatalogueEntryUpdate,
    TicketOptions,
)
from app.schemas.common import ListParams, Page
from app.services import catalogue, directory

CanRead = Annotated[User, Depends(require("ticket_setup", "read"))]
CanCreate = Annotated[User, Depends(require("ticket_setup", "create"))]
CanUpdate = Annotated[User, Depends(require("ticket_setup", "update"))]
CanDelete = Annotated[User, Depends(require("ticket_setup", "delete"))]
Params = Annotated[ListParams, Query()]


def entry_router(model: type[CatalogueEntry], path: str, one: str) -> APIRouter:
    """Get, edit and delete routes for one entry of a list."""
    router = APIRouter(prefix=f"/api/{path}", tags=["ticket setup"])

    def get_entry(
        entry_id: uuid.UUID, user: CanRead, db: DbSession
    ) -> CatalogueEntryOut:
        return catalogue.entry_out(db, directory.get_entry(db, model, entry_id))

    def update_entry(
        entry_id: uuid.UUID, data: CatalogueEntryUpdate, user: CanUpdate, db: DbSession
    ) -> CatalogueEntryOut:
        record = directory.get_entry(db, model, entry_id)
        directory.update_entry(db, record, data)
        db.commit()
        return catalogue.entry_out(db, record)

    def delete_entry(entry_id: uuid.UUID, user: CanDelete, db: DbSession) -> None:
        catalogue.delete_entry(db, directory.get_entry(db, model, entry_id))
        db.commit()

    # name: becomes the function name in the generated web client.
    router.add_api_route(
        "/{entry_id}", get_entry, responses={404: {}}, name=f"get_{one}"
    )
    router.add_api_route(
        "/{entry_id}",
        update_entry,
        methods=["PATCH"],
        responses={404: {}, 409: {}},
        name=f"update_{one}",
    )
    router.add_api_route(
        "/{entry_id}",
        delete_entry,
        methods=["DELETE"],
        status_code=status.HTTP_204_NO_CONTENT,
        responses={404: {}, 409: {}},
        name=f"delete_{one}",
    )
    return router


def list_router(
    model: type[Category] | type[Service] | type[IssueType], path: str, one: str
) -> APIRouter:
    """The routes above, plus list and add."""
    router = entry_router(model, path, one)

    def list_entries(
        params: Params, user: CanRead, db: DbSession
    ) -> Page[CatalogueEntryOut]:
        return catalogue.list_entries(db, model, params)

    def create_entry(
        data: CatalogueEntryCreate, user: CanCreate, db: DbSession
    ) -> CatalogueEntryOut:
        record = directory.create_entry(db, model, data)
        db.commit()
        return catalogue.entry_out(db, record)

    router.add_api_route("", list_entries, name=f"list_{path.replace('-', '_')}")
    router.add_api_route(
        "",
        create_entry,
        methods=["POST"],
        status_code=status.HTTP_201_CREATED,
        responses={409: {}},
        name=f"create_{one}",
    )
    return router


categories = list_router(Category, "categories", "category")
services = list_router(Service, "services", "service")
issue_types = list_router(IssueType, "issue-types", "issue_type")
subcategories = entry_router(Subcategory, "subcategories", "subcategory")
options = APIRouter(prefix="/api/ticket-options", tags=["ticket setup"])


@categories.get("/{category_id}/subcategories", responses={404: {}})
def list_subcategories(
    category_id: uuid.UUID, params: Params, user: CanRead, db: DbSession
) -> Page[CatalogueEntryOut]:
    category = directory.get_entry(db, Category, category_id)
    return catalogue.list_entries(
        db, Subcategory, params, Subcategory.category_id == category.id
    )


@categories.post(
    "/{category_id}/subcategories",
    status_code=status.HTTP_201_CREATED,
    responses={404: {}, 409: {}},
)
def create_subcategory(
    category_id: uuid.UUID, data: CatalogueEntryCreate, user: CanCreate, db: DbSession
) -> CatalogueEntryOut:
    category = directory.get_entry(db, Category, category_id)
    record = directory.create_entry(db, Subcategory, data, category_id=category.id)
    db.commit()
    return catalogue.entry_out(db, record)


@options.get("")
def get_ticket_options(user: CurrentUserDep, db: DbSession) -> TicketOptions:
    """Categories, services and issue types, for ticket forms and filters."""
    return catalogue.options(db, user)
