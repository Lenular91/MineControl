"""Fallen Kingdom: the game master's controls (ADR 0042).

MineControl keeps the wanted set-up of a game in its ``fk_games`` row (teams,
bases, rules, expected players) and applies it with the plugin's console
commands, built by ``fk_commands`` from checked parts only. The game's state
comes from the console (``FkTracker``). Starting a game backs the server up
first (« Avant la partie »), so the same map can be played again.
"""

import logging
import queue
import random
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import BackupKind, FkCombat, FkGame, Server, WorldPregen
from minecontrol.db.types import utc_now
from minecontrol.services import (
    fk_chests,
    fk_events,
    fk_guard,
    fk_hanami,
    fk_maps,
    fk_preload,
    fk_reports,
    fk_scores,
    fk_terrain,
    fk_titles,
    fk_watch,
)
from minecontrol.services import fk_commands as fk
from minecontrol.services.backup_live import _SAVED, ConsoleSaver, save_all, wait_written
from minecontrol.services.backups import BackupManager, BackupPhase, BackupService
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
)
from minecontrol.services.fk_console import (
    _ANSI,
    FK_SAVE,
    UNDERWAY,
    FkLive,
    FkPhase,
    FkTracker,
    PluginRule,
    game_told,
    load_rules,
    load_save,
    save_text,
)
from minecontrol.services.fk_layout import (
    MAX_TEAMS,
    TeamSplit,
    border_side,
    pregen_radius,
    team_splits,
)
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.player_lists import read_player_lists
from minecontrol.services.pregen import PregenController
from minecontrol.services.server_properties import (
    PROPERTIES_FILE,
    read_properties,
    update_properties,
)

logger = logging.getLogger(__name__)

PREGAME_LABEL = "Avant la partie"
OCM_CONFIG = Path("plugins") / "OldCombatMechanics" / "config.yml"
_BACKUP_POLL_SECONDS = 0.5
_RELEASE_SECONDS = 60.0  # the countdown and the teleportation are over by then


@dataclass(frozen=True)
class FkTeam:
    name: str
    color: str
    players: tuple[str, ...] = ()
    x: int = 0
    z: int = 0
    radius: int = fk.DEFAULT_BASE_RADIUS
    block: str | None = None
    manual: bool = False  # the base was moved by hand: kept when the map changes


@dataclass(frozen=True)
class FkStep:
    label: str
    ok: bool
    detail: str | None = None


@dataclass(frozen=True)
class FkState:
    """Everything the game master's tab shows."""

    combat: FkCombat
    expected_players: int
    border_side: int
    game_master: str | None
    teams: list[FkTeam]
    rules: dict[str, int | bool]
    rules_pending: bool
    splits: list[TeamSplit]
    live: FkLive
    has_pregame_backup: bool
    launching: bool  # the backup or the bases are being prepared
    launch_error: str | None  # an error code
    world: str
    plans: list[fk_maps.Plan]
    arena: fk_maps.Arena | None
    capacities: dict[str, int]
    requested_map: str
    automatic: bool
    tour: fk_events.VisitStatus | None
    target_teams: int | None
    setup_pending: bool
    original: str | None
    guarded: bool  # nobody but the master breaks the map before the game
    plugin_rules: dict[str, PluginRule] | None = None  # None: no readable save
    preload: "FkPreload | None" = None  # the bases are being loaded


@dataclass(frozen=True)
class FkPreload:
    ready: int  # bases loaded
    bases: int
    launch: bool  # the game starts next


@dataclass(frozen=True)
class FkPreloadPlan:
    mode: fk.PreloadMode
    bases: int
    chunks: int
    missing: int  # not generated yet


@dataclass
class _Preload:
    bases: int
    launch: bool
    ready: int = 0
    skip: threading.Event = field(default_factory=threading.Event)


@dataclass
class _Launches:
    running: set[str] = field(default_factory=set)
    errors: dict[str, str] = field(default_factory=dict)
    preloads: dict[str, _Preload] = field(default_factory=dict)
    releases: dict[str, float] = field(default_factory=dict)  # server -> when (monotonic)


def _in_thread(task: Callable[[], None]) -> None:
    threading.Thread(target=task, name="fk", daemon=True).start()


def _team(data: dict[str, object]) -> FkTeam:
    players = data.get("players") or []
    block = data.get("block")
    return FkTeam(
        name=str(data["name"]),
        color=str(data["color"]),
        players=tuple(str(p) for p in players) if isinstance(players, list) else (),
        x=int(str(data.get("x", 0))),
        z=int(str(data.get("z", 0))),
        radius=int(str(data.get("radius", fk.DEFAULT_BASE_RADIUS))),
        block=str(block) if block else None,
        manual=bool(data.get("manual", False)),
    )


def _row(team: FkTeam) -> dict[str, object]:
    return {
        "name": team.name,
        "color": team.color,
        "players": list(team.players),
        "x": team.x,
        "z": team.z,
        "radius": team.radius,
        "block": team.block,
        "manual": team.manual,
    }


def _setup(game: FkGame) -> dict[str, object]:
    # Only what we can send. FK confirms base placements separately, in game.
    return {
        "teams": game.teams,
        "master": game.game_master,
        "world": game.layout_world,
        "border": fk_maps.shape(game).model_dump(),
        "target": game.target_teams,
    }


def _setup_pending(game: FkGame) -> bool:
    # Preserve the workflow of legacy games until a host chooses a format.
    return game.target_teams is not None and game.sent_setup != _setup(game)


def check_teams(game_master: str | None, teams: list[FkTeam]) -> None:
    """Every name checked before anything is saved: nothing unchecked can reach a command."""
    if len(teams) > MAX_TEAMS:
        raise RuleViolationError("too_many_teams", f"A game has at most {MAX_TEAMS} teams.")
    if game_master is not None:
        fk.valid_player(game_master)
    names: set[str] = set()
    players: set[str] = set()
    for team in teams:
        fk.valid_team(team.name)
        fk.valid_color(team.color)
        fk.set_base_typed(team.name, team.radius, team.block)  # radius and wall block
        if team.name.casefold() in names:
            raise RuleViolationError("duplicate_team", f"Two teams are named {team.name}.")
        names.add(team.name.casefold())
        for player in team.players:
            fk.valid_player(player)
            if player.casefold() in players:
                raise RuleViolationError("duplicate_player", f"{player} is in two teams.")
            players.add(player.casefold())


class FallenKingdom:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        lifecycle: Callable[[Session], Lifecycle],
        tracker: FkTracker,
        backups: BackupManager,
        online: Callable[[str], list[str] | None],
        pregen: PregenController,
        *,
        run_later: Callable[[Callable[[], None]], None] = _in_thread,
        rng: random.Random | None = None,
    ) -> None:
        self.database = database
        self.layout = layout
        self.lifecycle = lifecycle
        self.tracker = tracker
        self.backups = backups
        self.online = online
        self.pregen = pregen
        self.run_later = run_later
        self.rng = rng or random.Random()  # noqa: S311 - a team draw, not a secret
        self._lock = threading.RLock()
        self._launches = _Launches()
        tracker.on_ready = self.on_ready
        tracker.on_join = self.on_join
        tracker.on_rule = self.on_rule
        tracker.on_order = self.on_order
        self._orders = threading.Lock()
        self.atlas = fk_terrain.Atlas()
        self._events: dict[str, fk_events.SessionEvents] = {}
        # Run of a server -> whether its map was last protected (True) or opened (False).
        self._guards: dict[str, tuple[object, bool]] = {}
        self._chest_turns: dict[str, threading.Lock] = {}
        # Generated during this run: the server writes them to the disk later.
        self._generated: dict[str, tuple[object | None, str, set[fk_preload.Chunk]]] = {}
        self._opened: dict[
            str, dict[str, tuple[str, list[fk_chests.ChestSlot | None], object | None]]
        ] = {}
        self.chest_timeout = 3.0
        self.save_timeout = 30.0
        self.preload_timeout = 30.0
        self.preload_pause = 0.05
        self._closing = threading.Event()
        self._timer = threading.Thread(target=self._watch, name="fk-events", daemon=True)

    # ------------------------------------------------------------------ reading

    def _game(self, session: Session, server_id: str) -> FkGame:
        if session.get(Server, server_id) is None:
            raise NotFoundError("server_not_found", "This server does not exist.")
        game = session.get(FkGame, server_id)
        if game is None:
            raise NotFoundError("not_fallen_kingdom", "This server is not a Fallen Kingdom one.")
        # A restore can bring back a different level-name without going through
        # the world switcher. Never show or send coordinates for the wrong map.
        if game.layout_world is not None:
            current = fk_maps.world_name(self.layout.server_dir(server_id))
            if game.layout_world != current.casefold():
                fk_maps.apply_plan(game, current)
        return game

    def live(self, server_id: str) -> FkLive:
        """The game's state: the plugin's save file, then what the console said since."""
        return self.tracker.state(server_id, load_save(self.layout.server_dir(server_id)))

    def _snapshot(self, session: Session, game: FkGame) -> FkLive:
        server_id = game.server_id
        if self.lifecycle(session).status(server_id).status == ServerStatus.RUNNING:
            return self.live(server_id)
        saved = load_save(self.layout.server_dir(server_id))
        if not saved or (game.rewound and saved.phase in UNDERWAY):
            return FkLive()
        return FkLive(day=saved.day, read_at=saved.at, day_source="save", last_phase=saved.phase)

    def view(self, server_id: str) -> FkState:
        with self.database.session() as session:
            game = self._game(session, server_id)
            with self._lock:
                launching = server_id in self._launches.running
                launch_error = self._launches.errors.get(server_id)
                loading = self._launches.preloads.get(server_id)
                events = self._current(server_id)
                tour = None
                if events and events.tour:
                    visit = events.tour
                    if (
                        visit.bases == self._bases(game)
                        and visit.player == game.game_master
                        and visit.world == fk_maps.world_name(self.layout.server_dir(server_id))
                    ):
                        tour = visit.status()
                    else:
                        events.tour = None
            has_backup = game.pregame_backup_id is not None
            return FkState(
                combat=game.combat,
                target_teams=game.target_teams,
                setup_pending=_setup_pending(game),
                guarded=game.guarded,
                original=game.originals.get(
                    fk_maps.world_name(self.layout.server_dir(server_id)).casefold()
                ),
                expected_players=game.expected_players,
                border_side=fk_maps.shape(game).side,
                arena=fk_maps.arena(game),
                capacities={k: int(v["capacity"]) for k, v in game.arenas.items() if k},
                requested_map=fk_maps.requested(game),
                automatic=events.automatic if events else False,
                tour=tour,
                game_master=game.game_master,
                teams=[_team(team) for team in game.teams],
                rules=dict(game.rules),
                rules_pending=game.rules_pending,
                splits=[
                    s
                    for s in team_splits(game.expected_players)
                    if len(s.sizes) <= fk_maps.shape(game).capacity
                ],
                live=self._snapshot(session, game),
                has_pregame_backup=has_backup,
                launching=launching,
                launch_error=launch_error,
                preload=FkPreload(loading.ready, loading.bases, loading.launch)
                if loading
                else None,
                plugin_rules=load_rules(self.layout.server_dir(server_id)),
                world=fk_maps.world_name(self.layout.server_dir(server_id)),
                plans=fk_maps.plans(game),
            )

    # ------------------------------------------------------------------ set-up

    def start_events(self) -> None:
        self._timer.start()

    def shutdown_events(self) -> None:
        self.close_preloads()
        self._timer.join()

    def _current(self, sid: str) -> fk_events.SessionEvents | None:
        events = self._events.get(sid)
        if events and events.run is not self.tracker.run(sid):
            self._events.pop(sid, None)
            return None
        return events

    def _event_session(self, sid: str) -> fk_events.SessionEvents:
        run = self.tracker.run(sid)
        if run is None:
            raise ConflictError("server_not_running", "No live console session.")
        return self._current(sid) or self._events.setdefault(sid, fk_events.SessionEvents(run))

    def _watch(self) -> None:
        while not self._closing.wait(1):
            try:
                self.release_due(time.monotonic())
            except Exception:
                logger.exception("Preloaded chunks not released")
            try:
                self.watch_maps()
            except Exception:
                logger.exception("Maps not protected")
            with self._lock:
                watched = list(self._events)
            for sid in watched:
                try:
                    self.tick(sid, time.monotonic())
                except Exception:
                    logger.exception("FK event paused after a read or console error on %s", sid)
                    with self._lock:
                        current = self._current(sid)
                        if current and current.tour and current.tour.state == "visiting":
                            current.tour.state = "interrupted"

    def tick(self, sid: str, now: float) -> None:
        with self._lock:
            current = self._current(sid)
            if not current:
                return
            tour = current.tour
            if not current.automatic and not (tour and tour.state == "visiting"):
                return
            with self.database.session() as session:
                game = self._game(session, sid)
                lifecycle = self.lifecycle(session)
                if lifecycle.status(sid).status != ServerStatus.RUNNING:
                    self._events.pop(sid, None)
                    return

                def send(command: str) -> None:
                    if current.run is not self.tracker.run(sid):
                        raise ConflictError("fk_run_changed", "Session changed.")
                    lifecycle.send_internal(sid, command)

                if tour and tour.state == "visiting":
                    self._next_visit(sid, game, lifecycle, tour, now)
                current.tick(self.live(sid), game.rules, send)

    def announce(self, sid: str, message: fk_events.Announcement) -> None:
        with self._lock, self.database.session() as session:
            self._game(session, sid)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, sid)
            lifecycle.send_internal(sid, fk_events.chat(message.text, message.tone))

    def automatic(self, sid: str, enabled: bool) -> None:
        with self._lock, self.database.session() as session:
            self._game(session, sid)
            self._running(self.lifecycle(session), sid)
            events = self._event_session(sid)
            events.automatic = enabled
            live = self.live(sid)
            events.last_day = 0 if live.phase in (FkPhase.WAITING, FkPhase.STARTING) else live.day

    @staticmethod
    def _identity(game: FkGame) -> list[tuple[str, str]]:
        return [(t.name, t.color) for t in map(_team, game.teams)]

    def terrain(self, sid: str) -> fk_terrain.Survey:
        # Keep the database and game controls available during the scan.
        with self.database.session() as session:
            game = self._game(session, sid)
            teams = self._identity(game)
            area = fk_maps.arena(game)
        return self.atlas.scan(sid, self.layout.server_dir(sid), teams, area)

    def save_world(self, sid: str) -> None:
        """Only on the user's request: a running server writes its loaded chunks,
        so the next map read shows recent changes. Never during a backup."""
        with self.database.session() as session:
            server = self._game(session, sid).server
            command = save_all(server.software.value, server.minecraft_version)
            self._running(self.lifecycle(session), sid)
        with self._chest_turn(sid), self.backups.exclusive(sid):
            replies = self.tracker.expect(
                sid, lambda line: "saved" if _SAVED.match(_ANSI.sub("", line).strip()) else None
            )
            try:
                with self.database.session() as session:
                    self.lifecycle(session).send_internal(sid, command)
                replies.get(timeout=self.save_timeout)
            except queue.Empty as exc:
                raise ConflictError(
                    "save_not_confirmed", "The server did not confirm that it saved its worlds."
                ) from exc
            finally:
                self.tracker.stop_expecting(sid)
            if command == "save-all":  # chunks still being written: the map would miss them
                wait_written(self.layout.server_dir(sid), threading.Event())

    def _no_active_visit(self, sid: str) -> None:
        current = self._current(sid)
        if current and current.tour and current.tour.state == "visiting":
            raise ConflictError("fk_tour_active", "Finish or cancel the tour.")

    def use_sites(self, sid: str, token: str) -> None:
        with self._lock, self.backups.exclusive(sid), self.database.session() as session:
            game = self._game(session, sid)
            self._setup_allowed(sid)
            self._no_active_visit(sid)
            status = self.lifecycle(session).status(sid).status
            if status not in (ServerStatus.RUNNING, ServerStatus.STOPPED):
                raise ConflictError("server_running", "Wait for a stable server.")
            plan = self.atlas.plan(sid, self.layout.server_dir(sid), self._identity(game), token)
            fixed = fk_maps.arena(game)
            wanted = fk_maps.MAP_CAPACITY.get(fk_maps.requested(game))
            if (
                not plan.proposed
                or (wanted and wanted != len(plan.sites))
                or (fixed and fixed.capacity != len(plan.sites))
            ):
                raise ConflictError("fk_scan_mismatch", "Check the expected number of bases.")
            if status == ServerStatus.RUNNING and fk_maps.requested(game):
                raise ConflictError("server_running", "Confirm the new border while stopped.")
            if not fixed:
                fixed = (
                    plan.proposed
                    if status == ServerStatus.STOPPED
                    else fk_maps.Arena(x=0, z=0, side=game.border_side, capacity=len(plan.sites))
                )
            game.layout_world = plan.world.casefold()
            game.arenas = {
                **{k: v for k, v in game.arenas.items() if k},
                game.layout_world: fixed.model_dump(),
            }
            game.teams = [
                {**t, "manual": True, "block": None, "x": s.x, "z": s.z, "radius": s.radius}
                for t, s in zip(game.teams, plan.assigned, strict=True)
            ]
            fk_maps.check_ready(game)
            fk_maps.remember(game, plan.world)
            session.commit()

    def set_arena(self, server_id: str, world: str, area: fk_maps.Arena | None) -> None:
        with self._lock, self.backups.exclusive(server_id), self.database.session() as session:
            game = self._game(session, server_id)
            if self.lifecycle(session).status(server_id).status != ServerStatus.STOPPED:
                raise ConflictError("server_running", "Stop the server to change the map.")
            self._setup_allowed(server_id)
            if fk_maps.world_name(self.layout.server_dir(server_id)) != world:
                raise ConflictError("world_changed", "Refresh the list first.")
            key = world.casefold()
            game.layout_world = key
            arenas = {k: v for k, v in game.arenas.items() if k and k != key}
            if area:
                arenas[key] = area.model_dump()
            game.arenas = arenas
            fk_maps.check_capacity(game, len(game.teams))
            # Never silently translate a manually surveyed base. Invalid positions
            # remain editable, while preparation checks the whole footprint.
            spots = fk_maps.spots_for(game, len(game.teams))
            game.teams = [
                {
                    **t,
                    "x": t["x"] if t.get("manual") else x,
                    "z": t["z"] if t.get("manual") else z,
                    "block": None if area else t.get("block"),
                }
                for t, (x, z) in zip(game.teams, spots, strict=True)
            ]
            fk_maps.remember(game, world)
            session.commit()

    def set_teams(
        self,
        server_id: str,
        game_master: str | None,
        teams: list[FkTeam],
        expected_world: str | None = None,
    ) -> None:
        check_teams(game_master, teams)
        with self._lock, self.backups.exclusive(server_id), self.database.session() as session:
            game = self._game(session, server_id)
            for team in teams:
                fk.check_wall(team.block, game.server.minecraft_version)
            if server_id in self._launches.running:
                raise ConflictError("game_launching", "The game is being launched.")
            world = fk_maps.world_name(self.layout.server_dir(server_id))
            if expected_world is not None and world != expected_world:
                raise ConflictError("world_changed", "World changed. Refresh first.")
            spots = fk_maps.spots_for(game, len(teams))
            changed_host_slot = bool(game.game_master) != bool(game_master)
            changed_master = game.game_master != game_master
            game.game_master = game_master
            game.teams = [
                _row(
                    team
                    if team.manual and fk_maps.arena(game)
                    else _with_manual(team, spots[index])
                )
                for index, team in enumerate(teams)
            ]
            fk_maps.check_bases(game)
            if fk_maps.arena(game) and any(t.block for t in teams):
                raise RuleViolationError("fk_wall", "A pre-built base cannot request a wall.")
            fk_maps.remember(game, world)
            if changed_host_slot:
                slots = game.expected_players + int(bool(game_master))
                game.server.max_players = slots
                directory = self.layout.server_dir(server_id)
                if (directory / PROPERTIES_FILE).is_file():
                    update_properties(directory, {"max-players": str(slots)})
            session.commit()
        if changed_master:
            self.run_later(lambda: self._title(server_id))

    def split(self, server_id: str, sizes: list[int]) -> None:
        """New teams for a proposed split: default names and colours, nobody placed."""
        if not 2 <= len(sizes) <= MAX_TEAMS:
            raise RuleViolationError("invalid_split", f"A game has 2 to {MAX_TEAMS} teams.")
        with self._lock, self.backups.exclusive(server_id), self.database.session() as session:
            game = self._game(session, server_id)
            if server_id in self._launches.running:
                raise ConflictError("game_launching", "The game is being launched.")
            if tuple(sizes) not in [split.sizes for split in team_splits(game.expected_players)]:
                raise RuleViolationError("invalid_split", "Choose a proposed split.")
            world = fk_maps.world_name(self.layout.server_dir(server_id))
            fk_maps.remember(game, world)
            fk_maps.check_capacity(game, len(sizes))
            spots = fk_maps.spots_for(game, len(sizes))
            game.teams = [
                _row(FkTeam(name=name, color=color, x=x, z=z))
                for (name, color), (x, z) in zip(fk.DEFAULT_TEAMS, spots, strict=False)
            ]
            fk_maps.apply_plan(game, world)
            session.commit()

    def shuffle(self, server_id: str) -> None:
        """Every whitelisted player but the game master, spread at random over the teams."""
        with self._lock, self.backups.exclusive(server_id), self.database.session() as session:
            game = self._game(session, server_id)
            if server_id in self._launches.running:
                raise ConflictError("game_launching", "The game is being launched.")
            teams = [_team(team) for team in game.teams]
            if not teams:
                raise ConflictError("no_teams", "Choose a split first.")
            master = (game.game_master or "").casefold()
            names = {p.casefold(): p for team in teams for p in team.players}
            lists = read_player_lists(self.layout.server_dir(server_id))
            for listed in lists.whitelist:
                names.setdefault(listed.name.casefold(), listed.name)
            pool = sorted(
                name for key, name in names.items() if key != master and fk.is_player(name)
            )
            self.rng.shuffle(pool)
            placed: list[list[str]] = [[] for _ in teams]
            for index, player in enumerate(pool):
                placed[index % len(teams)].append(player)
            game.teams = [
                _row(_replace_players(team, tuple(players)))
                for team, players in zip(teams, placed, strict=True)
            ]
            session.commit()

    def set_players(self, server_id: str, expected: int, target: int | None = None) -> None:
        """The expected players may change at any time: map, slots, proposed bases."""
        with self._lock, self.backups.exclusive(server_id), self.database.session() as session:
            game = self._game(session, server_id)
            if server_id in self._launches.running:
                raise ConflictError("game_launching", "The game is being launched.")
            server = game.server
            if target is not None:
                self._setup_allowed(server_id)
                if not 2 <= target <= min(expected, MAX_TEAMS):
                    raise RuleViolationError("invalid_split", "Too many teams for this group.")
                game.target_teams = target
            side = border_side(expected)
            game.expected_players = expected
            game.border_side = side
            teams = [_team(team) for team in game.teams]
            spots = fk_maps.spots_for(game, len(teams))
            game.teams = [
                _row(team if team.manual else _moved(team, spots[index]))
                for index, team in enumerate(teams)
            ]
            server.max_players = expected + int(bool(game.game_master))
            directory = self.layout.server_dir(server_id)
            fk_maps.remember(game, fk_maps.world_name(directory))
            if (directory / PROPERTIES_FILE).is_file():
                update_properties(directory, {"max-players": str(server.max_players)})
            pregen = session.get(WorldPregen, server_id)
            grow = (
                not fk_maps.arena(game)
                and pregen is not None
                and pregen_radius(side) > pregen.radius_blocks
            )
            session.commit()
        if grow:
            self.pregen.set_radius(server_id, pregen_radius(side))

    def set_rules(self, server_id: str, rules: dict[str, int | bool]) -> None:
        """Saved, then sent if the server is up; else sent as soon as it is ready."""
        checked = {name: fk.valid_rule(name, value) for name, value in rules.items()}
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            if server_id in self._launches.running:
                raise ConflictError("game_launching", "The game is being launched.")
            game.rules = {**game.rules, **checked}
            commands = fk.rule_commands(game.rules, None if game.rules_pending else checked)
            lifecycle = self.lifecycle(session)
            if lifecycle.status(server_id).status is ServerStatus.RUNNING:
                for command in commands:
                    lifecycle.send_internal(server_id, command)
                game.rules_pending = False
            else:
                game.rules_pending = game.rules_pending or bool(checked)
            session.commit()

    def preset(self, server_id: str, name: str) -> None:
        values = fk.PRESETS.get(name)
        if values is None:
            raise RuleViolationError("invalid_preset", "The presets are classique and rapide.")
        self.set_rules(server_id, dict(values))

    def on_rule(self, server_id: str, name: str, value: str) -> None:
        """A rule typed in game and accepted by the plugin (console listener)."""
        self.run_later(lambda: self._keep_rule(server_id, name, value))

    def _keep_rule(self, server_id: str, name: str, value: str) -> None:
        """Keep the app's value in step, so « Préparer » never undoes it. Sends nothing."""
        spec = next((r for r in fk.RULES.values() if r.name.casefold() == name.casefold()), None)
        if spec is None:
            return
        try:
            if spec.kind == "bool":
                if value.casefold() not in ("true", "false"):
                    return
                checked = fk.valid_rule(spec.name, value.casefold() == "true")
            else:
                checked = fk.valid_rule(spec.name, int(value))
            with self._lock, self.database.session() as session:
                game = session.get(FkGame, server_id)
                if game is None:
                    return
                game.rules = {**game.rules, spec.name: checked}
                session.commit()
        except (ValueError, ServiceError):
            return

    def on_ready(self, server_id: str) -> None:
        """The server is up (console listener): send what waited while it was stopped.

        Off the console's thread: sending writes to the console too."""
        self.run_later(lambda: self._title(server_id, set_up=True))
        self.run_later(lambda: self._send_pending(server_id))
        self.run_later(lambda: self._release(server_id))

    def on_join(self, server_id: str, name: str) -> None:
        """A player comes in (console listener)."""
        self.run_later(lambda: self._title(server_id, joined=name))
        self.run_later(lambda: self._guard(server_id, joined=name))

    def _closed(self, server_id: str) -> bool | None:
        """True before a game, False in one, None when neither is sure: the countdown, a pause
        (the plugin holds the players itself), or a save that cannot be read right now."""
        phase = self.live(server_id).phase
        if phase is FkPhase.UNKNOWN:
            return None if (self.layout.server_dir(server_id) / FK_SAVE).exists() else True
        return {FkPhase.WAITING: True, FkPhase.STARTED: False}.get(phase)

    def watch_maps(self) -> None:
        """Protect a map when its game is over, open it when the game starts."""
        runs = self.tracker.runs()
        self._guards = {sid: seen for sid, seen in self._guards.items() if sid in runs}
        for server_id, run in runs.items():
            closed = self._closed(server_id)
            if closed is not None and self._guards.get(server_id) != (run, closed):
                self._guards[server_id] = (run, closed)
                self._guard(server_id)

    def _guard(self, server_id: str, *, joined: str | None = None) -> None:
        """The mode of who just came in, or of everybody."""
        closed = self._closed(server_id)
        if closed is None:
            return
        try:
            with self._lock, self.database.session() as session:
                game = session.get(FkGame, server_id)
                if game is None or not game.guarded:
                    return
                version = game.server.minecraft_version
                if closed:
                    master = (game.game_master or "").casefold()
                    players = [joined] if joined else self.online(server_id) or []
                    commands = [
                        fk_guard.shut(version, name)
                        for name in players
                        if name.casefold() != master and fk.is_player(name)
                    ]
                else:
                    commands = [fk_guard.opened(version)]
                lifecycle = self.lifecycle(session)
                for command in commands:
                    lifecycle.send_internal(server_id, command)
        except ServiceError as exc:  # not running
            logger.debug("Map of server %s left as it is: %s", server_id, exc.code)

    def guard(self, server_id: str, enabled: bool) -> None:
        """Whether the map is protected before the game."""
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            changed, game.guarded = game.guarded != enabled, enabled
            version = game.server.minecraft_version
            session.commit()
            running = self.lifecycle(session).status(server_id).status is ServerStatus.RUNNING
            if changed and running and not enabled and self._closed(server_id):
                self.lifecycle(session).send_internal(server_id, fk_guard.opened(version))
        if changed and running and enabled:
            self._guard(server_id)

    def before_start(self, server_id: str) -> None:
        """The files of the server are free, for a moment."""
        with self.database.session() as session:
            game = session.get(FkGame, server_id)
            if game is None or not fk_titles.legacy(game.server.minecraft_version):
                return
        fk_titles.write_team(self.layout.server_dir(server_id))

    def _title(self, server_id: str, *, set_up: bool = False, joined: str | None = None) -> None:
        """The title of the game master, on a server that runs (ADR 0072)."""
        try:
            with self._lock, self.database.session() as session:
                game = session.get(FkGame, server_id)
                if game is None:
                    return
                master, version = game.game_master, game.server.minecraft_version
                if joined is not None:
                    if master is None or joined.casefold() != master.casefold():
                        return
                    commands = [fk_titles.join(version, joined)]
                else:
                    commands = fk_titles.set_up(version) if set_up else []
                    commands += fk_titles.give(version, self._as_online(server_id, master))
                lifecycle = self.lifecycle(session)
                for command in commands:
                    lifecycle.send_internal(server_id, command)
        except ServiceError as exc:  # not running: its next start will tell it
            logger.debug("No title for the master of server %s: %s", server_id, exc.code)

    def _as_online(self, server_id: str, name: str | None) -> str | None:
        """The game tells « ana » from « Ana »."""
        online = self.online(server_id) or []
        same = (seen for seen in online if name and seen.casefold() == name.casefold())
        return next(same, name)

    def _send_pending(self, server_id: str) -> None:
        try:
            with self._lock, self.database.session() as session:
                game = session.get(FkGame, server_id)
                if game is None or not (game.rewound or game.rules_pending):
                    return
                lifecycle = self.lifecycle(session)
                # The plugin saves nothing after a stopped game: the backup made before
                # the next one tells of the first, and the plugin has just resumed it.
                if game.rewound and self.live(server_id).phase in UNDERWAY:
                    self._send_action(lifecycle, server_id, "stop")
                game.rewound = False
                if game.rules_pending:
                    for command in fk.rule_commands(game.rules):
                        lifecycle.send_internal(server_id, command)
                    game.rules_pending = False
                session.commit()
        except ServiceError as exc:
            logger.warning("Game of server %s not set up: %s", server_id, exc.code)

    # ------------------------------------------------------------------ game

    def _running(self, lifecycle: Lifecycle, server_id: str) -> None:
        status = lifecycle.status(server_id)
        if status.status is not ServerStatus.RUNNING:
            raise ConflictError("server_not_running", "Start the server first.")
        if status.process is not None and status.process.ready_at is None:
            raise ConflictError("server_starting", "Wait for the server to finish starting.")

    def _setup_allowed(self, server_id: str) -> None:
        if server_id in self._launches.running:
            raise ConflictError("game_launching", "A pre-game backup is running.")
        live = self.live(server_id)
        if live.phase in UNDERWAY or live.pending:
            raise ConflictError("game_started", "The game has already started.")

    def prepare(self, server_id: str) -> list[FkStep]:
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, server_id)
            self._setup_allowed(server_id)
            self._no_active_visit(server_id)
            self.stop_visit(server_id)
            teams = [_team(team) for team in game.teams]
            check_teams(game.game_master, teams)
            # The master first needs whitelist access to survey the map. This
            # step sends no base placements. Require the survey for launch.
            fk_maps.check_ready(game, require_centres=False)

            steps: list[FkStep] = []

            def step(label: str, commands: list[str]) -> bool:
                try:
                    for command in commands:
                        lifecycle.send_internal(server_id, command)
                except ServiceError as exc:
                    steps.append(FkStep(label, False, exc.message))
                    return False
                steps.append(FkStep(label, True))
                return True

            step("Langue du plugin en français", [fk.lang_fr()])
            area = fk_maps.shape(game)
            step(f"Bordure de {area.side} blocs", fk.border(area.side, area.x, area.z))
            if game.game_master:
                step(
                    f"{game.game_master} maître du jeu et opérateur",
                    [fk.whitelist_add(game.game_master), fk.op(game.game_master)],
                )
            players = [player for team in teams for player in team.players]
            if players:
                step("Joueurs dans la whitelist", [fk.whitelist_add(p) for p in players])
            # Keeping an existing team preserves its setBase and chest room when
            # the host returns to the player step after the placement tour.
            existing = set(game.prepared_teams)
            obsolete = existing - {team.name for team in teams}
            if obsolete:
                step(
                    "Anciennes équipes retirées",
                    [fk.team_remove(name) for name in sorted(obsolete)],
                )
            assigned = {p.casefold(): team.name for team in teams for p in team.players}
            removed = [
                fk.remove_player(p)
                for p, old in game.sent_roster.items()
                if old not in obsolete and assigned.get(p.casefold()) != old
            ]
            if removed:
                step("Retrait des anciennes affectations", removed)
            created: list[str] = []
            for team in teams:
                commands = [] if team.name in existing else [fk.team_create(team.name)]
                commands.append(fk.team_color(team.name, team.color))
                commands += [fk.add_player(player, team.name) for player in team.players]
                if step(f"Équipe {team.name}", commands):
                    created.append(team.name)
            if game.rules:
                rules = fk.rule_commands(game.rules)
                if step("Règles", rules):
                    game.rules_pending = False
            if game.combat is FkCombat.MODERN_OLD_COMBAT:
                steps.append(self._old_combat(lifecycle, server_id))
            game.sent_setup = _setup(game) if all(step.ok for step in steps) else None
            game.prepared_teams = created
            game.sent_roster = {p: t.name for t in teams if t.name in created for p in t.players}
            session.commit()
            if (master := self._as_online(server_id, game.game_master)) is not None:
                # Just taken out of a team, maybe: the title is back.
                version = game.server.minecraft_version
                lifecycle.send_internal(server_id, fk_titles.join(version, master))
            return steps

    def _old_combat(self, lifecycle: Lifecycle, server_id: str) -> FkStep:
        label = "Combat 1.8 pour tous (OldCombatMechanics)"
        path = self.layout.server_dir(server_id) / OCM_CONFIG
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return FkStep(label, False, "La configuration d'OldCombatMechanics est introuvable.")
        forced = fk.force_old_combat(text)
        try:
            if forced is not None:
                path.write_text(forced, encoding="utf-8")
                lifecycle.send_internal(server_id, fk.ocm_reload())
        except OSError:
            return FkStep(label, False, "La configuration n'a pas pu être écrite.")
        except ServiceError as exc:
            return FkStep(label, False, exc.message)
        return FkStep(label, True)

    @staticmethod
    def _bases(game: FkGame) -> tuple[tuple[str, int, int, int], ...]:
        return tuple((t.name, t.x, t.z, t.radius) for t in map(_team, game.teams))

    def visit(self, sid: str, world: str) -> None:
        with self._lock, self.database.session() as session:
            game = self._game(session, sid)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, sid)
            self._setup_allowed(sid)
            if world != fk_maps.world_name(self.layout.server_dir(sid)):
                raise ConflictError("world_changed", "Refresh the map first.")
            fk_maps.check_ready(game)
            if not game.game_master:
                raise ConflictError("no_game_master", "Choose the game master first.")
            if len(game.teams) < 2 or any(t.get("block") for t in game.teams):
                raise RuleViolationError("fk_visit", "Choose at least two bases without walls.")
            self._no_active_visit(sid)
            events = self._event_session(sid)
            tour = fk_events.Tour(
                game.game_master,
                world,
                self._bases(game),
                time.monotonic(),
                self.tracker.placement(sid),
            )
            self._send_base(sid, game, lifecycle, _team(game.teams[0]))
            events.tour = tour

    def stop_visit(self, sid: str) -> None:
        with self._lock:
            events = self._current(sid)
            if events:
                events.tour = None

    def _next_visit(
        self, sid: str, game: FkGame, lifecycle: Lifecycle, tour: fk_events.Tour, now: float
    ) -> None:
        live = self.live(sid)
        if (
            now - tour.start > 120
            or game.game_master != tour.player
            or tour.bases != self._bases(game)
            or any(t.get("block") for t in game.teams)
            or tour.world != fk_maps.world_name(self.layout.server_dir(sid))
            or live.phase in UNDERWAY
            or live.pending
            or sid in self._launches.running
        ):
            tour.state = "interrupted"
            return
        entry = self.tracker.placement(sid)
        name, _, _, radius = tour.bases[tour.index]
        wanted = fk.set_base_typed(name, radius, None).casefold()
        if not entry or entry == tour.previous or entry[:2] != (tour.player.casefold(), wanted):
            return
        # The log proves the player issued this command, not the plugin's result.
        if tour.index + 1 == len(tour.bases):
            tour.state = "finished"
            return
        fk_maps.check_ready(game)
        self._send_base(sid, game, lifecycle, _team(game.teams[tour.index + 1]))
        tour.index += 1
        tour.previous = entry
        tour.start = now

    def go_to_base(self, server_id: str, team_name: str) -> str:
        """Takes the game master to the team's spot and sends them the clickable
        link; returns the command to type if the link does not show."""
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, server_id)
            self._setup_allowed(server_id)
            fk_maps.check_ready(game)
            team = next((_team(t) for t in game.teams if t["name"] == team_name), None)
            if team is None:
                raise NotFoundError("fk_team_not_found", "This team does not exist.")
            self.stop_visit(server_id)
            return self._send_base(server_id, game, lifecycle, team)

    def _send_base(self, server_id: str, game: FkGame, lifecycle: Lifecycle, team: FkTeam) -> str:
        master = game.game_master
        if master is None:
            raise ConflictError("no_game_master", "Choose the game master first.")
        online = {name.casefold() for name in self.online(server_id) or []}
        if master.casefold() not in online:
            raise ConflictError("game_master_offline", f"{master} is not on the server.")
        command = fk.set_base_typed(team.name, team.radius, team.block)
        version = game.server.minecraft_version
        for line in fk.spread(master, team.x, team.z, version):
            lifecycle.send_internal(server_id, line)
        lifecycle.send_internal(server_id, fk.base_link(master, team.name, team.radius, team.block))
        return command

    def roster(self, sid: str, *, locate: bool) -> fk_watch.FkRoster:
        """Snapshot only while an admin is viewing the live map."""
        with self._lock, self.database.session() as session:
            game = self._game(session, sid)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, sid)
            supported = fk.supports_positions(game.server.minecraft_version)
            names = self.online(sid)
            if names is None:
                return fk_watch.FkRoster(supported, None)
            names = [name for name in names if fk.is_player(name)]
            if not locate or not supported or not names:
                return fk_watch.FkRoster(
                    supported, [fk_watch.FkOnlinePlayer(n, None) for n in names]
                )
            run = self.tracker.run(sid)
            sample, fresh = self.tracker.sample(sid, names)
            if fresh:
                for command in fk_watch.QUERIES:
                    lifecycle.send_internal(sid, command)

        # Release the session and service lock before waiting for console replies.
        points = sample.read()
        if self.tracker.run(sid) is not run:
            raise ConflictError("server_not_running", "The server run ended during the request.")
        return fk_watch.FkRoster(
            supported,
            [fk_watch.FkOnlinePlayer(name, points.get(name.casefold())) for name in names],
        )

    def join_player(self, sid: str, target: str) -> None:
        """Only the saved game master can move. Both names must still be online."""
        with self._lock, self.database.session() as session:
            master = self._game(session, sid).game_master
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, sid)
            if master is None:
                raise ConflictError("no_game_master", "Choose the game master first.")
            fk.valid_player(target)
            online = {
                name.casefold(): name for name in self.online(sid) or [] if fk.is_player(name)
            }
            if master.casefold() not in online:
                raise ConflictError("game_master_offline", "Connect the game master first.")
            if target.casefold() == master.casefold() or target.casefold() not in online:
                raise ConflictError("fk_target_unavailable", "Choose another online player.")
            lifecycle.send_internal(
                sid, fk.join_player(online[master.casefold()], online[target.casefold()])
            )

    def chests(self, sid: str) -> list[fk_chests.LockedChest]:
        with self.database.session() as session:
            self._game(session, sid)
        return self._listed(sid)

    def _listed(self, sid: str) -> list[fk_chests.LockedChest]:
        """The saved chests, with those created or removed in game since the last save.

        A removal hides the saved chests of that name; the tracker already forgot
        the chests made in game before it, so one made again after it stays."""
        directory = self.layout.server_dir(sid)
        removed = self.tracker.removed(sid)
        saved = fk_chests.saved_at(directory)
        chests = [
            c
            for c in fk_chests.load_chests(directory)
            if removed.get(c.name.casefold(), saved) <= saved
        ]
        known = {c.key for c in chests}
        return chests + [
            fk_chests.LockedChest(f"{x}-{y}-{z}", x, y, z, day, seconds, name, "LOCKED")
            for name, x, y, z, day, seconds, at in self.tracker.added(sid)
            if at > saved and f"{x}-{y}-{z}" not in known
        ]

    # ------------------------------------------------------------ lock chests

    def _chest(self, sid: str, key: str, *, editing: bool) -> fk_chests.LockedChest:
        with self._lock, self.database.session() as session:
            game = self._game(session, sid)
            self._running(self.lifecycle(session), sid)
            version = game.server.minecraft_version
        chest = next((c for c in self._listed(sid) if c.key == key), None)
        if chest is None:
            raise NotFoundError("fk_chest_missing", "This lock chest is not in the plugin save.")
        if editing and not fk.supports_chest_edit(version):
            raise ConflictError("fk_chest_version", "Chests can be read from Minecraft 1.17.")
        return chest

    @contextmanager
    def _chest_turn(self, sid: str) -> Iterator[None]:
        with self._lock:
            turn = self._chest_turns.setdefault(sid, threading.Lock())
        if not turn.acquire(blocking=False):
            raise ConflictError("fk_chest_busy", "Another chest request is running.")
        try:
            yield
        finally:
            turn.release()

    def _read_chest(
        self, sid: str, chest: fk_chests.LockedChest
    ) -> list[fk_chests.ChestSlot | None]:
        """Asks the server for the chest's items and waits for its answer, without
        holding the service lock while waiting."""
        x, y, z = chest.x, chest.y, chest.z
        replies = self.tracker.expect(sid, lambda line: fk_chests.answer(line, x, y, z))
        try:
            with self._lock, self.database.session() as session:
                lifecycle = self.lifecycle(session)
                self._running(lifecycle, sid)
                lifecycle.send_internal(sid, fk_chests.read_command(x, y, z))
            try:
                reply = replies.get(timeout=self.chest_timeout)
            except queue.Empty as exc:
                raise ConflictError("fk_chest_timeout", "The server did not answer.") from exc
        finally:
            self.tracker.stop_expecting(sid)
        if reply == "unloaded":
            raise ConflictError("fk_chest_unloaded", "Nobody is near this chest.")
        if reply == "not_container":
            raise ConflictError("fk_chest_missing", "There is no chest at this place.")
        if reply == "":
            return [None] * fk_chests.SLOTS
        try:
            return fk_chests.parse_items(reply)
        except fk_chests.InvalidChestDataError as exc:
            raise ConflictError(
                "fk_chest_unreadable", "The chest content was not understood."
            ) from exc

    def _remember(
        self, sid: str, key: str, slots: list[fk_chests.ChestSlot | None], run: object | None
    ) -> str:
        token = secrets.token_hex(12)
        with self._lock:
            opened = self._opened.setdefault(sid, {})
            opened[token] = (key, slots, run)
            while len(opened) > 32:
                del opened[next(iter(opened))]
        return token

    def open_chest(self, sid: str, key: str) -> fk_chests.ChestContent:
        run = self.tracker.run(sid)
        chest = self._chest(sid, key, editing=True)
        with self._chest_turn(sid):
            slots = self._read_chest(sid, chest)
            return fk_chests.ChestContent(token=self._remember(sid, key, slots, run), slots=slots)

    def save_chest(
        self, sid: str, key: str, content: fk_chests.ChestContent
    ) -> fk_chests.ChestContent:
        """Writes the slots changed since ``open_chest``, unless the chest changed
        in game meanwhile."""
        chest = self._chest(sid, key, editing=True)
        with self._chest_turn(sid):
            with self._lock:
                known = self._opened.get(sid, {}).get(content.token)
            if known is None or known[0] != key or known[2] is not self.tracker.run(sid):
                raise ConflictError("fk_chest_changed", "The chest changed: open it again.")
            before = self._read_chest(sid, chest)
            if before != known[1]:
                raise ConflictError("fk_chest_changed", "The chest changed in game: open it again.")
            if any(
                old != new and ((old and old.protected) or (new and new.protected))
                for old, new in zip(before, content.slots, strict=True)
            ):
                raise ConflictError("fk_chest_protected", "A protected slot cannot be changed.")
            commands = fk_chests.write_commands(chest.x, chest.y, chest.z, before, content.slots)
            # A sequence of console commands can partially succeed. Never replay
            # the same edit, even if the final read times out.
            with self._lock:
                self._opened[sid].pop(content.token)
            if commands:
                with self._lock, self.database.session() as session:
                    lifecycle = self.lifecycle(session)
                    self._running(lifecycle, sid)
                    if self.tracker.run(sid) is not known[2]:
                        raise ConflictError("fk_chest_changed", "The server restarted.")
                    for command in commands:
                        lifecycle.send_internal(sid, command)
            after = self._read_chest(sid, chest)
            if after != content.slots or self.tracker.run(sid) is not known[2]:
                raise ConflictError("fk_chest_unconfirmed", "The chest differs after writing.")
            return fk_chests.ChestContent(
                token=self._remember(sid, key, after, known[2]), slots=after
            )

    def chest_tp(self, sid: str, key: str) -> None:
        chest = self._chest(sid, key, editing=False)
        with self._lock, self.database.session() as session:
            game = self._game(session, sid)
            lifecycle = self.lifecycle(session)
            master = game.game_master
            if master is None:
                raise ConflictError("no_game_master", "Choose the game master first.")
            if master.casefold() not in {p.casefold() for p in self.online(sid) or []}:
                raise ConflictError("game_master_offline", "Connect the game master first.")
            lifecycle.send_internal(sid, fk.teleport(master, chest.x, chest.y, chest.z))

    def spots(self, sid: str) -> tuple[fk_hanami.Spot, ...]:
        """The places prepared for lock chests, on the map shipped with MineControl."""
        with self.database.session() as session:
            self._game(session, sid)
        if not fk_hanami.is_world(fk_maps.world_name(self.layout.server_dir(sid))):
            return ()
        return fk_hanami.plan().spots

    def spot_tp(self, sid: str, index: int) -> None:
        """Takes the game master before a prepared place, looking at it."""
        spots = self.spots(sid)
        if not 0 <= index < len(spots):
            raise NotFoundError("fk_spot_missing", "The active map has no such place.")
        spot = spots[index]
        with self._lock, self.database.session() as session:
            game = self._game(session, sid)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, sid)
            master = game.game_master
            if master is None:
                raise ConflictError("no_game_master", "Choose the game master first.")
            if master.casefold() not in {p.casefold() for p in self.online(sid) or []}:
                raise ConflictError("game_master_offline", "Connect the game master first.")
            feet = (spot.stand_x, spot.stand_y, spot.stand_z)
            chest = (spot.x + 0.5, spot.y + 0.5, spot.z + 0.5)
            lifecycle.send_internal(sid, fk.teleport_facing(master, feet, chest))

    def send_lock(self, sid: str, day: int, seconds: int, name: str) -> None:
        """Sends the game master the clickable « /fk chests add » link."""
        with self._lock, self.database.session() as session:
            game = self._game(session, sid)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, sid)
            master = game.game_master
            if master is None:
                raise ConflictError("no_game_master", "Choose the game master first.")
            if master.casefold() not in {p.casefold() for p in self.online(sid) or []}:
                raise ConflictError("game_master_offline", "Connect the game master first.")
            lifecycle.send_internal(sid, fk.lock_link(master, day, seconds, name))

    def scoreboard(self, server_id: str, tool: fk.Tool, value: str, line: int, color: str) -> None:
        """Edits the plugin's scoreboard from the console, for every player."""
        with self._lock, self.database.session() as session:
            version = self._game(session, server_id).server.minecraft_version
            self._running(self.lifecycle(session), server_id)
            run = self.tracker.run(server_id)
        if tool in ("hud", "reset"):
            if self._ask(server_id, run, fk.board_reset, fk.BOARD_RESET) is None:
                raise ConflictError("fk_scoreboard", "The plugin did not answer.")
            commands = fk.board_model() if tool == "hud" else []
        else:
            commands = [fk.board_edit(tool, value, line, color, version)]
        with self._lock, self.database.session() as session:
            lifecycle = self.lifecycle(session)
            for command in commands:
                lifecycle.send_internal(server_id, command)

    def tool(self, server_id: str, tool: fk.Tool, value: str, line: int, color: str) -> None:
        if tool in fk.BOARD_TOOLS:
            self.scoreboard(server_id, tool, value, line, color)
            return
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, server_id)
            master = game.game_master
            if master is None:
                raise ConflictError("no_game_master", "Choose a game master first.")
            if master.casefold() not in {p.casefold() for p in self.online(server_id) or []}:
                raise ConflictError("game_master_offline", "Connect the game master first.")
            if tool == "crystal" and not any(team["name"] == value for team in game.teams):
                raise NotFoundError("fk_team_not_found", "This team does not exist.")
            if tool in ("crystal", "starter", "chests"):
                self._setup_allowed(server_id)
            lifecycle.send_internal(server_id, fk.tool_link(master, tool, value))

    def _send_action(self, lifecycle: Lifecycle, server_id: str, action: fk.GameAction) -> None:
        # The console listener may receive an immediate answer while writing.
        self.tracker.sent(server_id, action)
        try:
            lifecycle.send_internal(server_id, fk.game(action))
            if action in ("start", "stop"):
                # The plugin asks to type a stop again to confirm it. It says nothing of
                # a start, but refuses the second one: that tells the game runs.
                lifecycle.send_internal(server_id, fk.game(action))
            if action == "start" and (events := self._current(server_id)):
                events.last_day = 0
        except Exception:
            self.tracker.cancel(server_id)
            raise

    def game(self, server_id: str, action: fk.GameAction) -> None:
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, server_id)
            if server_id in self._launches.running:
                raise ConflictError("game_launching", "The game is being launched.")
            if action != "start":
                live = self.live(server_id)
                valid = {
                    # Without an answer to the start, the one to a pause tells the
                    # real state.
                    "pause": live.phase == FkPhase.STARTED or live.pending == "start",
                    "resume": live.phase == FkPhase.PAUSED,
                    "stop": live.phase in UNDERWAY or live.pending == "start",
                }
                if not valid[action] or (
                    live.pending and not (live.pending == "start" and action in ("stop", "pause"))
                ):
                    raise ConflictError(
                        "fk_phase", "Wait for the plugin to confirm the game state."
                    )
                scores = self._scores(game) if action == "stop" else None
                self._send_action(lifecycle, server_id, action)
                current = self._current(server_id)
                if current and action == "stop":
                    current.last_day = None
                if scores:
                    fk_reports.keep(session, server_id, scores, utc_now(), live.day)
                return
            self._setup_allowed(server_id)
            self._no_active_visit(server_id)
            self._check_roster(game)
            run = self.tracker.run(server_id)
            snapshot = self.backups.start(
                game.server,
                BackupKind.MANUAL,
                PREGAME_LABEL,
                status=lambda: lifecycle.status(server_id).status,
                saver=ConsoleSaver(lifecycle.processes),
            )
            with self._lock:
                self._launches.running.add(server_id)
                self._launches.errors.pop(server_id, None)
        self.run_later(lambda: self._launch(server_id, snapshot.job_id, run))

    @staticmethod
    def _check_roster(game: FkGame) -> None:
        teams = [_team(row) for row in game.teams]
        check_teams(game.game_master, teams)
        if len(teams) < 2 or any(not team.players for team in teams):
            raise ConflictError("fk_roster", "Each of at least two teams needs a player.")
        if game.target_teams and (
            len(teams) != game.target_teams
            or sum(len(t.players) for t in teams) > game.expected_players
        ):
            raise ConflictError("fk_roster", "Verify the match format.")
        fk_maps.check_ready(game)
        if _setup_pending(game):
            raise ConflictError("fk_setup_pending", "Send the current setup first.")

    def _launch(self, server_id: str, job_id: str, run: object | None) -> None:
        """Once the backup is made: remember it, then start the game."""
        try:
            job = self.backups.job(server_id)
            while job is not None and job.job_id == job_id and not job.finished:
                time.sleep(_BACKUP_POLL_SECONDS)
                job = self.backups.job(server_id)
            if job is None or job.job_id != job_id:
                raise ConflictError("pregame_backup_failed", "The pre-game backup was superseded.")
            if job.phase is not BackupPhase.DONE or job.backup_id is None:
                code = job.error_code or "pregame_backup_failed"
                raise ConflictError(code, "The backup before the game failed.")
            with self._lock, self.database.session() as session:
                game = self._launchable(session, server_id, run)
                game.pregame_backup_id = job.backup_id
                session.commit()
            self._preload(server_id, run, launch=True)
            with self._lock, self.database.session() as session:
                self._launchable(session, server_id, run)
                if self._closing.is_set():
                    raise ConflictError("fk_run_changed", "MineControl is closing.")
                self._send_action(self.lifecycle(session), server_id, "start")
                if server_id in self._launches.releases:
                    self._launches.releases[server_id] = time.monotonic() + _RELEASE_SECONDS
        except ServiceError as exc:
            logger.warning("Fallen Kingdom game of %s not started: %s", server_id, exc.code)
            with self._lock:
                self._launches.errors[server_id] = exc.code  # shown in French by the app
            self._release(server_id)
        finally:
            with self._lock:
                self._launches.running.discard(server_id)

    def _launchable(self, session: Session, server_id: str, run: object | None) -> FkGame:
        game = self._game(session, server_id)
        self._running(self.lifecycle(session), server_id)
        if self.tracker.run(server_id) is not run or self.live(server_id).phase in UNDERWAY:
            raise ConflictError("fk_run_changed", "Server or game changed meanwhile.")
        self._check_roster(game)
        return game

    # ------------------------------------------------------------ scores (ADR 0068)

    def _scores(self, game: FkGame) -> fk_scores.Scores | None:
        """The running game's: the plugin's last save, then the deaths heard since. A
        game it has not saved starts from its launch, when that was heard."""
        if game.rewound:
            return None
        sid = game.server_id
        falls = self.tracker.falls(sid)
        found = save_text(self.layout.server_dir(sid))
        over = self.tracker.over(sid)
        if found and (over is None or found[1] > over):
            scores = fk_scores.read_scores(*found)
            if scores:
                return fk_scores.after(scores, falls)
        launched = self.tracker.launched(sid)
        if launched is None:
            return None
        teams = [(team.name, team.color, team.players) for team in map(_team, game.teams)]
        others = [*(self.online(sid) or []), *([game.game_master] if game.game_master else [])]
        return fk_scores.unsaved(launched, teams, others, falls)

    def reports(
        self, server_id: str
    ) -> tuple[fk_scores.Scores | None, list[fk_reports.KeptReport]]:
        """The scores of the running game, and those of the finished ones."""
        with self.database.session() as session:
            game = self._game(session, server_id)
            return self._scores(game), fk_reports.listed(session, server_id)

    def on_order(self, server_id: str, at: datetime) -> None:
        """Someone typed the start or the stop of the game (console listener)."""
        self.run_later(lambda: self._ordered(server_id, at))

    def _ordered(self, server_id: str, at: datetime) -> None:
        """The plugin answers the players only, and a player without the right prints
        the same lines. So the plugin is asked whether a game runs: any difference with
        what was known is the effect of the order."""
        try:
            with self._orders:
                with self.database.session() as session:
                    game = session.get(FkGame, server_id)
                    if game is None:
                        return
                    scores = self._scores(game)
                run = self.tracker.run(server_id)
                live = self.live(server_id)
                told = self._ask(server_id, run, game_told, fk.game_question())
                if told == "running" and live.phase not in UNDERWAY:
                    self.tracker.launch(server_id, at)
                    with self._lock:
                        if events := self._current(server_id):
                            events.last_day = 0
                elif told == "none" and live.phase in UNDERWAY:
                    self.tracker.stopped(server_id)
                    if scores:
                        with self.database.session() as session:
                            fk_reports.keep(session, server_id, scores, utc_now(), live.day)
        except ServiceError as exc:
            logger.warning("Game of %s not checked: %s", server_id, exc.code)

    def keep_report(self, server_id: str) -> None:
        """For a server stopped before its game: the plugin saved exact scores then."""
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            if self.lifecycle(session).status(server_id).status is not ServerStatus.STOPPED:
                raise ConflictError("server_running", "Stop the game instead.")
            scores = self._scores(game)
            if scores is None:
                raise ConflictError("fk_no_scores", "The plugin saved no running game.")
            fk_reports.keep(session, server_id, scores, scores.saved_at, scores.day)

    def choose_winner(self, server_id: str, report_id: int, winner: str | None) -> None:
        with self.database.session() as session:
            fk_reports.choose_winner(session, server_id, report_id, winner)

    def announce_report(self, server_id: str, report_id: int) -> None:
        with self._lock, self.database.session() as session:
            report = fk_reports.read(fk_reports.find(session, server_id, report_id))
            lifecycle = self.lifecycle(session)
            self._running(lifecycle, server_id)
            for line in fk_scores.announcement(report.teams, report.winner):
                lifecycle.send_internal(server_id, fk_events.chat(line))

    def delete_report(self, server_id: str, report_id: int) -> None:
        with self.database.session() as session:
            session.delete(fk_reports.find(session, server_id, report_id))
            session.commit()

    # ------------------------------------------------------------ bases loaded ahead

    def _base_areas(self, game: FkGame) -> list[fk_preload.Area]:
        directory = self.layout.server_dir(game.server_id)
        try:
            view = int(read_properties(directory / PROPERTIES_FILE).get("view-distance", "10"))
        except (OSError, ValueError):
            view = 10
        size = fk_preload.radius(view, len(game.teams))
        return [fk_preload.square(x, z, size) for _, x, z, _ in self._bases(game)]

    def _missing(self, server_id: str, areas: list[fk_preload.Area]) -> set[fk_preload.Chunk]:
        directory = self.layout.server_dir(server_id)
        world = fk_maps.world_name(directory)
        wanted = {chunk for area in areas for chunk in fk_preload.chunks(area)}
        run, name, made = self._generated.get(server_id, (None, "", set()))
        if run is not None and run is self.tracker.run(server_id) and name == world:
            wanted -= made
        return fk_preload.missing(directory / world, wanted)

    def _made(self, server_id: str, run: object | None, tile: fk_preload.Area) -> None:
        world = fk_maps.world_name(self.layout.server_dir(server_id))
        known = self._generated.get(server_id)
        if known is None or known[0] is not run or known[1] != world:
            known = self._generated[server_id] = (run, world, set())
        known[2].update(fk_preload.chunks(tile))

    def preload_plan(self, server_id: str) -> FkPreloadPlan:
        """What launching will load, and what the world does not contain yet."""
        with self.database.session() as session:
            game = self._game(session, server_id)
            mode = fk.preload_mode(game.server.minecraft_version)
            areas = self._base_areas(game) if mode != "none" else []
            bases = len(game.teams)
        chunks = {chunk for area in areas for chunk in fk_preload.chunks(area)}
        missing = self._missing(server_id, areas) if areas else set()
        return FkPreloadPlan(mode, bases, len(chunks), len(missing))

    def generate_bases(self, server_id: str) -> None:
        """Creates the terrain around the bases ahead of the game, without starting it."""
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            self._running(self.lifecycle(session), server_id)
            self._setup_allowed(server_id)
            self._no_active_visit(server_id)
            if fk.preload_mode(game.server.minecraft_version) == "none":
                raise ConflictError("fk_preload_version", "This version cannot do it.")
            fk_maps.check_ready(game)
            run = self.tracker.run(server_id)
            self._launches.running.add(server_id)
            self._launches.errors.pop(server_id, None)
        self.run_later(lambda: self._generate(server_id, run))

    def _generate(self, server_id: str, run: object | None) -> None:
        try:
            self._preload(server_id, run, launch=False)
        except ServiceError as exc:
            logger.warning("Bases of %s not generated: %s", server_id, exc.code)
            with self._lock:
                self._launches.errors[server_id] = "fk_generation_failed"
        finally:
            self._release(server_id)
            with self._lock:
                self._launches.running.discard(server_id)

    def skip_preload(self, server_id: str) -> None:
        with self._lock:
            loading = self._launches.preloads.get(server_id)
            if loading is None:
                raise ConflictError("fk_no_preload", "The bases are not being loaded.")
            loading.skip.set()

    def _preload(self, server_id: str, run: object | None, *, launch: bool) -> None:
        """Loads the surroundings of each base, a tile at a time. Without an
        answer to the first question, the server is left alone."""
        with self.database.session() as session:
            game = self._game(session, server_id)
            mode = fk.preload_mode(game.server.minecraft_version)
            if mode == "none":
                return
            areas = self._base_areas(game)
        loading = _Preload(len(areas), launch)
        with self._lock:
            self._launches.preloads[server_id] = loading
        try:
            if mode == "generate":
                self._walk_bases(server_id, run, areas, loading)
                return
            self._release(server_id)  # an earlier launch: never taken for someone else's
            answer = self._ask(server_id, run, fk_preload.listed, "forceload query")
            if answer is None:
                logger.warning("Bases of %s not loaded ahead: no answer", server_id)
                if not launch:
                    raise ConflictError("fk_preload_failed", "The server did not answer.")
                return
            avoid = fk_preload.forced(answer)
            missing = self._missing(server_id, areas)
            self._hold(server_id, areas, avoid)
            for area in areas:
                for tile in self._steps(area, avoid, missing):
                    if loading.skip.is_set() or self._closing.is_set():
                        return
                    began = time.monotonic()
                    if self._ask(server_id, run, fk_preload.added, fk_preload.add(tile)) is None:
                        raise ConflictError("fk_preload_failed", "The server did not answer.")
                    if not missing.isdisjoint(fk_preload.chunks(tile)):
                        self._made(server_id, run, tile)
                    # At least half of the time stays for the game itself.
                    loading.skip.wait(max(self.preload_pause, time.monotonic() - began))
                loading.ready += 1
        finally:
            with self._lock:
                self._launches.preloads.pop(server_id, None)

    def _walk_bases(
        self,
        server_id: str,
        run: object | None,
        areas: list[fk_preload.Area],
        loading: _Preload,
    ) -> None:
        """Versions without forceload: an invisible marker visits the chunks to
        generate. Saved chunks need nothing, these servers load them in the background."""
        missing = self._missing(server_id, areas)
        if not missing:
            return
        directory = self.layout.server_dir(server_id)
        spawn = fk_preload.spawn(directory / fk_maps.world_name(directory))
        if spawn is None:
            raise ConflictError("fk_preload_failed", "The world's spawn is unknown.")

        def summon() -> None:
            commands = (fk_preload.kill(), fk_preload.summon(*spawn))
            if self._ask(server_id, run, fk_preload.summoned, *commands) != "summoned":
                raise ConflictError("fk_preload_failed", "The marker did not appear.")

        summon()
        try:
            for area in areas:
                for tile in fk_preload.tiles(area, fk_preload.GENERATE_SIDE):
                    wanted = sorted(fk_preload.chunks(tile) & missing)
                    if not wanted:
                        continue
                    if loading.skip.is_set() or self._closing.is_set():
                        return
                    began = time.monotonic()
                    commands = [fk_preload.visit(chunk) for chunk in wanted]
                    for attempt in range(2):
                        answer = self._ask(server_id, run, fk_preload.visited(wanted), *commands)
                        if answer == "done":
                            break
                        if answer is None or attempt:
                            raise ConflictError("fk_preload_failed", "The server did not answer.")
                        summon()  # its chunk was unloaded meanwhile
                    self._made(server_id, run, tile)
                    loading.skip.wait(max(self.preload_pause, time.monotonic() - began))
                loading.ready += 1
        finally:
            with suppress(ServiceError), self._lock, self.database.session() as session:
                self.lifecycle(session).send_internal(server_id, fk_preload.kill())

    @staticmethod
    def _steps(
        area: fk_preload.Area, avoid: set[fk_preload.Chunk], missing: set[fk_preload.Chunk]
    ) -> Iterator[fk_preload.Area]:
        for tile in fk_preload.tiles(area, fk_preload.LOAD_SIDE, avoid):
            if missing.isdisjoint(fk_preload.chunks(tile)):
                yield tile
            else:
                yield from fk_preload.tiles(tile, fk_preload.GENERATE_SIDE)

    def _ask(
        self,
        server_id: str,
        run: object | None,
        match: Callable[[str], str | None],
        *commands: str,
    ) -> str | None:
        """Sends commands and waits for their answer; None when it never comes."""
        with self._lock:
            turn = self._chest_turns.setdefault(server_id, threading.Lock())
        if not turn.acquire(timeout=self.preload_timeout):
            return None
        try:
            replies = self.tracker.expect(server_id, match)
            with self._lock, self.database.session() as session:
                lifecycle = self.lifecycle(session)
                self._running(lifecycle, server_id)
                if self.tracker.run(server_id) is not run or self._closing.is_set():
                    raise ConflictError("fk_run_changed", "The server restarted.")
                for command in commands:
                    lifecycle.send_internal(server_id, command)
            return replies.get(timeout=self.preload_timeout)
        except queue.Empty:
            return None
        finally:
            self.tracker.stop_expecting(server_id)
            turn.release()

    def _hold(
        self, server_id: str, areas: list[fk_preload.Area], avoid: set[fk_preload.Chunk]
    ) -> None:
        """Written before the first command: the world remembers forced chunks, so
        they must be released even after a crash."""
        kept = [
            list(tile)
            for area in areas
            for tile in fk_preload.tiles(area, fk_preload.RELEASE_SIDE, avoid)
        ]
        with self._lock, self.database.session() as session:
            game = self._game(session, server_id)
            world = fk_maps.world_name(self.layout.server_dir(server_id))
            game.preloaded = {**game.preloaded, world: kept}
            session.commit()
            self._launches.releases[server_id] = float("inf")  # until the game starts

    def release_due(self, now: float) -> None:
        with self._lock:
            due = [sid for sid, at in self._launches.releases.items() if at <= now]
        for server_id in due:
            self._release(server_id)

    def _release(self, server_id: str) -> None:
        """Gives back the areas of the active world. If the server is stopped they
        stay noted, and are released when it is ready again."""
        try:
            with self._lock, self.database.session() as session:
                self._launches.releases.pop(server_id, None)
                game = session.get(FkGame, server_id)
                if game is None or not game.preloaded:
                    return
                world = fk_maps.world_name(self.layout.server_dir(server_id))
                lifecycle = self.lifecycle(session)
                for x1, z1, x2, z2 in game.preloaded.get(world, []):
                    lifecycle.send_internal(server_id, fk_preload.remove((x1, z1, x2, z2)))
                game.preloaded = {w: a for w, a in game.preloaded.items() if w != world}
                session.commit()
        except ServiceError as exc:
            logger.warning("Bases of %s not released yet: %s", server_id, exc.code)

    def close_preloads(self) -> None:
        """MineControl is closing: release while the servers still run."""
        with self._lock:
            self._closing.set()
            waiting = list(self._launches.releases)
        for server_id in waiting:
            self._release(server_id)

    def replay(self, server_id: str, confirm: str) -> None:
        """Destructive: the server's folder goes back to the backup made before the game."""
        with self.database.session() as session:
            game = self._game(session, server_id)
            server = game.server
            if confirm.strip().casefold() != server.name.casefold():
                raise RuleViolationError(
                    "confirmation_mismatch", "Type the server name to confirm."
                )
            lifecycle = self.lifecycle(session)
            if lifecycle.status(server_id).status is not ServerStatus.STOPPED:
                raise ConflictError("server_running", "Stop the server first.")
            if game.pregame_backup_id is None:
                raise ConflictError("no_pregame_backup", "No backup was made before a game.")
            backup = BackupService(session).get(server_id, game.pregame_backup_id)
            if scores := self._scores(game):  # the restore erases them
                fk_reports.keep(session, server_id, scores, scores.saved_at, scores.day)
            self.backups.restore(
                server,
                backup,
                confirm_name=confirm,
                status=lambda: lifecycle.status(server_id).status,
            )


def _with_manual(team: FkTeam, spot: tuple[int, int]) -> FkTeam:
    return replace(team, manual=(team.x, team.z) != spot)


def _moved(team: FkTeam, spot: tuple[int, int]) -> FkTeam:
    return replace(team, x=spot[0], z=spot[1])


def _replace_players(team: FkTeam, players: tuple[str, ...]) -> FkTeam:
    return replace(team, players=players)
