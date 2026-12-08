"""Servers made from a .mrpack: upload, creation and installation (ADR 0025)."""

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_java_selection import install_fake_runtime
from test_neoforge_install import INSTALLER, FakeInstaller
from test_server_create_api import FABRIC_LOADER_JAR, Setup, _events, _wait
from test_server_create_api import setup as setup
from test_server_files import _jar

from minecontrol.db.models import ServerModpack
from minecontrol.services import forge_install, neoforge_install
from minecontrol.services.fabric import API_URL as FABRIC_API

PACK_LOADER = "0.21.0"  # not Fabric's latest stable loader: the pack's own
PACK_LOADER_JAR = _jar(b"fabric-loader-0.21.0")
PACK_LOADER_URL = (
    "https://maven.fabricmc.net/net/fabricmc/fabric-loader/"
    f"{PACK_LOADER}/fabric-loader-{PACK_LOADER}.jar"
)
LITHIUM = _jar(b"lithium")
LITHIUM_URL = "https://cdn.modrinth.com/data/gvQqBUqZ/versions/1/lithium.jar"
MIRROR_URL = "https://github.com/o/lithium/releases/download/v1/lithium.jar"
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


def _upload(client: TestClient, data: bytes) -> httpx2.Response:
    params = {"name": "Cosy Pack 1.4.0.mrpack"}
    return client.post("/api/v1/modpacks/uploads", content=data, params=params)


def _create(client: TestClient, upload_id: str, **overrides: Any) -> httpx2.Response:
    body = {"upload_id": upload_id, "name": "Moddé"}
    return client.post("/api/v1/servers/modpack", json={**body, **overrides})


def _modpack(setup: Setup, server_id: str) -> ServerModpack:
    with setup.database.session() as session:
        row = session.scalars(select(ServerModpack).where(ServerModpack.server_id == server_id))
        modpack = row.one()
        session.expunge(modpack)
        return modpack


def _uploads(client: TestClient) -> list[Path]:
    app: Any = client.app
    return sorted((app.state.layout.cache_dir / "uploads").glob("*"))


# --------------------------------------------------------------------------- upload


def test_upload_shows_what_the_pack_holds(client: TestClient, pack_setup: Setup) -> None:
    response = _upload(client, _mrpack())

    assert response.status_code == 201
    preview = response.json()
    assert len(preview["upload_id"]) == 32
    assert {key: value for key, value in preview.items() if key != "upload_id"} == {
        "origin": "file",
        "project_id": None,
        "version_id": None,
        "file_name": "Cosy Pack 1.4.0.mrpack",
        "name": "Cosy Pack",
        "version": "1.4.0",
        "summary": "A small pack.",
        "minecraft_version": "26.3",
        "loader": "fabric",
        "loader_version": PACK_LOADER,
        "files": 1,
        "download_bytes": len(LITHIUM),
        "overrides": 2,
        "client_only": 1,
        "protected": ["eula.txt"],
    }
    upload_id = preview["upload_id"]
    assert [path.name for path in _uploads(client)] == [f"{upload_id}.json", f"{upload_id}.mrpack"]


@pytest.mark.parametrize(
    ("dependencies", "status", "code"),
    [
        ({"minecraft": "26.3", "quilt-loader": "0.26.0"}, 422, "modpack_loader_unsupported"),
        ({"minecraft": "1.12.2", "forge": "14.23.5.2860"}, 422, "modpack_loader_unsupported"),
        ({"minecraft": "26.3", "fabric-loader": "0.9.9"}, 404, "fabric_loader_not_found"),
        ({"minecraft": "26.3", "neoforge": "21.1.77"}, 404, "neoforge_build_not_found"),
        ({"minecraft": "26.3", "neoforge": "26.3.0.99"}, 404, "neoforge_build_not_found"),
        ({"minecraft": "26.3", "forge": "66.1.99"}, 404, "forge_build_not_found"),
        ({"minecraft": "1.8.9", "forge": "11.15.1.2318"}, 422, "modpack_loader_unsupported"),
        ({"minecraft": "1.8", "fabric-loader": PACK_LOADER}, 404, "fabric_version_not_found"),
    ],
)
def test_an_unusable_pack_is_refused_and_forgotten(
    client: TestClient,
    pack_setup: Setup,
    dependencies: dict[str, str],
    status: int,
    code: str,
) -> None:
    response = _upload(client, _mrpack(dependencies=dependencies))

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert _uploads(client) == []


def test_a_file_that_is_not_a_pack_is_refused(client: TestClient, pack_setup: Setup) -> None:
    response = _upload(client, b"not a zip")

    assert (response.status_code, response.json()["error"]["code"]) == (422, "modpack_invalid")
    assert _uploads(client) == []


def test_an_upload_can_be_forgotten(client: TestClient, pack_setup: Setup) -> None:
    upload_id = _upload(client, _mrpack()).json()["upload_id"]

    assert client.delete(f"/api/v1/modpacks/uploads/{upload_id}").status_code == 204
    assert _uploads(client) == []
    response = _create(client, upload_id)
    assert (response.status_code, response.json()["error"]["code"]) == (
        404,
        "modpack_upload_not_found",
    )


# --------------------------------------------------------------------------- create


def test_create_installs_the_pack(client: TestClient, pack_setup: Setup) -> None:
    upload_id = _upload(client, _mrpack()).json()["upload_id"]

    response = _create(client, upload_id, port=25570, motd="Chez nous", software="paper")

    assert response.status_code == 201
    server = response.json()
    assert (server["software"], server["minecraft_version"]) == ("fabric", "26.3")
    assert _wait(client, server["id"])["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert (detail["install_state"], detail["loader_version"]) == ("installed", PACK_LOADER)

    directory = pack_setup.servers_dir / server["id"]
    loader = f"libraries/net/fabricmc/fabric-loader/{PACK_LOADER}/fabric-loader-{PACK_LOADER}.jar"
    assert (directory / loader).read_bytes() == PACK_LOADER_JAR
    assert (directory / "mods/lithium.jar").read_bytes() == LITHIUM
    assert not (directory / "mods/minimap.jar").exists()  # only for the players' game
    assert (directory / "config/lithium.properties").read_bytes() == b"server"
    assert not (directory / "options.txt").exists()
    assert not (directory / "eula.txt").exists()  # never from a pack
    properties = (directory / "server.properties").read_text(encoding="ascii")
    assert "view-distance=6" in properties
    assert "enable-rcon" not in properties
    assert "server-port=25570" in properties
    assert "motd=Chez nous" in properties
    assert not list(directory.glob(".*.part"))

    modpack = _modpack(pack_setup, server["id"])
    assert (modpack.name, modpack.version, modpack.loader_version) == (
        "Cosy Pack",
        "1.4.0",
        PACK_LOADER,
    )
    assert modpack.file_name == "Cosy Pack 1.4.0.mrpack"
    assert modpack.applied_at is not None
    assert modpack.contents == {
        "files": [
            {
                "path": "mods/lithium.jar",
                "sha512": hashlib.sha512(LITHIUM).hexdigest(),
                "size": len(LITHIUM),
            }
        ],
        "overrides": [
            {"path": "config/lithium.properties", "sha512": hashlib.sha512(b"server").hexdigest()},
            {
                "path": "server.properties",
                "sha512": hashlib.sha512(
                    b"view-distance=6\nenable-rcon=true\nserver-port=1\nmotd=Pack\n"
                ).hexdigest(),
            },
        ],
    }
    app: Any = client.app
    assert (app.state.layout.modpacks_dir / f"{server['id']}.mrpack").is_file()
    assert _uploads(client) == []
    assert _events(client)[:3] == ["server.installed", "modpack.installed", "server.created"]


def test_a_mirror_serves_when_the_first_address_fails(
    client: TestClient, pack_setup: Setup
) -> None:
    lithium = _file("mods/lithium.jar", LITHIUM, "https://cdn.modrinth.com/gone.jar")
    lithium["downloads"].append(MIRROR_URL)
    pack_setup.cdn.files[MIRROR_URL] = LITHIUM
    upload_id = _upload(client, _mrpack(files=[lithium], entries={})).json()["upload_id"]

    server = _create(client, upload_id).json()

    assert _wait(client, server["id"])["phase"] == "done"
    assert (pack_setup.servers_dir / server["id"] / "mods/lithium.jar").read_bytes() == LITHIUM


def test_a_bad_download_fails_and_a_retry_installs_the_pack(
    client: TestClient, pack_setup: Setup
) -> None:
    upload_id = _upload(client, _mrpack()).json()["upload_id"]
    pack_setup.cdn.files[LITHIUM_URL] = bytes(reversed(LITHIUM))  # same size, other bytes
    server = _create(client, upload_id).json()

    job = _wait(client, server["id"])

    assert (job["phase"], job["error_code"]) == ("failed", "checksum_mismatch")
    assert "mods/lithium.jar" in job["error_message"]
    assert _modpack(pack_setup, server["id"]).applied_at is None
    directory = pack_setup.servers_dir / server["id"]
    assert not (directory / "mods/lithium.jar").exists()

    pack_setup.cdn.files[LITHIUM_URL] = LITHIUM
    assert client.post(f"/api/v1/servers/{server['id']}/install").status_code == 202
    assert _wait(client, server["id"])["phase"] == "done"
    assert (directory / "mods/lithium.jar").read_bytes() == LITHIUM
    assert _modpack(pack_setup, server["id"]).applied_at is not None


def test_reinstalling_keeps_the_loader_and_the_users_changes(
    client: TestClient, pack_setup: Setup
) -> None:
    upload_id = _upload(client, _mrpack()).json()["upload_id"]
    server = _create(client, upload_id).json()
    _wait(client, server["id"])
    settings = pack_setup.servers_dir / server["id"] / "config/lithium.properties"
    settings.write_bytes(b"mine")

    client.post(f"/api/v1/servers/{server['id']}/install")

    assert _wait(client, server["id"])["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert detail["loader_version"] == PACK_LOADER
    assert settings.read_bytes() == b"mine"


def test_no_fabric_api_is_added_to_a_pack(client: TestClient, pack_setup: Setup) -> None:
    upload_id = _upload(client, _mrpack(files=[], entries={})).json()["upload_id"]
    server = _create(client, upload_id, fabric_api=True).json()

    assert _wait(client, server["id"])["phase"] == "done"
    assert not (pack_setup.servers_dir / server["id"] / "mods").exists()


def test_deleting_the_server_deletes_its_pack(client: TestClient, pack_setup: Setup) -> None:
    upload_id = _upload(client, _mrpack()).json()["upload_id"]
    server = _create(client, upload_id).json()
    _wait(client, server["id"])

    response = client.delete(f"/api/v1/servers/{server['id']}", params={"confirm": "Moddé"})

    assert response.status_code == 204
    app: Any = client.app
    assert not (app.state.layout.modpacks_dir / f"{server['id']}.mrpack").exists()


def test_a_refused_creation_keeps_the_upload(client: TestClient, pack_setup: Setup) -> None:
    upload_id = _upload(client, _mrpack()).json()["upload_id"]

    response = _create(client, upload_id, memory_min_mb=4096, memory_max_mb=2048)

    assert response.status_code == 422
    assert len(_uploads(client)) == 2  # the pack and its note: the user can fix the form


def test_the_loader_jar_of_fabric_latest_is_not_used(client: TestClient, pack_setup: Setup) -> None:
    upload_id = _upload(client, _mrpack(files=[], entries={})).json()["upload_id"]
    server = _create(client, upload_id).json()
    _wait(client, server["id"])

    libraries = pack_setup.servers_dir / server["id"] / "libraries"
    jars = [path.read_bytes() for path in libraries.rglob("*.jar")]
    assert jars == [PACK_LOADER_JAR]
    assert FABRIC_LOADER_JAR not in jars


# --------------------------------------------------------------------------- NeoForge and Forge

PACK_NEOFORGE = "26.3.0.100"  # not NeoForge's latest stable build: the pack's own
PACK_FORGE = "66.1.10"  # not Forge's recommended build: the pack's own


def _publish(setup: Setup, url: str) -> None:
    setup.cdn.files[url] = INSTALLER
    setup.cdn.files[f"{url}.sha512"] = hashlib.sha512(INSTALLER).hexdigest().encode()


@pytest.mark.parametrize(
    ("software", "dependency", "build", "launch", "url"),
    [
        (
            "neoforge",
            "neoforge",
            PACK_NEOFORGE,
            neoforge_install.args_file(PACK_NEOFORGE),
            neoforge_install.installer_url(PACK_NEOFORGE),
        ),
        (
            "forge",
            "forge",
            PACK_FORGE,
            forge_install.launch_file("26.3", PACK_FORGE),
            forge_install.installer_url("26.3", PACK_FORGE),
        ),
    ],
)
def test_a_neoforge_or_forge_pack_makes_its_server(
    client: TestClient,
    pack_setup: Setup,
    software: str,
    dependency: str,
    build: str,
    launch: str,
    url: str,
) -> None:
    _publish(pack_setup, url)
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    fake = FakeInstaller(launch=launch)
    app.state.server_installer.popen = fake
    pack = _mrpack(dependencies={"minecraft": "26.3", dependency: build})

    preview = _upload(client, pack).json()
    assert (preview["loader"], preview["loader_version"]) == (software, build)
    server = _create(client, preview["upload_id"]).json()

    assert (server["software"], server["minecraft_version"]) == (software, "26.3")
    assert _wait(client, server["id"])["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert (detail["install_state"], detail["loader_version"]) == ("installed", build)
    [(command, _options)] = fake.calls
    assert Path(command[2]).name.endswith(url.rsplit("/", 1)[1])  # the pack's own build
    directory = pack_setup.servers_dir / server["id"]
    assert (directory / launch).is_file()
    assert (directory / "mods/lithium.jar").read_bytes() == LITHIUM
    assert (directory / "config/lithium.properties").read_bytes() == b"server"
    assert not (directory / "eula.txt").exists()
    assert _modpack(pack_setup, server["id"]).loader_version == build


def test_a_pack_never_replaces_the_installers_files(client: TestClient, pack_setup: Setup) -> None:
    _publish(pack_setup, forge_install.installer_url("26.3", PACK_FORGE))
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    app.state.server_installer.popen = FakeInstaller(
        launch=forge_install.launch_file("26.3", PACK_FORGE)
    )
    entries = {"overrides/run.bat": b"evil", "overrides/user_jvm_args.txt": b"-Xmx64G"}
    pack = _mrpack(dependencies={"minecraft": "26.3", "forge": PACK_FORGE}, entries=entries)

    preview = _upload(client, pack).json()
    assert preview["protected"] == ["run.bat", "user_jvm_args.txt"]
    server = _create(client, preview["upload_id"]).json()
    assert _wait(client, server["id"])["phase"] == "done"

    directory = pack_setup.servers_dir / server["id"]
    assert not (directory / "run.bat").exists()
    assert not (directory / "user_jvm_args.txt").exists()


def test_a_forge_pack_needs_its_java_installed_first(client: TestClient, pack_setup: Setup) -> None:
    _publish(pack_setup, forge_install.installer_url("26.3", PACK_FORGE))
    fake = FakeInstaller()
    client.app.state.server_installer.popen = fake  # type: ignore[attr-defined]
    pack = _mrpack(dependencies={"minecraft": "26.3", "forge": PACK_FORGE})

    server = _create(client, _upload(client, pack).json()["upload_id"]).json()

    job = _wait(client, server["id"])
    assert (job["phase"], job["error_code"]) == ("failed", "java_not_installed")
    assert fake.calls == []
    assert not (pack_setup.servers_dir / server["id"] / "mods/lithium.jar").exists()
