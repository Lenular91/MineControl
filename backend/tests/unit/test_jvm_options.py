from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.models import JvmProfile
from minecontrol.services.jvm_options import jvm_options


def _value(options: tuple[str, ...], name: str) -> str | None:
    prefix = f"-XX:{name}="
    return next((option[len(prefix) :] for option in options if option.startswith(prefix)), None)


def test_standard_adds_nothing() -> None:
    assert jvm_options(JvmProfile.STANDARD, 4096) == ()


@pytest.mark.parametrize(
    ("memory_mb", "region", "young", "occupancy"),
    [(2048, None, "30", "15"), (6144, "8M", "30", "15"), (16384, "16M", "40", "20")],
)
def test_optimized_follows_the_memory(
    memory_mb: int, region: str | None, young: str, occupancy: str
) -> None:
    options = jvm_options(JvmProfile.OPTIMIZED, memory_mb)

    assert options[0] == "-XX:+UseG1GC"  # asked for: Java 8 does not choose it
    assert _value(options, "G1HeapRegionSize") == region
    assert _value(options, "G1NewSizePercent") == young
    assert _value(options, "InitiatingHeapOccupancyPercent") == occupancy
    # Experimental options are unlocked before any of them.
    unlock = options.index("-XX:+UnlockExperimentalVMOptions")
    assert unlock < options.index(f"-XX:G1NewSizePercent={young}")
    assert len(set(options)) == len(options)
    assert "-XX:+AlwaysPreTouch" not in options


@pytest.mark.parametrize("memory_mb", [2048, 4096, 16384])
def test_optimized_gives_unused_memory_back(memory_mb: int) -> None:
    """Without these, a server keeps all the memory its start needed, even empty."""
    options = jvm_options(JvmProfile.OPTIMIZED, memory_mb)

    assert _value(options, "MinHeapFreeRatio") == "10"
    assert _value(options, "MaxHeapFreeRatio") == "30"


# --------------------------------------------------------------------------- API and launch


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _launch(world: World, server_id: str) -> list[str]:
    world.manager.start(server_id)
    launch = world.folder(server_id) / "launch.txt"
    until(launch.exists)
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)
    return launch.read_text(encoding="utf-8").splitlines()


def test_a_new_server_is_optimized(world: World) -> None:
    server_id = world.server(memory_max_mb=2048)

    detail = world.client.get(f"/api/v1/servers/{server_id}").json()
    arguments = _launch(world, server_id)

    assert detail["jvm_profile"] == "optimized"
    assert arguments[:3] == ["-Xms1024M", "-Xmx2048M", "-Dfile.encoding=UTF-8"]
    assert "-XX:+UseG1GC" in arguments and "-XX:MaxGCPauseMillis=200" in arguments
    assert arguments[-3:] == ["-jar", "server.jar", "nogui"]


def test_the_standard_options_can_be_chosen_then_changed(world: World) -> None:
    server_id = world.server(jvm_profile="standard")
    assert not any(argument.startswith("-XX:") for argument in _launch(world, server_id))

    response = world.client.patch(f"/api/v1/servers/{server_id}", json={"jvm_profile": "optimized"})

    assert response.status_code == 200 and response.json()["jvm_profile"] == "optimized"
    (world.folder(server_id) / "launch.txt").unlink()
    assert "-XX:+UseG1GC" in _launch(world, server_id)


def test_an_unknown_profile_is_refused(world: World) -> None:
    server_id = world.server()

    response = world.client.patch(f"/api/v1/servers/{server_id}", json={"jvm_profile": "turbo"})

    assert response.status_code == 422
