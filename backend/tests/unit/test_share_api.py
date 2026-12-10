"""The share API (api/v1/share.py, ADR 0037)."""

import time
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_mod_share import Modrinth, write_jar
from test_server_create_api import Setup, _create, _wait

from minecontrol.services import modpacks
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


@pytest.fixture
def modrinth() -> Modrinth:
    return Modrinth()


@pytest.fixture
def fabric(client: TestClient, setup: Setup, modrinth: Modrinth, tmp_path: Path) -> dict[str, Any]:
    created: dict[str, Any] = _create(client, software="fabric", name="Amis").json()
    _wait(client, created["id"])
    mods = setup.servers_dir / created["id"] / "mods"
    modrinth.add(write_jar(mods, "jei.jar", "jei"), "u6dRKJwZ", "JEI", "required", "required")
    write_jar(mods, "mine.jar", "mine", name="My Mod")
    app: Any = client.app
    app.state.remote = RemoteJson(
        build_http_client(transport=httpx2.MockTransport(modrinth)),
        JsonCache(tmp_path / "share-cache"),
    )
    return created


def _url(server: dict[str, Any], rest: str = "") -> str:
    return f"/api/v1/servers/{server['id']}/share{rest}"


def _finished(client: TestClient, server: dict[str, Any]) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while True:
        job: dict[str, Any] = client.get(_url(server, "/job")).json()
        if job["phase"] in {"done", "failed"}:
            return job
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_view_lists_the_mods(client: TestClient, fabric: dict[str, Any]) -> None:
    body = client.get(_url(fabric)).json()

    assert (body["software"], body["modrinth_reachable"]) == ("fabric", True)
    items = {item["file_name"]: item for item in body["items"]}
    assert items["jei.jar"]["locked"] and items["jei.jar"]["source"] == "modrinth"
    assert items["mine.jar"]["source"] == "by_hand"
    assert "sha512" not in items["jei.jar"]


def test_prepare_then_download(client: TestClient, fabric: dict[str, Any], tmp_path: Path) -> None:
    assert client.get(_url(fabric, "/job")).json() is None

    started = client.post(_url(fabric), json={"format": "mrpack", "excluded": []})

    assert started.status_code == 202
    job = _finished(client, fabric)
    assert (job["phase"], job["file_name"]) == ("done", "Amis-mods.mrpack")
    response = client.get(_url(fabric, "/file"))
    assert response.status_code == 200
    assert "Amis-mods.mrpack" in response.headers["content-disposition"]
    path = tmp_path / "got.mrpack"
    path.write_bytes(response.content)
    modpacks.read_modpack(path)
    with zipfile.ZipFile(path) as archive:
        assert "overrides/mods/mine.jar" in archive.namelist()


def test_paper_has_no_mods(client: TestClient, setup: Setup) -> None:
    created = _create(client, software="paper", name="Papier").json()
    _wait(client, created["id"])

    response = client.get(_url(created))

    assert (response.status_code, response.json()["error"]["code"]) == (422, "mods_not_supported")


def test_a_locked_mod_stays(client: TestClient, fabric: dict[str, Any]) -> None:
    response = client.post(_url(fabric), json={"format": "zip", "excluded": ["jei.jar"]})

    assert (response.status_code, response.json()["error"]["code"]) == (422, "share_locked_mod")


def test_file_before_preparing(client: TestClient, fabric: dict[str, Any]) -> None:
    response = client.get(_url(fabric, "/file"))

    assert (response.status_code, response.json()["error"]["code"]) == (409, "share_not_ready")
