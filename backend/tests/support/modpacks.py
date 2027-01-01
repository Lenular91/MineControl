"""Modpacks, and the servers made from them."""

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from minecontrol.db.models import ServerModpack
from minecontrol.services.fabric import API_URL as FABRIC_API
from support.neoforge import INSTALLER
from support.servers import Setup, _jar

PACK_LOADER = "0.21.0"  # not Fabric's latest stable loader: the pack's own
PACK_LOADER_JAR = _jar(b"fabric-loader-0.21.0")
PACK_LOADER_URL = (
    "https://maven.fabricmc.net/net/fabricmc/fabric-loader/"
    f"{PACK_LOADER}/fabric-loader-{PACK_LOADER}.jar"
)
LITHIUM = _jar(b"lithium")
LITHIUM_URL = "https://cdn.modrinth.com/data/gvQqBUqZ/versions/1/lithium.jar"
MINIMAP = _jar(b"minimap")


def _file(path: str, data: bytes, url: str, server: str = "required") -> dict[str, Any]:
    return {
        "path": path,
        "hashes": {
            "sha1": hashlib.sha1(data, usedforsecurity=False).hexdigest(),
            "sha512": hashlib.sha512(data).hexdigest(),
        },
        "env": {"client": "required", "server": server},
        "downloads": [url],
        "fileSize": len(data),
    }


def _mrpack(
    *,
    files: list[dict[str, Any]] | None = None,
    dependencies: dict[str, str] | None = None,
    entries: dict[str, bytes] | None = None,
) -> bytes:
    index = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": "1.4.0",
        "name": "Cosy Pack",
        "summary": "A small pack.",
        "files": files
        if files is not None
        else [
            _file("mods/lithium.jar", LITHIUM, LITHIUM_URL),
            _file("mods/minimap.jar", MINIMAP, LITHIUM_URL, server="unsupported"),
        ],
        "dependencies": dependencies or {"minecraft": "26.3", "fabric-loader": PACK_LOADER},
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("modrinth.index.json", json.dumps(index))
        default = {
            "overrides/config/lithium.properties": b"both",
            "server-overrides/config/lithium.properties": b"server",
            "client-overrides/options.txt": b"client",
            "overrides/eula.txt": b"eula=true",
            "overrides/server.properties": (
                b"view-distance=6\nenable-rcon=true\nserver-port=1\nmotd=Pack\n"
            ),
        }
        for name, data in (entries if entries is not None else default).items():
            archive.writestr(name, data)
    return buffer.getvalue()


@pytest.fixture
def pack_setup(setup: Setup) -> Setup:
    setup.sources.fabric.documents[f"{FABRIC_API}/loader/26.3/{PACK_LOADER}/server/json"] = {
        "mainClass": "net.fabricmc.loader.impl.launch.knot.KnotServer",
        "libraries": [
            {
                "name": f"net.fabricmc:fabric-loader:{PACK_LOADER}",
                "url": "https://maven.fabricmc.net/",
                "sha512": hashlib.sha512(PACK_LOADER_JAR).hexdigest(),
                "size": len(PACK_LOADER_JAR),
            }
        ],
    }
    setup.cdn.files[PACK_LOADER_URL] = PACK_LOADER_JAR
    setup.cdn.files[LITHIUM_URL] = LITHIUM
    return setup


def _modpack(setup: Setup, server_id: str) -> ServerModpack:
    with setup.database.session() as session:
        row = session.scalars(select(ServerModpack).where(ServerModpack.server_id == server_id))
        modpack = row.one()
        session.expunge(modpack)
        return modpack


def _uploads(client: TestClient) -> list[Path]:
    app: Any = client.app
    return sorted((app.state.layout.cache_dir / "uploads").glob("*"))


PACK_FORGE = "66.1.10"  # not Forge's recommended build: the pack's own


def _publish(setup: Setup, url: str) -> None:
    setup.cdn.files[url] = INSTALLER
    setup.cdn.files[f"{url}.sha512"] = hashlib.sha512(INSTALLER).hexdigest().encode()
