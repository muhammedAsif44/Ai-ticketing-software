import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.core.email import send_email
from app.models import User
from app.models.enums import UserRole
from app.routers.deps import DbSession, require
from app.routers.limits import limit_invites
from app.schemas.auth import CurrentUser, InviteRequest
from app.schemas.common import ListParams, Page
from app.schemas.user import RoleOption, UserListItem, UserUpdate
from app.services import auth as auth_service
from app.services import roles as roles_service
from app.services import users as users_service

router = APIRouter(prefix="/api/users", tags=["users"])

CanRead = Annotated[User, Depends(require("users", "read"))]
CanCreate = Annotated[User, Depends(require("users", "create"))]
CanUpdate = Annotated[User, Depends(require("users", "update"))]


@router.get("")
def list_users(
    params: Annotated[ListParams, Query()],
    user: CanRead,
    db: DbSession,
    role: UserRole | None = None,
) -> Page[UserListItem]:
    return users_service.list_users(db, user, params, role)


@router.get("/role-options")
def list_role_options(user: CanRead, db: DbSession) -> list[RoleOption]:
    """Roles a staff account can have: Admin, Support staff, custom roles."""
    return roles_service.role_options(db)


@router.patch("/{user_id}", responses={400: {}, 404: {}})
def update_user(
    user_id: uuid.UUID, data: UserUpdate, actor: CanUpdate, db: DbSession
) -> UserListItem:
    """Edit name or role, or deactivate (signs them out everywhere)."""
    user = users_service.update_user(db, actor, user_id, data)
    db.commit()
    return users_service.users_out(db, [user])[0]


@router.post(
    "/invite",
    status_code=status.HTTP_201_CREATED,
    responses={409: {}, 404: {}, 429: {}},
    dependencies=[Depends(limit_invites)],
)
def invite(
    data: InviteRequest, actor: CanCreate, db: DbSession, background: BackgroundTasks
) -> CurrentUser:
    try:
        user, token = users_service.invite(db, actor, data)
    except auth_service.EmailTakenError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except auth_service.CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    db.commit()
    subject, body = auth_service.invite_email(user, token)
    background.add_task(send_email, user.email, subject, body)
    return users_service.current_user_out(db, user)
