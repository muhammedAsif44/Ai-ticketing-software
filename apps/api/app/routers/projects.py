import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.routers.deps import AdminDep, DbSession, StaffDep
from app.schemas.common import ListParams, Page
from app.schemas.project import (
    MemberAdd,
    ProjectCreate,
    ProjectDetail,
    ProjectOut,
    ProjectUpdate,
)
from app.services import projects as projects_service

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("")
def list_projects(
    params: Annotated[ListParams, Query()],
    user: StaffDep,
    db: DbSession,
    customer_id: uuid.UUID | None = None,
) -> Page[ProjectOut]:
    return projects_service.list_projects(db, user, params, customer_id)


@router.post(
    "", status_code=status.HTTP_201_CREATED, responses={400: {}, 404: {}, 409: {}}
)
def create_project(
    data: ProjectCreate, admin: AdminDep, db: DbSession
) -> ProjectDetail:
    project = projects_service.create_project(db, data)
    db.commit()
    return projects_service.project_detail(project)


@router.get("/{project_id}", responses={404: {}})
def get_project(project_id: uuid.UUID, user: StaffDep, db: DbSession) -> ProjectDetail:
    project = projects_service.get_project(db, user, project_id)
    return projects_service.project_detail(project)


@router.patch("/{project_id}", responses={404: {}, 409: {}})
def update_project(
    project_id: uuid.UUID, data: ProjectUpdate, admin: AdminDep, db: DbSession
) -> ProjectDetail:
    project = projects_service.get_project(db, admin, project_id)
    projects_service.update_project(db, project, data)
    db.commit()
    return projects_service.project_detail(project)


@router.post("/{project_id}/members", responses={400: {}, 404: {}, 409: {}})
def add_project_member(
    project_id: uuid.UUID, data: MemberAdd, admin: AdminDep, db: DbSession
) -> ProjectDetail:
    """Put an Admin or Support staff user on the project's team."""
    project = projects_service.get_project(db, admin, project_id)
    projects_service.add_member(db, project, data.user_id)
    db.commit()
    return projects_service.project_detail(project)


@router.delete(
    "/{project_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {}},
)
def remove_project_member(
    project_id: uuid.UUID, user_id: uuid.UUID, admin: AdminDep, db: DbSession
) -> None:
    project = projects_service.get_project(db, admin, project_id)
    projects_service.remove_member(db, project, user_id)
    db.commit()
