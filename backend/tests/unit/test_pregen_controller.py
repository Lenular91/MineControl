from datetime import timedelta

import pytest
from sqlalchemy import select

from minecontrol.db.models import (
    Event,
    PregenState,
    WorldPregen,
)
from minecontrol.services.errors import NotFoundError
from minecontrol.services.lifecycle import ServerStatus
from support.pregen import World
from support.pregen import world as world

FIRST = [
    "chunky cancel",
    "chunky confirm",
    "chunky quiet 5",
    "chunky spawn",
    "chunky radius 2000",
    "chunky start",
]
RUNNING_LINE = (
    "[12:00:01] [Server thread/INFO]: [Chunky] Task running for minecraft:overworld. "
    "Processed: {chunks} chunks ({percent}%), ETA: 0:01:23, Rate: 150.2 cps, Current: 1, 2"
)


def test_empty_running_server_starts_the_task(world: World) -> None:
    server_id = world.server()
    assert world.tick() == []  # stopped: nothing

    world.statuses[server_id] = ServerStatus.RUNNING

    assert world.tick() == FIRST
    row = world.row(server_id)
    assert (row.state, row.started) == (PregenState.RUNNING, True)
    assert world.tick() == []  # already running


def test_second_time_continues(world: World) -> None:
    server_id = world.server(started=True)
    world.statuses[server_id] = ServerStatus.RUNNING

    assert world.tick() == ["chunky continue"]


def test_not_ready_is_left_alone(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.STARTING

    assert world.tick() == []


def test_player_pauses(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()

    world.players[server_id] = 1

    assert world.tick() == ["chunky pause"]
    assert world.row(server_id).state is PregenState.PAUSED_PLAYERS


def test_resumes_after_one_empty_minute(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()
    world.players[server_id] = 2
    world.tick()

    world.players[server_id] = 0
    assert world.tick() == []
    assert world.tick(timedelta(seconds=59)) == []
    assert world.tick(timedelta(seconds=1)) == ["chunky continue"]


def test_unknown_players_never_generate(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.players[server_id] = None

    assert world.tick() == []
    assert world.row(server_id).state is PregenState.WAITING


def test_manual_pause_stops_automatic(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()

    world.sent.clear()
    world.controller.pause(server_id)

    assert world.sent == ["chunky pause"]
    assert world.row(server_id).state is PregenState.PAUSED_USER
    assert world.tick(timedelta(minutes=10)) == []
    world.controller.resume(server_id)
    assert world.tick() == ["chunky continue"]


def test_pause_without_pregen(world: World) -> None:
    with pytest.raises(NotFoundError) as raised:
        world.controller.pause("0" * 32)

    assert raised.value.code == "pregen_not_enabled"


def test_progress_is_saved(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()

    world.controller.line(server_id, RUNNING_LINE.format(chunks="1,234", percent="12.34"))
    world.controller.line(server_id, RUNNING_LINE.format(chunks="1300", percent="13.00"))

    row = world.row(server_id)
    assert (row.chunks, row.percent) == (1234, 12.34)  # at most once per 5 s
    world.now += timedelta(seconds=5)
    world.controller.line(server_id, RUNNING_LINE.format(chunks="2000", percent="20.00"))
    assert world.row(server_id).chunks == 2000


def test_finished_records_event(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()

    world.controller.line(
        server_id,
        "[12:05:00] [Server thread/INFO]: [Chunky] Task finished for minecraft:overworld. "
        "Processed: 63001 chunks (100.00%), Total time: 0:05:00",
    )

    row = world.row(server_id)
    assert (row.state, row.chunks, row.percent) == (PregenState.DONE, 63001, 100.0)
    with world.database.session() as session:
        event = session.scalars(select(Event).where(Event.kind == "pregen.finished")).one()
        assert event.message.endswith(": monde pré-généré jusqu'à 2 000 blocs")
    world.statuses[server_id] = ServerStatus.RUNNING
    assert world.tick() == []


def test_stop_returns_to_waiting(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()
    world.controller.line(server_id, RUNNING_LINE.format(chunks="500", percent="5.00"))

    world.statuses[server_id] = ServerStatus.STOPPED
    world.controller.end(server_id)

    row = world.row(server_id)
    assert (row.state, row.chunks) == (PregenState.WAITING, 500)
    world.statuses[server_id] = ServerStatus.RUNNING
    assert world.tick() == ["chunky continue"]  # at once: empty since the start


def test_radius_change_cancels_and_restarts(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING
    world.tick()

    world.controller.set_radius(server_id, 5000)

    row = world.row(server_id)
    assert (row.radius_blocks, row.state, row.started, row.percent) == (
        5000,
        PregenState.WAITING,
        False,
        0.0,
    )
    assert world.tick() == [*FIRST[:4], "chunky radius 5000", "chunky start"]


def test_set_radius_creates_the_row(world: World) -> None:
    server_id = world.server()
    with world.database.session() as session:
        session.delete(session.get(WorldPregen, server_id))
        session.commit()

    world.controller.set_radius(server_id, 1000)

    assert world.row(server_id).radius_blocks == 1000


def test_preparing_is_ignored(world: World) -> None:
    server_id = world.server()
    world.statuses[server_id] = ServerStatus.RUNNING

    with world.controller.preparing(server_id):
        assert world.tick() == []
    assert world.tick() == FIRST
