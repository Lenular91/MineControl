"""Modrinth's Fabric modpacks: search, versions, and a server made of one (ADR 0025)."""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_modpack_servers import LITHIUM, LITHIUM_URL, PACK_LOADER, _modpack, _mrpack, _uploads
from test_modpack_servers import pack_setup as pack_setup
from test_server_create_api import Setup, _wait
from test_server_create_api import setup as setup

from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client

PROJECT = "AANobbMI"
VERSION = "tFw0iWAk"
PACK = _mrpack()
PACK_URL = f"https://cdn.modrinth.com/data/{PROJECT}/versions/{VERSION}/Cosy%20Pack-1.4.0.mrpack"


def _version(version_id: str = VERSION, **changes: Any) -> dict[str, Any]:
    version: dict[str, Any] = {
        "id": version_id,
        "project_id": PROJECT,
        "name": "Cosy Pack 1.4.0",
        "version_number": "1.4.0",
        "version_type": "release",
        "status": "listed",
        "date_published": "2026-11-20T10:00:00Z",
        "loaders": ["fabric"],
        "game_versions": ["26.3"],
        "files": [
            {
                "url": PACK_URL,
                "filename": "Cosy Pack-1.4.0.mrpack",
                "primary": True,
                "size": len(PACK),
                "hashes": {"sha512": hashlib.sha512(PACK).hexdigest(), "sha1": "0" * 40},
            }
        ],
    }
    version.update(changes)
    return version


class Modrinth:
    def __init__(self, fallback: Callable[[httpx2.Request], httpx2.Response]) -> None:
        self.fallback = fallback
        self.requests: list[httpx2.URL] = []
        self.versions = [
            _version(),
            _version(
                "OldOne12",
                version_number="1.3.0",
                version_type="beta",
                date_published="2026-10-01T10:00:00Z",
            ),
            _version("Hidden12", status="draft"),
            _version("NoPack12", files=[], date_published="2026-09-01T10:00:00Z"),
            _version(
                "NeoOne12",
                loaders=["neoforge"],
                version_number="1.4.0-neoforge",
                date_published="2026-11-01T10:00:00Z",
            ),
            _version("Quilt123", loaders=["quilt"]),
        ]
        self.pack = PACK

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        url = request.url
        if url.host == "cdn.modrinth.com":
            if str(url) in (PACK_URL, PACK_URL.replace("%20", " ")):
                return httpx2.Response(200, content=self.pack)
            return httpx2.Response(404)
        if url.host != "api.modrinth.com":
            return self.fallback(request)
        self.requests.append(url)
        if url.path == "/v2/search":
            hits = [
                {
                    "project_id": PROJECT,
                    "slug": "cosy-pack",
                    "title": "Cosy Pack",
                    "description": "A small pack.",
                    "author": "someone",
                    "downloads": 1200,
                    "icon_url": "https://cdn.modrinth.com/data/AANobbMI/icon.png",
                    "date_modified": "2026-11-20T10:00:00Z",
                    "versions": ["26.2", "26.3"],
                    "categories": ["adventure", "fabric"],
                    "server_side": "required",
                },
                {
                    "project_id": "ForgePk1",
                    "title": "Forged",
                    "versions": ["1.20.1"],
                    "categories": ["neoforge", "forge", "tech"],
                    "server_side": "optional",
                },
                {"project_id": "QuiltPk1", "title": "Quilted", "categories": ["quilt"]},
                {
                    "project_id": "ClientPk",
                    "title": "Shaders only",
                    "icon_url": "https://evil.example/icon.png",
                    "categories": ["fabric"],
                    "server_side": "unsupported",
                },
            ]
            return httpx2.Response(200, json={"hits": hits, "total_hits": 4})
        if url.path == f"/v2/project/{PROJECT}/version":
            return httpx2.Response(200, json=self.versions)
        if url.path.startswith("/v2/version/"):
            version_id = url.path.rsplit("/", 1)[1]
            found = [item for item in self.versions if item["id"] == version_id]
            return httpx2.Response(200, json=found[0]) if found else httpx2.Response(404)
        return httpx2.Response(404)


@pytest.fixture
def modrinth(client: TestClient, pack_setup: Setup, tmp_path: Path) -> Modrinth:
    fake = Modrinth(pack_setup.sources)
    app: Any = client.app
    app.state.remote = RemoteJson(
        build_http_client(transport=httpx2.MockTransport(fake)), JsonCache(tmp_path / "cache-2")
    )
    pack_setup.cdn.files[LITHIUM_URL] = LITHIUM
    return fake


def _download(client: TestClient, version_id: str = VERSION) -> httpx2.Response:
    return client.post(f"/api/v1/modpacks/catalog/{PROJECT}/versions/{version_id}/download")


# --------------------------------------------------------------------------- search


def test_search_lists_packs_for_servers(client: TestClient, modrinth: Modrinth) -> None:
    response = client.get("/api/v1/modpacks/catalog", params={"query": "cosy"})

    assert response.status_code == 200
    body = response.json()
    assert (body["total"], body["offset"]) == (4, 0)
    assert body["items"] == [
        {
            "project_id": PROJECT,
            "name": "Cosy Pack",
            "description": "A small pack.",
            "author": "someone",
            "downloads": 1200,
            "icon_url": "https://cdn.modrinth.com/data/AANobbMI/icon.png",
            "page_url": "https://modrinth.com/modpack/cosy-pack",
            "updated": "2026-11-20T10:00:00Z",
            "game_versions": ["26.2", "26.3"],
            "loaders": ["fabric"],
        },
        {
            "project_id": "ForgePk1",
            "name": "Forged",
            "description": "",
            "author": "",
            "downloads": 0,
            "icon_url": None,
            "page_url": "https://modrinth.com/modpack/ForgePk1",
            "updated": None,
            "game_versions": ["1.20.1"],
            "loaders": ["neoforge", "forge"],
        },
    ]
    facets = json.loads(modrinth.requests[0].params["facets"])
    assert facets == [
        ["project_type:modpack"],
        ["categories:fabric", "categories:neoforge", "categories:forge"],
        ["server_side!=unsupported"],
    ]
    assert modrinth.requests[0].params["index"] == "relevance"


def test_search_can_ask_for_a_minecraft_version(client: TestClient, modrinth: Modrinth) -> None:
    client.get("/api/v1/modpacks/catalog", params={"minecraft_version": "26.3"})

    facets = json.loads(modrinth.requests[0].params["facets"])
    assert ["versions:26.3"] in facets
    assert modrinth.requests[0].params["index"] == "downloads"  # no query: most downloaded


def test_versions_are_listed_newest_first(client: TestClient, modrinth: Modrinth) -> None:
    response = client.get(f"/api/v1/modpacks/catalog/{PROJECT}/versions")

    assert response.status_code == 200
    items = response.json()["items"]
    assert [(item["version_id"], item["installable"], item["loaders"]) for item in items] == [
        (VERSION, True, ["fabric"]),
        ("NeoOne12", True, ["neoforge"]),
        ("OldOne12", True, ["fabric"]),
        ("NoPack12", False, ["fabric"]),
    ]
    assert items[0]["size_bytes"] == len(PACK)
    assert items[2]["channel"] == "beta"
    loaders = json.loads(modrinth.requests[0].params["loaders"])
    assert loaders == ["fabric", "neoforge", "forge"]


def test_search_can_ask_for_one_loader(client: TestClient, modrinth: Modrinth) -> None:
    client.get("/api/v1/modpacks/catalog", params={"loader": "forge"})

    facets = json.loads(modrinth.requests[0].params["facets"])
    assert ["categories:forge"] in facets
    response = client.get("/api/v1/modpacks/catalog", params={"loader": "quilt"})
    assert response.status_code == 422


def test_versions_can_ask_for_one_loader(client: TestClient, modrinth: Modrinth) -> None:
    response = client.get(
        f"/api/v1/modpacks/catalog/{PROJECT}/versions", params={"loader": "neoforge"}
    )

    assert [item["version_id"] for item in response.json()["items"]] == ["NeoOne12"]
    assert json.loads(modrinth.requests[0].params["loaders"]) == ["neoforge"]


def test_a_version_for_another_loader_is_refused(client: TestClient, modrinth: Modrinth) -> None:
    response = _download(client, "Quilt123")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "modpack_not_found")


def test_an_unknown_project_is_not_found(client: TestClient, modrinth: Modrinth) -> None:
    response = client.get("/api/v1/modpacks/catalog/..%2Fx/versions")

    assert response.status_code == 404


# --------------------------------------------------------------------------- download


def test_a_downloaded_version_is_previewed(client: TestClient, modrinth: Modrinth) -> None:
    response = _download(client)

    assert response.status_code == 201
    preview = response.json()
    assert (preview["origin"], preview["project_id"], preview["version_id"]) == (
        "modrinth",
        PROJECT,
        VERSION,
    )
    assert preview["file_name"] == "Cosy Pack-1.4.0.mrpack"
    assert (preview["name"], preview["loader_version"]) == ("Cosy Pack", PACK_LOADER)


def test_a_tampered_pack_is_refused(client: TestClient, modrinth: Modrinth) -> None:
    modrinth.pack = bytes(reversed(PACK))  # same size, other bytes

    response = _download(client)

    assert (response.status_code, response.json()["error"]["code"]) == (503, "checksum_mismatch")
    assert _uploads(client) == []


def test_a_version_without_pack_file_is_not_installable(
    client: TestClient, modrinth: Modrinth
) -> None:
    response = _download(client, "NoPack12")

    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "modpack_not_installable",
    )


def test_a_version_of_another_project_is_refused(client: TestClient, modrinth: Modrinth) -> None:
    modrinth.versions.append(_version("Other123", project_id="SomeoneElse"))

    response = _download(client, "Other123")

    assert (response.status_code, response.json()["error"]["code"]) == (404, "modpack_not_found")


def test_a_server_made_from_the_catalogue_remembers_its_pack(
    client: TestClient, modrinth: Modrinth, pack_setup: Setup
) -> None:
    upload_id = _download(client).json()["upload_id"]

    response = client.post(
        "/api/v1/servers/modpack", json={"upload_id": upload_id, "name": "Depuis Modrinth"}
    )

    assert response.status_code == 201
    server = response.json()
    assert _wait(client, server["id"])["phase"] == "done"
    modpack = _modpack(pack_setup, server["id"])
    assert (modpack.origin.value, modpack.project_id, modpack.version_id) == (
        "modrinth",
        PROJECT,
        VERSION,
    )
    assert modpack.file_name == "Cosy Pack-1.4.0.mrpack"
    assert (pack_setup.servers_dir / server["id"] / "mods/lithium.jar").read_bytes() == LITHIUM
    assert _uploads(client) == []
    shown = client.get(f"/api/v1/servers/{server['id']}/modpack").json()
    assert shown["page_url"] == f"https://modrinth.com/modpack/{PROJECT}"
    assert shown["version_url"] == f"https://modrinth.com/modpack/{PROJECT}/version/{VERSION}"
    download = client.get(shown["download_url"])
    assert download.content == PACK
    assert "Cosy%20Pack-1.4.0.mrpack" in download.headers["content-disposition"] or (
        "Cosy Pack-1.4.0.mrpack" in download.headers["content-disposition"]
    )
