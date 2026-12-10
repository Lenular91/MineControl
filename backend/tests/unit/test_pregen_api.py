from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_mod_install import _mod_bytes
from test_mod_install import created as created  # fixtures
from test_mod_install import modrinth as modrinth
from test_performance_mods import _published
from test_plugins import _code
from test_server_create_api import Setup, _create, _wait
from test_server_create_api import setup as setup

from minecontrol.services.performance_mods import CHUNKY
from minecontrol.services.pregen import estimated_bytes
from minecontrol.services.servers import ServerService

CHUNKY_JAR = _mod_bytes('{"schemaVersion": 1, "id": "chunky", "version": "1.4.27"}')


@pytest.fixture
def chunky(created: Any, setup: Setup) -> Any:
    version, url = _published(CHUNKY.project_id, "Chunky", CHUNKY_JAR)
    created.files[url] = CHUNKY_JAR
    created.documents[f"/v2/project/{CHUNKY.project_id}/version"] = [version]
    return created


def _url(server_id: str, path: str = "") -> str:
    return f"/api/v1/servers/{server_id}/pregen{path}"


def _server(client: TestClient, software: str) -> str:
    server_id: str = _create(client, software=software, name=software).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    return server_id


def test_vanilla_cannot_pregenerate(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _server(client, "vanilla")

    body = client.get(_url(server_id)).json()

    assert (body["available"], body["installed"], body["state"]) == (False, False, None)
    assert body["radii"] == [1000, 2000, 3000, 5000]
    response = client.put(_url(server_id), json={"radius_blocks": 2000})
    assert (response.status_code, _code(response)) == (422, "pregen_not_supported")


def test_enable_installs_chunky(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _server(client, "fabric")

    response = client.put(_url(server_id), json={"radius_blocks": 2000})

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["available"], body["installed"], body["state"]) == (True, True, "waiting")
    assert (body["radius_blocks"], body["percent"], body["chunks"]) == (2000, 0.0, 0)
    assert body["estimated_bytes"] == estimated_bytes(2000)
    mods = setup.servers_dir / server_id / "mods"
    assert (mods / "chunky-fabric-1.0.0.jar").is_file()
    items = client.get(f"/api/v1/servers/{server_id}/mods").json()["items"]
    assert CHUNKY.project_id in {(item["origin"] or {}).get("project_id") for item in items}
    assert client.get(_url(server_id)).json()["installed"] is True

    again = client.put(_url(server_id), json={"radius_blocks": 5000}).json()
    assert again["radius_blocks"] == 5000


def test_invalid_radius(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _server(client, "fabric")

    response = client.put(_url(server_id), json={"radius_blocks": 1234})

    assert (response.status_code, _code(response)) == (422, "invalid_radius")


def test_running_server_without_chunky(
    client: TestClient, setup: Setup, chunky: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = _server(client, "fabric")
    monkeypatch.setattr(ServerService, "open_run", lambda _self, _id: object())

    response = client.put(_url(server_id), json={"radius_blocks": 2000})

    assert (response.status_code, _code(response)) == (409, "server_running")


def test_chunky_unavailable(client: TestClient, setup: Setup, created: Any) -> None:
    server_id = _server(client, "fabric")  # Chunky not published

    response = client.put(_url(server_id), json={"radius_blocks": 2000})

    assert (response.status_code, _code(response)) == (503, "chunky_unavailable")
    assert client.get(_url(server_id)).json()["state"] is None


def test_chunky_not_released(client: TestClient, setup: Setup, created: Any) -> None:
    created.documents[f"/v2/project/{CHUNKY.project_id}/version"] = []  # none for this version
    server_id = _server(client, "fabric")

    assert client.get(_url(server_id)).json()["released"] is False
    response = client.put(_url(server_id), json={"radius_blocks": 2000})

    assert (response.status_code, _code(response)) == (422, "chunky_not_released")


def test_chunky_released(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _server(client, "fabric")

    assert client.get(_url(server_id)).json()["released"] is True


def test_released_not_asked_once_installed(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _server(client, "fabric")
    client.put(_url(server_id), json={"radius_blocks": 2000})

    assert client.get(_url(server_id)).json()["released"] is None


def test_pause_and_resume(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _server(client, "fabric")
    response = client.post(_url(server_id, "/pause"))
    assert (response.status_code, _code(response)) == (404, "pregen_not_enabled")
    client.put(_url(server_id), json={"radius_blocks": 1000})

    assert client.post(_url(server_id, "/pause")).json()["state"] == "paused_user"
    assert client.post(_url(server_id, "/resume")).json()["state"] == "waiting"
