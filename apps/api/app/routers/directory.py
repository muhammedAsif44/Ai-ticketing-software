"""Department, location and team routes. Rules live in app/services/directory.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import Department, Location, Team, User
from app.routers.deps import CurrentUserDep, DbSession, require
from app.schemas.common import ListParams, Page
from app.schemas.directory import (
    EntryCreate,
    EntryOut,
    EntryUpdate,
    MemberAdd,
    OrganisationOptions,
    TeamCreate,
    TeamDetail,
    TeamOut,
    TeamUpdate,
)
from app.services import directory

CanRead = Annotated[User, Depends(require("organisation", "read"))]
CanCreate = Annotated[User, Depends(require("organisation", "create"))]
CanUpdate = Annotated[User, Depends(require("organisation", "update"))]
Params = Annotated[ListParams, Query()]


def entry_router(model: type[Department] | type[Location]) -> APIRouter:
    """List, add and edit routes for a plain list of names."""
    one = directory.LABELS[model]
    router = APIRouter(prefix=f"/api/{one}s", tags=["organisation"])

    def list_entries(params: Params, user: CanRead, db: DbSession) -> Page[EntryOut]:
        return directory.list_entries(db, model, params)

    def create_entry(data: EntryCreate, user: CanCreate, db: DbSession) -> EntryOut:
        record = directory.create_entry(db, model, data)
        db.commit()
        return directory.entry_out(db, record)

    def update_entry(
        entry_id: uuid.UUID, data: EntryUpdate, user: CanUpdate, db: DbSession
    ) -> EntryOut:
        record = directory.get_entry(db, model, entry_id)
        directory.update_entry(db, record, data)
        db.commit()
        return directory.entry_out(db, record)

    # name: becomes the function name in the generated web client.
    router.add_api_route("", list_entries, name=f"list_{one}s")
    router.add_api_route(
        "",
        create_entry,
        methods=["POST"],
        status_code=status.HTTP_201_CREATED,
        responses={409: {}},
        name=f"create_{one}",
    )
    router.add_api_route(
        "/{entry_id}",
        update_entry,
        methods=["PATCH"],
        responses={404: {}, 409: {}},
        name=f"update_{one}",
    )
    return router


departments = entry_router(Department)
locations = entry_router(Location)
teams = APIRouter(prefix="/api/teams", tags=["organisation"])
options = APIRouter(prefix="/api/organisation", tags=["organisation"])


@options.get("/options")
def get_organisation_options(
    user: CurrentUserDep, db: DbSession
) -> OrganisationOptions:
    """Departments, locations and (for staff) teams to choose from."""
    return directory.options(db, user)


@teams.get("")
def list_teams(params: Params, user: CanRead, db: DbSession) -> Page[TeamOut]:
    page = directory.list_entries(db, Team, params)
    return Page[TeamOut].model_validate(page, from_attributes=True)


@teams.post("", status_code=status.HTTP_201_CREATED, responses={409: {}})
def create_team(data: TeamCreate, user: CanCreate, db: DbSession) -> TeamDetail:
    team = directory.create_entry(db, Team, data)
    db.commit()
    return directory.team_detail(team)


@teams.get("/{team_id}", responses={404: {}})
def get_team(team_id: uuid.UUID, user: CanRead, db: DbSession) -> TeamDetail:
    return directory.team_detail(directory.get_entry(db, Team, team_id))


@teams.patch("/{team_id}", responses={404: {}, 409: {}})
def update_team(
    team_id: uuid.UUID, data: TeamUpdate, user: CanUpdate, db: DbSession
) -> TeamDetail:
    team = directory.get_entry(db, Team, team_id)
    directory.update_entry(db, team, data)
    db.commit()
    return directory.team_detail(team)


@teams.post("/{team_id}/members", responses={400: {}, 404: {}, 409: {}})
def add_team_member(
    team_id: uuid.UUID, data: MemberAdd, user: CanUpdate, db: DbSession
) -> TeamDetail:
    """Put a staff member on the team."""
    team = directory.get_entry(db, Team, team_id)
    directory.add_member(db, team, data.user_id)
    db.commit()
    return directory.team_detail(team)


@teams.delete(
    "/{team_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {}},
)
def remove_team_member(
    team_id: uuid.UUID, user_id: uuid.UUID, user: CanUpdate, db: DbSession
) -> None:
    team = directory.get_entry(db, Team, team_id)
    directory.remove_member(db, team, user_id)
    db.commit()
