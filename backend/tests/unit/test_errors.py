"""Every error leaves the API in the same shape: {"error": {"code", "message", "details"}}."""

from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from minecontrol.api.errors import ApiError
from minecontrol.core.config import Settings
from minecontrol.main import create_app

BASE_URL = "http://127.0.0.1:8000"


def _error(body: dict[str, Any]) -> dict[str, Any]:
    assert set(body) == {"error"}
    error: dict[str, Any] = body["error"]
    assert set(error) == {"code", "message", "details"}
    return error


@pytest.fixture
def failing_client(settings: Settings) -> TestClient:
    app = create_app(settings)

    @app.get("/test/items/{item_id}")
    def read_item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @app.get("/test/http-error")
    def http_error() -> None:
        raise HTTPException(status_code=409, detail="Server is already running")

    @app.get("/test/api-error")
    def api_error() -> None:
        raise ApiError(409, "server_running", "Stop the server before deleting it.")

    @app.get("/test/crash")
    def crash() -> None:
        raise RuntimeError("secret internal detail C:\\Users\\someone")

    return TestClient(app, base_url=BASE_URL, raise_server_exceptions=False)


def test_unknown_route_returns_not_found(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    error = _error(response.json())
    assert error["code"] == "not_found"
    assert error["details"] == []


def test_wrong_method_returns_method_not_allowed(client: TestClient) -> None:
    response = client.delete("/api/v1/health")

    assert response.status_code == 405
    assert _error(response.json())["code"] == "method_not_allowed"
    assert "GET" in response.headers["allow"]


def test_validation_error_lists_fields_without_echoing_input(failing_client: TestClient) -> None:
    response = failing_client.get("/test/items/not-a-number")

    assert response.status_code == 422
    error = _error(response.json())
    assert error["code"] == "validation_error"
    (detail,) = error["details"]
    assert detail["location"] == ["path", "item_id"]
    assert detail["type"] == "int_parsing"
    assert detail["message"]
    assert "not-a-number" not in response.text


def test_http_exception_keeps_its_message(failing_client: TestClient) -> None:
    response = failing_client.get("/test/http-error")

    assert response.status_code == 409
    error = _error(response.json())
    assert error == {"code": "conflict", "message": "Server is already running", "details": []}


def test_api_error_uses_its_own_code(failing_client: TestClient) -> None:
    response = failing_client.get("/test/api-error")

    assert response.status_code == 409
    assert _error(response.json())["code"] == "server_running"


def test_unexpected_exception_returns_generic_500_without_leaking(
    failing_client: TestClient,
) -> None:
    response = failing_client.get("/test/crash")

    assert response.status_code == 500
    assert _error(response.json())["code"] == "internal_error"
    assert "secret" not in response.text
    assert "Users" not in response.text


def test_error_schema_is_documented_in_openapi(client: TestClient) -> None:
    schemas = client.get("/openapi.json").json()["components"]["schemas"]

    assert "ErrorResponse" in schemas
