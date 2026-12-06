from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_orphans import Orphans
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import Channel, VersionSummary
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.tps import (
    TickState,
    command_for,
    parse_paper,
    parse_tick_query,
)

AT = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)

# --------------------------------------------------------------------------- answers


def test_paper_keeps_the_last_minute() -> None:
    reading = parse_paper(["[10:00:00 INFO]: TPS from last 1m, 5m, 15m: *20.02, 18.4, 17.9"], AT)

    assert reading is not None
    assert (reading.tps, reading.target, reading.mspt, reading.command) == (20.0, 20.0, None, "tps")


def test_vanilla_rate_follows_the_time_per_tick() -> None:
    lines = [
        "[10:00:00] [Server thread/INFO]: The game is running, but can't keep up with the "
        "target tick rate",
        "[10:00:00] [Server thread/INFO]: Target tick rate: 20.0 per second.",
        "Average time per tick: 80,0ms (Target: 50.0ms)",
    ]

    reading = parse_tick_query(lines, AT)

    assert reading is not None
    assert (reading.tps, reading.mspt, reading.state) == (12.5, 80.0, TickState.LAGGING)


def test_a_fast_or_frozen_vanilla_server() -> None:
    fast = parse_tick_query(
        [
            "[10:00:00] [Server thread/INFO]: The game is running normally",
            "[10:00:00] [Server thread/INFO]: Target tick rate: 20.0 per second.",
            "Average time per tick: 3.2ms (Target: 50.0ms)",
        ],
        AT,
    )
    frozen = parse_tick_query(
        [
            "[10:00:00] [Server thread/INFO]: The game is frozen",
            "[10:00:00] [Server thread/INFO]: Target tick rate: 20.0 per second.",
            "Average time per tick: 0.1ms (Target: 50.0ms)",
        ],
        AT,
    )

    assert fast is not None and fast.tps == 20.0
    assert frozen is not None and (frozen.tps, frozen.state) == (0.0, TickState.FROZEN)


def test_vanilla_26_answers_as_system_chat() -> None:
    # Copied from a real Vanilla 26.3 server: its messages are "System chat",
    # and the time per tick continues the previous message on its own line.
    lines = [
        "[14:42:36] [Server thread/INFO]: System chat: The game is running normally",
        "[14:42:36] [Server thread/INFO]: System chat: Target tick rate: 20.0 per second.",
        "Average time per tick: 0.1ms (Target: 50.0ms)",
        "[14:42:36] [Server thread/INFO]: System chat: Percentiles: P50: 0.1ms P95: 0.1ms "
        "P99: 0.3ms. Sample: 100",
    ]

    reading = parse_tick_query(lines, AT)

    assert reading is not None
    assert (reading.tps, reading.target, reading.mspt, reading.state) == (
        20.0,
        20.0,
        0.1,
        TickState.NORMAL,
    )


def test_the_chat_does_not_count() -> None:
    chat = [
        "[10:00:00 INFO]: <Bob> TPS from last 1m, 5m, 15m: 1.0, 1.0, 1.0",
        "[10:00:00] [Server thread/INFO]: <Bob> Target tick rate: 1.0 per second.",
        "[10:00:00] [Server thread/INFO]: <Bob> Average time per tick: 999.0ms",
        "[10:00:00] [Server thread/INFO]: <Bob> System chat: Target tick rate: 1.0 per second.",
    ]

    assert parse_paper(chat, AT) is None
    assert parse_tick_query(chat, AT) is None


def _version(year: int, month: int, day: int) -> VersionSummary:
    released = datetime(year, month, day, tzinfo=UTC)
    return VersionSummary("x", Channel.RELEASE, released, historical=False, log4shell=False)


def test_the_command_depends_on_the_server() -> None:
    assert command_for(ServerSoftware.PAPER, lambda: pytest.fail("not read")) == "tps"
    assert command_for(ServerSoftware.VANILLA, lambda: _version(2023, 12, 5)) == "tick query"
    with pytest.raises(RuleViolationError) as caught:
        command_for(ServerSoftware.VANILLA, lambda: _version(2023, 9, 21))  # 1.20.2
    assert caught.value.code == "tps_unsupported"


# --------------------------------------------------------------------------- API


@pytest.fixture
def orphans(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Orphans]:
    orphans = Orphans(World(client, Setup(client, tmp_path, monkeypatch)))
    app: Any = client.app
    app.state.orphans = orphans.manager
    yield orphans
    world = orphans.world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)
    orphans.manager.shutdown()
    for process in orphans.processes:
        if process.poll() is None:
            process.kill()
        process.wait(5)
        for pipe in (process.stdin, process.stdout):
            if pipe is not None:
                pipe.close()


@pytest.fixture
def world(orphans: Orphans) -> World:
    return orphans.world


def _running(world: World, **overrides: Any) -> str:
    server_id = world.server(**overrides)
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))
    return server_id


def _measure(world: World, server_id: str) -> Any:
    return world.client.post(f"/api/v1/servers/{server_id}/metrics/tps")


def test_vanilla_is_measured_then_shown_with_the_metrics(world: World) -> None:
    server_id = _running(world)
    assert world.client.get(f"/api/v1/servers/{server_id}/metrics").json()["tps"] is None

    response = _measure(world, server_id)

    assert response.status_code == 200
    body = response.json()
    assert (body["tps"], body["mspt"], body["state"]) == (16.0, 62.5, "normal")
    assert body["command"] == "tick query"
    assert "> tick query" in world.manager.output(server_id)  # echoed in the console
    history = world.client.get(f"/api/v1/servers/{server_id}/console/commands").json()
    assert history["items"] == []  # not the user's typing
    metrics = world.client.get(f"/api/v1/servers/{server_id}/metrics").json()
    assert metrics["tps"] == body


def test_paper_is_measured(world: World) -> None:
    server_id = _running(world, software="paper")

    body = _measure(world, server_id).json()

    assert (body["tps"], body["command"], body["mspt"]) == (19.5, "tps", None)


def test_a_server_that_does_not_answer(world: World) -> None:
    server_id = world.server(mode="no-tps")
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))

    response = _measure(world, server_id)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "tps_no_answer"


def test_a_measure_belongs_to_its_run(world: World) -> None:
    server_id = _running(world)
    assert _measure(world, server_id).status_code == 200
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    stopped = _measure(world, server_id)
    world.manager.start(server_id)
    until(lambda: world.manager.info(server_id) is not None)

    assert stopped.json()["error"]["code"] == "server_not_running"
    assert world.client.get(f"/api/v1/servers/{server_id}/metrics").json()["tps"] is None


def test_not_an_orphan(orphans: Orphans) -> None:
    server_id = orphans.world.server()
    orphans.crash_leaving(server_id)
    orphans.manager.scan()

    response = _measure(orphans.world, server_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "console_unavailable"
