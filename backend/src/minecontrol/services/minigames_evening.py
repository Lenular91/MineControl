"""An evening on a minigames server: the next game, the players, the scores (ADR 0054).

The orders are functions of MineControl's data pack, run from the console. The
scores come from the console too (``minigames_tracker``); each finished round is
kept in the database, and a new evening only moves the date they are added from. The
rankings are kept up to date by ``minigames_scores``.

The best times of the races are the game's own: it is asked for them at each start and
after each race, and they are kept here with the name of who holds them (ADR 0095).

The lobby shows the rankings too: the evening on its square, all the rounds in its
pagoda. The game knows neither, so it is told both at each start and after each round.
"""

import json
import logging
import re
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import EventLevel, MinigameRound, Server
from minecontrol.db.types import utc_now
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
)
from minecontrol.services.events import EventService
from minecontrol.services.file_manager import FileManager
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.minigames import (
    Minigame,
    Race,
    current_datapack,
    installed_revision,
    minigames_bundle,
    remove_plugins,
    update_minigames,
)
from minecontrol.services.minigames_scores import PlayedRound, ScoreBook, Standing
from minecontrol.services.minigames_tracker import (
    GamePhase,
    GameState,
    MinigamesTracker,
    RaceRecord,
    RoundResult,
)
from minecontrol.services.performance_mods import PerformanceMod, PerformanceResult, addon_rows
from minecontrol.services.player_lists import read_player_lists
from minecontrol.services.servers import ServerService

logger = logging.getLogger(__name__)

ANNOUNCED = 5
SHOWN_IN_LOBBY = 10  # the lines of its boards
_MEDALS = {1: "gold", 2: "gray", 3: "#cd7f32"}


@dataclass(frozen=True, slots=True)
class EveningGame:
    game: Minigame
    ready: bool  # the installed files know how to send everyone there
    state: GameState


@dataclass(frozen=True, slots=True)
class EveningView:
    games: list[EveningGame]
    online: list[str] | None  # None: not known
    standings: list[Standing]
    rounds: list[PlayedRound]  # newest first
    round_count: int
    all_time_standings: list[Standing]  # every evening since the first round
    all_time_round_count: int
    records: list[tuple[Race, RaceRecord | None]] | None  # None: older files, which tell nothing
    started_at: datetime | None
    update_available: bool
    points_paused: bool  # the arenas of the server cannot be read: no round counts
    founder: str | None  # with a title before their name (ADR 0072), like the admins
    admins: list[str]
    titles_ready: bool  # the installed files know them
    known_players: list[str]


def _in_thread(task: Callable[[], None]) -> None:
    threading.Thread(target=task, name="minigames", daemon=True).start()


class MinigamesEvening:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        lifecycle: Callable[[Session], Lifecycle],
        tracker: MinigamesTracker,
        online: Callable[[str], list[str] | None],
        now: Callable[[], datetime] = utc_now,
        run_later: Callable[[Callable[[], None]], None] = _in_thread,
    ) -> None:
        self.database = database
        self.layout = layout
        self.lifecycle = lifecycle
        self.tracker = tracker
        self.online = online
        self.now = now
        self.run_later = run_later
        self.book = ScoreBook(database)
        self._sending = threading.Lock()
        self._waiting: list[tuple[Callable[[str], None], str]] = []  # what the game is to be told
        self._telling = False
        self._queue = threading.Lock()
        tracker.on_round = self.record
        tracker.on_records = self.keep_records
        tracker.on_empty = self._race_over

    # ------------------------------------------------------------------ scores

    def record(self, server_id: str, game: str, results: list[RoundResult]) -> None:
        """Called from the console's thread: a failure must not stop the console."""
        try:
            with self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None or not server.minigames:
                    return
                session.add(
                    MinigameRound(
                        server_id=server_id,
                        game=game,
                        ended_at=self.now(),
                        results=[
                            {"name": r.name, "place": r.place, "points": r.points} for r in results
                        ],
                    )
                )
                session.commit()
            self._soon(self._show, server_id)
        except Exception:
            logger.exception("A minigame round of server %s was not saved", server_id)

    def keep_records(self, server_id: str, records: dict[str, RaceRecord]) -> None:
        """Called from the console's thread too. The answer tells all of them each time."""
        try:
            races = {race.id for race in minigames_bundle().races}
            held = {
                arena: [record.name, record.ticks]
                for arena, record in records.items()
                if arena in races
            }
            with self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None or not server.minigames or server.race_records == held:
                    return
                server.race_records = held
                session.commit()
        except Exception:
            logger.exception("The records of server %s were not saved", server_id)

    def new_evening(self, server_id: str) -> None:
        """Back to zero; the older rounds stay in the database."""
        with self.database.session() as session:
            self._server(session, server_id).evening_started_at = self.now()
            session.commit()
        self._soon(self._show, server_id)

    def view(self, server_id: str) -> EveningView:
        with self.database.session() as session:
            server = self._server(session, server_id)
            founder, admins = server.founder, list(server.admins)
            held = dict(server.race_records)
            running = self.lifecycle(session).status(server_id).status is ServerStatus.RUNNING
        scores = self.book.scores(server_id)
        pack = self._datapack(server_id)
        ready = _ready(pack)
        online = self.online(server_id) if running else []
        tonight = dict.fromkeys(row.name.casefold() for row in scores.evening)
        known = self._known(server_id, online, [scores.names[key] for key in tonight])
        live = self.tracker.state(server_id)
        return EveningView(
            games=[
                EveningGame(game, game.id in ready, _present(live.get(game.id), online))
                for game in minigames_bundle().by_category()
            ],
            online=online,
            standings=scores.evening,
            rounds=scores.last_rounds,
            round_count=scores.evening_count,
            all_time_standings=scores.all_time,
            all_time_round_count=scores.all_time_count,
            records=[
                (race, RaceRecord(*held[race.id]) if race.id in held else None)
                for race in minigames_bundle().races
            ]
            if (pack / _RECORDS).is_file()
            else None,
            started_at=scores.started_at,
            update_available=installed_revision(pack) < minigames_bundle().revision,
            points_paused=self.tracker.uncounted(server_id),
            founder=founder,
            admins=admins,
            titles_ready=(pack / _TITLES).is_file(),
            known_players=known,
        )

    def playing(self, server_id: str) -> list[str]:
        """The names of the games being played, or about to be."""
        live, online = self.tracker.state(server_id), self.online(server_id)
        busy = (GamePhase.COUNTDOWN, GamePhase.PLAYING)
        return [
            game.name
            for game in minigames_bundle().by_category()
            if _present(live.get(game.id), online).phase in busy
        ]

    # ------------------------------------------------------------------ lobby

    def on_ready(self, server_id: str) -> None:
        """A server takes commands (its console's thread): the lobby gets what it shows."""
        self._soon(self._show, server_id)
        self._soon(self._tell_titles, server_id)
        self._soon(self._tell_profiles, server_id)
        self._soon(self._ask_records, server_id)

    def _soon(self, task: Callable[[str], None], server_id: str) -> None:
        """In one thread, that ends when nothing is left to tell. What already waits is
        not asked twice: it reads the rankings when its turn comes."""
        with self._queue:
            if (task, server_id) not in self._waiting:
                self._waiting.append((task, server_id))
            if self._telling:
                return
            self._telling = True
        try:
            self.run_later(self._tell)
        except BaseException:
            with self._queue:
                self._telling = False
            raise

    def _tell(self) -> None:
        while True:
            with self._queue:
                if not self._waiting:
                    self._telling = False
                    return
                task, server_id = self._waiting.pop(0)
            try:
                task(server_id)
            except Exception:  # the next ones must still be told
                logger.exception("Server %s was not told something", server_id)

    def _show(self, server_id: str) -> None:
        """Computed and sent under the same lock: an older ranking never comes last."""
        try:
            with self._sending, self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None or not server.minigames:
                    return
                if not (self._datapack(server_id) / _BOARDS).is_file():
                    return  # an older lobby
                scores = self.book.scores(server_id)
                boards = {"soiree": _board(scores.evening), "general": _board(scores.all_time)}
                self.lifecycle(session).send_internal(
                    server_id,
                    "function minijeux:classement/maj " + json.dumps(boards, ensure_ascii=False),
                )
        except ServiceError as exc:  # not running: it will be told at its next start
            logger.debug("No ranking for the lobby of server %s: %s", server_id, exc.code)
        except Exception:
            logger.exception("The lobby of server %s was not told its ranking", server_id)

    def _race_over(self, server_id: str, game: str) -> None:
        if game in {race.game for race in minigames_bundle().races}:
            self._soon(self._ask_records, server_id)

    def _ask_records(self, server_id: str) -> None:
        """The answer comes by the console (``keep_records``)."""
        try:
            with self._sending, self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None or not server.minigames:
                    return
                if not (self._datapack(server_id) / _RECORDS).is_file():
                    return  # an older lobby
                lifecycle = self.lifecycle(session)
                lifecycle.send_internal(server_id, "function minijeux:records/reprend")
                lifecycle.send_internal(server_id, "data get storage minijeux:records")
        except ServiceError as exc:  # not running: it will be asked at its next start
            logger.debug("No record from server %s: %s", server_id, exc.code)
        except Exception:
            logger.exception("Server %s was not asked for its records", server_id)

    # ------------------------------------------------------------------ titles

    def set_titles(self, server_id: str, founder: str | None, admins: Sequence[str]) -> None:
        """Kept, then told to the game now or at its next start. One title each."""
        online = self.online(server_id)
        with self.database.session() as session:
            server = self._server(session, server_id)
            names = self.book.scores(server_id).names
            known = {
                name.casefold(): name for name in self._known(server_id, online, names.values())
            }
            named = {name.casefold(): known.get(name.casefold(), name) for name in admins}
            if founder is not None:
                named.pop(founder.casefold(), None)
                founder = known.get(founder.casefold(), founder)
            server.founder, server.admins = founder, list(named.values())
            session.commit()
        self._soon(self._tell_titles, server_id)

    def _tell_titles(self, server_id: str) -> None:
        try:
            with self._sending, self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None or not server.minigames:
                    return
                if not (self._datapack(server_id) / _TITLES).is_file():
                    return  # an older lobby
                founders = [server.founder] if server.founder else []
                players = [
                    {"nom": name, "rang": rank}
                    for rank, names in enumerate((founders, server.admins), 1)
                    for name in names
                ]
                self.lifecycle(session).send_internal(
                    server_id, "function minijeux:titres/maj " + json.dumps({"joueurs": players})
                )
        except ServiceError as exc:  # not running: it will be told at its next start
            logger.debug("No title for the lobby of server %s: %s", server_id, exc.code)
        except Exception:
            logger.exception("The game of server %s was not told its titles", server_id)

    # ------------------------------------------------------------------ profiles

    def _tell_profiles(self, server_id: str) -> None:
        """The game counts what each player does (ADR 0079); the rounds kept here are older.
        It never goes down, so the same numbers may be told at every start."""
        try:
            with self._sending, self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None or not server.minigames:
                    return
                if not (self._datapack(server_id) / _PROFILES).is_file():
                    return  # an older lobby
                played = self.book.games_played(server_id)
                lifecycle = self.lifecycle(session)
                for values in _older_rounds(played, [game.id for game in minigames_bundle().games]):
                    lifecycle.send_internal(
                        server_id, "function minijeux:profil/importe " + json.dumps(values)
                    )
        except ServiceError as exc:  # not running: it will be told at its next start
            logger.debug("No profile for the lobby of server %s: %s", server_id, exc.code)
        except Exception:
            logger.exception("The game of server %s was not told its older rounds", server_id)

    def _known(self, server_id: str, online: list[str] | None, played: Iterable[str]) -> list[str]:
        """Names as the game writes them: who is there, who played, who is on a list."""
        lists = read_player_lists(self.layout.server_dir(server_id))
        names = [
            *(online or []),
            *played,
            *(entry.name for entry in lists.whitelist),
            *(entry.name for entry in lists.operators),
        ]
        first: dict[str, str] = {}
        for name in names:
            first.setdefault(name.casefold(), name)
        return [first[key] for key in sorted(first)]

    # ------------------------------------------------------------------ orders

    def send(self, server_id: str, game_id: str) -> None:
        """Everyone goes to that game; whoever waits or watches elsewhere leaves it."""
        if game_id not in {game.id for game in minigames_bundle().games}:
            raise RuleViolationError("unknown_minigame", "This game does not exist.")
        with self._sending, self.database.session() as session:
            lifecycle = self._running(session, server_id)
            if not _knows(self._datapack(server_id), game_id):
                raise _update_needed()
            online = self.online(server_id)
            if online is not None and not online:
                raise ConflictError("nobody_online", "Nobody is on the server.")
            for state in self.tracker.state(server_id).values():
                if state.phase in (GamePhase.PLAYING, GamePhase.ENDED):
                    raise ConflictError("minigame_running", "Wait for the end of the round.")
            lifecycle.send_internal(server_id, f"function minijeux:soiree/aller_{game_id}")

    def recall(self, server_id: str) -> None:
        """Everyone back to the lobby; a round cut short does not count."""
        with self._sending, self.database.session() as session:
            lifecycle = self._running(session, server_id)
            if not (self._datapack(server_id) / _FUNCTIONS / "rappel.mcfunction").is_file():
                raise _update_needed()
            lifecycle.send_internal(server_id, "function minijeux:soiree/rappel")

    def announce(self, server_id: str) -> None:
        """The ranking of the evening in the chat."""
        with self._sending, self.database.session() as session:
            lifecycle = self._running(session, server_id)
            ranking = self.book.scores(server_id).evening
            if not ranking:
                raise ConflictError("no_scores", "No round has been played yet.")
            for command in announcement(ranking):
                lifecycle.send_internal(server_id, command)

    # ------------------------------------------------------------------ update

    def update(
        self,
        server_id: str,
        files: FileManager,
        install: Callable[[Path, Sequence[PerformanceMod]], PerformanceResult],
    ) -> None:
        """The minigames' files of this MineControl version, on a stopped server.

        A plugin the server was never given is installed first; it goes away again
        if the rest cannot be put in place."""
        with self.database.session() as session:
            jars = {
                plugin.project_id: plugin.file_name
                for plugin in self._server(session, server_id).installed_plugins
            }
        with files.guard(server_id, "plugins") as (server, directory):
            if files.lifecycle.status(server_id).status is not ServerStatus.STOPPED:
                raise ConflictError("server_running", "Stop the server first.")
            new = [p for p in minigames_bundle().plugins if p.project_id not in jars]
            added = install(directory, new) if new else PerformanceResult()
            jars |= {item.project_id: item.file_name for item in added.installed}
            try:
                update_minigames(directory, jars)
            except BaseException:
                remove_plugins(directory, added)
                raise
            session = files.servers.session
            session.add_all(addon_rows(server_id, added))
            EventService(session).record(
                EventLevel.INFO, "minigames.updated", "Mini-jeux mis à jour", server
            )
            session.commit()

    # ------------------------------------------------------------------ helpers

    def _server(self, session: Session, server_id: str) -> Server:
        server = ServerService(session, system_memory_mb=0).get(server_id)
        if not server.minigames:
            raise NotFoundError("not_minigames", "This server was not made for minigames.")
        return server

    def _running(self, session: Session, server_id: str) -> Lifecycle:
        self._server(session, server_id)
        lifecycle = self.lifecycle(session)
        status = lifecycle.status(server_id)
        if status.status is not ServerStatus.RUNNING:
            raise ConflictError("server_not_running", "Start the server first.")
        if status.process is not None and status.process.ready_at is None:
            raise ConflictError("server_starting", "Wait for the server to finish starting.")
        return lifecycle

    def _datapack(self, server_id: str) -> Path:
        return current_datapack(self.layout.server_dir(server_id))


_FUNCTIONS = Path("data/minijeux/function/soiree")
_BOARDS = Path("data/minijeux/function/classement/maj.mcfunction")
_TITLES = Path("data/minijeux/function/titres/maj.mcfunction")
_PROFILES = Path("data/minijeux/function/profil/importe.mcfunction")
_RECORDS = Path("data/minijeux/function/records/reprend.mcfunction")
_NAME = re.compile(r"[A-Za-z0-9_]{1,16}")


def _knows(pack: Path, game_id: str) -> bool:
    return (pack / _FUNCTIONS / f"aller_{game_id}.mcfunction").is_file()


def _ready(pack: Path) -> set[str]:
    """The games the installed files know how to send everyone to, in one look."""
    try:
        names = [path.name for path in (pack / _FUNCTIONS).iterdir()]
    except OSError:
        return set()
    return {
        name.removeprefix("aller_").removesuffix(".mcfunction")
        for name in names
        if name.startswith("aller_") and name.endswith(".mcfunction")
    }


def _older_rounds(
    played: Mapping[tuple[str, str], tuple[int, int]], games: list[str]
) -> list[dict[str, str | int]]:
    """For each player: how many rounds (p) and wins (v) of each game."""
    known = sorted({name for name, _ in played if _NAME.fullmatch(name)})
    return [
        {
            "nom": name,
            **{
                f"{game}_{key}": number
                for game in games
                for key, number in zip("pv", played.get((name, game), (0, 0)), strict=True)
            },
        }
        for name in known
    ]


def _update_needed() -> ConflictError:
    return ConflictError("minigames_update_needed", "Update the minigames of this server first.")


def _present(state: GameState | None, online: list[str] | None) -> GameState:
    """Without the players who left the server; an empty game is waiting."""
    if state is None:
        return GameState(GamePhase.WAITING, [], [])
    if online is None:
        return state
    here = {name.casefold() for name in online}
    players = [name for name in state.players if name.casefold() in here]
    watching = [name for name in state.watching if name.casefold() in here]
    phase = state.phase if players or watching else GamePhase.WAITING
    return GameState(phase, players, watching)


def _board(ranking: list[Standing]) -> list[dict[str, str | int]]:
    """What the lobby writes of a ranking: whoever has a point, the best first."""
    return [
        {"rang": row.place, "nom": row.name, "points": _points(row)}
        for row in ranking[:SHOWN_IN_LOBBY]
        if row.points
    ]


def _points(row: Standing) -> str:
    return f"{row.points} point{'s' if row.points > 1 else ''}"


def announcement(ranking: list[Standing]) -> list[str]:
    """One tellraw per line; every text goes through JSON, never as typed."""
    title = [{"text": "Classement de la soirée", "color": "#ff9ecf", "bold": True}]
    lines: list[list[dict[str, str | bool]]] = [title]  # type: ignore[list-item]
    for row in ranking[:ANNOUNCED]:
        lines.append(
            [
                {"text": f" {row.place}. ", "color": _MEDALS.get(row.place, "dark_gray")},
                {"text": row.name, "color": "white"},
                {"text": f"  {_points(row)}", "color": "gray"},
            ]
        )
    return ["minecraft:tellraw @a " + json.dumps(["", *line], ensure_ascii=False) for line in lines]
