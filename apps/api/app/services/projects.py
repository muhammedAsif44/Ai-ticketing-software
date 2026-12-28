"""Projects and their teams. No HTTP code here."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager

from app.models import Customer, Project, ProjectMember, User
from app.models.enums import UserRole
from app.schemas.common import ListParams, Page
from app.schemas.project import (
    ProjectCreate,
    ProjectDetail,
    ProjectOut,
    ProjectUpdate,
    TeamMember,
)
from app.services import permissions
from app.services.access import visible_customers, visible_projects
from app.services.errors import ConflictError, NotFoundError, RuleError
from app.services.paging import matches, paginate, with_status
from app.services.unique import unique_or_raise

NAME_TAKEN = "This customer already has a project with this name."
CUSTOMER_INACTIVE = (
    "This customer is deactivated. Reactivate it before adding projects."
)
STAFF_ONLY = "Only Admins and Support staff can join a project team."
ALREADY_MEMBER = "This person is already on the team."


# --- Response shapes ---


def _member_counts(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    rows = db.execute(
        select(ProjectMember.project_id, func.count())
        .where(ProjectMember.project_id.in_(ids))
        .group_by(ProjectMember.project_id)
    ).all()
    return {row[0]: row[1] for row in rows}


def _out(project: Project, member_count: int) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        customer_id=project.customer_id,
        customer_name=project.customer.name,
        name=project.name,
        description=project.description,
        is_active=project.is_active,
        member_count=member_count,
        created_at=project.created_at,
    )


def projects_out(db: Session, projects: Sequence[Project]) -> list[ProjectOut]:
    counts = _member_counts(db, [p.id for p in projects])
    return [_out(p, counts.get(p.id, 0)) for p in projects]


def project_detail(project: Project) -> ProjectDetail:
    members = sorted(project.members, key=lambda u: u.full_name.lower())
    return ProjectDetail(
        **_out(project, len(members)).model_dump(),
        members=[
            TeamMember(
                id=u.id,
                full_name=u.full_name,
                email=u.email,
                role=u.role,
                role_label=permissions.role_label(u),
                is_active=u.is_active,
            )
            for u in members
        ],
    )


# --- Projects ---


def list_projects(
    db: Session,
    user: User,
    params: ListParams,
    customer_id: uuid.UUID | None = None,
) -> Page[ProjectOut]:
    query = (
        visible_projects(user)
        .join(Project.customer)
        .options(contains_eager(Project.customer))
    )
    query = with_status(query, Project.is_active, params.status)
    if customer_id is not None:
        query = query.where(Project.customer_id == customer_id)
    if params.search:
        query = query.where(
            or_(
                matches(Project.name, params.search),
                matches(Customer.name, params.search),
            )
        )
    query = query.order_by(
        func.lower(Customer.name), func.lower(Project.name), Project.id
    )
    rows, total = paginate(db, query, params)
    return Page(
        items=projects_out(db, rows),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def get_project(db: Session, user: User, project_id: uuid.UUID) -> Project:
    """404 when it does not exist or this user may not see it."""
    project = db.scalar(visible_projects(user).where(Project.id == project_id))
    if project is None:
        raise NotFoundError("Project not found.")
    return project


def _ensure_name_free(
    db: Session, customer_id: uuid.UUID, name: str, except_id: uuid.UUID | None = None
) -> None:
    query = select(Project.id).where(
        Project.customer_id == customer_id, func.lower(Project.name) == name.lower()
    )
    if except_id is not None:
        query = query.where(Project.id != except_id)
    if db.scalar(query) is not None:
        raise ConflictError(NAME_TAKEN)


def create_project(db: Session, user: User, data: ProjectCreate) -> Project:
    customer = db.scalar(visible_customers(user).where(Customer.id == data.customer_id))
    if customer is None:
        raise NotFoundError("Customer not found.")
    if not customer.is_active:
        raise RuleError(CUSTOMER_INACTIVE)
    _ensure_name_free(db, customer.id, data.name)
    project = Project(customer=customer, name=data.name, description=data.description)
    with unique_or_raise(db, ConflictError(NAME_TAKEN)):
        db.add(project)
    return project


def update_project(db: Session, project: Project, data: ProjectUpdate) -> Project:
    if data.name is not None and data.name != project.name:
        _ensure_name_free(db, project.customer_id, data.name, except_id=project.id)
        with unique_or_raise(db, ConflictError(NAME_TAKEN)):
            project.name = data.name
    if "description" in data.model_fields_set:
        project.description = data.description
    if data.is_active is not None:
        project.is_active = data.is_active
    db.flush()
    return project


# --- Team ---


def add_member(db: Session, project: Project, user_id: uuid.UUID) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if user.role == UserRole.CUSTOMER:
        raise RuleError(STAFF_ONLY)
    if not user.is_active:
        raise RuleError("This user is deactivated. Reactivate them first.")
    if db.get(ProjectMember, (project.id, user.id)) is not None:
        raise ConflictError(ALREADY_MEMBER)
    with unique_or_raise(db, ConflictError(ALREADY_MEMBER)):
        db.add(ProjectMember(project_id=project.id, user_id=user.id))
    db.expire(project, ["members"])


def remove_member(db: Session, project: Project, user_id: uuid.UUID) -> None:
    """Takes the person off the team. Their tickets and history stay."""
    row = db.get(ProjectMember, (project.id, user_id))
    if row is None:
        raise NotFoundError("This person is not on the team.")
    db.delete(row)
    db.flush()
    db.expire(project, ["members"])
