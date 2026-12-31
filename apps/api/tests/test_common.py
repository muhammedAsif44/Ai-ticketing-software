"""Shared pieces: list paging, validation messages, the OpenAPI file."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.openapi_export import write_openapi
from app.schemas.common import ListParams
from app.services.paging import like_pattern
from tests.auth_helpers import World, csrf, login


def test_like_pattern_treats_wildcards_as_plain_text() -> None:
    assert like_pattern("50%_off") == "%50\\%\\_off%"
    assert like_pattern("a\\b") == "%a\\\\b%"


def test_list_params_limits_page_size() -> None:
    assert ListParams().page_size == 20
    with pytest.raises(ValidationError):
        ListParams(page_size=101)
    with pytest.raises(ValidationError):
        ListParams(page=0)


def test_validation_errors_name_the_field_and_hide_the_input(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/auth/login", json={"email": "not-an-email", "password": ""}
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    messages = [d["msg"] for d in detail]
    assert messages == [
        "Email is not a valid email address.",
        "Password cannot be empty.",
    ]
    # The default FastAPI answer echoes the input back: never send a password.
    assert all("input" not in d for d in detail)


def test_missing_field_says_it_is_required(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"email": "a@t.example"})
    assert response.json()["detail"][0]["msg"] == "Password is required."


def test_rule_errors_drop_the_value_error_prefix(
    client: TestClient, world: World
) -> None:
    login(client, "admin@t.example")
    response = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={
            "email": "c@t.example",
            "full_name": "C",
            "role": "ADMIN",
            "staff_role_id": str(world.admin.id),
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == (
        "staff_role_id is only allowed with role AGENT"
    )


def test_operation_ids_are_the_function_names() -> None:
    operations = [
        op["operationId"]
        for path in app.openapi()["paths"].values()
        for op in path.values()
    ]
    assert "login" in operations and "list_users" in operations
    assert len(operations) == len(set(operations))


def test_write_openapi_creates_the_file(tmp_path: Path) -> None:
    target = tmp_path / "openapi.json"
    write_openapi(target)
    document = json.loads(target.read_text(encoding="utf-8"))
    assert "/api/health" in document["paths"]
