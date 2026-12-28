"""The game master's service, with a fake lifecycle, backups and pre-generation."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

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
from minecontrol.services.fk_console import FkPhase, FkTracker
from minecontrol.services.lifecycle import ServerStatus, StatusView

OCM_DEFAULT = 'worlds:\n  __default__: [ "old", "new" ]\n  world: []\n'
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


def test_prepare_sends_commands_in_order(game: Game) -> None:
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.service.set_rules(server_id, {"pvpCap": 2})
    game.run(server_id)
    with game.database.session() as session:
        row = session.get(FkGame, server_id)
        assert row is not None
        row.prepared_teams = ["Ancienne"]
        session.commit()

    steps = game.service.prepare(server_id)

    assert all(step.ok for step in steps), steps
    assert game.sent == [
        "fk lang set fr",
        "worldborder center 0 0",
        "worldborder set 1300",
        "whitelist add Maitre",
        "op Maitre",
        "whitelist add Alice",
        "whitelist add Bob",
        "whitelist add Carol",
        "fk team remove Ancienne",
        "fk team create Rouge",
        "fk team setColor Rouge rouge",
        "fk team addPlayer Alice Rouge",
        "fk team addPlayer Bob Rouge",
        "fk team create Bleu",
        "fk team setColor Bleu bleu",
        "fk team addPlayer Carol Bleu",
        "fk rules pvpCap 2",
    ]
    row = game.row(server_id)
    assert row.prepared_teams == ["Rouge", "Bleu"]
    assert row.rules_pending is False


def test_prepare_refused_when_stopped(game: Game) -> None:
    server_id = game.server()

    with pytest.raises(ConflictError) as raised:
        game.service.prepare(server_id)

    assert raised.value.code == "server_not_running"
    assert game.sent == []


def test_prepare_refused_after_start(game: Game) -> None:
    server_id = game.server()
    game.run(server_id)
    game.save_file(server_id, "STARTED", 1)

    with pytest.raises(ConflictError) as raised:
        game.service.prepare(server_id)

    assert raised.value.code == "game_started"
    assert game.sent == []


def test_go_to_base_needs_game_master_online(game: Game) -> None:
    server_id = game.server()
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.run(server_id)
    game.online = ["Alice"]

    with pytest.raises(ConflictError) as raised:
        game.service.go_to_base(server_id, "Rouge")

    assert raised.value.code == "game_master_offline"
    game.online = None  # players unknown
    with pytest.raises(ConflictError):
        game.service.go_to_base(server_id, "Rouge")
    assert game.sent == []


def test_go_to_base_sends_spread_then_link_and_returns_command(game: Game) -> None:
    server_id = game.server()
    game.service.set_teams(
        server_id, "Maitre", [TEAMS[0], FkTeam("Bleu", "bleu", (), -390, 0, 20, "stone_bricks")]
    )
    game.run(server_id)
    game.online = ["maitre"]

    command = game.service.go_to_base(server_id, "Bleu")

    assert command == "/fk team setBase Bleu 20 stone_bricks"
    assert game.sent[:3] == [
        "forceload add -390 0",
        "execute positioned -390 0 0 positioned over motion_blocking run tp Maitre ~ ~ ~",
        "forceload remove -390 0",
    ]
    assert game.sent[3].startswith("tellraw Maitre ")
    assert "/fk team setBase Bleu 20 stone_bricks" in game.sent[3]
    assert len(game.sent) == 4


def test_prepare_forces_old_combat(game: Game) -> None:
    old = game.server(combat=FkCombat.MODERN_OLD_COMBAT, name="Old")
    modern = game.server(combat=FkCombat.MODERN, name="Modern")
    paths = {}
    for server_id in (old, modern):
        path = game.servers_dir / server_id / "plugins" / "OldCombatMechanics" / "config.yml"
        path.parent.mkdir(parents=True)
        path.write_text(OCM_DEFAULT, encoding="utf-8")
        paths[server_id] = path
        game.run(server_id)

    steps = game.service.prepare(old)

    assert steps[-1].ok and "OldCombatMechanics" in steps[-1].label
    assert '__default__: [ "old" ]' in paths[old].read_text(encoding="utf-8")
    assert game.sent[-1] == "ocm reload"
    game.sent.clear()
    steps = game.service.prepare(modern)
    assert paths[modern].read_text(encoding="utf-8") == OCM_DEFAULT
    assert "ocm reload" not in game.sent
    assert not any("OldCombatMechanics" in step.label for step in steps)


def test_old_combat_config_missing_is_a_failed_step(game: Game) -> None:
    server_id = game.server(combat=FkCombat.MODERN_OLD_COMBAT)
    game.run(server_id)

    steps = game.service.prepare(server_id)

    assert steps[-1].ok is False
    assert steps[-1].detail is not None


def test_rules_pending_applied_on_ready(game: Game) -> None:
    server_id = game.server()

    game.service.set_rules(server_id, {"pvpCap": 3, "friendlyFire": False})

    assert game.row(server_id).rules_pending is True
    assert game.sent == []
    game.run(server_id)
    game.tracker.line(server_id, READY)
    assert game.sent == ["fk rules pvpCap 3", "fk rules friendlyFire false"]
    assert game.row(server_id).rules_pending is False
    game.sent.clear()
    game.tracker.line(server_id, READY)
    assert game.sent == []  # already sent


def test_rules_sent_at_once_when_running(game: Game) -> None:
    server_id = game.server()
    game.run(server_id)

    game.service.preset(server_id, "rapide")

    assert game.sent == [
        "fk rules pvpCap 1",
        "fk rules netherCap 2",
        "fk rules tntCap 2",
        "fk rules endCap 3",
        "fk rules dayDuration 10",
    ]
    assert game.row(server_id).rules_pending is False


def test_start_makes_pregame_backup_first(game: Game) -> None:
    server_id = game.server()
    game.run(server_id)

    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.service.game(server_id, "start")

    # The plugin says nothing of a start: it refuses the second one, which tells the game runs.
    start = ["fk game start", "fk game start"]
    assert game.sent == ["<backup Avant la partie>", "forceload query", *start]
    assert game.row(server_id).pregame_backup_id == game.backups.made[-1]
    view = game.service.view(server_id)
    assert view.has_pregame_backup is True
    assert view.live.phase is FkPhase.UNKNOWN and view.live.pending == "start"

    with pytest.raises(ConflictError) as raised:
        game.service.game(server_id, "start")
    assert raised.value.code == "game_started"


def test_start_never_picks_up_an_unrelated_backup(game: Game) -> None:
    server_id = game.server()
    game.run(server_id)
    game.service.run_later = game.later.append
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.service.game(server_id, "start")
    game.backups.made.append("d" * 32)
    game.later.pop()()
    assert game.sent == ["<backup Avant la partie>"]
    assert game.row(server_id).pregame_backup_id is None
    assert game.service.view(server_id).launch_error == "pregame_backup_failed"


def test_state_read_from_the_plugin_save_file(game: Game) -> None:
    server_id = game.server()
    assert game.service.view(server_id).live.phase is FkPhase.UNKNOWN

    game.save_file(server_id, "PAUSE", 3)

    live = game.service.view(server_id).live
    assert (live.phase, live.last_phase, live.day) == (FkPhase.UNKNOWN, FkPhase.PAUSED, 3)
    assert live.read_at is not None


def test_failed_backup_does_not_start_the_game(game: Game) -> None:
    server_id = game.server()
    game.run(server_id)
    game.backups.phase = BackupPhase.FAILED

    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.service.game(server_id, "start")

    assert "fk game start" not in game.sent
    view = game.service.view(server_id)
    assert (view.launching, view.launch_error) == (False, "backup_failed")  # a code
    assert view.has_pregame_backup is False


def test_other_game_actions(game: Game) -> None:
    server_id = game.server()
    game.run(server_id)

    for action in ("pause", "resume", "stop"):
        with pytest.raises(ConflictError):
            game.service.game(server_id, action)
    game.save_file(server_id, "STARTED", 1)
    with pytest.raises(ConflictError):
        game.service.game(server_id, "resume")
    game.service.game(server_id, "pause")
    with pytest.raises(ConflictError):
        game.service.game(server_id, "pause")
    game.tracker.line(server_id, "[12:00:00 INFO]: [Fk] La partie est maintenant en pause.")
    with pytest.raises(ConflictError):
        game.service.game(server_id, "pause")
    game.service.game(server_id, "resume")
    game.tracker.line(server_id, "[12:00:01 INFO]: [Fk] La partie reprend.")
    game.service.game(server_id, "stop")
    # The plugin only stops when the command is typed twice.
    assert game.sent == ["fk game pause", "fk game resume", "fk game stop", "fk game stop"]
    assert game.service.view(server_id).live.pending == "stop"


def test_replay_refused_when_running_or_without_backup(game: Game) -> None:
    server_id = game.server()

    with pytest.raises(ConflictError) as raised:
        game.service.replay(server_id, "FK")
    assert raised.value.code == "no_pregame_backup"

    game.run(server_id)
    game.service.set_teams(server_id, "Maitre", TEAMS)
    game.service.game(server_id, "start")
    with pytest.raises(ConflictError) as raised:
        game.service.replay(server_id, "FK")
    assert raised.value.code == "server_running"
    assert game.backups.restored == []

    game.statuses[server_id] = ServerStatus.STOPPED
    game.service.replay(server_id, "fk")
    assert game.backups.restored == [game.backups.made[-1]]


def test_shuffle_places_whitelisted_players(game: Game) -> None:
    server_id = game.server(players=5)
    (game.servers_dir / server_id / "whitelist.json").write_text(
        '[{"uuid": null, "name": "Alice"}, {"uuid": null, "name": "Bob"},'
        ' {"uuid": null, "name": "Carol"}, {"uuid": null, "name": "Dan"},'
        ' {"uuid": null, "name": "Eve"}, {"uuid": null, "name": "Maitre"}]',
        encoding="utf-8",
    )
    game.service.split(server_id, [3, 2])
    game.service.set_teams(
        server_id,
        "Maitre",
        [FkTeam(t.name, t.color, (), t.x, t.z) for t in _teams(game, server_id)],
    )

    game.service.shuffle(server_id)

    teams = _teams(game, server_id)
    placed = sorted(p for team in teams for p in team.players)
    assert placed == ["Alice", "Bob", "Carol", "Dan", "Eve"]
    assert [len(team.players) for team in teams] == [3, 2]


def _teams(game: Game, server_id: str) -> list[FkTeam]:
    return game.service.view(server_id).teams


def test_expected_players_change_keeps_manual_bases(game: Game) -> None:
    server_id = game.server(players=10, pregen=1000)
    game.service.split(server_id, [5, 5])
    red, blue = _teams(game, server_id)
    assert (red.x, red.z, red.manual) == (390, 0, False)
    game.service.set_teams(server_id, None, [red, FkTeam("Bleu", "bleu", (), -100, 50)])

    game.service.set_players(server_id, 16)

    red, blue = _teams(game, server_id)
    assert (red.x, red.z) == (570, 0)  # 0.3 x 1900
    assert (blue.x, blue.z, blue.manual) == (-100, 50, True)
    game.service.set_players(server_id, 40)
    assert game.pregen.radii == []  # a 2000 side needs 1000 blocks: already covered


def test_new_run_during_backup_never_receives_start(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.tracker.begin(sid)
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.service.run_later = game.later.append
    game.service.game(sid, "start")
    actions: list[Literal["start", "pause", "resume", "stop"]] = [
        "start",
        "pause",
        "resume",
        "stop",
    ]
    for action in actions:
        with pytest.raises(ConflictError):
            game.service.game(sid, action)
    with pytest.raises(ConflictError):
        game.service.prepare(sid)
    game.tracker.end(sid)
    game.tracker.begin(sid)
    game.later.pop()()
    assert game.sent == ["<backup Avant la partie>"]
    assert game.service.view(sid).launch_error == "fk_run_changed"


def test_final_guard_when_other_player_starts_during_backup(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.service.run_later = game.later.append
    game.service.game(sid, "start")
    game.save_file(sid, "STARTED", 1)
    game.later.pop()()
    assert game.sent == ["<backup Avant la partie>"]
    assert not game.service.view(sid).has_pregame_backup


def test_stopped_server_keeps_only_saved_history(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    game.save_file(sid, "STARTED", 3)
    assert game.service.view(sid).live.phase == FkPhase.STARTED
    game.tracker.end(sid)
    game.statuses[sid] = ServerStatus.STOPPED
    live = game.service.view(sid).live
    assert (live.phase, live.day, live.last_phase) == (FkPhase.UNKNOWN, 3, FkPhase.STARTED)


def test_combined_rules_validated_saved_and_replayed(game: Game) -> None:
    sid = game.server()
    game.service.set_rules(
        sid,
        {
            "pauseAfterDay": True,
            "pauseAfterCapture": False,
            "creeperSpawn": 10,
            "creeperDrop": 50,
            "creeperTnt": 1,
        },
    )
    game.run(sid)
    game.tracker.line(sid, READY)
    assert game.sent == [
        "fk rules autoPause afterDay true",
        "fk rules autoPause afterCapture false",
        "fk rules chargedCreepers 10 50 1",
    ]
    game.service.set_rules(sid, {"creeperDrop": 70})
    assert game.sent[-1] == "fk rules chargedCreepers 10 70 1"


def test_map_layouts_follow_world_and_team_count(game: Game) -> None:
    from minecontrol.db.models import InstallState
    from minecontrol.services.server_properties import update_properties
    from minecontrol.services.worlds import prepare_world_switch

    sid = game.server()  # a fresh FK server has a pending pre-generation job
    directory = game.servers_dir / sid
    for name in ("world", "Arena"):
        (directory / name).mkdir()
        (directory / name / "level.dat").write_bytes(b"level")

    def switch(name: str) -> None:
        with game.database.session() as session:
            server = session.get(Server, sid)
            assert server
            server.install_state = InstallState.INSTALLED
            prepare_world_switch(session, server, directory, name)
            update_properties(directory, {"level-name": name})
            session.commit()

    game.service.set_teams(
        sid, "Maitre", [TEAMS[0], FkTeam("Bleu", "bleu", ("Carol",), -150, 35, 21, "stone")]
    )
    switch("Arena")
    assert _teams(game, sid)[1] == TEAMS[1]
    with pytest.raises(ConflictError):
        game.service.set_teams(sid, None, TEAMS, "world")
    game.service.set_teams(sid, "Maitre", [TEAMS[0], FkTeam("Bleu", "bleu", ("Carol",), -80, 80)])
    switch("world")
    blue = _teams(game, sid)[1]
    assert (blue.x, blue.z, blue.radius, blue.block, blue.players) == (
        -150,
        35,
        21,
        "stone",
        ("Carol",),
    )
    game.service.split(sid, [4, 3, 3])
    game.service.split(sid, [5, 5])
    assert _teams(game, sid)[1].x == -150
    assert _teams(game, sid)[1].players == ()
    # A backup restored server.properties outside the world switcher.
    update_properties(directory, {"level-name": "Arena"})
    assert _teams(game, sid)[1].x == -80
    update_properties(directory, {"level-name": "world"})
    assert _teams(game, sid)[1].x == -150
    game.save_file(sid, "PAUSE", 1)
    with pytest.raises(ConflictError) as exc:
        switch("Arena")
    assert exc.value.code == "fk_world_in_use"


def test_a_game_can_be_paused_before_the_plugin_saves_its_start(game: Game) -> None:
    # The plugin says nothing in the console on start and saves every 5 minutes.
    server_id = game.server()
    game.run(server_id)
    game.tracker.sent(server_id, "start")
    game.service.game(server_id, "pause")
    assert game.sent == ["fk game pause"]
    game.tracker.line(server_id, "[12:00:00 INFO]: [Fk] La partie est maintenant en pause.")
    assert game.service.view(server_id).live.phase == "paused"
