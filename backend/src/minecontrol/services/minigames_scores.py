"""The rankings of the minigames servers, kept up to date round by round (ADR 0102).

The rounds in the database are the only truth. Adding them all up again at every look
took a quarter of a second for ten thousand of them, so a ``ScoreBook`` keeps the totals
in memory, and only reads the rounds that came since. Nothing is written: after a restart,
an update or a restored database, the totals come from the rounds again.

When a round has come, and once a minute at most, the number of rounds of the server and
the last of them (its key and its date) must be those expected. If not (rounds taken away
or changed by another program, a clock set back), everything is read again.
"""

import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, Row, Select, func, literal_column, select
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import MinigameRound, Server
from minecontrol.services.minigames_tracker import RoundResult

ROUNDS_SHOWN = 20
_NEVER = datetime.min.replace(tzinfo=UTC)
_READ_AT_ONCE = 1000
CHECKED_EVERY = 60.0  # seconds: counting fifty thousand rounds takes 7 ms
_Raw = list[dict[str, str | int]]  # as the database keeps the results of a round


@dataclass(frozen=True, slots=True)
class Standing:
    place: int
    name: str
    points: int
    wins: int
    played: int


@dataclass(frozen=True, slots=True)
class PlayedRound:
    id: int
    game: str
    ended_at: datetime
    results: list[RoundResult]


@dataclass(frozen=True, slots=True)
class Scores:
    """What the rounds of a server say, at one moment. Shared: never change it."""

    started_at: datetime | None  # of the evening; None: since the first round
    evening: list[Standing]
    evening_count: int
    last_rounds: list[PlayedRound]  # of the evening, newest first
    all_time: list[Standing]  # every evening since the first round
    all_time_count: int
    names: dict[str, str]  # as they were last written, by their name in small letters


def _results(raw: _Raw) -> list[RoundResult]:
    return [RoundResult(str(r["name"]), int(r["place"]), int(r["points"])) for r in raw]


def played_round(row: MinigameRound) -> PlayedRound:
    return PlayedRound(row.id, row.game, row.ended_at, _results(row.results))


@dataclass
class _Tally:
    count: int = 0
    points: Counter[str] = field(default_factory=Counter)
    wins: Counter[str] = field(default_factory=Counter)
    played: Counter[str] = field(default_factory=Counter)

    def add(self, results: Iterable[RoundResult]) -> None:
        self.count += 1
        for result in results:
            self.points[result.name] += result.points
            self.wins[result.name] += result.place == 1
            self.played[result.name] += 1

    def ranking(self) -> list[Standing]:
        """Best first; the same points share a place."""
        rows: list[Standing] = []
        order = sorted(
            self.points.items(), key=lambda item: (-item[1], item[0].casefold(), item[0])
        )
        for number, (name, total) in enumerate(order, 1):
            shared = bool(rows) and rows[-1].points == total
            place = rows[-1].place if shared else number
            rows.append(Standing(place, name, total, self.wins[name], self.played[name]))
        return rows


def after_round(server_id: str, last: int) -> tuple[ColumnElement[bool], ColumnElement[bool]]:
    """The rounds of a server that came after that one, found by their key: the index of the
    server would go through all the older ones, hence the « + » that keeps SQLite off it."""
    return MinigameRound.id > last, literal_column("+minigame_rounds.server_id") == server_id


def standings(rounds: Iterable[PlayedRound]) -> list[Standing]:
    tally = _Tally()
    for done in rounds:
        tally.add(done.results)
    return tally.ranking()


@dataclass
class _Book:
    """The totals of a server, up to its round ``last``."""

    lock: threading.Lock = field(default_factory=threading.Lock)
    newest: int | None = None  # round of any server at the last look
    checked: float = 0.0
    last: int = 0
    latest: datetime = _NEVER
    started_at: datetime | None = None
    all_time: _Tally = field(default_factory=_Tally)
    evening: _Tally = field(default_factory=_Tally)
    names: dict[str, str] = field(default_factory=dict)
    by_game: Counter[tuple[str, str]] = field(default_factory=Counter)  # (name, game)
    won: Counter[tuple[str, str]] = field(default_factory=Counter)
    scores: Scores | None = None  # None: to write again

    def clear(self) -> None:
        self.newest, self.last, self.latest, self.scores = None, 0, _NEVER, None
        self.all_time, self.evening, self.names = _Tally(), _Tally(), {}
        self.by_game, self.won = Counter(), Counter()


class ScoreBook:
    """One for the whole application: everybody who looks shares the same totals."""

    def __init__(self, database: Database, checked_every: float = CHECKED_EVERY) -> None:
        self.database = database
        self.checked_every = checked_every
        self._books: dict[str, _Book] = {}
        self._lock = threading.Lock()

    def scores(self, server_id: str) -> Scores:
        return self._look(server_id, _written)

    def games_played(self, server_id: str) -> dict[tuple[str, str], tuple[int, int]]:
        """How many rounds and wins, by name and game, since the first round."""
        return self._look(
            server_id,
            lambda _session, book, _server_id: {
                key: (played, book.won[key]) for key, played in book.by_game.items()
            },
        )

    def known(self) -> int:
        """Servers whose totals are in memory."""
        return len(self._books)

    def _look[T](self, server_id: str, answer: Callable[[Session, _Book, str], T]) -> T:
        with self._lock:
            book = self._books.setdefault(server_id, _Book())
        # The session begins under the lock: whoever comes next never sees an older database
        with book.lock, self.database.session() as session:
            try:
                if not _follow(session, book, server_id, self.checked_every):
                    with self._lock:
                        self._books.pop(server_id, None)  # the server was deleted
                return answer(session, book, server_id)
            except BaseException:
                book.clear()  # maybe half of a round: all of them are read next time
                raise


def _follow(session: Session, book: _Book, server_id: str, checked_every: float) -> bool:
    """Adds what came since the last look. False: there is no such server."""
    row = session.execute(
        select(
            Server.evening_started_at,
            select(func.max(MinigameRound.id)).scalar_subquery().label("newest"),  # at once
        ).where(Server.id == server_id)
    ).one_or_none()
    if row is None:
        book.clear()
        return False
    moved = row.evening_started_at != book.started_at
    if moved:
        book.started_at, book.scores = row.evening_started_at, None
    now, newest = time.monotonic(), row.newest or 0
    if newest != book.newest or now - book.checked >= checked_every:
        whole = _catch_up(session, book, server_id)
        book.newest, book.checked = newest, now
        if whole:  # the evening was read too
            return True
    if moved:
        book.evening = _Tally()
        for done in session.execute(_rounds(server_id, since=book.started_at)):
            book.evening.add(_results(done.results))
    return True


def _catch_up(session: Session, book: _Book, server_id: str) -> bool:
    """True: every round had to be read."""
    count, last, latest = session.execute(
        select(func.count(), func.max(MinigameRound.id), func.max(MinigameRound.ended_at)).where(
            MinigameRound.server_id == server_id
        )
    ).one()  # the index is enough: no round is read
    expected = (count, last or 0, latest or _NEVER)
    if expected != (book.all_time.count, book.last, book.latest):
        book.scores = None
        _add_new(session, book, server_id)
        if expected != (book.all_time.count, book.last, book.latest):
            book.clear()
            _add(book, session.execute(_rounds(server_id)))
            return True
    return False


def _rounds(server_id: str, since: datetime | None = None) -> Select[int, str, datetime, _Raw]:
    """Oldest first, a few at a time."""
    query = select(
        MinigameRound.id, MinigameRound.game, MinigameRound.ended_at, MinigameRound.results
    ).where(MinigameRound.server_id == server_id)
    if since is not None:
        query = query.where(MinigameRound.ended_at >= since)
    query = query.order_by(MinigameRound.ended_at, MinigameRound.id)
    return query.execution_options(yield_per=_READ_AT_ONCE)


def _add_new(session: Session, book: _Book, server_id: str) -> None:
    """Nothing when they do not simply come after those known."""
    if book.last == 0:
        return
    new = select(
        MinigameRound.id, MinigameRound.game, MinigameRound.ended_at, MinigameRound.results
    ).where(*after_round(server_id, book.last))
    rows = sorted(session.execute(new), key=lambda row: (row.ended_at, row.id))
    if rows and rows[0].ended_at >= book.latest:
        _add(book, rows)


def _add(book: _Book, rows: Iterable[Row[int, str, datetime, _Raw]]) -> None:
    """Oldest first."""
    for row in rows:
        results = _results(row.results)
        book.all_time.add(results)
        if book.started_at is None or row.ended_at >= book.started_at:
            book.evening.add(results)
        for result in reversed(results):  # the newest round tells how a name is written
            book.names[result.name.casefold()] = result.name
            book.by_game[result.name, row.game] += 1
            book.won[result.name, row.game] += result.place == 1
        book.last, book.latest = max(book.last, row.id), row.ended_at


def _written(session: Session, book: _Book, server_id: str) -> Scores:
    if book.scores is None:
        query = select(MinigameRound).where(MinigameRound.server_id == server_id)
        if book.started_at is not None:
            query = query.where(MinigameRound.ended_at >= book.started_at)
        query = query.order_by(MinigameRound.ended_at.desc(), MinigameRound.id.desc())
        book.scores = Scores(
            started_at=book.started_at,
            evening=book.evening.ranking(),
            evening_count=book.evening.count,
            last_rounds=[played_round(r) for r in session.scalars(query.limit(ROUNDS_SHOWN))],
            all_time=book.all_time.ranking(),
            all_time_count=book.all_time.count,
            names=dict(book.names),
        )
    return book.scores
