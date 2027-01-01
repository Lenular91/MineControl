"""The mods to hand to the players, and Modrinth's answers about them."""

import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest

from minecontrol.services import modpacks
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
