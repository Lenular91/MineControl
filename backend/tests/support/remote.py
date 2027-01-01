"""The remote access, with a Tailscale that is not one."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from minecontrol.api.v1.remote import get_tailscale
from minecontrol.core.config import Settings
from minecontrol.main import create_app
from minecontrol.services.tailscale import TailscaleError, TailscaleState, TailscaleStatus

REMOTE = "pc.tail1234.ts.net"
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
