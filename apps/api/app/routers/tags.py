from fastapi import APIRouter

from app.routers.deps import DbSession, StaffDep
from app.services import tickets as tickets_service

router = APIRouter(prefix="/api/tags", tags=["tickets"])


@router.get("")
def list_tags(user: StaffDep, db: DbSession, search: str | None = None) -> list[str]:
    """Tag names for autocomplete, up to 20."""
    return tickets_service.search_tags(db, search)
