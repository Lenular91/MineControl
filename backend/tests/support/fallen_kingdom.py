"""A Fallen Kingdom game driven without a server."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.db.database import Database
from minecontrol.db.models import (
    Backup,
    BackupKind,
    Difficulty,
    FkCombat,
    FkGame,
    GameMode,
    Server,
    ServerSoftware,
    WorldPregen,
)
from minecontrol.services.backups import BackupJob, BackupOperation, BackupPhase
from minecontrol.services.errors import ConflictError
from minecontrol.services.fallen_kingdom import FallenKingdom, FkTeam
from minecontrol.services.fk_console import FkTracker
from minecontrol.services.lifecycle import ServerStatus, StatusView

READY = '[12:00:00] [Server thread/INFO]: Done (3.21s)! For help, type "help"'


class FakeLifecycle:
    processes = None

    def __init__(self, game: "Game") -> None:
        self.game = game

    def status(self, server_id: str) -> StatusView:
        return StatusView(self.game.statuses.get(server_id, ServerStatus.STOPPED), None)

    def send_internal(self, server_id: str, command: str) -> None:
        if self.status(server_id).status is not ServerStatus.RUNNING:
            raise ConflictError("server_not_running", "Not running.")
        aside = self.game.modes if "gamemode " in command else self.game.sent
        (self.game.titles if " mc_maitre" in command else aside).append(command)
        self.game.tracker.line(server_id, f"> {command}")
        reply = self.game.reply(command) if self.game.reply else None
        if reply is not None:
            self.game.tracker.line(server_id, reply)


class FakeBackups:
    def exclusive(self, server_id: str) -> object:
        from contextlib import nullcontext

        return nullcontext()

    def __init__(self, game: "Game") -> None:
        self.game = game
        self.made: list[str] = []
        self.restored: list[str] = []
        self.phase = BackupPhase.DONE

    def _job(self, server_id: str, backup_id: str | None) -> BackupJob:
        return BackupJob(
            server_id,
            BackupOperation.BACKUP,
            BackupKind.MANUAL,
            self.phase,
            0,
            0,
            backup_id,
            None,
            None if self.phase is BackupPhase.DONE else "backup_failed",
            None if self.phase is BackupPhase.DONE else "Disque plein.",
            datetime(2026, 12, 14, tzinfo=UTC),
            job_id=backup_id or "pending",
        )

    def start(self, server: Server, kind: BackupKind, label: str | None, **_: Any) -> BackupJob:
        self.game.sent.append(f"<backup {label}>")
        with self.game.database.session() as session:
            backup = Backup(
                server_id=server.id,
                kind=kind,
                label=label,
                minecraft_version=server.minecraft_version,
                size_bytes=1,
                file_count=1,
                sha256="0" * 64,
            )
            session.add(backup)
            session.commit()
            self.made.append(backup.id)
        return self.job(server.id)

    def job(self, server_id: str) -> BackupJob:
        return self._job(server_id, self.made[-1] if self.made else None)

    def restore(self, server: Server, backup: Backup, **_: Any) -> BackupJob:
        self.restored.append(backup.id)
        return self.job(server.id)


class FakePregen:
    def __init__(self) -> None:
        self.radii: list[int] = []

    def set_radius(self, server_id: str, radius_blocks: int) -> None:
        self.radii.append(radius_blocks)


class Game:
    def __init__(self, database: Database, servers_dir: Path, layout: Any) -> None:
        self.database = database
        self.servers_dir = servers_dir
        self.statuses: dict[str, ServerStatus] = {}
        self.online: list[str] | None = []
        self.sent: list[str] = []
        self.titles: list[str] = []  # the orders about the game master's title, apart
        self.modes: list[str] = []  # and those that protect the map
        # A console answer to a command, as the server would print it.
        self.reply: Callable[[str], str | None] | None = None
        self.tracker = FkTracker()
        self.backups = FakeBackups(self)
        self.pregen = FakePregen()
        self.later: list[Callable[[], None]] = []
        self.service = FallenKingdom(
            database,
            layout,
            lambda _session: FakeLifecycle(self),  # type: ignore[arg-type, return-value]
            self.tracker,
            self.backups,  # type: ignore[arg-type]
            lambda _server_id: self.online,
            self.pregen,  # type: ignore[arg-type]
            run_later=lambda task: task(),
        )
        self.service.preload_timeout = 0.01

    def server(
        self,
        *,
        combat: FkCombat | None = FkCombat.MODERN,
        players: int = 10,
        pregen: int | None = 1000,
        name: str = "FK",
        version: str = "26.3",
    ) -> str:
        with self.database.session() as session:
            server = Server(
                name=name,
                software=ServerSoftware.PAPER,
                minecraft_version=version,
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=2048,
                port=25565 + len(self.statuses),
                max_players=players,
                gamemode=GameMode.SURVIVAL,
                difficulty=Difficulty.NORMAL,
            )
            session.add(server)
            session.flush()
            if combat is not None:
                session.add(
                    FkGame(
                        server_id=server.id,
                        combat=combat,
                        expected_players=players,
                        border_side=300 + 100 * players,
                    )
                )
            if pregen is not None:
                session.add(WorldPregen(server_id=server.id, radius_blocks=pregen))
            session.commit()
            server_id = server.id
        (self.servers_dir / server_id).mkdir(parents=True, exist_ok=True)
        self.statuses[server_id] = ServerStatus.STOPPED
        return server_id

    def run(self, server_id: str) -> None:
        self.statuses[server_id] = ServerStatus.RUNNING
        self.tracker.begin(server_id)

    def save_file(self, server_id: str, state: str, day: int) -> None:
        """What the plugin writes in plugins/FallenKingdom/save.yml."""
        path = self.servers_dir / server_id / "plugins" / "FallenKingdom" / "save.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"Game:\n  State: {state}\n  Day: {day}\n  Time: 0\n", encoding="utf-8")

    def row(self, server_id: str) -> FkGame:
        with self.database.session() as session:
            game = session.get(FkGame, server_id)
            assert game is not None
            session.expunge(game)
            return game


@pytest.fixture
def game(client: TestClient) -> Game:
    app: Any = client.app
    layout = app.state.layout
    made = Game(app.state.database, layout.servers_dir, layout)
    app.state.fallen_kingdom = made.service
    return made


TEAMS = [
    FkTeam("Rouge", "rouge", ("Alice", "Bob"), 390, 0),
    FkTeam("Bleu", "bleu", ("Carol",), -390, 0),
]


def _login(game: Game, server_id: str, name: str) -> None:
    game.tracker.line(
        server_id,
        f"[12:00:00 INFO]: {name}[/127.0.0.1:50441] logged in with entity id 78 at ([w]1, 2, 3)",
    )
