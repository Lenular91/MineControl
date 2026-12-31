"""What happens in the minigames, read from the server's console (ADR 0054).

MineControl's data pack and the arenas' settings print three kinds of lines:

- « Running function minijeux:phase/spleef_2 »: a game changes phase;
- « Bob has 2 [mj_lieu] »: where Bob is (0 the lobby, 1 the first game, 2 the
  second, 1001 the balcony of the first, 101 before ADR 0101). A game can have
  several rooms, each with a number of its own after those of the games, and its
  own phases. The numbers are those of the server's files, which may be older than
  this version of MineControl. As long as they cannot be read, no round counts
  (ADR 0099), and a number that none of them has is nowhere: it is never guessed;
- « Bob has 3 [mj_rang] »: Bob left the round, three players were still in
  (1: won, 100: still in when the time was up, 0: nothing to count). In a race
  it is the place at the finish, 101 for whoever did not get there.

The answer to « data get storage minijeux:records » tells who holds the record of
each race (ADR 0095): ``{jump: {nom: "Bob", temps: 1853}}``, in twentieths of a second.

A chat message never starts with those words: a player's name comes first,
between brackets, and the whole line must match.
"""

import logging
import re
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

logger = logging.getLogger(__name__)

_LINE = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): (?:"
    r"Running function minijeux:phase/(?P<game>[a-z0-9_]{1,32})_(?P<phase>[0-3])"
    r"|(?P<name>[A-Za-z0-9_]{3,16}) has (?P<value>[0-9]{1,4}) \[mj_(?P<kind>rang|lieu)\])$",
    re.ASCII,
)
_HOLDER = (
    r"""(?:nom: "[A-Za-z0-9_]{1,16}", temps: \d{1,9}|temps: \d{1,9}, nom: "[A-Za-z0-9_]{1,16}")"""
)
_RECORD = r"[a-z0-9_]{1,32}: \{" + _HOLDER + r"\}"
_RECORDS = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): "
    r"Storage minijeux:records has the following contents: "
    rf"\{{(?P<all>(?:{_RECORD}(?:, {_RECORD})*)?)\}}$",
    re.ASCII,
)
_ONE_RECORD = re.compile(r"(\w+): \{([^}]*)\}", re.ASCII)
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
BALCONY = 1000  # added to the number of an arena for who watches (ADR 0101)
OLD_BALCONY = 100  # before that: a server then had 99 arenas at most
STILL_IN = 100  # rank of whoever was still in when the time was up
NOT_ARRIVED = 101  # rank of whoever did not finish a race
END_SECONDS = 8.0  # the winner's screen lasts five seconds
POINTS = {1: 3, 2: 2, 3: 1}
RETRY_SECONDS = 10.0  # before the numbers of a server are looked for again


class GamePhase(StrEnum):
    WAITING = "waiting"
    COUNTDOWN = "countdown"
    PLAYING = "playing"
    ENDED = "ended"  # the winner is shown


_PHASES = (GamePhase.WAITING, GamePhase.COUNTDOWN, GamePhase.PLAYING, GamePhase.ENDED)
# What a game with several rooms says of itself: what its busiest room does
_BUSIEST = (GamePhase.PLAYING, GamePhase.COUNTDOWN, GamePhase.ENDED, GamePhase.WAITING)


@dataclass(frozen=True, slots=True)
class Arenas:
    """All those of a server, and what the numbers of its console mean."""

    rooms: tuple[tuple[str, str], ...]  # (id, game), in the order of their numbers
    balcony: int = BALCONY


@dataclass(frozen=True, slots=True)
class RoundResult:
    name: str
    place: int
    points: int


@dataclass(frozen=True, slots=True)
class GameState:
    phase: GamePhase
    players: list[str]
    watching: list[str]


@dataclass(frozen=True, slots=True)
class RaceRecord:
    name: str
    ticks: int


def read_records(line: str) -> dict[str, RaceRecord] | None:
    """Those of each arena; None: the line is about something else."""
    match = _RECORDS.fullmatch(line)
    if match is None:
        return None
    found = {}
    for arena, values in _ONE_RECORD.findall(match["all"]):
        held = dict(value.split(": ") for value in values.split(", "))
        found[arena] = RaceRecord(held["nom"].strip('"'), int(held["temps"]))
    return found


def score(ranks: dict[str, int]) -> list[RoundResult]:
    """3, 2 and 1 points for the first three, as long as they beat someone.
    Time up: one point for each player still in. Not at the finish of a race: last, no
    point. No winner: nothing to count."""
    still_in = [name for name, rank in ranks.items() if rank == STILL_IN]
    if len(ranks) < 2 or not (still_in or 1 in ranks.values()):
        return []

    arrived = sum(rank != NOT_ARRIVED for rank in ranks.values())

    def result(name: str, rank: int) -> RoundResult:
        if still_in:
            return RoundResult(name, *((1, 1) if rank == STILL_IN else (rank, 0)))
        if rank == NOT_ARRIVED:
            return RoundResult(name, arrived + 1, 0)
        return RoundResult(name, rank, POINTS.get(rank, 0) if rank < len(ranks) else 0)

    results = [result(name, rank) for name, rank in ranks.items()]
    return sorted(results, key=lambda item: (item.place, item.name.casefold()))


_Finished = tuple[str, list[RoundResult]]  # the game, and nothing when it does not count


@dataclass
class _Game:
    phase: GamePhase = GamePhase.WAITING
    since: float = 0.0
    ranks: dict[str, int] = field(default_factory=dict)
    whole: bool = True  # False: some of its ranks may have been missed


@dataclass
class _Run:
    known: bool = False  # what the numbers of its files mean
    tried: float = 0.0
    rooms: tuple[str, ...] = ()  # in the order of their numbers
    balcony: int = BALCONY
    game_of: dict[str, str] = field(default_factory=dict)
    games: dict[str, _Game] = field(default_factory=dict)  # one for each room
    phases: dict[str, tuple[GamePhase, float]] = field(default_factory=dict)  # not known yet
    places: dict[str, int] = field(default_factory=dict)


def _arena(run: _Run, place: int) -> int:
    """The number of the arena somebody is in, or watches from its balcony. 0: none has it."""
    number = place - run.balcony if place > run.balcony else place
    return number if number <= len(run.rooms) else 0


def _ignore(_server_id: str, _game: str, _results: list[RoundResult]) -> None:
    """Until the service listens."""


def _nobody(_server_id: str, _value: object) -> None:
    """Until the service listens."""


class MinigamesTracker:
    """A console listener; ``on_round`` is called once per finished round."""

    def __init__(
        self,
        games: Sequence[str],
        rooms: Sequence[tuple[str, str]] = (),
        clock: Callable[[], float] = time.monotonic,
        installed: Callable[[str], Arenas | None] | None = None,
    ) -> None:
        """rooms: the other arenas of some games, as (id, game). installed: all the arenas
        of a server's own files; it answers None when they
        cannot be read. Without it, every server has the numbers of this version."""
        self.games = tuple(games)
        self.arenas = Arenas((*((game, game) for game in games), *rooms))
        self.installed = installed or (lambda _server_id: self.arenas)
        self.clock = clock
        self.on_round: Callable[[str, str, list[RoundResult]], None] = _ignore
        self.on_empty: Callable[[str, str], None] = _nobody  # the last player left a game
        self.on_records: Callable[[str, dict[str, RaceRecord]], None] = _nobody
        self._lock = threading.Lock()
        self._runs: dict[str, _Run] = {}

    def begin(self, server_id: str) -> None:
        with self._lock:
            self._runs.pop(server_id, None)  # its files may have been updated

    def line(self, server_id: str, text: str) -> None:
        if "minijeux:records" in text:
            records = read_records(_ANSI.sub("", text))
            if records is not None:
                self.on_records(server_id, records)
            return
        if "minijeux:phase/" not in text and "[mj_" not in text:
            return
        match = _LINE.fullmatch(_ANSI.sub("", text))
        if match is None:
            return
        left: list[_Finished] = []
        with self._lock:
            run = self._runs.get(server_id)
            if run is None:
                run = self._runs[server_id] = _Run()
                self._read_numbers(run, server_id, first=True)
            elif not run.known and self.clock() - run.tried >= RETRY_SECONDS:
                self._read_numbers(run, server_id)
            if match["game"] is not None:
                finished = self._phase(run, match["game"], int(match["phase"]))
            elif match["kind"] == "rang":
                finished = []
                self._rank(run, match["name"], int(match["value"]))
            else:
                finished = left = self._place(run, match["name"], int(match["value"]))
        self._tell(server_id, finished)
        for game, _ in left:
            self.on_empty(server_id, game)

    def end(self, server_id: str) -> None:
        with self._lock:
            run = self._runs.pop(server_id, None)
            finished = [] if run is None else [self._close(run, game) for game in run.games]
        self._tell(server_id, finished)

    def state(self, server_id: str) -> dict[str, GameState]:
        """Each game's phase and players, all its rooms together. Not known: nobody plays."""
        with self._lock:
            run = self._runs.get(server_id)
            if run is None:  # nobody has played yet
                return {game: GameState(GamePhase.WAITING, [], []) for game in self.games}
            return {game: self._game(run, game) for game in self.games}

    def uncounted(self, server_id: str) -> bool:
        """People play, but nobody knows which game: the rounds give no points."""
        with self._lock:
            run = self._runs.get(server_id)
            return run is not None and not run.known

    # ------------------------------------------------------------------ under the lock

    def _read_numbers(self, run: _Run, server_id: str, *, first: bool = False) -> None:
        run.tried = self.clock()
        arenas = self.installed(server_id)
        if arenas is None:
            if first:
                logger.warning(
                    "The arenas of server %s cannot be read: its rounds are not counted", server_id
                )
            return
        run.known = True
        run.game_of = dict(arenas.rooms)
        run.rooms, run.balcony = tuple(run.game_of), arenas.balcony
        for room in run.rooms:
            phase, since = run.phases.get(room, (GamePhase.WAITING, 0.0))
            run.games[room] = _Game(phase, since, whole=first)

    def _game(self, run: _Run, game: str) -> GameState:
        rooms = [
            (self._current(run, room), *self._people(run, number))
            for number, room in enumerate(run.rooms, 1)
            if run.game_of[room] == game
        ]
        if not rooms:  # a game these files do not have
            return GameState(GamePhase.WAITING, [], [])
        return GameState(
            min((phase for phase, _, _ in rooms), key=_BUSIEST.index),
            sorted((name for _, players, _ in rooms for name in players), key=str.casefold),
            sorted((name for _, _, watching in rooms for name in watching), key=str.casefold),
        )

    def _people(self, run: _Run, number: int) -> tuple[list[str], list[str]]:
        """Still in or waiting to play, then watching: from the balcony, or out."""
        ranks = run.games[run.rooms[number - 1]].ranks
        out = {name for name, rank in ranks.items() if rank not in (1, STILL_IN)}
        players, watching = [], []
        for name in sorted(run.places, key=str.casefold):
            if run.places[name] == number and name not in out:
                players.append(name)
            elif _arena(run, run.places[name]) == number:
                watching.append(name)
        return players, watching

    def _current(self, run: _Run, name: str) -> GamePhase:
        game = run.games[name]
        if game.phase is GamePhase.ENDED and self.clock() - game.since > END_SECONDS:
            return GamePhase.WAITING
        return game.phase

    def _phase(self, run: _Run, name: str, number: int) -> list[_Finished]:
        phase = _PHASES[number]
        if not run.known:
            run.phases[name] = phase, self.clock()
            return []
        game = run.games.get(name)
        if game is None:
            return []
        finished = []
        if phase in (GamePhase.WAITING, GamePhase.COUNTDOWN):
            finished = [self._close(run, name)]
        game.phase, game.since = phase, self.clock()
        return finished

    def _rank(self, run: _Run, name: str, rank: int) -> None:
        place = _arena(run, run.places.get(name, 0))
        if rank and place:
            ranks = run.games[run.rooms[place - 1]].ranks
            ranks[name] = min(rank, ranks.get(name, rank))  # who left and came back: the best

    def _place(self, run: _Run, name: str, place: int) -> list[_Finished]:
        before = _arena(run, run.places.pop(name, 0))
        if place:
            run.places[name] = place
        if not before:
            return []
        game = run.rooms[before - 1]
        ranks = run.games[game].ranks
        if any(_arena(run, place) == before for n, place in run.places.items() if n in ranks):
            return []  # the others are still leaving
        if run.games[game].phase is GamePhase.ENDED:
            if not run.games[game].ranks:
                return []  # a spectator who left before the ranks were printed
        elif before in run.places.values():
            return []
        run.games[game].phase = GamePhase.WAITING
        return [self._close(run, game)]

    def _close(self, run: _Run, name: str) -> _Finished:
        game = run.games[name]
        results = score(game.ranks) if game.whole else []
        game.ranks, game.whole = {}, True
        return run.game_of[name], results

    def _tell(self, server_id: str, finished: list[_Finished]) -> None:
        for game, results in finished:
            if results:
                self.on_round(server_id, game, results)
