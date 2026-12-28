"""Helpers for list endpoints: search text, active filter, paging."""

from typing import Any

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.schemas.common import ListParams, StatusFilter

# The escape character used in like_pattern. Pass it to ilike(..., escape=).
LIKE_ESCAPE = "\\"


def like_pattern(text: str) -> str:
    """'%text%' for ILIKE, with % and _ in the text matched as plain characters."""
    escaped = (
        text.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", LIKE_ESCAPE + "%")
        .replace("_", LIKE_ESCAPE + "_")
    )
    return f"%{escaped}%"


def matches(column: InstrumentedAttribute[str], text: str) -> ColumnElement[bool]:
    """Case-insensitive 'contains text' for one column."""
    return column.ilike(like_pattern(text), escape=LIKE_ESCAPE)


def with_status[T: Any](
    query: Select[tuple[T]],
    is_active: InstrumentedAttribute[bool],
    status: StatusFilter,
) -> Select[tuple[T]]:
    if status == "active":
        return query.where(is_active.is_(True))
    if status == "inactive":
        return query.where(is_active.is_(False))
    return query


def paginate[T: Any](
    db: Session, query: Select[tuple[T]], params: ListParams
) -> tuple[list[T], int]:
    """One page of rows and the total number of rows the query matches."""
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(query.limit(params.page_size).offset(params.offset)).all()
    return list(rows), total or 0
