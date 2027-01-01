"""Tag routes. Rules live in app/services/tags.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import User
from app.routers.deps import DbSession, StaffDep, require
from app.schemas.common import ListParams, Page
from app.schemas.tag import TagIn, TagMerge, TagOut
from app.services import tags

router = APIRouter(prefix="/api/tags", tags=["ticket setup"])

CanRead = Annotated[User, Depends(require("ticket_setup", "read"))]
CanCreate = Annotated[User, Depends(require("ticket_setup", "create"))]
CanUpdate = Annotated[User, Depends(require("ticket_setup", "update"))]
CanDelete = Annotated[User, Depends(require("ticket_setup", "delete"))]


@router.get("")
def list_tags(user: StaffDep, db: DbSession, search: str | None = None) -> list[str]:
    """Tag names for autocomplete, up to 20."""
    return tags.suggest(db, search)


@router.get("/usage")
def list_tag_usage(
    params: Annotated[ListParams, Query()], user: CanRead, db: DbSession
) -> Page[TagOut]:
    """Every tag with how many tickets have it."""
    return tags.list_tags(db, params)


@router.post("", status_code=status.HTTP_201_CREATED, responses={409: {}})
def create_tag(data: TagIn, user: CanCreate, db: DbSession) -> TagOut:
    tag = tags.create(db, data.name)
    db.commit()
    return tag


@router.patch("/{tag_id}", responses={404: {}, 409: {}})
def rename_tag(
    tag_id: uuid.UUID, data: TagIn, user: CanUpdate, db: DbSession
) -> TagOut:
    tag = tags.rename(db, tag_id, data.name)
    db.commit()
    return tag


@router.post("/{tag_id}/merge", responses={400: {}, 404: {}})
def merge_tag(
    tag_id: uuid.UUID, data: TagMerge, user: CanUpdate, db: DbSession
) -> TagOut:
    """Move this tag's tickets to another tag. Returns the tag that is left."""
    tag = tags.merge(db, user, tag_id, data.target_id)
    db.commit()
    return tag


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: {}})
def delete_tag(tag_id: uuid.UUID, user: CanDelete, db: DbSession) -> None:
    """Delete the tag and take it off every ticket."""
    tags.remove(db, user, tag_id)
    db.commit()
