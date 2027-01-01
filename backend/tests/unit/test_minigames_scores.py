"""The rankings follow the rounds without reading them all again (ADR 0102)."""

import random
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, select, update

from minecontrol.core.config import Settings
from minecontrol.db.database import Database
from minecontrol.db.models import MinigameRound, Server
from minecontrol.main import create_app
from minecontrol.services.minigames_scores import (
    ROUNDS_SHOWN,
    PlayedRound,
    ScoreBook,
    Scores,
    played_round,
    standings,
)
from minecontrol.services.minigames_tracker import RoundResult
from support.minigames_evening import Evening
from support.minigames_evening import evening as evening

NIGHT = datetime(2026, 12, 22, 20, 0, tzinfo=UTC)
NAMES = ("Ana", "Bob", "Cyd", "Dan", "Eve", "ana")  # « ana » came back under another spelling


def _add(database: Database, server_id: str, at: datetime, *names: str, game: str = "jump") -> int:
    points = (3, 2, 1, 0, 0, 0)
    with database.session() as session:
        row = MinigameRound(
            server_id=server_id,
            game=game,
            ended_at=at,
            results=[
                {"name": name, "place": place, "points": points[place - 1]}
                for place, name in enumerate(names, 1)
            ],
        )
        session.add(row)
        session.commit()
        return row.id


def _start(database: Database, server_id: str, at: datetime | None) -> None:
    with database.session() as session:
        session.execute(update(Server).where(Server.id == server_id).values(evening_started_at=at))
        session.commit()


def _everything(database: Database, server_id: str) -> Scores:
    """The same, computed from every round at once: the answer that is always right."""
    with database.session() as session:
        start = session.scalar(select(Server.evening_started_at).where(Server.id == server_id))
        query = select(MinigameRound).where(MinigameRound.server_id == server_id)
        query = query.order_by(MinigameRound.ended_at.desc(), MinigameRound.id.desc())
        every = [played_round(row) for row in session.scalars(query)]
    night = [done for done in every if start is None or done.ended_at >= start]
    names: dict[str, str] = {}
    for done in every:
        for result in done.results:
            names.setdefault(result.name.casefold(), result.name)
    return Scores(
        started_at=start,
        evening=standings(night),
        evening_count=len(night),
        last_rounds=night[:ROUNDS_SHOWN],
        all_time=standings(every),
        all_time_count=len(every),
        names=names,
    )


@contextmanager
def _reads(database: Database) -> Iterator[list[int]]:
    """How many times rounds are read from the database meanwhile."""
    times = [0]

    def executed(_c: Any, _cursor: Any, statement: str, *_: Any) -> None:
        if "minigame_rounds.results" in statement:
            times[0] += 1

    event.listen(database.engine, "before_cursor_execute", executed)
    try:
        yield times
    finally:
        event.remove(database.engine, "before_cursor_execute", executed)


def test_the_places_of_a_ranking() -> None:
    def done(*rows: tuple[str, int, int]) -> PlayedRound:
        return PlayedRound(1, "jump", NIGHT, [RoundResult(*row) for row in rows])

    rounds = [done(("Bob", 1, 3), ("Ana", 2, 2)), done(("Ana", 1, 1), ("Cyd", 2, 0), ("Dan", 3, 0))]
    rows = [(row.place, row.name, row.points, row.wins, row.played) for row in standings(rounds)]
    assert rows == [
        (1, "Ana", 3, 1, 2),
        (1, "Bob", 3, 1, 1),
        (3, "Cyd", 0, 0, 1),
        (3, "Dan", 0, 0, 1),
    ]


@pytest.mark.parametrize("seed", range(8))
def test_whatever_happens_the_scores_are_those_of_every_round(evening: Evening, seed: int) -> None:
    """New rounds, new evenings, a clock set back, another server, rounds taken away."""
    chance, database = random.Random(seed), evening.database  # noqa: S311
    ours, other = evening.server(), evening.server(port=25566)
    every = (
        60.0 if seed % 2 else 0.0
    )  # seconds between two full checks: they see what is taken away
    book, now, ids = ScoreBook(database, every), NIGHT, []
    for _ in range(60):
        now += timedelta(minutes=chance.randint(0, 9))
        what = chance.random()
        if what < 0.55:
            for _ in range(chance.choice((1, 1, 1, 3))):  # several between two looks
                names = chance.sample(NAMES, chance.randint(2, 6))
                ids.append(_add(database, ours, now, *names, game=chance.choice(("jump", "rush"))))
        elif what < 0.7:
            _add(database, other, now, "Zoe", "Yan")
        elif what < 0.8:
            _start(database, ours, chance.choice((now, now, NIGHT, None)))
        elif what < 0.88:
            now -= timedelta(minutes=chance.randint(1, 60))
        elif what < 0.94 and ids and not every:
            with database.session() as session:  # an older copy of the database, or a repair
                gone = ids.pop(chance.randrange(len(ids)))
                session.execute(delete(MinigameRound).where(MinigameRound.id == gone))
                session.commit()
        else:
            book = ScoreBook(database, every)  # MineControl starts again
        assert book.scores(ours) == _everything(database, ours)
    assert book.scores(other) == _everything(database, other)


def test_a_refresh_reads_nothing_again(evening: Evening) -> None:
    database, server_id = evening.database, evening.server()
    for k in range(50):
        _add(database, server_id, NIGHT + timedelta(minutes=k), "Ana", "Bob")
    book = ScoreBook(database)
    first = book.scores(server_id)
    with _reads(database) as times:
        assert book.scores(server_id) is first
    assert times == [0]


def test_rounds_taken_away_are_noticed_at_the_next_full_check(evening: Evening) -> None:
    """Nothing in MineControl does it: only another program, in the database itself."""
    database, server_id = evening.database, evening.server()
    old = _add(database, server_id, NIGHT, "Bob", "Ana")
    _add(database, server_id, NIGHT, "Ana", "Bob")
    book = ScoreBook(database)
    assert book.scores(server_id).all_time_count == 2
    with database.session() as session:
        session.execute(delete(MinigameRound).where(MinigameRound.id == old))
        session.commit()
    book.checked_every = 0.0  # a minute later
    assert book.scores(server_id) == _everything(database, server_id)


@pytest.mark.parametrize(("which", "later"), [(0, True), (-1, True), (-1, False)])
def test_a_round_changed_by_another_program(evening: Evening, which: int, later: bool) -> None:
    """The same rounds, as many of them: only the date of the last one tells."""
    database, server_id = evening.database, evening.server()
    ids = [_add(database, server_id, NIGHT + timedelta(minutes=k), "Ana", "Bob") for k in range(3)]
    _start(database, server_id, NIGHT)
    book = ScoreBook(database)
    book.scores(server_id)
    at = NIGHT + timedelta(minutes=30) if later else NIGHT - timedelta(minutes=30)
    with database.session() as session:
        changed = [{"name": "Cyd", "place": 1, "points": 9}]
        session.execute(
            update(MinigameRound)
            .where(MinigameRound.id == ids[which])
            .values(ended_at=at, results=changed)
        )
        session.commit()
    book.checked_every = 0.0  # a minute later
    assert book.scores(server_id) == _everything(database, server_id)
    _add(database, server_id, NIGHT + timedelta(hours=1), "Bob", "Ana")
    assert book.scores(server_id) == _everything(database, server_id)


def test_a_deleted_server_leaves_nothing(evening: Evening) -> None:
    server_id = evening.server()
    _add(evening.database, server_id, NIGHT, "Ana", "Bob")
    book = ScoreBook(evening.database)
    assert book.scores(server_id).all_time_count == 1
    with evening.database.session() as session:
        session.execute(delete(Server).where(Server.id == server_id))
        session.commit()
    assert book.scores(server_id).all_time == []
    assert book.known() == 0


def test_a_failure_does_not_leave_half_a_ranking(
    evening: Evening, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, server_id = evening.database, evening.server()
    _add(database, server_id, NIGHT, "Ana", "Bob")
    book = ScoreBook(database)
    book.scores(server_id)
    _add(database, server_id, NIGHT, "Ana", "Bob")
    bad = _add(database, server_id, NIGHT, "Bob", "Ana")
    with database.session() as session:
        session.execute(
            update(MinigameRound).where(MinigameRound.id == bad).values(results=[{"name": "Bob"}])
        )
        session.commit()
    with pytest.raises(KeyError):
        book.scores(server_id)
    with database.session() as session:
        session.execute(delete(MinigameRound).where(MinigameRound.id == bad))
        session.commit()
    assert book.scores(server_id) == _everything(database, server_id)


def test_many_people_look_while_rounds_end(evening: Evening) -> None:
    """Each view is a whole one: never the points of a round without the round."""
    database, server_id = evening.database, evening.server()
    book, stop = ScoreBook(database), threading.Event()
    wrong: list[object] = []

    def look() -> None:
        before = 0
        while not stop.is_set():
            try:
                seen = book.scores(server_id)
            except Exception as exc:
                wrong.append(exc)
                return
            played = sum(row.played for row in seen.all_time)
            if played != 2 * seen.all_time_count or seen.all_time_count < before:
                wrong.append((played, seen.all_time_count, before))
            before = seen.all_time_count

    people = [threading.Thread(target=look) for _ in range(8)]
    for one in people:
        one.start()
    for k in range(60):
        _add(database, server_id, NIGHT + timedelta(minutes=k), "Ana", "Bob")
    stop.set()
    for one in people:
        one.join()
    assert wrong == []
    assert book.scores(server_id) == _everything(database, server_id)


def test_the_page_of_a_long_history_reads_no_round(evening: Evening) -> None:
    server_id = evening.server()
    for k in range(30):
        _add(evening.database, server_id, NIGHT + timedelta(minutes=k), "Ana", "Bob")
    before = evening.get(server_id)
    with _reads(evening.database) as times:
        assert evening.get(server_id) == before
    assert times == [0]
    evening.now = NIGHT + timedelta(hours=2)
    evening.round(server_id, "Bob", "Ana")  # and a new round is there at once
    after = evening.get(server_id)
    assert after["all_time_round_count"] == 31
    assert after["rounds"][0]["results"][0]["name"] == "Bob"


def test_the_rankings_after_a_restart_and_an_older_database(settings: Settings) -> None:
    """Nothing about them is kept elsewhere: they are always those of the rounds that are there."""

    def run(*rounds: tuple[str, str]) -> dict[str, Any]:
        with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
            evening = Evening(client)
            if not servers:
                servers.append(evening.server())
                evening.now = NIGHT - timedelta(hours=1)
                evening.post(servers[0], "/evenings")
                evening.now = NIGHT
            for names in rounds:
                evening.round(servers[0], *names)
            body = evening.get(servers[0])
            assert evening.service.book.scores(servers[0]) == _everything(
                evening.database, servers[0]
            )
        keys = ("standings", "all_time_standings", "rounds", "round_count", "known_players")
        return {key: body[key] for key in keys}

    servers: list[str] = []
    first = run(("Ana", "Bob"), ("Bob", "Ana"))
    assert run() == first  # started again
    (file,) = settings.data_dir.rglob("*.db")
    kept = file.read_bytes()
    later = run(("Bob", "Cyd"))
    assert [row["name"] for row in later["standings"]] == ["Bob", "Ana", "Cyd"]
    file.write_bytes(kept)  # the copy made before
    assert run() == first


def test_the_names_to_choose_from_are_those_of_the_evening(evening: Evening) -> None:
    evening.online = []
    server_id = evening.server()
    evening.round(server_id, "Ana", "Bob")
    evening.now = NIGHT + timedelta(days=1)
    evening.post(server_id, "/evenings")
    assert evening.get(server_id)["known_players"] == []
    evening.round(server_id, "bob", "Cyd")
    assert evening.get(server_id)["known_players"] == ["bob", "Cyd"]


def test_one_thread_tells_the_game_and_the_last_ranking_wins(client: TestClient) -> None:
    """Ten rounds that end at once: the lobby is not told ten times, nor by ten threads."""
    evening = Evening(client)
    server_id = evening.server(boards=True)
    waiting: list[Any] = []
    evening.service.run_later = waiting.append
    for _ in range(10):
        evening.round(server_id, "Ana", "Bob")
    assert (len(waiting), evening.sent) == (1, [])
    waiting.pop()()
    assert len(evening.sent) == 1
    assert evening.shown()["general"][0] == (1, "Ana", "30 points")
    evening.round(server_id, "Ana", "Bob")  # later: it is told again
    waiting.pop()()
    assert evening.shown()["general"][0] == (1, "Ana", "33 points")
