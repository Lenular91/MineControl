"""The scores of a Fallen Kingdom game, kept when it ends (ADR 0068)."""

import json
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from test_fallen_kingdom import READY, FakeLifecycle, Game
from test_fallen_kingdom import game as game  # fixture

from minecontrol.db.models import FkGame, FkReport
from minecontrol.services import fk_reports
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.fallen_kingdom import FkTeam
from minecontrol.services.fk_console import FkPhase
from minecontrol.services.fk_scores import Scores
from minecontrol.services.lifecycle import ServerStatus

P = "[16:49:30 INFO]: "
TYPED = P + "Alice issued server command: /fk game stop"
TYPED_START = P + "Alice issued server command: /fk game start"
ASKED = "fk team chestsRoom offset 99"  # refused either way, in two different ways
TEAMS = [
    FkTeam("Rouge", "rouge", ("Alice", "Bob"), -80, 0),
    FkTeam("Bleu", "bleu", ("Carol",), 80, 0),
]

SAVE = """\
FkPI:
  TeamManager:
    Rouge:
      Members: [Alice, Bob]
      Color: '#ff5555'
      Base: {{Nexus: {{type: chests-room, state: NORMAL}}}}
    Bleu:
      Members: [Carol]
      Color: '#5555ff'
      Base: {{Nexus: {{type: chests-room, state: {blue}}}}}
Game: {{State: {state}, Day: {day}, Time: 5411}}
PlayerManager:
  Players:
    Alice: {{Kills: {kills}, Deaths: 0}}
    Carol: {{Kills: 0, Deaths: {kills}}}
"""


@pytest.fixture(autouse=True)
def distinct_moments(game: Game) -> None:
    """Windows can give the same time twice in a row, which no game does."""
    last = datetime.now(UTC)

    def clock() -> datetime:
        nonlocal last
        last = max(datetime.now(UTC), last + timedelta(microseconds=1))
        return last

    game.tracker._clock = clock


class Plugin:
    """The plugin's answers to the console, as seen on 1.8.8 and 26.1.2."""

    def __init__(self, running: bool = True) -> None:
        self.running = running

    def __call__(self, command: str) -> str | None:
        if command == ASKED:
            return P + (
                "La partie est déjà commencée, vous ne pouvez utiliser que show ou help."
                if self.running
                else "L'espace doit être un nombre entier compris entre 1 et 10 inclus."
            )
        if command == "fk game start":
            if self.running:
                return P + "La partie est déjà commencée."
            self.running = True
        elif command == "fk game stop":  # once is enough from the console, and silent
            if not self.running:
                return P + "La partie n'a pas encore commencé."
            self.running = False
        return None


def write_save(
    game: Game,
    sid: str,
    *,
    age: float = 60,
    state: str = "STARTED",
    day: int = 3,
    kills: int = 4,
    blue: str = "NORMAL",
) -> datetime:
    """The plugin's save, written ``age`` seconds ago; returns that moment."""
    path = game.servers_dir / sid / "plugins" / "FallenKingdom" / "save.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SAVE.format(state=state, day=day, kills=kills, blue=blue), encoding="utf-8")
    written = time.time() - age
    os.utime(path, (written, written))
    return datetime.fromtimestamp(path.stat().st_mtime, UTC)


def playing(game: Game, **save: object) -> tuple[str, Plugin]:
    """A server in the middle of a game."""
    sid = game.server()
    game.run(sid)
    write_save(game, sid, **save)  # type: ignore[arg-type]
    plugin = game.reply = Plugin()
    return sid, plugin


def ready(game: Game) -> tuple[str, Plugin]:
    """A server whose teams are set, before any game."""
    sid = game.server()
    game.run(sid)
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.sent.clear()
    plugin = game.reply = Plugin(running=False)
    return sid, plugin


def die(game: Game, sid: str, message: str) -> None:
    game.tracker.line(sid, f"{P}[Fk] {message}")


def current(game: Game, sid: str) -> Scores | None:
    return game.service.reports(sid)[0]


def kept(game: Game, sid: str) -> list[fk_reports.KeptReport]:
    return game.service.reports(sid)[1]


def counters(teams: object) -> dict[str, tuple[int, int]]:
    return {p.name: (p.kills, p.deaths) for team in teams for p in team.players}  # type: ignore[attr-defined]


# ---------------------------------------------------------------- the running game


def test_the_scores_of_a_running_game(game: Game) -> None:
    sid, _ = playing(game)
    die(game, sid, "Carol was slain by Bob")
    scores = current(game, sid)
    assert scores is not None
    assert counters(scores.teams) == {"Alice": (4, 0), "Bob": (1, 0), "Carol": (0, 5)}
    assert (scores.day, kept(game, sid), game.sent) == (3, [], [])


def test_no_scores_before_the_plugins_first_save_of_the_game(game: Game) -> None:
    sid = game.server()
    game.run(sid)
    assert current(game, sid) is None
    write_save(game, sid, state="BEFORE_STARTING")
    assert current(game, sid) is None


def test_a_launched_game_has_scores_from_its_first_death(game: Game) -> None:
    """The plugin only saves it minutes later."""
    sid, _ = ready(game)
    die(game, sid, "Alice was slain by Carol")  # someone was in a hurry
    game.service.game(sid, "start")
    assert game.sent[-2:] == ["fk game start", "fk game start"]
    live = game.service.view(sid).live
    assert (live.phase, live.pending) == (FkPhase.STARTING, None)  # told by the second start
    assert current(game, sid) is None

    die(game, sid, "Carol was slain by Bob")

    scores = current(game, sid)
    assert scores is not None
    assert counters(scores.teams) == {"Alice": (0, 0), "Bob": (1, 0), "Carol": (0, 1)}
    assert (scores.saved, scores.day) == (False, None)
    assert [(t.color, t.captured) for t in scores.teams] == [("#ff5555", None), ("#5555ff", None)]
    write_save(game, sid, age=-1, kills=7)
    scores = current(game, sid)  # the plugin's own figures are better
    assert scores is not None
    assert (scores.saved, counters(scores.teams)["Alice"]) == (True, (7, 0))


def test_a_player_without_a_team_scores_nothing_in_an_unsaved_game(game: Game) -> None:
    sid, _ = ready(game)
    game.service.game(sid, "start")
    game.online = ["Alice", "Nemo"]
    for killer in ("Maitre", "Nemo", "Zombie"):  # the last one is a monster
        die(game, sid, f"Carol was slain by {killer}")
    scores = current(game, sid)
    assert scores is not None
    assert counters(scores.teams)["Carol"] == (0, 1)


# ---------------------------------------------------------------- the end of a game


def test_stopping_the_game_keeps_its_scores(game: Game) -> None:
    sid, plugin = playing(game)
    die(game, sid, "Carol was shot by Alice using [Arc]")
    before = datetime.now(UTC)

    game.service.game(sid, "stop")

    assert game.sent == ["fk game stop", "fk game stop"]
    assert plugin.running is False
    view = game.service.view(sid).live
    assert (view.phase, view.pending) == (FkPhase.WAITING, None)  # told by the second stop
    (report,) = kept(game, sid)
    assert counters(report.teams) == {"Alice": (5, 0), "Bob": (0, 0), "Carol": (0, 5)}
    assert (report.day, report.winner) == (3, None)
    assert before <= report.ended_at <= datetime.now(UTC)
    assert current(game, sid) is None  # the save still tells the finished game


def test_a_stop_that_was_not_sent_keeps_nothing(
    game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid, _ = playing(game)

    def refused(*_: object) -> None:
        raise ConflictError("server_not_running", "Not running.")

    monkeypatch.setattr(FakeLifecycle, "send_internal", refused)
    with pytest.raises(ConflictError):
        game.service.game(sid, "stop")
    assert kept(game, sid) == []


def test_a_game_without_a_save_nor_a_death_has_no_report(game: Game) -> None:
    """A launch stopped at once, to try."""
    sid, _ = ready(game)
    game.service.game(sid, "start")
    game.service.game(sid, "stop")
    assert kept(game, sid) == []


def test_a_stop_typed_in_game_is_checked_then_kept(game: Game) -> None:
    sid, plugin = playing(game)
    game.tracker.line(sid, TYPED)
    assert game.sent == []
    plugin.running = False  # Alice is an operator: the plugin obeyed

    game.tracker.line(sid, TYPED)

    assert game.sent == [ASKED]
    live = game.service.view(sid).live
    assert (live.phase, live.autosave) == (FkPhase.WAITING, False)
    assert [counters(r.teams)["Alice"] for r in kept(game, sid)] == [(4, 0)]


def test_a_stop_typed_without_the_right_changes_nothing(game: Game) -> None:
    sid, plugin = playing(game)
    game.tracker.line(sid, TYPED)
    game.tracker.line(sid, TYPED)
    assert (game.sent, plugin.running) == ([ASKED], True)
    assert kept(game, sid) == []
    live = game.service.view(sid).live
    assert (live.phase, live.day, live.autosave) == (FkPhase.STARTED, 3, True)


def test_a_stop_typed_in_the_console_tab(game: Game) -> None:
    sid, plugin = playing(game, state="PAUSE")
    plugin.running = False
    game.tracker.line(sid, "> fk game stop")
    assert len(kept(game, sid)) == 1


def test_a_stop_typed_during_the_countdown(game: Game) -> None:
    sid, plugin = ready(game)
    game.service.game(sid, "start")
    plugin.running = False
    game.tracker.line(sid, "> fk game stop")
    assert game.service.view(sid).live.phase is FkPhase.WAITING
    assert kept(game, sid) == []


def test_without_an_answer_nothing_is_kept(game: Game) -> None:
    sid, _ = playing(game)
    game.reply = None
    game.tracker.line(sid, "> fk game stop")
    assert game.sent == [ASKED]
    assert kept(game, sid) == []
    assert game.service.view(sid).live.phase is FkPhase.STARTED


def test_a_classic_server_is_left_alone(game: Game) -> None:
    sid = game.server(combat=None)
    game.run(sid)
    write_save(game, sid)
    game.tracker.line(sid, "> fk game stop")
    assert game.sent == []


# ---------------------------------------------------------------- a game started by a command


def test_a_start_typed_in_game_is_checked_then_followed(game: Game) -> None:
    sid, plugin = ready(game)
    plugin.running = True  # Alice is an operator: the plugin obeyed
    game.tracker.line(sid, TYPED_START)
    assert game.sent == [ASKED]
    assert game.service.view(sid).live.phase is FkPhase.STARTING
    die(game, sid, "Carol was slain by Bob")
    game.service.game(sid, "stop")
    assert [counters(r.teams)["Bob"] for r in kept(game, sid)] == [(1, 0)]


def test_a_start_typed_without_the_right_changes_nothing(game: Game) -> None:
    sid, _ = ready(game)
    write_save(game, sid, state="BEFORE_STARTING")
    game.tracker.line(sid, TYPED_START)
    assert game.sent == [ASKED]
    assert game.service.view(sid).live.phase is FkPhase.WAITING
    die(game, sid, "Carol was slain by Bob")
    assert current(game, sid) is None


def test_a_start_typed_during_a_game_does_not_restart_its_scores(game: Game) -> None:
    sid, _ = playing(game)
    game.tracker.line(sid, TYPED_START)
    assert game.service.view(sid).live.phase is FkPhase.STARTED
    scores = current(game, sid)
    assert scores is not None
    assert (scores.saved, counters(scores.teams)["Alice"]) == (True, (4, 0))


# ---------------------------------------------------------------- one game after another


def test_a_second_game_is_followed_without_the_plugins_saves(game: Game) -> None:
    """Once a game was stopped, the plugin saves nothing until the server stops."""
    sid, _ = playing(game)
    game.service.game(sid, "stop")
    assert game.service.view(sid).live.autosave is False
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.service.game(sid, "start")
    live = game.service.view(sid).live
    assert (live.phase, live.day, live.autosave) == (FkPhase.STARTING, None, False)
    assert current(game, sid) is None  # the save still tells the first game
    die(game, sid, "Alice was slain by Carol")

    game.service.game(sid, "stop")

    second, first = kept(game, sid)
    assert counters(second.teams) == {"Alice": (0, 1), "Bob": (0, 0), "Carol": (1, 0)}
    assert (second.day, second.standing) == (None, None)
    assert counters(first.teams)["Alice"] == (4, 0)


def test_the_save_of_a_second_game_is_used_when_there_is_one(game: Game) -> None:
    sid, plugin = playing(game)
    game.service.game(sid, "stop")
    plugin.running = True
    game.tracker.line(sid, P + "[Fk] La partie est maintenant en pause.")
    assert current(game, sid) is None  # nobody heard when it started
    write_save(game, sid, age=-5, day=1, kills=1)
    scores = current(game, sid)
    assert scores is not None
    assert (scores.day, counters(scores.teams)["Alice"]) == (1, (1, 0))
    assert len(kept(game, sid)) == 1


# ---------------------------------------------------------------- a stopped server


def stopped(game: Game, sid: str) -> None:
    game.tracker.end(sid)
    game.statuses[sid] = ServerStatus.STOPPED


def test_a_server_stopped_during_the_game_keeps_it_on_request(game: Game) -> None:
    sid, _ = playing(game, blue="CAPTURED")
    with pytest.raises(ConflictError) as running:
        game.service.keep_report(sid)
    assert running.value.code == "server_running"
    stopped(game, sid)
    at = write_save(game, sid, age=30, blue="CAPTURED")
    assert current(game, sid) is not None
    game.service.keep_report(sid)
    game.service.keep_report(sid)  # a second click
    (report,) = kept(game, sid)
    assert (report.ended_at, report.saved_at, report.day) == (at, at, 3)
    assert report.standing == "Rouge"


def test_nothing_to_keep_without_a_game(game: Game) -> None:
    sid = game.server()
    with pytest.raises(ConflictError) as nothing:
        game.service.keep_report(sid)
    assert nothing.value.code == "fk_no_scores"


def test_going_back_before_the_game_keeps_its_scores_first(game: Game) -> None:
    sid, _ = playing(game)
    with game.database.session() as session:
        server = game.row(sid)
        from minecontrol.db.models import BackupKind, Server

        live = session.get(Server, sid)
        assert live is not None and server is not None
        made = game.backups.start(live, BackupKind.MANUAL, "Avant la partie")
        row = session.get(FkGame, sid)
        assert row is not None
        row.pregame_backup_id = made.backup_id
        session.commit()
    stopped(game, sid)
    with pytest.raises(RuleViolationError):
        game.service.replay(sid, "wrong")
    assert kept(game, sid) == []
    game.service.replay(sid, "FK")
    assert len(game.backups.restored) == 1
    assert [counters(r.teams)["Carol"] for r in kept(game, sid)] == [(0, 4)]


def rewound(game: Game, **save: object) -> str:
    """A stopped server whose folder was just put back as it was before a game."""
    sid = game.server()
    write_save(game, sid, **save)  # type: ignore[arg-type]
    with game.database.session() as session:
        row = session.get(FkGame, sid)
        assert row is not None
        row.rewound = True
        session.commit()
    return sid


@pytest.mark.parametrize("state", ["STARTING", "STARTED", "PAUSE"])
def test_an_older_game_in_the_backup_is_not_resumed(game: Game, state: str) -> None:
    """The plugin saves nothing after a stopped game: the backup made before the next
    one tells of the first, which it resumes as soon as the server starts."""
    sid = rewound(game, state=state)
    assert current(game, sid) is None
    assert game.service.view(sid).live.last_phase is None
    game.service.set_rules(sid, {"pvpCap": 2})
    plugin = game.reply = Plugin()

    game.run(sid)
    game.tracker.line(sid, READY)

    assert not plugin.running
    assert game.sent == ["fk game stop", "fk game stop", "fk rules pvpCap 2"]
    live = game.service.live(sid)
    assert (live.phase, live.pending, live.autosave) == (FkPhase.WAITING, None, False)
    assert (current(game, sid), kept(game, sid)) == (None, [])
    assert not game.row(sid).rewound


def test_a_server_put_back_before_its_first_game_is_left_alone(game: Game) -> None:
    sid = rewound(game, state="BEFORE_STARTING", day=0)
    assert game.service.view(sid).live.last_phase is FkPhase.WAITING
    game.reply = Plugin(running=False)

    game.run(sid)
    game.tracker.line(sid, READY)

    assert game.sent == []
    live = game.service.live(sid)
    assert (live.phase, live.autosave) == (FkPhase.WAITING, True)
    assert not game.row(sid).rewound


def test_a_game_goes_on_after_a_restart(game: Game) -> None:
    sid, plugin = playing(game)
    stopped(game, sid)
    game.run(sid)
    game.tracker.line(sid, READY)
    assert (game.sent, plugin.running) == ([], True)
    assert game.service.live(sid).phase is FkPhase.STARTED


# ---------------------------------------------------------------- a kept report


def finished(game: Game) -> tuple[str, int]:
    sid, _ = playing(game)
    game.service.game(sid, "stop")
    game.sent.clear()
    return sid, kept(game, sid)[0].id


def test_the_game_master_names_the_winner(game: Game) -> None:
    sid, report_id = finished(game)
    game.service.choose_winner(sid, report_id, "Bleu")
    assert kept(game, sid)[0].winner == "Bleu"
    with pytest.raises(RuleViolationError) as unknown:
        game.service.choose_winner(sid, report_id, "Vert")
    assert unknown.value.code == "fk_report_team"
    game.service.choose_winner(sid, report_id, None)
    assert kept(game, sid)[0].winner is None


def test_the_scores_are_announced_in_the_chat(game: Game) -> None:
    sid, report_id = finished(game)
    game.service.choose_winner(sid, report_id, "Rouge")
    game.service.announce_report(sid, report_id)
    told = [json.loads(c.removeprefix("minecraft:tellraw @a ")) for c in game.sent]
    assert [line["extra"][0]["text"] for line in told] == [
        "Partie terminée : victoire de l'équipe Rouge !",
        "Meilleur tueur : Alice (4 kills).",
        "Kills par équipe : Rouge 4, Bleu 0.",
    ]
    stopped(game, sid)
    with pytest.raises(ConflictError) as off:
        game.service.announce_report(sid, report_id)
    assert off.value.code == "server_not_running"


def test_a_deleted_report_is_gone(game: Game) -> None:
    sid, report_id = finished(game)
    game.service.delete_report(sid, report_id)
    assert kept(game, sid) == []
    attempts: list[Callable[[], None]] = [
        lambda: game.service.delete_report(sid, report_id),
        lambda: game.service.announce_report(sid, report_id),
        lambda: game.service.choose_winner(sid, report_id, None),
    ]
    for attempt in attempts:
        with pytest.raises(NotFoundError) as gone:
            attempt()
        assert gone.value.code == "fk_report_missing"


def test_a_report_belongs_to_its_server(game: Game) -> None:
    sid, report_id = finished(game)
    other = game.server(name="Autre")
    with pytest.raises(NotFoundError):
        game.service.delete_report(other, report_id)
    assert len(kept(game, sid)) == 1


def test_the_last_reports_are_shown_newest_first(game: Game) -> None:
    sid = game.server()
    start = datetime(2026, 12, 1, 20, tzinfo=UTC)
    with game.database.session() as session:
        for number in range(fk_reports.SHOWN + 2):
            at = start + timedelta(hours=number)
            session.add(FkReport(server_id=sid, ended_at=at, saved_at=at, day=number, teams=[]))
        session.commit()
    shown = kept(game, sid)
    assert len(shown) == fk_reports.SHOWN
    assert [r.day for r in shown[:2]] == [fk_reports.SHOWN + 1, fk_reports.SHOWN]
