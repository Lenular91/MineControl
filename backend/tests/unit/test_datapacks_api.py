"""Datapacks: install from Modrinth, list, change and apply through the API (ADR 0034)."""

import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_processes import World, until, world  # noqa: F401 - fixture
from test_server_create_api import _events

from minecontrol.db.models import InstalledDatapack
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.processes import ProcessState
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

PROJECT = "Terralth"
RULES = "Tweakss1"
CDN = "https://cdn.modrinth.com/data"
MCMETA = json.dumps({"pack": {"pack_format": 61, "description": "Un pack"}})


def _archive(entries: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in entries.items():
            archive.writestr(name, text)
    return buffer.getvalue()


RULES_ZIP = _archive({"pack.mcmeta": MCMETA, "data/t/recipe/a.json": "{}"})
WORLDGEN_ZIP = _archive({"pack.mcmeta": MCMETA, "data/terralith/worldgen/biome/a.json": "{}"})


def _version(project: str, version_id: str, file_name: str, data: bytes, **extra: Any) -> Any:
    return {
        "id": version_id,
        "project_id": project,
        "name": f"{project} {version_id}",
        "version_number": version_id,
        "version_type": "release",
        "status": "listed",
        "date_published": extra.pop("published", "2026-11-01T10:00:00Z"),
        "files": [
            {
                "url": f"{CDN}/{project}/versions/{version_id}/{file_name}",
                "filename": file_name,
                "primary": True,
                "size": len(data),
                "hashes": {"sha512": extra.pop("digest", hashlib.sha512(data).hexdigest())},
            }
        ],
        "dependencies": extra.pop("dependencies", []),
    }


class Modrinth:
    """Modrinth's API and CDN for two datapacks."""

    def __init__(self, others: httpx2.Client) -> None:
        self.others = others  # Mojang's and Paper's fakes, to start servers
        self.files: dict[str, bytes] = {}
        self.versions: dict[str, list[Any]] = {}
        self.requests: list[httpx2.URL] = []
        self.publish(RULES, "r1", "tweaks-1.zip", RULES_ZIP)
        self.publish(PROJECT, "t1", "Terralith-1.zip", WORLDGEN_ZIP)

    def publish(
        self, project: str, version_id: str, file_name: str, data: bytes, **extra: Any
    ) -> None:
        version = _version(project, version_id, file_name, data, **extra)
        self.files[version["files"][0]["url"]] = data
        self.versions.setdefault(project, []).insert(0, version)

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if "modrinth" not in request.url.host:
            return self.others.send(request)
        self.requests.append(request.url)
        url, path = str(request.url), request.url.path
        if url in self.files:
            return httpx2.Response(200, content=self.files[url])
        if path == "/v2/search":
            hits = [
                {
                    "project_id": RULES,
                    "slug": "tweaks",
                    "title": "Tweaks",
                    "categories": ["utility"],
                },
                {
                    "project_id": PROJECT,
                    "slug": "terralith",
                    "title": "Terralith",
                    "categories": ["datapack", "worldgen"],
                },
            ]
            return httpx2.Response(200, json={"hits": hits, "total_hits": 2})
        if path == "/v2/projects":
            titles = {RULES: "Tweaks", PROJECT: "Terralith"}
            ids = json.loads(request.url.params["ids"])
            return httpx2.Response(200, json=[{"id": i, "title": titles[i]} for i in ids])
        for project, versions in self.versions.items():
            if path == f"/v2/project/{project}/version":
                return httpx2.Response(200, json=versions)
        return httpx2.Response(404, json={})


@pytest.fixture
def server_id(world: World) -> str:  # noqa: F811
    return world.server()


@pytest.fixture
def modrinth(world: World, server_id: str, tmp_path: Path) -> Modrinth:  # noqa: F811
    app: Any = world.client.app
    fake = Modrinth(app.state.remote.client)
    http = build_http_client(transport=httpx2.MockTransport(fake))
    app.state.remote = RemoteJson(http, JsonCache(tmp_path / "datapack-cache"))
    world.manager.start_listeners.append(app.state.datapack_changes.clear)
    return fake


def _url(server_id: str, suffix: str = "") -> str:
    return f"/api/v1/servers/{server_id}/datapacks{suffix}"


def _code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def _install(client: TestClient, server_id: str, project: str, version_id: str) -> Any:
    body = {"source": "modrinth", "project_id": project, "version_id": version_id}
    return client.post(_url(server_id, "/install"), json=body)


def _datapacks(world: World, server_id: str) -> Path:  # noqa: F811
    return world.folder(server_id) / "world" / "datapacks"


def _running(world: World, server_id: str) -> None:  # noqa: F811
    world.manager.start(server_id)
    until(
        lambda: (
            (info := world.manager.info(server_id)) is not None
            and info.state is ProcessState.RUNNING
        )
    )


def _rows(world: World) -> list[InstalledDatapack]:  # noqa: F811
    app: Any = world.client.app
    with app.state.database.session() as session:
        return list(session.scalars(select(InstalledDatapack)))


def test_install_before_the_world_exists(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    listing = world.client.get(_url(server_id)).json()
    assert (listing["supported"], listing["world_exists"], listing["items"]) == (True, False, [])

    response = _install(world.client, server_id, RULES, "r1")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["installed"] == "tweaks-1.zip"
    [item] = body["items"]
    assert (item["file_name"], item["enabled"], item["worldgen"], item["description"]) == (
        "tweaks-1.zip",
        True,
        False,
        "Un pack",
    )
    assert item["origin"]["project_name"] == "Tweaks"
    assert (_datapacks(world, server_id) / "tweaks-1.zip").read_bytes() == RULES_ZIP
    assert [row.project_id for row in _rows(world)] == [RULES]
    assert body["pending"] is None  # stopped: loaded at the next start
    assert "datapacks.installed" in _events(world.client)


def test_only_datapack_versions_are_asked(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811

    world.client.get(_url(server_id, f"/catalog/{RULES}/versions"))

    [asked] = [url for url in modrinth.requests if url.path.endswith("/version")]
    assert json.loads(asked.params["loaders"]) == ["datapack"]


def test_search_marks_worldgen(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811

    body = world.client.get(_url(server_id, "/catalog")).json()

    assert {entry["name"]: entry["worldgen"] for entry in body["items"]} == {
        "Tweaks": False,
        "Terralith": True,
    }


def test_wrong_digest_refused(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    modrinth.publish(RULES, "r2", "tweaks-2.zip", RULES_ZIP, digest="0" * 128)

    response = _install(world.client, server_id, RULES, "r2")

    assert _code(response) == "checksum_mismatch"
    assert not _datapacks(world, server_id).exists()
    assert _rows(world) == []


def test_zip_without_root_mcmeta_refused(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    nested = _archive({"Pack/pack.mcmeta": MCMETA})
    modrinth.publish(RULES, "r2", "tweaks-2.zip", nested)

    response = _install(world.client, server_id, RULES, "r2")

    assert _code(response) == "not_a_datapack"
    assert not _datapacks(world, server_id).exists()


def test_installed_once(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    _install(world.client, server_id, RULES, "r1")

    assert _code(_install(world.client, server_id, RULES, "r1")) == "datapack_already_installed"


def test_disable_enable_and_delete(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    _install(world.client, server_id, RULES, "r1")
    folder = _datapacks(world, server_id) / "hand"
    folder.mkdir()
    (folder / "pack.mcmeta").write_text(MCMETA, encoding="utf-8")

    body = world.client.put(
        _url(server_id, "/state"), json={"file_name": "tweaks-1.zip", "enabled": False}
    ).json()
    assert [(i["file_name"], i["enabled"]) for i in body["items"]] == [
        ("hand", True),
        ("tweaks-1.zip.disabled", False),
    ]
    assert body["items"][1]["origin"]["project_id"] == RULES
    world.client.put(_url(server_id, "/state"), json={"file_name": "hand", "enabled": False})
    assert (folder.parent.parent / "datapacks-disabled" / "hand" / "pack.mcmeta").is_file()

    refused = world.client.delete(
        _url(server_id), params={"file": "tweaks-1.zip.disabled", "confirm": "x"}
    )
    assert _code(refused) == "confirmation_mismatch"
    body = world.client.delete(
        _url(server_id),
        params={"file": "tweaks-1.zip.disabled", "confirm": "tweaks-1.zip.disabled"},
    ).json()
    assert [i["file_name"] for i in body["items"]] == ["hand"]
    assert _rows(world) == []
    world.client.delete(_url(server_id), params={"file": "hand", "confirm": "hand"})
    assert world.client.get(_url(server_id)).json()["items"] == []


def test_update_replaces_zip(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    _install(world.client, server_id, RULES, "r1")
    newer = _archive({"pack.mcmeta": MCMETA, "data/t/recipe/b.json": "{}"})
    modrinth.publish(RULES, "r2", "tweaks-2.zip", newer, published="2026-12-01T10:00:00Z")

    [check] = world.client.get(_url(server_id, "/updates")).json()["items"]
    assert check["latest"]["version_id"] == "r2"
    response = world.client.post(
        _url(server_id, "/update"), json={"file_name": "tweaks-1.zip", "version_id": "r2"}
    )

    assert response.status_code == 200, response.text
    assert [i["file_name"] for i in response.json()["items"]] == ["tweaks-2.zip"]
    assert (_datapacks(world, server_id) / "tweaks-2.zip").read_bytes() == newer
    assert not (_datapacks(world, server_id) / "tweaks-1.zip").exists()
    assert [row.version_id for row in _rows(world)] == ["r2"]


def test_change_while_running_waits_for_reload(
    world: World,  # noqa: F811
    modrinth: Modrinth,
    server_id: str,
) -> None:
    _running(world, server_id)

    body = _install(world.client, server_id, RULES, "r1").json()
    assert body["pending"] == {"worldgen": False}
    applied = world.client.post(_url(server_id, "/reload"))

    assert applied.status_code == 200, applied.text
    assert applied.json()["pending"] is None
    until(lambda: any("Received: reload" in line for line in world.manager.output(server_id)))


def test_worldgen_change_needs_restart(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    _running(world, server_id)

    body = _install(world.client, server_id, PROJECT, "t1").json()
    assert body["pending"] == {"worldgen": True}

    assert _code(world.client.post(_url(server_id, "/reload"))) == "datapacks_need_restart"


def test_start_clears_pending(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811
    _running(world, server_id)
    _install(world.client, server_id, RULES, "r1")
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    _running(world, server_id)

    assert world.client.get(_url(server_id)).json()["pending"] is None


def test_reload_needs_running_server(world: World, modrinth: Modrinth, server_id: str) -> None:  # noqa: F811

    assert _code(world.client.post(_url(server_id, "/reload"))) == "server_not_running"


class _Dated:
    def __init__(self, released_at: datetime) -> None:
        self.version = self
        self.released_at = released_at


def test_old_server_not_supported(
    world: World,  # noqa: F811
    modrinth: Modrinth,
    server_id: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        MojangCatalog, "version", lambda self, version_id: _Dated(datetime(2017, 6, 7, tzinfo=UTC))
    )

    assert world.client.get(_url(server_id)).json()["supported"] is False
    response = world.client.put(
        _url(server_id, "/state"), json={"file_name": "a.zip", "enabled": False}
    )
    assert _code(response) == "datapacks_not_supported"
