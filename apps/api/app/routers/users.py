import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status

from app.core.email import send_email
from app.models.enums import UserRole
from app.routers.deps import AdminDep, DbSession
from app.schemas.auth import CurrentUser, InviteRequest
from app.schemas.common import ListParams, Page
from app.schemas.user import UserListItem, UserUpdate
from app.services import auth as auth_service
from app.services import users as users_service
from app.services.access import customer_id_of

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
def list_users(
    params: Annotated[ListParams, Query()],
    admin: AdminDep,
    db: DbSession,
    role: UserRole | None = None,
) -> Page[UserListItem]:
    return users_service.list_users(db, params, role)


@router.patch("/{user_id}", responses={400: {}, 404: {}})
def update_user(
    user_id: uuid.UUID, data: UserUpdate, admin: AdminDep, db: DbSession
) -> UserListItem:
    """Edit name or role, or deactivate (signs them out everywhere)."""
    user = users_service.update_user(db, admin, user_id, data)
    db.commit()
    return users_service.users_out(db, [user])[0]


@router.post(
    "/invite", status_code=status.HTTP_201_CREATED, responses={409: {}, 404: {}}
)
def invite(
    data: InviteRequest, admin: AdminDep, db: DbSession, background: BackgroundTasks
) -> CurrentUser:
    try:
        user, token = auth_service.invite_user(db, data)
    except auth_service.EmailTakenError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    except auth_service.CustomerNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    db.commit()
    subject, body = auth_service.invite_email(user, token)
    background.add_task(send_email, user.email, subject, body)
    out = CurrentUser.model_validate(user)
    out.customer_id = customer_id_of(db, user)
    return out
