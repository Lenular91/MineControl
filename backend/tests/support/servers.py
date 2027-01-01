"""Creating a server through the API: its downloads are fakes, its files are real."""

import hashlib
import io
import time
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from minecontrol.db.database import Database
from minecontrol.services.fabric import API_URL as FABRIC_API
from minecontrol.services.forge_install import installer_url as forge_installer_url
from minecontrol.services.paper import API_URL
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from minecontrol.services.server_installs import ServerInstaller
from support.catalogs import Sources
from support.fabric import LOADER
from support.mojang import SERVER_26_3
from support.neoforge import INSTALLER
from support.neoforge import URL as NEOFORGE_INSTALLER_URL
from support.paper import _build


def _jar(content: bytes = b"class") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        bundle.writestr("net/minecraft/Main.class", content)
    return buffer.getvalue()


FORGE_INSTALLER_URL = forge_installer_url("26.3", "66.1.9")  # the Sources fake's
VANILLA_JAR = _jar(b"vanilla")
PAPER_JAR = _jar(b"paper")
VANILLA_URL = "https://piston-data.mojang.com/v1/objects/abc/server.jar"
PAPER_URL = "https://fill-data.papermc.io/v1/objects/def/paper-26.3-271.jar"
FABRIC_LOADER_JAR = _jar(b"fabric-loader")
FABRIC_LOADER_URL = (
    f"https://maven.fabricmc.net/net/fabricmc/fabric-loader/{LOADER}/fabric-loader-{LOADER}.jar"
)


class Cdn:
    def __init__(self) -> None:
        self.files = {
            VANILLA_URL: VANILLA_JAR,
            PAPER_URL: PAPER_JAR,
            FABRIC_LOADER_URL: FABRIC_LOADER_JAR,
            NEOFORGE_INSTALLER_URL: INSTALLER,
            f"{NEOFORGE_INSTALLER_URL}.sha512": hashlib.sha512(INSTALLER).hexdigest().encode(),
            FORGE_INSTALLER_URL: INSTALLER,
            f"{FORGE_INSTALLER_URL}.sha512": hashlib.sha512(INSTALLER).hexdigest().encode(),
        }
        self.corrupt = False

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        body = self.files.get(str(request.url))
        if body is None:
            return httpx2.Response(404)
        return httpx2.Response(200, content=b"x" * len(body) if self.corrupt else body)


class Setup:
    def __init__(self, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        # Mojang's 26.3 server and Paper's stable build 271 point to real bytes.
        monkeypatch.setitem(
            SERVER_26_3,
            "sha1",
            hashlib.sha1(VANILLA_JAR, usedforsecurity=False).hexdigest(),
        )
        monkeypatch.setitem(SERVER_26_3, "size", len(VANILLA_JAR))
        monkeypatch.setitem(SERVER_26_3, "url", VANILLA_URL)
        self.sources = Sources()
        build = _build(271, "STABLE")
        build["downloads"]["server:default"].update(
            url=PAPER_URL,
            size=len(PAPER_JAR),
            checksums={"sha256": hashlib.sha256(PAPER_JAR).hexdigest()},
        )
        self.sources.paper.documents[f"{API_URL}/versions/26.3/builds"] = [build]
        self.sources.fabric.documents[f"{FABRIC_API}/loader/26.3/{LOADER}/server/json"] = {
            "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotServer",
            "libraries": [
                {
                    "name": f"net.fabricmc:fabric-loader:{LOADER}",
                    "url": "https://maven.fabricmc.net/",
                    "sha512": hashlib.sha512(FABRIC_LOADER_JAR).hexdigest(),
                    "size": len(FABRIC_LOADER_JAR),
                }
            ],
        }
        app: Any = client.app
        app.state.remote = RemoteJson(
            build_http_client(transport=httpx2.MockTransport(self.sources)),
            JsonCache(tmp_path / "test-cache"),
        )
        self.cdn = Cdn()
        installer: ServerInstaller = app.state.server_installer
        self.cdn_client = build_http_client(transport=httpx2.MockTransport(self.cdn))
        installer.client = self.cdn_client
        self.database: Database = app.state.database
        self.servers_dir: Path = app.state.layout.servers_dir


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)


def _create(client: TestClient, **overrides: Any) -> httpx2.Response:
    body = {"name": "Survie", "software": "vanilla", "minecraft_version": "26.3", **overrides}
    return client.post("/api/v1/servers", json=body)


def _wait(client: TestClient, server_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 40  # the minigames are thousands of files
    while True:
        job: dict[str, Any] = client.get(f"/api/v1/servers/{server_id}/install").json()
        if job["phase"] in {"done", "failed", "cancelled"}:
            return job
        assert time.monotonic() < deadline
        time.sleep(0.02)


def _events(client: TestClient) -> list[str]:
    return [event["kind"] for event in client.get("/api/v1/events").json()["items"]]
