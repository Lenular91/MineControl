"""The diagnosis as the interface receives it, and what a start prepares for it (ADR 0104)."""

import os
import shutil
import zipfile
from collections.abc import Iterator
from typing import Any

import psutil
import pytest
from fastapi.testclient import TestClient

from minecontrol.db.models import (
    InstalledPlugin,
    MinigamesUpdate,
    Server,
    ServerRun,
    ServerSoftware,
    StopReason,
    UpdateOutcome,
    VitalsLevel,
)
from minecontrol.db.types import utc_now
from minecontrol.services import vitals_setup
from minecontrol.services.file_swap import WORK
from minecontrol.services.minigames import DATAPACK
from minecontrol.services.server_properties import read_properties, update_properties
from minecontrol.services.vitals import VitalsConfig
from minecontrol.services.vitals_details import arena_name
from support.minigames_server import _minigames
from support.minigames_server import games as games  # fixtures
from support.minigames_server import small as small
from support.minigames_server import small_bundle as small_bundle
from support.mods import Modrinth
from support.mods import created as created
from support.mods import modrinth as modrinth
from support.processes import World, until
from support.processes import world as world
from support.rcon import _paper
from support.rcon_server import FakeRcon
from support.servers import Setup, _wait
from support.servers import setup as setup
from support.vitals import CHUNKS, HEAP, MSPT, TICK_QUERY

STORAGE = "Storage minijeux:veille has the following contents: "
AWAKE = {"jump": 2, "rush_s2": 1, "spleef": 2, "murder": 2, "towers": 2}  # 1: waking up
ANSWERS = {
    "tick query": TICK_QUERY,
    "mspt": MSPT,
    "tps mem": HEAP,
    "paper chunkinfo": CHUNKS,
    "execute in minecraft:overworld if entity @e[distance=0..]": "Test passed. Count: 106",
    "execute in minijeux:arenes if entity @e[distance=0..]": "Test failed",
    # a long list is cut by the game: « [{i: "a"}, {i: "b"},... », and says nothing
    "data get storage minijeux:veille debout": STORAGE + '[{i: "jump"}, {i: "rush_s2"},...',
    "data get storage minijeux:veille reveils": STORAGE + '[{i: "jump", ms: 640}, ...',
    "execute if data storage minijeux:veille debout": "Test passed. Count: 1",
    "execute if data storage minijeux:veille debout[]": "Test passed. Count: 5",
    "execute if data storage minijeux:veille reveils": "Test passed. Count: 1",
    "execute if data storage minijeux:veille reveils[]": "Test passed. Count: 3",
    **{
        f"data get storage minijeux:veille debout[{k}]": STORAGE + f'{{i: "{arena}"}}'
        for k, arena in enumerate(AWAKE)
    },
    **{
        f"scoreboard players get #{arena}_veille mj_n": f"#{arena}_veille has {state} [mj_n]"
        for arena, state in AWAKE.items()
    },
    "data get storage minijeux:veille reveils[0]": STORAGE + '{i: "spleef", ms: 812}',
    "data get storage minijeux:veille reveils[1]": STORAGE + '{i: "jump", ms: 640}',
    "data get storage minijeux:veille reveils[2]": STORAGE + '{ms: 95, i: "rush_s2"}',
}


@pytest.fixture
def rcon() -> Iterator[FakeRcon]:
    ticks = iter(range(1000, 100_000, 1))
    fake = FakeRcon(
        lambda command: (
            f"The game time is {next(ticks)} tick(s)"
            if command == "time query gametime"
            else ANSWERS.get(command, "Unknown or incomplete command. See below for error")
        )
    )
    yield fake
    fake.close()


def _get(client: TestClient, server_id: str, what: str = "") -> Any:
    response = client.get(f"/api/v1/servers/{server_id}/vitals{what}")
    assert response.status_code == 200, response.text
    return response.json()


def _settings(client: TestClient, server_id: str, **changes: Any) -> Any:
    body = {"level": "advanced", "interval_seconds": 5, "slow_tps": 18, "slow_tick_ms": 500}
    return client.put(f"/api/v1/servers/{server_id}/vitals/settings", json={**body, **changes})


def test_a_stopped_server_has_no_measure(client: TestClient, world: World) -> None:
    server_id = world.server(java=False)
    body = _get(client, server_id)
    assert body["settings"] == {
        "level": "essential",
        "interval_seconds": 10,
        "slow_tps": 18.0,
        "slow_tick_ms": 500,
    }
    assert (body["status"], body["samples"], body["slowdowns"]) == ("stopped", [], [])
    for what in ("heap", "gc"):
        assert (body[what], body[f"{what}_missing"]) == (None, "stopped")
    assert body["ticks_missing"] == "stopped"
    assert _get(client, server_id, "/details")["worlds_missing"] == "off"


def test_the_settings_are_checked(client: TestClient, world: World) -> None:
    server_id = world.server(java=False)
    assert _settings(client, server_id, interval_seconds=30).json()["interval_seconds"] == 30
    assert _get(client, server_id)["settings"]["level"] == "advanced"
    for wrong in (
        {"interval_seconds": 1},
        {"level": "all"},
        {"slow_tps": 20},
        {"slow_tick_ms": 0},
        {"command": "op me"},
    ):
        assert _settings(client, server_id, **wrong).status_code == 422
    assert client.get(f"/api/v1/servers/{'0' * 32}/vitals").status_code == 404


def test_a_start_prepares_what_it_takes(client: TestClient, world: World) -> None:
    server_id = world.server()
    folder = world.folder(server_id)
    _paper(folder)
    world.manager.diagnosed = lambda _server_id: True
    asked: list[Any] = []
    command = world.manager.command

    def noted(spec: Any) -> Any:
        asked.append(spec)
        return command(spec)

    world.manager.command = noted
    world.manager.start(server_id)  # Vanilla could only listen on every address
    assert "enable-rcon" not in read_properties(folder / "server.properties")
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    with world.setup.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None
        server.software = ServerSoftware.PAPER
        session.commit()
    world.manager.start(server_id)
    values = read_properties(folder / "server.properties")
    assert (values["enable-rcon"], values["rcon.ip"]) == ("true", "127.0.0.1")
    assert "-Xlog:async" in asked[-1].jvm_args
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    world.manager.diagnosed = lambda _server_id: False
    world.manager.start(server_id)
    assert read_properties(folder / "server.properties")["enable-rcon"] == "false"
    assert not [option for option in asked[-1].jvm_args if "Xlog" in option]
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)


def test_our_password_stays_out_of_backups(client: TestClient, world: World) -> None:
    server_id = world.server(java=False)
    folder = world.folder(server_id)
    for password, saved in ((vitals_setup.OURS + "secret", False), ("mine", True)):
        update_properties(folder, {"rcon.password": password})
        assert client.post(f"/api/v1/servers/{server_id}/backups", json={}).is_success
        until(
            lambda: (
                client.get(f"/api/v1/servers/{server_id}/backups").json()["job"] is None
                or client.get(f"/api/v1/servers/{server_id}/backups").json()["job"]["phase"]
                == "done"
            )
        )
        newest = max((folder.parent.parent / "backups").rglob("*.zip"), key=os.path.getmtime)
        with zipfile.ZipFile(newest) as archive:
            text = archive.read("server.properties").decode()
        assert (f"rcon.password={password}" in text) is saved


def _running(client: TestClient, server_id: str) -> None:
    """The tests' own process stands for the server."""
    app: Any = client.app
    with app.state.database.session() as session:
        session.add(
            ServerRun(
                server_id=server_id,
                started_at=utc_now(),
                pid=os.getpid(),
                process_created_at=psutil.Process().create_time(),
            )
        )
        session.commit()


@pytest.mark.usefixtures("small")
def test_a_running_server_of_minigames(
    client: TestClient,
    setup: Setup,
    games: Modrinth,
    rcon: FakeRcon,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id
    update_properties(
        folder,
        {"enable-rcon": "true", "rcon.port": str(rcon.port), "rcon.password": rcon.password},
    )
    app: Any = client.app
    _running(client, server_id)
    monkeypatch.setattr(app.state.orphans, "identify", lambda _run, _directory: psutil.Process())
    app.state.orphans.scan()
    sampler = app.state.vitals
    assert _get(client, server_id)["ticks_missing"] in ("waiting", None)
    sampler.configure(server_id, VitalsConfig(VitalsLevel.ADVANCED, 5))
    until(lambda: _get(client, server_id)["heap"] is not None)

    body = _get(client, server_id)
    assert body["heap"]["used_bytes"] == 636 * 2**20
    assert body["heap"]["after_cleaning"] is False
    assert body["samples"][-1]["p99_ms"] == 396.4
    assert (body["gc"], body["gc_missing"]) == (None, "next_start")

    details = _get(client, server_id, "/details")
    assert details["worlds"] == [
        {
            "world": "minecraft:overworld",
            "loaded_chunks": 306,
            "ticking_chunks": 182,
            "entities": 106,
        },
        {"world": "minijeux:arenes", "loaded_chunks": 0, "ticking_chunks": 0, "entities": 0},
    ]
    arenas = details["arenas"]
    assert arenas["asleep"] == arenas["total"] - 5
    assert arenas["awake"] == [arena_name(a) for a, state in AWAKE.items() if state == 2]
    assert arenas["waking"] == ["Rush · salle 2"]
    assert details["wakes"] == [
        {"arena": "Rush · salle 2", "ms": 95},
        {"arena": arena_name("jump"), "ms": 640},
        {"arena": arena_name("spleef"), "ms": 812},
    ]
    asked = len(rcon.asked)
    _get(client, server_id, "/details")
    assert not [c for c in rcon.asked[asked:] if "chunkinfo" in c]  # shared for a moment

    nobody = ANSWERS | {
        f"execute if data storage minijeux:veille {name}[]": "Test failed"
        for name in ("debout", "reveils")
    }
    rcon.answer = lambda command: nobody.get(command, "Found no elements matching debout[0]")
    app.state.vitals_details.monotonic = lambda: 5e11
    quiet = _get(client, server_id, "/details")
    assert (quiet["arenas"]["awake"], quiet["arenas"]["waking"], quiet["wakes"]) == ([], [], [])

    older = {k: v for k, v in ANSWERS.items() if "storage" not in k}
    rcon.answer = lambda command: older.get(command, "Test failed")
    app.state.vitals_details.monotonic = lambda: 1e12
    old = _get(client, server_id, "/details")
    assert (old["arenas"], old["arenas_missing"], old["wakes"]) == (None, "version", None)
    app.state.vitals_details.monotonic = lambda: 2e12
    sampler.configure(server_id, VitalsConfig(VitalsLevel.ESSENTIAL))
    assert _get(client, server_id, "/details")["worlds_missing"] == "off"


@pytest.mark.usefixtures("small")
def test_what_is_wrong(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id

    def codes() -> dict[str, tuple[str, float | None, list[str]]]:
        found = _get(client, server_id, "/checks")["anomalies"]
        return {a["code"]: (a["severity"], a["number"], a["names"]) for a in found}

    healthy = _get(client, server_id, "/checks")
    assert "points_paused" not in codes() and "plugin_missing" not in codes()
    assert healthy["minigames_revision"] == healthy["minigames_available"]
    assert healthy["software"] == "paper" and len(healthy["plugins"]) > 3

    app: Any = client.app
    with app.state.database.session() as session:
        server = session.get(Server, server_id)
        gone = sorted(server.installed_plugins, key=lambda row: row.project_name)[0]
        (folder / "plugins" / gone.file_name).unlink()
        now = utc_now()
        session.add(
            MinigamesUpdate(
                id="1", server_id=server_id, started_at=now, ended_at=now, from_revision=50,
                to_revision=51, outcome=UpdateOutcome.DONE, files=10,
            )
        )  # fmt: skip
        session.add(
            ServerRun(
                server_id=server_id, started_at=now, stopped_at=now, pid=1,
                process_created_at=1.0, stop_reason=StopReason.CRASHED,
            )
        )  # fmt: skip
        session.commit()
        assert isinstance(gone, InstalledPlugin)
    assert codes()["plugin_missing"] == ("critical", 1, [gone.project_name])
    assert codes()["crashes"] == ("warning", 1, [])
    assert "failed_after_update" not in codes()  # there is nothing to go back to

    shutil.rmtree(folder / DATAPACK / "data/minijeux/function/soiree")
    assert codes()["points_paused"][0] == "critical"
    (folder / WORK).mkdir()
    (folder / WORK / "journal.json").write_text("{")
    assert next(iter(codes())) == "update_unfinished" and "points_paused" not in codes()


def test_the_name_of_an_arena() -> None:
    assert arena_name("rush") == "Rush"
    assert arena_name("rush_s2") == "Rush · salle 2"
    assert arena_name("unknown") == "unknown"
    assert " · " in arena_name("jump")  # the name of its course
