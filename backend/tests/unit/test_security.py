"""Local-only protection: Host allowlist (DNS rebinding) and Origin check (CSRF, WebSockets)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import WebSocketRoute
from starlette.websockets import WebSocket, WebSocketDisconnect

from minecontrol.api.security import LocalOnlyMiddleware, allowed_origins, is_allowed_host
from minecontrol.core.config import Settings
from minecontrol.main import create_app

HEALTH = "/api/v1/health"

# --------------------------------------------------------------------------- Host header


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1:8000", "127.0.0.1", "localhost:8000", "LOCALHOST:5173", "[::1]:8000", "[::1]"],
)
def test_loopback_hosts_are_accepted(client: TestClient, host: str) -> None:
    response = client.get(HEALTH, headers={"Host": host})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "host",
    [
        "evil.example",
        "evil.example:8000",
        "127.0.0.1.evil.example",
        "localhost.evil.example:8000",
        "localhost.",
        "127.0.0.1@evil.example",
        "0.0.0.0:8000",
        "192.168.1.10:8000",
        "[::]:8000",
        "localhost:notaport",
        "",
    ],
)
def test_other_hosts_are_rejected_with_400(client: TestClient, host: str) -> None:
    response = client.get(HEALTH, headers={"Host": host})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_host"


def test_host_check_also_protects_unknown_routes(client: TestClient) -> None:
    response = client.get("/does-not-exist", headers={"Host": "evil.example"})

    assert response.status_code == 400


# --------------------------------------------------------------------------- Origin header


def test_requests_without_origin_are_accepted(client: TestClient) -> None:
    # Non-browser clients and same-origin GET requests send no Origin.
    assert client.get(HEALTH).status_code == 200


@pytest.mark.parametrize(
    "origin",
    [
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://[::1]:8000",
        "http://localhost:5173",  # Vite development server
        "http://127.0.0.1:5173",
        "HTTP://LOCALHOST:8000",
    ],
)
def test_loopback_origins_are_accepted(client: TestClient, origin: str) -> None:
    response = client.get(HEALTH, headers={"Origin": origin})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "origin",
    [
        "http://evil.example",
        "https://localhost:8000",
        "http://localhost:9999",
        "http://localhost",
        "http://localhost:8000.evil.example",
        "http://evil.example:8000",
        "null",  # sandboxed iframes, file:// pages
        "http://localhost:8000 http://evil.example",
        "",
    ],
)
def test_other_origins_are_rejected_with_403(client: TestClient, origin: str) -> None:
    response = client.post(HEALTH, headers={"Origin": origin})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "origin_not_allowed"


def test_allowed_origins_follow_configured_ports(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, port=9000, dev_frontend_port=3000)
    with TestClient(create_app(settings), base_url="http://127.0.0.1:9000") as client:
        assert client.get(HEALTH, headers={"Origin": "http://localhost:9000"}).status_code == 200
        assert client.get(HEALTH, headers={"Origin": "http://localhost:3000"}).status_code == 200
        assert client.get(HEALTH, headers={"Origin": "http://localhost:8000"}).status_code == 403
        assert client.get(HEALTH, headers={"Origin": "http://localhost:5173"}).status_code == 403


def test_allowed_origins_cover_every_loopback_name_and_default_http_port() -> None:
    assert allowed_origins([8000]) == {
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://[::1]:8000",
    }
    assert "http://localhost" in allowed_origins([80])


@pytest.mark.parametrize(
    ("host", "expected"),
    [("localhost:8000", True), (None, False), ("[::1", False), ("a b", False)],
)
def test_is_allowed_host(host: str | None, expected: bool) -> None:
    assert is_allowed_host(host) is expected


# --------------------------------------------------------------------------- WebSockets
# CORS does not apply to WebSockets: the Origin check is the only browser-side protection.


async def _echo(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_text("ready")
    await websocket.close()


# websocket_connect() ignores base_url and sends "Host: testserver": set it explicitly.
LOCAL_HOST = {"Host": "127.0.0.1:8000"}


def _websocket_client() -> TestClient:
    app = Starlette(routes=[WebSocketRoute("/ws", _echo)])
    guarded = LocalOnlyMiddleware(app, allowed_origins=allowed_origins([8000]))
    return TestClient(guarded)


def test_websocket_from_allowed_origin_is_accepted() -> None:
    client = _websocket_client()

    with client.websocket_connect(
        "/ws", headers={**LOCAL_HOST, "Origin": "http://localhost:8000"}
    ) as ws:
        assert ws.receive_text() == "ready"


@pytest.mark.parametrize(
    "headers",
    [
        {**LOCAL_HOST, "Origin": "http://evil.example"},
        {**LOCAL_HOST, "Origin": "null"},
        {"Host": "evil.example", "Origin": "http://localhost:8000"},
    ],
)
def test_websocket_from_foreign_page_is_refused(headers: dict[str, str]) -> None:
    client = _websocket_client()

    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect("/ws", headers=headers),
    ):
        pass

    assert exc_info.value.code == 1008  # policy violation
