"""Generating a world in advance: Chunky, and a server with a clock of its own."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.db.database import Database
from minecontrol.db.models import (
    Difficulty,
    GameMode,
    PregenState,
    Server,
    ServerSoftware,
    WorldPregen,
)
from minecontrol.services.lifecycle import ServerStatus, StatusView
from minecontrol.services.performance_mods import CHUNKY
from minecontrol.services.pregen import PregenController
from support.mods import _mod_bytes
from support.performance_mods import _published
from support.servers import Setup

T0 = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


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


CHUNKY_JAR = _mod_bytes('{"schemaVersion": 1, "id": "chunky", "version": "1.4.27"}')


@pytest.fixture
def chunky(created: Any, setup: Setup) -> Any:
    version, url = _published(CHUNKY.project_id, "Chunky", CHUNKY_JAR)
    created.files[url] = CHUNKY_JAR
    created.documents[f"/v2/project/{CHUNKY.project_id}/version"] = [version]
    return created
