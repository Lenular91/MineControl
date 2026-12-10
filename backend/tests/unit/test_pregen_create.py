import threading
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_java_selection import install_fake_runtime
from test_mod_install import created as created  # fixtures
from test_mod_install import modrinth as modrinth
from test_pregen_api import chunky as chunky
from test_pregen_controller import World
from test_server_create_api import Setup, _create, _events, _wait
from test_server_create_api import setup as setup

from minecontrol.db.models import PregenState, WorldPregen
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.performance_mods import CHUNKY
from minecontrol.services.server_installs import ServerInstaller


class Prep:
    """Stands in for PregenController.prepare in the installation job."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.release = threading.Event()
        self.skipped = False
        self.fail = False

    def __call__(self, server_id: str, skip: threading.Event) -> None:
        self.calls.append(server_id)
        self.release.wait(5)
        self.skipped = skip.is_set()
        if self.fail:
            raise RuntimeError("boom")


@pytest.fixture
def prep(client: TestClient, setup: Setup) -> Prep:
    prep = Prep()
    installer: ServerInstaller = client.app.state.server_installer  # type: ignore[attr-defined]
    installer.world_prep = prep
    return prep


def _java(client: TestClient) -> None:
    app: Any = client.app
    install_fake_runtime(app.state.layout.runtimes_dir, "temurin-25", 25)


def _row(client: TestClient, server_id: str) -> WorldPregen | None:
    app: Any = client.app
    with app.state.database.session() as session:
        row: WorldPregen | None = session.get(WorldPregen, server_id)
        if row is not None:
            session.expunge(row)
        return row


def _phase(client: TestClient, server_id: str) -> str:
    phase: str = client.get(f"/api/v1/servers/{server_id}/install").json()["phase"]
    return phase


def _until(predicate: Any) -> None:
    for _ in range(250):
        if predicate():
            return
        threading.Event().wait(0.02)
    raise AssertionError("timed out")


def test_create_with_pregen_installs_chunky(
    client: TestClient, setup: Setup, chunky: Any, prep: Prep
) -> None:
    server_id = _create(client, software="fabric", pregen=True).json()["id"]

    assert _wait(client, server_id)["phase"] == "done"

    row = _row(client, server_id)
    assert row is not None
    assert (row.radius_blocks, row.state) == (2000, PregenState.WAITING)
    assert (setup.servers_dir / server_id / "mods" / "chunky-fabric-1.0.0.jar").is_file()
    assert prep.calls == []  # no EULA: never started


def test_no_java_no_start(client: TestClient, setup: Setup, chunky: Any, prep: Prep) -> None:
    server_id = _create(client, software="fabric", pregen=True, accept_eula=True).json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    assert prep.calls == []


def test_eula_runs_the_preparation(
    client: TestClient, setup: Setup, chunky: Any, prep: Prep
) -> None:
    _java(client)
    server_id = _create(client, software="fabric", pregen=True, accept_eula=True).json()["id"]

    _until(lambda: _phase(client, server_id) == "preparing_world")
    assert client.get(f"/api/v1/servers/{server_id}").json()["install_state"] == "installed"
    prep.release.set()

    assert _wait(client, server_id)["phase"] == "done"
    assert prep.calls == [server_id]
    assert prep.skipped is False


def test_skip_world_stops_early(client: TestClient, setup: Setup, chunky: Any, prep: Prep) -> None:
    _java(client)
    server_id = _create(client, software="fabric", pregen=True, accept_eula=True).json()["id"]
    _until(lambda: _phase(client, server_id) == "preparing_world")

    response = client.post(f"/api/v1/servers/{server_id}/install/skip-world")

    assert response.status_code == 204
    prep.release.set()
    assert _wait(client, server_id)["phase"] == "done"
    assert prep.skipped is True


def test_skip_world_without_install(client: TestClient, setup: Setup) -> None:
    response = client.post(f"/api/v1/servers/{'0' * 32}/install/skip-world")

    assert response.status_code == 404


def test_prepare_failure_is_a_warning(
    client: TestClient, setup: Setup, chunky: Any, prep: Prep
) -> None:
    _java(client)
    prep.fail = True
    prep.release.set()
    server_id = _create(client, software="fabric", pregen=True, accept_eula=True).json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    assert "pregen.prepare_failed" in _events(client)
    assert client.get(f"/api/v1/servers/{server_id}").json()["install_state"] == "installed"


def test_vanilla_pure_ignores_pregen(
    client: TestClient, setup: Setup, chunky: Any, prep: Prep
) -> None:
    server_id = _create(client, pregen=True).json()["id"]

    _wait(client, server_id)

    assert _row(client, server_id) is None
    assert not (setup.servers_dir / server_id / "mods").exists()


def test_without_pregen_no_chunky(client: TestClient, setup: Setup, chunky: Any) -> None:
    server_id = _create(client, software="fabric").json()["id"]

    _wait(client, server_id)

    assert _row(client, server_id) is None


def test_chunky_failure_is_a_warning(client: TestClient, setup: Setup, created: Any) -> None:
    server_id = _create(client, software="fabric", pregen=True).json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    assert _row(client, server_id) is None
    assert "pregen.chunky_failed" in _events(client)


def test_chunky_not_released_says_so(client: TestClient, setup: Setup, created: Any) -> None:
    created.documents[f"/v2/project/{CHUNKY.project_id}/version"] = []
    server_id = _create(client, software="fabric", pregen=True).json()["id"]

    assert _wait(client, server_id)["phase"] == "done"
    messages = [
        event["message"]
        for event in client.get("/api/v1/events").json()["items"]
        if event["kind"] == "pregen.chunky_failed"
    ]
    assert messages == ["« Survie » : Chunky n'existe pas encore pour Minecraft 26.3"]


# --------------------------------------------------------------------------- prepare


@pytest.fixture
def world(client: TestClient) -> World:
    app: Any = client.app
    return World(app.state.database)


def _ticking(world: World, step: timedelta) -> None:
    """Each look at the clock moves it on."""

    def clock() -> Any:
        world.now += step
        return world.now

    world.controller.clock = clock


def test_prepare_budget(world: World) -> None:
    server_id = world.server()
    _ticking(world, timedelta(seconds=10))

    world.controller.prepare(server_id, threading.Event(), poll=0)

    assert world.sent == [
        "<start>",
        "chunky cancel",
        "chunky confirm",
        "chunky quiet 5",
        "chunky spawn",
        "chunky radius 2000",
        "chunky start",
        "chunky pause",
        "<stop>",
    ]
    row = world.row(server_id)
    assert (row.state, row.started) == (PregenState.WAITING, True)


def test_prepare_skip(world: World) -> None:
    server_id = world.server()
    skip = threading.Event()
    skip.set()

    world.controller.prepare(server_id, skip, poll=0)

    assert world.sent == ["<start>", "<stop>"]  # skipped before any generation


def test_prepare_never_ready(world: World) -> None:
    server_id = world.server()
    world.on_start = ServerStatus.STARTING
    _ticking(world, timedelta(seconds=30))

    with pytest.raises(TimeoutError):
        world.controller.prepare(server_id, threading.Event(), poll=0)

    assert world.sent == ["<start>", "<stop>"]
