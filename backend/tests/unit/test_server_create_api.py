from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.core.system import LOADER_ARGS_FILE
from minecontrol.db.models import InstallState
from minecontrol.services.forge_install import launch_file as forge_launch_file
from minecontrol.services.paper import API_URL
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.servers import ServerService
from support.fabric import LOADER
from support.java import install_fake_runtime
from support.neoforge import VERSION as NEOFORGE
from support.neoforge import FakeInstaller
from support.paper import _build
from support.servers import (
    FABRIC_LOADER_JAR,
    PAPER_JAR,
    VANILLA_JAR,
    Setup,
    _create,
    _events,
    _wait,
)
from support.servers import setup as setup

# --------------------------------------------------------------------------- create


def test_create_installs_a_vanilla_server(client: TestClient, setup: Setup) -> None:
    response = _create(client, port=25570, max_players=7, gamemode="creative", motd="Café")

    assert response.status_code == 201
    server = response.json()
    assert server["install_state"] == "installing"
    assert server["java_major"] == 25  # from the catalogue
    assert server["eula_accepted_at"] is None
    assert _wait(client, server["id"])["phase"] == "done"

    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert detail["install_state"] == "installed"
    directory = setup.servers_dir / server["id"]
    assert (directory / "server.jar").read_bytes() == VANILLA_JAR
    properties = (directory / "server.properties").read_text(encoding="ascii")
    assert "server-port=25570" in properties
    assert "max-players=7" in properties
    assert "gamemode=1" in properties
    assert "motd=Caf\\u00E9" in properties
    assert not (directory / "eula.txt").exists()  # never without the user's consent
    assert _events(client)[:2] == ["server.installed", "server.created"]


def test_eula_is_written_only_when_accepted(client: TestClient, setup: Setup) -> None:
    server = _create(client, accept_eula=True).json()

    assert server["eula_accepted_at"] is not None
    _wait(client, server["id"])
    eula = (setup.servers_dir / server["id"] / "eula.txt").read_text(encoding="ascii")
    assert eula.splitlines()[-1] == "eula=true"
    assert "server.eula_accepted" in _events(client)


def test_create_a_paper_server_with_its_stable_build(client: TestClient, setup: Setup) -> None:
    server = _create(client, software="paper").json()

    assert server["software_build"] == 271
    assert _wait(client, server["id"])["phase"] == "done"
    assert (setup.servers_dir / server["id"] / "server.jar").read_bytes() == PAPER_JAR


def test_create_a_fabric_server_with_the_latest_stable_loader(
    client: TestClient, setup: Setup
) -> None:
    server = _create(client, software="fabric").json()

    assert server["software"] == "fabric"
    assert server["java_major"] == 25  # Mojang's requirement
    assert _wait(client, server["id"])["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert (detail["install_state"], detail["loader_version"]) == ("installed", LOADER)
    directory = setup.servers_dir / server["id"]
    assert (directory / "minecraft-server.jar").read_bytes() == VANILLA_JAR
    loader = directory / f"libraries/net/fabricmc/fabric-loader/{LOADER}/fabric-loader-{LOADER}.jar"
    assert loader.read_bytes() == FABRIC_LOADER_JAR
    assert (directory / "server.jar").is_file()
    assert not (directory / "eula.txt").exists()
    message = client.get("/api/v1/events").json()["items"][0]["message"]
    assert message == "Serveur « Survie » installé (Fabric 26.3)"


def test_fabric_is_refused_for_a_version_it_does_not_cover(
    client: TestClient, setup: Setup
) -> None:
    response = _create(client, software="fabric", minecraft_version="1.8")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "fabric_version_not_found"


def test_caller_cannot_choose_java_or_build(client: TestClient, setup: Setup) -> None:
    server = _create(client, java_major=8, software_build=1).json()

    assert (server["java_major"], server["software_build"]) == (25, None)
    _wait(client, server["id"])


@pytest.mark.parametrize(
    ("overrides", "status", "code"),
    [
        ({"minecraft_version": "nope"}, 404, "version_not_found"),
        ({"minecraft_version": "1.18"}, 404, "server_jar_not_available"),
        ({"software": "paper", "minecraft_version": "1.2.5"}, 404, "paper_version_not_found"),
        ({"software": "paper", "minecraft_version": "1.18"}, 404, "paper_build_not_available"),
        ({"memory_min_mb": 4096, "memory_max_mb": 1024}, 422, "invalid_memory"),
        ({"memory_min_mb": 1024, "memory_max_mb": 10_000_000}, 422, "memory_exceeds_system"),
        ({"name": "   "}, 422, "invalid_name"),
        ({"port": 80}, 422, "validation_error"),
        ({"software": "quilt"}, 422, "validation_error"),
    ],
)
def test_invalid_servers_are_refused(
    client: TestClient, setup: Setup, overrides: dict[str, Any], status: int, code: str
) -> None:
    response = _create(client, **overrides)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert client.get("/api/v1/servers").json()["total"] == 0


def test_paper_without_stable_build(client: TestClient, setup: Setup) -> None:
    setup.sources.paper.documents[f"{API_URL}/versions/26.3/builds"] = [_build(9, "BETA")]

    response = _create(client, software="paper")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "paper_build_not_available"


@pytest.mark.parametrize(
    ("field", "value", "code"), [("name", "SURVIE", "name_taken"), ("port", 25565, "port_taken")]
)
def test_name_and_port_are_unique(
    client: TestClient, setup: Setup, field: str, value: object, code: str
) -> None:
    first = _create(client).json()
    _wait(client, first["id"])

    response = _create(client, **{"name": "Autre", "port": 25566, field: value})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == code


def test_sources_unreachable(client: TestClient, setup: Setup) -> None:
    setup.sources.mojang.online = False

    response = _create(client)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "source_unreachable"


# --------------------------------------------------------------------------- install


def test_failed_install_then_reinstall(client: TestClient, setup: Setup) -> None:
    setup.cdn.corrupt = True
    server = _create(client).json()

    job = _wait(client, server["id"])
    assert (job["phase"], job["error_code"]) == ("failed", "checksum_mismatch")
    assert client.get(f"/api/v1/servers/{server['id']}").json()["install_state"] == "failed"
    assert "server.install_failed" in _events(client)
    assert not (setup.servers_dir / server["id"] / "server.jar").exists()

    setup.cdn.corrupt = False
    response = client.post(f"/api/v1/servers/{server['id']}/install")
    assert response.status_code == 202
    assert _wait(client, server["id"])["phase"] == "done"
    assert client.get(f"/api/v1/servers/{server['id']}").json()["install_state"] == "installed"


def test_unknown_install(client: TestClient, setup: Setup) -> None:
    response = client.get(f"/api/v1/servers/{'0' * 32}/install")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "install_not_found"

    response = client.post(f"/api/v1/servers/{'0' * 32}/install")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "server_not_found"


def test_interrupted_installs_are_marked_failed_at_startup(
    client: TestClient, setup: Setup
) -> None:
    server = _create(client).json()
    _wait(client, server["id"])
    with setup.database.session() as session:
        ServerService(session, system_memory_mb=10**6).set_install_state(
            server["id"], InstallState.INSTALLING
        )
    leftover = setup.servers_dir / server["id"] / ".abc.jar.part"
    leftover.write_bytes(b"half")
    installer: ServerInstaller = client.app.state.server_installer  # type: ignore[attr-defined]

    installer.recover()

    assert client.get(f"/api/v1/servers/{server['id']}").json()["install_state"] == "failed"
    assert not leftover.exists()
    assert "server.install_interrupted" in _events(client)


# --------------------------------------------------------------------------- NeoForge


def test_create_a_neoforge_server_with_its_installer(client: TestClient, setup: Setup) -> None:
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    fake = FakeInstaller()
    app.state.server_installer.popen = fake

    server = _create(client, software="neoforge").json()

    assert (server["software"], server["java_major"]) == ("neoforge", 25)
    assert _wait(client, server["id"])["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert (detail["install_state"], detail["loader_version"]) == ("installed", NEOFORGE)
    [(command, _options)] = fake.calls
    assert Path(command[0]).parent.parent.name == "temurin-jdk-25.0.1-x64"  # its Java
    directory = setup.servers_dir / server["id"]
    assert Path(command[4]) == directory
    assert (directory / f"libraries/net/neoforged/neoforge/{NEOFORGE}/{LOADER_ARGS_FILE}").is_file()
    assert "server-port=25565" in (directory / "server.properties").read_text(encoding="ascii")
    assert not (directory / "eula.txt").exists()
    message = client.get("/api/v1/events").json()["items"][0]["message"]
    assert message == "Serveur « Survie » installé (NeoForge 26.3)"


def test_neoforge_needs_its_java_installed_first(client: TestClient, setup: Setup) -> None:
    fake = FakeInstaller()
    client.app.state.server_installer.popen = fake  # type: ignore[attr-defined]

    server = _create(client, software="neoforge").json()

    job = _wait(client, server["id"])
    assert (job["phase"], job["error_code"]) == ("failed", "java_not_installed")
    assert fake.calls == []


def test_neoforge_betas_are_never_installed(client: TestClient, setup: Setup) -> None:
    setup.sources.neoforge.document = {"versions": ["26.3.0.119-beta"]}

    response = _create(client, software="neoforge")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "neoforge_build_not_available"


def test_neoforge_is_refused_for_a_version_it_does_not_cover(
    client: TestClient, setup: Setup
) -> None:
    response = _create(client, software="neoforge", minecraft_version="1.18")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "neoforge_version_not_found"


# --------------------------------------------------------------------------- Forge


def test_create_a_forge_server_with_its_installer(client: TestClient, setup: Setup) -> None:
    app: Any = client.app
    install_fake_runtime(app.state.runtimes.directory, "temurin-jdk-25.0.1-x64", 25)
    fake = FakeInstaller(launch=forge_launch_file("26.3", "66.1.9"))
    app.state.server_installer.popen = fake

    server = _create(client, software="forge").json()

    assert (server["software"], server["java_major"]) == ("forge", 25)
    assert _wait(client, server["id"])["phase"] == "done"
    detail = client.get(f"/api/v1/servers/{server['id']}").json()
    assert (detail["install_state"], detail["loader_version"]) == ("installed", "66.1.9")
    [(command, _options)] = fake.calls
    assert Path(command[0]).parent.parent.name == "temurin-jdk-25.0.1-x64"
    directory = setup.servers_dir / server["id"]
    assert (
        directory / f"libraries/net/minecraftforge/forge/26.3-66.1.9/{LOADER_ARGS_FILE}"
    ).is_file()
    assert (directory / "forge-26.3-66.1.9-installer.jar.log").is_file()
    assert not (directory / "eula.txt").exists()
    message = client.get("/api/v1/events").json()["items"][0]["message"]
    assert message == "Serveur « Survie » installé (Forge 26.3)"


def test_forge_needs_its_java_installed_first(client: TestClient, setup: Setup) -> None:
    fake = FakeInstaller()
    client.app.state.server_installer.popen = fake  # type: ignore[attr-defined]

    server = _create(client, software="forge").json()

    job = _wait(client, server["id"])
    assert (job["phase"], job["error_code"]) == ("failed", "java_not_installed")
    assert fake.calls == []


@pytest.mark.parametrize(
    ("version", "code"),
    [
        ("1.18", "forge_build_not_available"),  # a latest build only
        ("1.8", "forge_version_not_found"),  # before 1.13
        ("1.2.5", "forge_version_not_found"),
    ],
)
def test_forge_is_refused_without_a_recommended_build(
    client: TestClient, setup: Setup, version: str, code: str
) -> None:
    response = _create(client, software="forge", minecraft_version=version)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == code
