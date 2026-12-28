from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from sqlalchemy import select

from app.core.email import send_email
from app.models import User
from app.routers.deps import AdminDep, DbSession
from app.schemas.auth import CurrentUser, InviteRequest
from app.schemas.user import UserListItem
from app.services import auth as auth_service
from app.services.access import customer_id_of

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
def list_users(admin: AdminDep, db: DbSession) -> list[UserListItem]:
    users = db.scalars(select(User).order_by(User.role, User.full_name))
    return [UserListItem.model_validate(u) for u in users]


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
