from alembic import command
from sqlalchemy import Connection, create_engine, inspect, text

from tests.conftest import TEST_URL, alembic_config


def _table_names() -> set[str]:
    engine = create_engine(TEST_URL)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_upgrade_downgrade_upgrade() -> None:
    config = alembic_config()

    command.downgrade(config, "base")
    assert _table_names() <= {"alembic_version"}

    command.upgrade(config, "head")
    tables = _table_names() - {"alembic_version"}
    # 23 up to 0007 (0006 adds only a column), 4 from 0008, 5 from 0009
    assert len(tables) == 32
    assert {
        "users",
        "tickets",
        "refresh_tokens",
        "auth_tokens",
        "staff_roles",
    } <= tables


def test_models_match_database() -> None:
    # Same as `alembic check`: raises if a model differs from the migrations.
    command.check(alembic_config())


def test_priority_defaults_are_inserted_by_migration() -> None:
    engine = create_engine(TEST_URL)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT priority, target_hours FROM priority_settings")
        ).all()
    engine.dispose()
    assert {priority: hours for priority, hours in rows} == {
        "CRITICAL": 8,
        "HIGH": 16,
        "MEDIUM": 40,
        "LOW": None,
    }


def _insert_old_ticket(conn: Connection, user_id: object, kind: str, at: str) -> int:
    """A ticket as release 0008 writes it. Returns its number."""
    return conn.execute(
        text(
            "INSERT INTO tickets (title, description, type, priority, source, "
            "created_by_id, created_at) VALUES ('Old', 'x', :kind, 'HIGH', "
            "'PORTAL', :user, :at) RETURNING number"
        ),
        {"kind": kind, "user": user_id, "at": at},
    ).scalar_one()


def test_existing_tickets_survive_0009() -> None:
    config = alembic_config()
    engine = create_engine(TEST_URL)
    command.downgrade(config, "0008")
    try:
        with engine.begin() as conn:
            conn.execute(text("UPDATE business_hours SET timezone = 'Asia/Kolkata'"))
            user = conn.execute(
                text(
                    "INSERT INTO users (email, full_name, role) "
                    "VALUES ('old@t.example', 'Old', 'CUSTOMER') RETURNING id"
                )
            ).scalar_one()
            # 21:00 UTC is already 1 January 2026 in Dubai (UTC+4).
            bug = _insert_old_ticket(conn, user, "BUG", "2025-12-31 21:00+00")
            feature = _insert_old_ticket(
                conn, user, "FEATURE_REQUEST", "2025-12-31 19:00+00"
            )
            question = _insert_old_ticket(
                conn, user, "SUPPORT_QUESTION", "2026-06-01 08:00+00"
            )
        command.upgrade(config, "head")
        with engine.begin() as conn:
            rows = conn.execute(
                text(
                    "SELECT number, request_type, number_year, priority, category_id, "
                    "impact, priority_overridden FROM tickets ORDER BY number"
                )
            ).all()
            # The previous release can still add tickets after the migration.
            _insert_old_ticket(conn, user, "BUG", "2027-01-01 08:00+00")
        assert [tuple(r) for r in rows] == [
            (bug, "INCIDENT", 2026, "HIGH", None, None, False),
            (feature, "SERVICE_REQUEST", 2025, "HIGH", None, None, False),
            (question, "QUESTION", 2026, "HIGH", None, None, False),
        ]
        # The old type column is still right, so going back loses no types.
        command.downgrade(config, "0008")
        with engine.connect() as conn:
            kinds = conn.scalars(text("SELECT type FROM tickets ORDER BY number"))
            assert list(kinds)[:3] == ["BUG", "FEATURE_REQUEST", "SUPPORT_QUESTION"]
    finally:  # leave an empty, up-to-date database for the other tests
        with engine.begin() as conn:  # 0008 cannot go down with these tickets
            conn.execute(text("DELETE FROM tickets"))
            conn.execute(text("DELETE FROM users"))
        engine.dispose()
        command.downgrade(config, "base")
        command.upgrade(config, "head")
