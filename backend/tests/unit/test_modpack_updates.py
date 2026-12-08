"""Updating a server's modpack: plan, backup, kept changes (ADR 0025)."""

import hashlib
import io
import json
import shutil
import zipfile
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from test_fabric import LOADER
from test_java_selection import install_fake_runtime
from test_modpack_servers import PACK_FORGE, PACK_LOADER, _modpack, _publish
from test_modpack_servers import pack_setup as pack_setup
from test_neoforge_install import VERSION as NEOFORGE
from test_neoforge_install import FakeInstaller
from test_server_create_api import FABRIC_LOADER_JAR, Setup, _wait
from test_server_create_api import _create as create_vanilla
from test_server_create_api import setup as setup
from test_server_files import _jar

from minecontrol.db.models import ModpackOrigin, ServerModpack
from minecontrol.services import forge_install
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.modpack_installs import UploadSource
from minecontrol.services.modpack_updates import check_same_pack

CDN = "https://cdn.modrinth.com/data/x/versions"
LITHIUM_1, LITHIUM_2 = _jar(b"lithium-1"), _jar(b"lithium-2")
OLD_MOD, NEW_MOD = _jar(b"old-mod"), _jar(b"new-mod")
FILES = {
    f"{CDN}/1/lithium.jar": LITHIUM_1,
    f"{CDN}/2/lithium.jar": LITHIUM_2,
    f"{CDN}/1/old.jar": OLD_MOD,
    f"{CDN}/2/new.jar": NEW_MOD,
}


def _file(path: str, url: str) -> dict[str, Any]:
    data = FILES[url]
    return {
        "path": path,
        "hashes": {
            "sha1": hashlib.sha1(data, usedforsecurity=False).hexdigest(),
            "sha512": hashlib.sha512(data).hexdigest(),
        },
        "env": {"client": "required", "server": "required"},
        "downloads": [url],
        "fileSize": len(data),
    }


def _pack(
    version: str,
    minecraft: str = "26.3",
    loader: str = PACK_LOADER,
    kind: str = "fabric-loader",
) -> bytes:
    first = version == "1.0.0"
    files = (
        [
            _file("mods/lithium.jar", f"{CDN}/1/lithium.jar"),
            _file("mods/old.jar", f"{CDN}/1/old.jar"),
        ]
        if first
        else [
            _file("mods/lithium.jar", f"{CDN}/2/lithium.jar"),
            _file("mods/new.jar", f"{CDN}/2/new.jar"),
        ]
    )
    index = {
        "formatVersion": 1,
        "game": "minecraft",
        "versionId": version,
        "name": "Cosy Pack",
        "files": files,
        "dependencies": {"minecraft": minecraft, kind: loader},
    }
    number = "1" if first else "2"
    distance = "6" if first else "10"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("modrinth.index.json", json.dumps(index))
        archive.writestr("overrides/config/a.toml", f"a{number}")
        archive.writestr("overrides/config/b.toml", f"b{number}")
        archive.writestr(
            "overrides/server.properties", f"view-distance={distance}\nsimulation-distance=8\n"
        )
    return buffer.getvalue()


def _version_of(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        version: str = json.loads(archive.read("modrinth.index.json"))["versionId"]
    return version


def _upload(client: TestClient, data: bytes) -> str:
    response = client.post("/api/v1/modpacks/uploads", content=data, params={"name": "pack.mrpack"})
    assert response.status_code == 201, response.text
    upload_id: str = response.json()["upload_id"]
    return upload_id


@pytest.fixture
def server(client: TestClient, pack_setup: Setup) -> str:
    pack_setup.cdn.files.update(FILES)
    upload_id = _upload(client, _pack("1.0.0"))
    created = client.post("/api/v1/servers/modpack", json={"upload_id": upload_id, "name": "Moddé"})
    server_id: str = created.json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    return server_id


def _plan(client: TestClient, server_id: str, upload_id: str) -> httpx2.Response:
    return client.post(f"/api/v1/servers/{server_id}/modpack/plan", json={"upload_id": upload_id})


def _update(client: TestClient, server_id: str, upload_id: str) -> httpx2.Response:
    return client.post(f"/api/v1/servers/{server_id}/modpack/update", json={"upload_id": upload_id})


# --------------------------------------------------------------------------- the pack


def test_a_servers_modpack_is_shown(client: TestClient, server: str) -> None:
    response = client.get(f"/api/v1/servers/{server}/modpack")

    assert response.status_code == 200
    assert response.json() == {
        "server_id": server,
        "origin": "file",
        "project_id": None,
        "version_id": None,
        "name": "Cosy Pack",
        "version": "1.0.0",
        "minecraft_version": "26.3",
        "loader_version": PACK_LOADER,
        "file_name": "pack.mrpack",
        "installed": True,
        "files": 2,
        "overrides": 3,
        "page_url": None,
        "version_url": None,
        "download_url": f"/api/v1/servers/{server}/modpack/file",
        "file_size": len(_pack("1.0.0")),
    }


def test_the_players_download_the_servers_pack(client: TestClient, server: str) -> None:
    response = client.get(f"/api/v1/servers/{server}/modpack/file")

    assert response.status_code == 200
    assert _version_of(response.content) == "1.0.0"
    assert response.headers["content-type"] == "application/x-modrinth-modpack+zip"
    assert 'filename="pack.mrpack"' in response.headers["content-disposition"]


def test_the_players_get_the_pack_of_the_latest_update(client: TestClient, server: str) -> None:
    _update(client, server, _upload(client, _pack("2.0.0")))
    _wait(client, server)

    assert _version_of(client.get(f"/api/v1/servers/{server}/modpack/file").content) == "2.0.0"
    assert client.get(f"/api/v1/servers/{server}/modpack").json()["version"] == "2.0.0"


def test_a_missing_pack_file_is_reported(
    client: TestClient, server: str, pack_setup: Setup
) -> None:
    app: Any = client.app
    (app.state.layout.modpacks_dir / f"{server}.mrpack").unlink()

    assert client.get(f"/api/v1/servers/{server}/modpack").json()["file_size"] is None
    response = client.get(f"/api/v1/servers/{server}/modpack/file")
    assert (response.status_code, response.json()["error"]["code"]) == (
        404,
        "modpack_file_missing",
    )


def test_a_server_without_modpack_has_none(client: TestClient, pack_setup: Setup) -> None:
    vanilla = create_vanilla(client).json()["id"]
    _wait(client, vanilla)

    response = client.get(f"/api/v1/servers/{vanilla}/modpack")

    assert (response.status_code, response.json()["error"]["code"]) == (
        404,
        "server_has_no_modpack",
    )


# --------------------------------------------------------------------------- plan


def test_the_plan_keeps_what_the_user_changed(
    client: TestClient, server: str, pack_setup: Setup
) -> None:
    directory = pack_setup.servers_dir / server
    (directory / "config/b.toml").write_text("mine")

    response = _plan(client, server, _upload(client, _pack("2.0.0")))

    assert response.status_code == 200
    plan = response.json()
    assert (plan["version_from"], plan["version_to"]) == ("1.0.0", "2.0.0")
    assert (plan["loader_from"], plan["loader_to"]) == (PACK_LOADER, PACK_LOADER)
    assert plan["changes"] == [
        {"path": "config/a.toml", "kind": "update", "override": True},
        {"path": "mods/lithium.jar", "kind": "update", "override": False},
        {"path": "mods/new.jar", "kind": "add", "override": False},
        {"path": "mods/old.jar", "kind": "remove", "override": False},
    ]
    assert plan["kept"] == [{"path": "config/b.toml", "reason": "modified"}]
    assert plan["settings"] == ["view-distance"]
    assert plan["download_bytes"] == len(LITHIUM_2) + len(NEW_MOD)
    assert (directory / "mods/old.jar").is_file()  # a plan changes nothing


def test_another_minecraft_version_is_refused(
    client: TestClient, server: str, pack_setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    from minecontrol.api.v1 import modpacks

    # A pack for a version this catalogue does not hold: only its update is tested.
    monkeypatch.setattr(modpacks, "check_pack_loader", lambda *args: None)
    upload_id = _upload(client, _pack("2.0.0", minecraft="26.4"))

    response = _plan(client, server, upload_id)

    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "modpack_minecraft_change",
    )
    assert _update(client, server, upload_id).status_code == 422


def test_another_modrinth_project_is_refused() -> None:
    modpack = ServerModpack(
        server_id="a" * 32,
        origin=ModpackOrigin.MODRINTH,
        project_id="AAAAAAAA",
        name="A",
        version="1",
        minecraft_version="26.3",
        loader_version=PACK_LOADER,
        file_name="a.mrpack",
    )
    check_same_pack(modpack, UploadSource(ModpackOrigin.FILE, "b.mrpack"))
    check_same_pack(modpack, UploadSource(ModpackOrigin.MODRINTH, "a.mrpack", "AAAAAAAA", "v2"))
    with pytest.raises(RuleViolationError) as caught:
        check_same_pack(modpack, UploadSource(ModpackOrigin.MODRINTH, "b.mrpack", "BBBBBBBB", "v"))
    assert caught.value.code == "modpack_other_pack"


# --------------------------------------------------------------------------- update


def test_the_update_backs_up_then_changes_only_the_packs_files(
    client: TestClient, server: str, pack_setup: Setup
) -> None:
    directory = pack_setup.servers_dir / server
    (directory / "config/b.toml").write_text("mine")
    (directory / "mods/handmade.jar").write_bytes(b"mine")
    with (directory / "server.properties").open("a", encoding="ascii") as file:
        file.write("simulation-distance=4\n")

    response = _update(client, server, _upload(client, _pack("2.0.0")))

    assert response.status_code == 202
    assert _wait(client, server)["phase"] == "done"
    assert (directory / "mods/lithium.jar").read_bytes() == LITHIUM_2
    assert (directory / "mods/new.jar").read_bytes() == NEW_MOD
    assert not (directory / "mods/old.jar").exists()
    assert (directory / "mods/handmade.jar").read_bytes() == b"mine"
    assert (directory / "config/a.toml").read_text() == "a2"
    assert (directory / "config/b.toml").read_text() == "mine"
    properties = (directory / "server.properties").read_text(encoding="ascii")
    assert "view-distance=10" in properties
    assert "simulation-distance=4" in properties  # unchanged by the pack: the user's
    assert not list(directory.glob(".*.part"))

    detail = client.get(f"/api/v1/servers/{server}").json()
    assert detail["install_state"] == "installed"
    modpack = _modpack(pack_setup, server)
    assert modpack.version == "2.0.0"
    files = modpack.contents["files"]
    assert isinstance(files, list)
    paths = [item["path"] for item in files]
    assert sorted(paths) == ["mods/lithium.jar", "mods/new.jar"]
    backups = client.get(f"/api/v1/servers/{server}/backups").json()["items"]
    assert [backup["label"] for backup in backups] == [
        "Avant la mise à jour de Cosy Pack (1.0.0 → 2.0.0)"
    ]
    events = [event["kind"] for event in client.get("/api/v1/events").json()["items"]]
    assert events[:2] == ["modpack.updated", "backup.created"]
    message = client.get("/api/v1/events").json()["items"][0]["message"]
    assert "gardé" in message

    # The same version again: nothing to do, the user's file is left alone.
    plan = _plan(client, server, _upload(client, _pack("2.0.0"))).json()
    assert (plan["changes"], plan["kept"], plan["settings"]) == ([], [], [])


def test_a_disabled_mod_stays_disabled(client: TestClient, server: str, pack_setup: Setup) -> None:
    directory = pack_setup.servers_dir / server
    (directory / "mods/lithium.jar").rename(directory / "mods/lithium.jar.disabled")

    _update(client, server, _upload(client, _pack("2.0.0")))

    assert _wait(client, server)["phase"] == "done"
    assert (directory / "mods/lithium.jar.disabled").read_bytes() == LITHIUM_2
    assert not (directory / "mods/lithium.jar").exists()


def test_a_failed_download_leaves_the_server_as_it_was(
    client: TestClient, server: str, pack_setup: Setup
) -> None:
    pack_setup.cdn.files[f"{CDN}/2/new.jar"] = bytes(reversed(NEW_MOD))
    upload_id = _upload(client, _pack("2.0.0"))

    _update(client, server, upload_id)

    job = _wait(client, server)
    assert (job["phase"], job["error_code"]) == ("failed", "checksum_mismatch")
    directory = pack_setup.servers_dir / server
    assert (directory / "mods/lithium.jar").read_bytes() == LITHIUM_1
    assert (directory / "mods/old.jar").read_bytes() == OLD_MOD
    assert not (directory / "mods/new.jar").exists()
    assert not list(directory.glob(".*.part"))
    detail = client.get(f"/api/v1/servers/{server}").json()
    assert detail["install_state"] == "installed"  # it can still start
    assert _modpack(pack_setup, server).version == "1.0.0"

    pack_setup.cdn.files[f"{CDN}/2/new.jar"] = NEW_MOD  # the upload is kept: retry
    assert _update(client, server, upload_id).status_code == 202
    assert _wait(client, server)["phase"] == "done"
    assert _modpack(pack_setup, server).version == "2.0.0"


def test_an_unknown_upload_is_not_found(client: TestClient, server: str) -> None:
    response = _update(client, server, "f" * 32)

    assert (response.status_code, response.json()["error"]["code"]) == (
        404,
        "modpack_upload_not_found",
    )


def test_a_new_loader_is_installed_with_the_update(
    client: TestClient, server: str, pack_setup: Setup
) -> None:
    upload_id = _upload(client, _pack("2.0.0", loader=LOADER))
    assert _plan(client, server, upload_id).json()["loader_to"] == LOADER

    _update(client, server, upload_id)

    assert _wait(client, server)["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server}").json()
    assert detail["loader_version"] == LOADER
    library = f"libraries/net/fabricmc/fabric-loader/{LOADER}/fabric-loader-{LOADER}.jar"
    assert (pack_setup.servers_dir / server / library).read_bytes() == FABRIC_LOADER_JAR
    assert _modpack(pack_setup, server).loader_version == LOADER


def test_the_mods_tab_tells_the_packs_mods(
    client: TestClient, server: str, pack_setup: Setup
) -> None:
    directory = pack_setup.servers_dir / server
    (directory / "mods/handmade.jar").write_bytes(_jar(b"handmade"))
    (directory / "mods/old.jar").rename(directory / "mods/old.jar.disabled")

    items = client.get(f"/api/v1/servers/{server}/mods").json()["items"]

    assert {item["file_name"]: item["from_modpack"] for item in items} == {
        "handmade.jar": False,
        "lithium.jar": True,
        "old.jar.disabled": True,
    }


# --------------------------------------------------------------------------- NeoForge and Forge


def test_a_pack_cannot_change_the_servers_loader(client: TestClient, server: str) -> None:
    upload_id = _upload(client, _pack("2.0.0", loader=NEOFORGE, kind="neoforge"))

    response = _plan(client, server, upload_id)

    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "modpack_loader_change",
    )
    assert _update(client, server, upload_id).status_code == 422
    assert client.get(f"/api/v1/servers/{server}").json()["install_state"] == "installed"


@pytest.fixture
def forge_server(client: TestClient, pack_setup: Setup) -> tuple[str, FakeInstaller]:
    """A Forge 26.3 server made from a pack asking for Forge's recommended build."""
    pack_setup.cdn.files.update(FILES)
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    fake = FakeInstaller(launch=forge_install.launch_file("26.3", "66.1.9"))
    app.state.server_installer.popen = fake
    upload_id = _upload(client, _pack("1.0.0", loader="66.1.9", kind="forge"))
    created = client.post("/api/v1/servers/modpack", json={"upload_id": upload_id, "name": "Forgé"})
    server_id: str = created.json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    return server_id, fake


def test_a_new_forge_build_runs_its_installer_again(
    client: TestClient, forge_server: tuple[str, FakeInstaller], pack_setup: Setup
) -> None:
    server, fake = forge_server
    _publish(pack_setup, forge_install.installer_url("26.3", PACK_FORGE))
    fake.launch = forge_install.launch_file("26.3", PACK_FORGE)
    upload_id = _upload(client, _pack("2.0.0", loader=PACK_FORGE, kind="forge"))
    plan = _plan(client, server, upload_id).json()
    assert (plan["loader_from"], plan["loader_to"]) == ("66.1.9", PACK_FORGE)

    _update(client, server, upload_id)

    assert _wait(client, server)["phase"] == "done"
    assert len(fake.calls) == 2
    assert fake.calls[1][0][2].endswith(f"forge-26.3-{PACK_FORGE}-installer.jar")
    directory = pack_setup.servers_dir / server
    assert (directory / forge_install.launch_file("26.3", PACK_FORGE)).is_file()
    assert (directory / "mods/new.jar").read_bytes() == NEW_MOD
    detail = client.get(f"/api/v1/servers/{server}").json()
    assert (detail["install_state"], detail["loader_version"]) == ("installed", PACK_FORGE)
    assert _modpack(pack_setup, server).loader_version == PACK_FORGE


def test_the_same_forge_build_is_not_installed_again(
    client: TestClient, forge_server: tuple[str, FakeInstaller], pack_setup: Setup
) -> None:
    server, fake = forge_server
    upload_id = _upload(client, _pack("2.0.0", loader="66.1.9", kind="forge"))

    _update(client, server, upload_id)

    assert _wait(client, server)["phase"] == "done"
    assert len(fake.calls) == 1
    assert (pack_setup.servers_dir / server / "mods/new.jar").read_bytes() == NEW_MOD


def test_a_new_forge_build_needs_its_java_first(
    client: TestClient, forge_server: tuple[str, FakeInstaller], pack_setup: Setup
) -> None:
    server, fake = forge_server
    _publish(pack_setup, forge_install.installer_url("26.3", PACK_FORGE))
    app: Any = client.app
    shutil.rmtree(app.state.runtimes.directory / "temurin-jdk-25.0.1-x64")
    upload_id = _upload(client, _pack("2.0.0", loader=PACK_FORGE, kind="forge"))

    response = _plan(client, server, upload_id)
    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "java_not_installed",
    )
    response = _update(client, server, upload_id)

    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "java_not_installed",
    )
    assert len(fake.calls) == 1
    assert client.get(f"/api/v1/servers/{server}").json()["install_state"] == "installed"
    assert (pack_setup.servers_dir / server / "mods/old.jar").read_bytes() == OLD_MOD
