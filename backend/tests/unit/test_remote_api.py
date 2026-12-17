"""Remote access: remote requests, sign-in and local-only settings (ADR 0031)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from minecontrol.api.v1.remote import get_tailscale
from minecontrol.core.config import Settings
from minecontrol.main import create_app
from minecontrol.services.tailscale import TailscaleError, TailscaleState, TailscaleStatus

REMOTE = "pc.tail1234.ts.net"
CONSOLE = f"/ws/servers/{'0' * 32}/console"
PASSWORD = "correct horse battery"  # noqa: S105 - test value


class FakeTailscale:
    def __init__(self, state: TailscaleState = TailscaleState.RUNNING) -> None:
        self.state = state
        self.serving = False
        self.serve_error: TailscaleError | None = None
        self.stop_error: TailscaleError | None = None

    def status(self) -> TailscaleStatus:
        dns = REMOTE if self.state == TailscaleState.RUNNING else None
        return TailscaleStatus(self.state, dns, self.serving)

    def serve(self) -> None:
        if self.serve_error:
            raise self.serve_error
        self.serving = True

    def stop_serving(self) -> None:
        if self.stop_error:
            raise self.stop_error
        self.serving = False


@pytest.fixture
def tailscale() -> FakeTailscale:
    return FakeTailscale()


@pytest.fixture
def local(settings: Settings, tailscale: FakeTailscale) -> Iterator[TestClient]:
    app = create_app(settings)
    app.dependency_overrides[get_tailscale] = lambda: tailscale
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        yield client


def _remote(local: TestClient) -> TestClient:
    """Same app, as reached through Tailscale Serve (HTTPS, Tailscale name)."""
    client = TestClient(local.app, base_url=f"https://{REMOTE}")
    return client


def _enable(local: TestClient) -> TestClient:
    assert local.put("/api/v1/remote/password", json={"password": PASSWORD}).status_code == 204
    response = local.post("/api/v1/remote/enable")
    assert response.status_code == 200, response.text
    assert response.json()["status"]["url"] == f"https://{REMOTE}/"
    return _remote(local)


def _login(remote: TestClient, remember: bool = False) -> None:
    response = remote.post(
        "/api/v1/remote/login", json={"password": PASSWORD, "remember": remember}
    )
    assert response.status_code == 204, response.text


def test_remote_host_refused_when_disabled(local: TestClient) -> None:
    response = _remote(local).get("/api/v1/health")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_host"


def test_remote_requires_login(local: TestClient) -> None:
    remote = _enable(local)
    response = remote.get("/api/v1/servers")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "remote_login_required"
    assert remote.get("/api/v1/remote/session").json() == {
        "remote": True,
        "authenticated": False,
    }


def test_remote_login_sets_secure_cookie(local: TestClient) -> None:
    remote = _enable(local)
    response = remote.post("/api/v1/remote/login", json={"password": PASSWORD, "remember": True})
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    for flag in ("minecontrol_session=", "httponly", "secure", "samesite=strict", "expires="):
        assert flag in cookie


def test_bad_password_and_lockout(local: TestClient) -> None:
    remote = _enable(local)
    for _ in range(5):
        response = remote.post("/api/v1/remote/login", json={"password": "nope nope nope"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "remote_bad_password"
    response = remote.post("/api/v1/remote/login", json={"password": PASSWORD})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "remote_locked"


def test_remote_session_allows_api(local: TestClient) -> None:
    remote = _enable(local)
    _login(remote)
    assert remote.get("/api/v1/servers").status_code == 200
    assert remote.get("/api/v1/remote/session").json() == {
        "remote": True,
        "authenticated": True,
    }
    assert remote.post("/api/v1/remote/logout").status_code == 204
    assert remote.get("/api/v1/servers").status_code == 401


def test_remote_cannot_change_settings(local: TestClient) -> None:
    remote = _enable(local)
    _login(remote)
    for method, path in (
        ("PUT", "/api/v1/remote/password"),
        ("POST", "/api/v1/remote/enable"),
        ("POST", "/api/v1/remote/disable"),
    ):
        response = remote.request(method, path, json={"password": "a new long password"})
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "remote_local_only"
    assert remote.get("/api/v1/remote").status_code == 200  # reading is fine


def test_remote_websocket_requires_session(local: TestClient) -> None:
    remote = _enable(local)
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        remote.websocket_connect(CONSOLE, headers={"Host": REMOTE}) as socket,
    ):
        socket.receive_json()
    assert closed.value.code == 1008


def _cookie_header(remote: TestClient) -> str:
    return "; ".join(f"{name}={value}" for name, value in remote.cookies.items())


def test_remote_websocket_with_session(local: TestClient) -> None:
    remote = _enable(local)
    _login(remote)
    headers = {"Host": REMOTE, "Cookie": _cookie_header(remote)}
    with remote.websocket_connect(CONSOLE, headers=headers) as socket:
        assert socket.receive_json()["code"] == "server_not_found"


def test_local_needs_no_password(local: TestClient) -> None:
    _enable(local)
    assert local.get("/api/v1/servers").status_code == 200
    assert local.get("/api/v1/remote/session").json() == {"remote": False, "authenticated": True}


def test_remote_origin_allowed(local: TestClient) -> None:
    remote = _enable(local)
    _login(remote)
    ours = remote.get("/api/v1/servers", headers={"Origin": f"https://{REMOTE}"})
    assert ours.status_code == 200
    local_origin = remote.get("/api/v1/servers", headers={"Origin": "http://127.0.0.1:8000"})
    assert local_origin.status_code == 403
    evil = remote.get("/api/v1/servers", headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403


def test_enable_needs_a_password(local: TestClient) -> None:
    response = local.post("/api/v1/remote/enable")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "remote_password_required"


def test_enable_needs_running_tailscale(local: TestClient, tailscale: FakeTailscale) -> None:
    tailscale.state = TailscaleState.LOGGED_OUT
    local.put("/api/v1/remote/password", json={"password": PASSWORD})
    response = local.post("/api/v1/remote/enable")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "tailscale_not_ready"


def test_enable_returns_consent_link(local: TestClient, tailscale: FakeTailscale) -> None:
    tailscale.serve_error = TailscaleError(
        "tailscale_https_disabled", "HTTPS", consent_url="https://login.tailscale.com/f/serve?x"
    )
    local.put("/api/v1/remote/password", json={"password": PASSWORD})
    response = local.post("/api/v1/remote/enable")
    assert response.status_code == 200
    assert response.json()["consent_url"] == "https://login.tailscale.com/f/serve?x"
    assert response.json()["status"]["enabled"] is False
    assert _remote(local).get("/api/v1/health").status_code == 400


def test_disable_closes_sessions_even_if_tailscale_fails(
    local: TestClient, tailscale: FakeTailscale
) -> None:
    remote = _enable(local)
    _login(remote)
    tailscale.stop_error = TailscaleError("tailscale_failed", "nope")
    response = local.post("/api/v1/remote/disable")
    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert remote.get("/api/v1/servers").status_code == 400  # name refused again


def test_password_change_signs_devices_out(local: TestClient) -> None:
    remote = _enable(local)
    _login(remote)
    local.put("/api/v1/remote/password", json={"password": "another long password"})
    assert remote.get("/api/v1/servers").status_code == 401


def test_status_shows_tailscale(local: TestClient, tailscale: FakeTailscale) -> None:
    tailscale.state = TailscaleState.NOT_INSTALLED
    body = local.get("/api/v1/remote").json()
    assert body == {
        "password_set": False,
        "enabled": False,
        "url": None,
        "tailscale": {"state": "not_installed", "dns_name": None, "serving": False},
    }


def test_frontend_files_served_without_session(local: TestClient) -> None:
    remote = _enable(local)
    response = remote.get("/servers")
    assert response.status_code != 401


def test_enabled_access_survives_a_restart(settings: Settings, tailscale: FakeTailscale) -> None:
    app = create_app(settings)
    app.dependency_overrides[get_tailscale] = lambda: tailscale
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        _enable(client)
    again = create_app(settings)
    with TestClient(again, base_url=f"https://{REMOTE}") as remote:
        assert remote.get("/api/v1/servers").status_code == 401  # known name, needs login


@pytest.mark.parametrize("reason", ["logout", "password", "disable", "expiry"])
def test_open_remote_console_is_closed_on_revocation(
    local: TestClient, monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    remote = _enable(local)
    _login(remote)
    monkeypatch.setattr("minecontrol.api.console_ws._exists", lambda *_: True)
    if reason == "expiry":
        # Leave time for the initial snapshot, which uses a worker thread and disk.
        monkeypatch.setattr("minecontrol.api.remote_auth._remaining", lambda *_: 3.0)
    headers = {"Host": REMOTE, "Cookie": _cookie_header(remote)}
    with remote.websocket_connect(CONSOLE, headers=headers) as socket:
        assert socket.receive_json()["type"] == "snapshot"
        if reason == "logout":
            assert remote.post("/api/v1/remote/logout").status_code == 204
        elif reason == "password":
            assert (
                local.put("/api/v1/remote/password", json={"password": PASSWORD}).status_code == 204
            )
        elif reason == "disable":
            assert local.post("/api/v1/remote/disable").status_code == 200
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1008
