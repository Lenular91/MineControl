from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from minecontrol.db.database import Database
from minecontrol.db.models import (
    Difficulty,
    Event,
    GameMode,
    PregenState,
    Server,
    ServerSoftware,
    WorldPregen,
)
from minecontrol.services.errors import NotFoundError
from minecontrol.services.lifecycle import ServerStatus, StatusView
from minecontrol.services.pregen import PregenController

T0 = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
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


class FakeLifecycle:
    def __init__(self, world: "World") -> None:
        self.world = world

    def status(self, server_id: str) -> StatusView:
        return StatusView(self.world.statuses.get(server_id, ServerStatus.STOPPED), None)

    def send_internal(self, server_id: str, command: str) -> None:
        self.world.sent.append(command)

    def start(self, server_id: str) -> StatusView:
        self.world.sent.append("<start>")
        self.world.statuses[server_id] = self.world.on_start
        return self.status(server_id)

    def stop(self, server_id: str) -> StatusView:
        self.world.sent.append("<stop>")
        self.world.statuses[server_id] = ServerStatus.STOPPED
        return self.status(server_id)


class World:
    def __init__(self, database: Database) -> None:
        self.database = database
        self.statuses: dict[str, ServerStatus] = {}
        self.players: dict[str, int | None] = {}
        self.sent: list[str] = []
        self.now = T0
        self.on_start = ServerStatus.RUNNING  # what a start leads to
        self.controller = PregenController(
            database,
            lambda _session: FakeLifecycle(self),  # type: ignore[arg-type, return-value]
            lambda server_id: self.players.get(server_id, 0),
            clock=lambda: self.now,
        )

    def server(self, *, state: PregenState = PregenState.WAITING, started: bool = False) -> str:
        with self.database.session() as session:
            server = Server(
                name=f"S{len(self.statuses)}",
                software=ServerSoftware.FABRIC,
                minecraft_version="26.3",
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=2048,
                port=25565 + len(self.statuses),
                max_players=10,
                gamemode=GameMode.SURVIVAL,
                difficulty=Difficulty.NORMAL,
            )
            session.add(server)
            session.flush()
            session.add(
                WorldPregen(server_id=server.id, radius_blocks=2000, state=state, started=started)
            )
            session.commit()
            server_id = server.id
        self.statuses[server_id] = ServerStatus.STOPPED
        return server_id

    def row(self, server_id: str) -> WorldPregen:
        with self.database.session() as session:
            row = session.get(WorldPregen, server_id)
            assert row is not None
            session.expunge(row)
            return row

    def tick(self, after: timedelta = timedelta()) -> list[str]:
        self.now += after
        self.sent.clear()
        self.controller.tick()
        return list(self.sent)


@pytest.fixture
def world(client: TestClient) -> World:
    app: Any = client.app
    return World(app.state.database)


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
