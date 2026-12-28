"""Custom roles for staff. Built-in roles are listed but cannot change."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.models import User
from app.routers.deps import DbSession, require
from app.schemas.role import RoleCreate, RoleOut, RolesOverview, RoleUpdate
from app.services import roles as roles_service

router = APIRouter(prefix="/api/roles", tags=["roles"])

CanRead = Annotated[User, Depends(require("roles", "read"))]
CanCreate = Annotated[User, Depends(require("roles", "create"))]
CanUpdate = Annotated[User, Depends(require("roles", "update"))]
CanDelete = Annotated[User, Depends(require("roles", "delete"))]


@router.get("")
def list_roles(user: CanRead, db: DbSession) -> RolesOverview:
    return roles_service.overview(db)


@router.post("", status_code=status.HTTP_201_CREATED, responses={400: {}, 409: {}})
def create_role(data: RoleCreate, user: CanCreate, db: DbSession) -> RoleOut:
    role = roles_service.create_role(db, user, data)
    db.commit()
    return roles_service.role_out(role, people=0)


@router.patch("/{role_id}", responses={400: {}, 404: {}, 409: {}})
def update_role(
    role_id: uuid.UUID, data: RoleUpdate, user: CanUpdate, db: DbSession
) -> RoleOut:
    role = roles_service.update_role(db, user, role_id, data)
    db.commit()
    return roles_service.role_out(role, roles_service.people_with(db, role.id))


@router.delete(
    "/{role_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: {}, 409: {}}
)
def delete_role(role_id: uuid.UUID, user: CanDelete, db: DbSession) -> None:
    roles_service.delete_role(db, user, role_id)
    db.commit()
