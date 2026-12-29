from alembic import command
from sqlalchemy import create_engine, inspect, text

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
    assert (
        len(tables) == 23
    )  # 16 from 0001, 2 from 0002, 1 each from 0003-0005; 0006 adds a column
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
