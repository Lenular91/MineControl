"""The mods to give the players (services/mod_share.py, ADR 0037)."""

import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.db.models import ServerSoftware
from minecontrol.services import modpacks
from minecontrol.services.mod_share import ShareSource, share_view
from minecontrol.services.plugin_catalog import PlayersSide
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client


def write_jar(folder: Path, file_name: str, mod_id: str, **fields: Any) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / file_name
    descriptor = {"schemaVersion": 1, "id": mod_id, "version": "1.0.0", **fields}
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("fabric.mod.json", json.dumps(descriptor))
    return path


def sha512(path: Path) -> str:
    return hashlib.sha512(path.read_bytes()).hexdigest()


class Modrinth:
    """Modrinth's ``/version_files`` and ``/projects``, for known jars."""

    def __init__(self) -> None:
        self.versions: dict[str, dict[str, Any]] = {}
        self.projects: dict[str, dict[str, Any]] = {}
        self.down = False

    def add(self, jar: Path, project: str, title: str, client: str, server: str) -> None:
        digest = sha512(jar)
        sha1 = hashlib.sha1(jar.read_bytes(), usedforsecurity=False).hexdigest()
        self.versions[digest] = {
            "id": f"v{project}",
            "project_id": project,
            "files": [
                {
                    "hashes": {"sha1": sha1, "sha512": digest},
                    "url": f"https://cdn.modrinth.com/data/{project}/versions/v/{jar.name}",
                    "filename": jar.name,
                    "size": jar.stat().st_size,
                    "primary": True,
                }
            ],
        }
        self.projects[project] = {
            "id": project,
            "title": title,
            "client_side": client,
            "server_side": server,
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if self.down:
            raise httpx2.ConnectError("down", request=request)
        if request.method == "POST" and request.url.path == "/v2/version_files":
            hashes = json.loads(request.content)["hashes"]
            found = {digest: self.versions[digest] for digest in hashes if digest in self.versions}
            return httpx2.Response(200, json=found)
        if request.url.path == "/v2/projects":
            ids = json.loads(request.url.params["ids"])
            return httpx2.Response(200, json=[self.projects[i] for i in ids if i in self.projects])
        return httpx2.Response(404)


@pytest.fixture
def modrinth() -> Modrinth:
    return Modrinth()


@pytest.fixture
def remote(modrinth: Modrinth, tmp_path: Path) -> RemoteJson:
    http = build_http_client(transport=httpx2.MockTransport(modrinth))
    return RemoteJson(http, JsonCache(tmp_path / "cache"))


def view(server_dir: Path, remote: RemoteJson, pack: Path | None = None) -> Any:
    return share_view(
        server_dir,
        ServerSoftware.FABRIC,
        minecraft="1.21.4",
        loader_version="0.16.10",
        remote=remote,
        pack=pack,
    )


def test_required_mod_is_locked(tmp_path: Path, modrinth: Modrinth, remote: RemoteJson) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "jei.jar", "jei")
    modrinth.add(jar, "u6dRKJwZ", "Just Enough Items", "required", "required")

    shared = view(tmp_path / "server", remote)

    assert shared.modrinth_reachable
    [item] = shared.items
    assert (item.name, item.source, item.side) == (
        "Just Enough Items",
        ShareSource.MODRINTH,
        PlayersSide.REQUIRED,
    )
    assert item.included and item.locked
    assert item.url is not None and item.url.startswith("https://cdn.modrinth.com/")
    assert item.sha512 == sha512(jar)


def test_server_only_mod_is_left_out(
    tmp_path: Path, modrinth: Modrinth, remote: RemoteJson
) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "lithium.jar", "lithium")
    modrinth.add(jar, "gvQqBUqZ", "Lithium", "unsupported", "required")

    [item] = view(tmp_path / "server", remote).items

    assert item.side is PlayersSide.SERVER_ONLY
    assert not item.included and not item.locked


def test_optional_mod_can_be_unchecked(
    tmp_path: Path, modrinth: Modrinth, remote: RemoteJson
) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "map.jar", "map")
    modrinth.add(jar, "Map00001", "Map", "optional", "optional")

    [item] = view(tmp_path / "server", remote).items

    assert item.included and not item.locked


def test_disabled_jar_is_ignored(tmp_path: Path, remote: RemoteJson) -> None:
    mods = tmp_path / "server" / "mods"
    write_jar(mods, "a.jar", "a")
    write_jar(mods, "b.jar.disabled", "b")

    assert [item.file_name for item in view(tmp_path / "server", remote).items] == ["a.jar"]


def test_unknown_jar_is_joined(tmp_path: Path, remote: RemoteJson) -> None:
    write_jar(tmp_path / "server" / "mods", "mine.jar", "mine", name="My Mod")

    [item] = view(tmp_path / "server", remote).items

    assert (item.name, item.source, item.url) == ("My Mod", ShareSource.BY_HAND, None)
    assert item.included and not item.locked


def test_fabric_server_side_jar_is_left_out(tmp_path: Path, remote: RemoteJson) -> None:
    write_jar(tmp_path / "server" / "mods", "srv.jar", "srv", environment="server")

    [item] = view(tmp_path / "server", remote).items

    assert item.side is PlayersSide.SERVER_ONLY and not item.included


def _players_pack(tmp_path: Path) -> Path:
    def file(path: str, client: str, server: str) -> dict[str, Any]:
        return {
            "path": path,
            "hashes": {"sha1": "a" * 40, "sha512": "b" * 128},
            "env": {"client": client, "server": server},
            "downloads": [f"https://cdn.modrinth.com/data/x/versions/y/{path[5:]}"],
            "fileSize": 2048,
        }

    index = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.0",
        "name": "Pack",
        "files": [
            file("mods/minimap.jar", "required", "unsupported"),
            file("mods/zoom.jar", "optional", "unsupported"),
            file("mods/shared.jar", "required", "unsupported"),
            file("mods/lithium.jar", "unsupported", "required"),
            file("mods/both.jar", "required", "required"),
        ],
        "dependencies": {"minecraft": "1.21.4", "fabric-loader": "0.16.10"},
    }
    path = tmp_path / "kept.mrpack"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(modpacks.INDEX_FILE, json.dumps(index))
        archive.writestr("overrides/config/a.toml", b"1234")
    return path


def test_modpack_players_files_are_added(tmp_path: Path, remote: RemoteJson) -> None:
    write_jar(tmp_path / "server" / "mods", "shared.jar", "shared")

    shared = view(tmp_path / "server", remote, _players_pack(tmp_path))

    by_name = {item.file_name: item for item in shared.items}
    assert set(by_name) == {"minimap.jar", "zoom.jar", "shared.jar"}
    assert by_name["minimap.jar"].source is ShareSource.PACK
    assert by_name["minimap.jar"].side is PlayersSide.PLAYERS_FIRST
    assert by_name["zoom.jar"].side is PlayersSide.OPTIONAL
    assert by_name["shared.jar"].source is ShareSource.BY_HAND  # the server's jar wins
    assert shared.overrides_bytes == 4


def test_modrinth_unreachable(tmp_path: Path, modrinth: Modrinth, remote: RemoteJson) -> None:
    jar = write_jar(tmp_path / "server" / "mods", "lithium.jar", "lithium")
    modrinth.add(jar, "gvQqBUqZ", "Lithium", "unsupported", "required")
    modrinth.down = True

    shared = view(tmp_path / "server", remote)

    assert not shared.modrinth_reachable
    assert all(item.included and not item.locked for item in shared.items)


def test_included_come_first(tmp_path: Path, modrinth: Modrinth, remote: RemoteJson) -> None:
    mods = tmp_path / "server" / "mods"
    modrinth.add(write_jar(mods, "a.jar", "a"), "Aaaaaaaa", "Alpha", "unsupported", "required")
    write_jar(mods, "z.jar", "z", name="Zeta")

    assert [item.name for item in view(tmp_path / "server", remote).items] == ["Zeta", "Alpha"]
