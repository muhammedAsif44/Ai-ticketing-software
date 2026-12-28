from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.main import app

client = TestClient(app)


def test_health_ok_when_database_answers() -> None:
    # Uses the real Postgres from docker compose (DATABASE_URL in .env).
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_503_when_database_is_down() -> None:
    # Port 1 on localhost has nothing listening, so the connection fails fast.
    dead_engine = create_engine(
        "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )

    def dead_db() -> Iterator[Session]:
        with Session(dead_engine) as session:
            yield session

    app.dependency_overrides[get_db] = dead_db
    try:
        response = client.get("/api/health")
    finally:
        app.dependency_overrides.clear()
        dead_engine.dispose()

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}
