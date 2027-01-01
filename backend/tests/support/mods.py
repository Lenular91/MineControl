"""Mods, and Modrinth without the network."""

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from minecontrol.services.remote import RemoteJson, build_http_client
from support.servers import Setup


def _mod(mod_id: str, **fields: Any) -> str:
    return json.dumps({"schemaVersion": 1, "id": mod_id, "version": "1.0.0", **fields})


def _nested(mod_id: str, **fields: Any) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("fabric.mod.json", _mod(mod_id, **fields))
    return buffer.getvalue()


FABRIC_API: dict[str, str | bytes] = {
    "fabric.mod.json": _mod(
        "fabric-api",
        name="Fabric API",
        provides=["fabric"],
        jars=[
            {"file": "META-INF/jars/fabric-api-base.jar"},
            {"file": "META-INF/jars/fabric-networking-api-v1.jar"},
            {"file": "META-INF/jars/missing.jar"},
        ],
    ),
    "META-INF/jars/fabric-api-base.jar": _nested("fabric-api-base"),
    "META-INF/jars/fabric-networking-api-v1.jar": _nested(
        "fabric-networking-api-v1", provides=["fabric-networking-v0"]
    ),
}

LITHIUM = "gvQqBUqZ"
FABRIC_API_ID = "P7dR8mSH"
V1_URL = f"https://cdn.modrinth.com/data/{LITHIUM}/versions/lith0001/lithium-fabric-0.15.1.jar"
V2_URL = f"https://cdn.modrinth.com/data/{LITHIUM}/versions/lith0002/lithium-fabric-0.15.2.jar"


def _mod_bytes(descriptor: str | None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        if descriptor is None:
            archive.writestr("plugin.yml", "name: NotAMod\nversion: 1\n")
        else:
            archive.writestr("fabric.mod.json", descriptor)
    return buffer.getvalue()


LITHIUM_JAR = _mod_bytes(_mod("lithium", name="Lithium", depends={"fabric-api": "*"}))


def _hit(project_id: str, title: str, client_side: str, server_side: str) -> dict[str, Any]:
    return {
        "project_id": project_id,
        "slug": title.casefold(),
        "title": title,
        "author": "someone",
        "downloads": 10,
        "categories": ["fabric", "optimization"],
        "client_side": client_side,
        "server_side": server_side,
    }


def _version(version_id: str, number: str, url: str, data: bytes, published: str) -> dict[str, Any]:
    return {
        "id": version_id,
        "project_id": LITHIUM,
        "name": f"Lithium {number}",
        "version_number": number,
        "version_type": "release",
        "date_published": published,
        "files": [
            {
                "url": url,
                "filename": url.rsplit("/", 1)[1],
                "primary": True,
                "size": len(data),
                "hashes": {"sha512": hashlib.sha512(data).hexdigest()},
            }
        ],
        "dependencies": [
            {"project_id": FABRIC_API_ID, "dependency_type": "required"},
            {"project_id": "modmenu00", "dependency_type": "optional"},
        ],
    }


class Modrinth:
    """Modrinth's API and CDN behind one fake transport."""

    def __init__(self) -> None:
        self.requests: list[httpx2.URL] = []
        self.files: dict[str, bytes] = {}
        self.documents: dict[str, Any] = {
            "/v2/search": {
                "hits": [
                    _hit(LITHIUM, "Lithium", "optional", "required"),
                    _hit("voicechat", "Simple Voice Chat", "required", "required"),
                    _hit("minimap0", "Minimap", "required", "unsupported"),
                ],
                "total_hits": 3,
            },
            "/v2/projects": [{"id": FABRIC_API_ID, "title": "Fabric API"}],
        }
        self.publish(LITHIUM_JAR)

    def publish(self, data: bytes, newer: bytes | None = None) -> None:
        versions = [_version("lith0001", "0.15.1", V1_URL, data, "2026-11-01T10:00:00Z")]
        self.files[V1_URL] = data
        if newer is not None:
            versions.insert(
                0, _version("lith0002", "0.15.2", V2_URL, newer, "2026-11-20T10:00:00Z")
            )
            self.files[V2_URL] = newer
        self.documents[f"/v2/project/{LITHIUM}/version"] = versions

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request.url)
        data = self.files.get(str(request.url))
        if data is not None:
            return httpx2.Response(200, content=data)
        document = self.documents.get(request.url.path)
        if document is None:
            return httpx2.Response(404)
        return httpx2.Response(200, content=json.dumps(document).encode())

    def params(self, path: str) -> dict[str, str]:
        url = next(url for url in self.requests if url.path == path)
        return dict(url.params)


@pytest.fixture
def modrinth() -> Modrinth:
    return Modrinth()


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


def _url(server_id: str, path: str = "") -> str:
    return f"/api/v1/servers/{server_id}/mods{path}"


FABRIC_API_URL = (
    f"https://cdn.modrinth.com/data/{FABRIC_API_ID}/versions/fapi0001/fabric-api-0.119.0.jar"
)


def _zip(entries: dict[str, str | bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _fabric_api_version(
    version_id: str, number: str, channel: str, published: str, data: bytes
) -> dict[str, Any]:
    version = _version(version_id, number, FABRIC_API_URL, data, published)
    version.update(project_id=FABRIC_API_ID, version_type=channel, dependencies=[])
    return version


@pytest.fixture
def created(setup: Setup, client: TestClient, modrinth: Modrinth) -> Modrinth:
    """Modrinth next to the server sources, and Fabric API published on it."""
    data = _zip(FABRIC_API)
    modrinth.files[FABRIC_API_URL] = data
    modrinth.documents[f"/v2/project/{FABRIC_API_ID}/version"] = [
        _fabric_api_version("fapi0002", "0.120.0-beta", "beta", "2026-11-20T10:00:00Z", b"x"),
        _fabric_api_version("fapi0001", "0.119.0", "release", "2026-11-01T10:00:00Z", data),
    ]

    def routed(fallback: Any) -> httpx2.MockTransport:
        def handle(request: httpx2.Request) -> httpx2.Response:
            if request.url.host.endswith("modrinth.com"):
                return modrinth(request)
            response: httpx2.Response = fallback(request)
            return response

        return httpx2.MockTransport(handle)

    app: Any = client.app
    app.state.remote = RemoteJson(
        build_http_client(transport=routed(setup.sources)), app.state.remote.cache
    )
    app.state.server_installer.client = build_http_client(transport=routed(setup.cdn))
    return modrinth
