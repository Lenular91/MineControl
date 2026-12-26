"""Fallen Kingdom: the game's state, from the plugin's save file and real console lines."""

from datetime import UTC, datetime, timedelta
from typing import Literal

import pytest

from minecontrol.services.fk_console import (
    COUNTDOWN,
    FkFall,
    FkPhase,
    FkSaved,
    FkTracker,
    game_told,
    read_save,
)

T0 = datetime(2026, 12, 14, 21, 0, tzinfo=UTC)

# The end of a real plugins/FallenKingdom/save.yml (plugin 2.24.10).
SAVE = """\
Rules:
  PvPCap:
    value: 2
Game:
  State: {state}
  Day: {day}
  Time: 11995
"""


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> datetime:
        return self.now


def tracked() -> tuple[FkTracker, Clock]:
    clock = Clock()
    tracker = FkTracker(clock=clock)
    tracker.begin("s1")
    return tracker, clock


def feed(tracker: FkTracker, *lines: str) -> None:
    for line in lines:
        tracker.line("s1", f"[21:54:01] [Server thread/INFO]: {line}")


def saved(state: str, day: int, at: datetime) -> FkSaved:
    parsed = read_save(SAVE.format(state=state, day=day), at)
    assert parsed is not None
    return parsed


def test_read_save() -> None:
    parsed = saved("STARTED", 3, T0)
    assert parsed == FkSaved(FkPhase.STARTED, 3, T0)
    assert saved("PAUSE", 3, T0).phase is FkPhase.PAUSED
    assert saved("BEFORE_STARTING", 0, T0).phase is FkPhase.WAITING
    assert saved("STARTING", 0, T0).phase is FkPhase.STARTING


def test_read_save_ignores_what_it_does_not_know() -> None:
    assert read_save("Game:\n  State: SOMETHING\n  Day: 2\n", T0) is None
    assert read_save("Rules: {}\n", T0) is None
    assert read_save("Game: [oops", T0) is None
    assert read_save("Game:\n  State: STARTED\n  Day: many\n", T0) == FkSaved(
        FkPhase.STARTED, None, T0
    )


def test_unknown_without_any_source() -> None:
    tracker, _ = tracked()
    feed(tracker, "Some other line")
    assert tracker.state("s1", None).phase is FkPhase.UNKNOWN
    assert tracker.state("other", None).phase is FkPhase.UNKNOWN


def test_the_save_file_gives_phase_and_day() -> None:
    tracker, _ = tracked()
    state = tracker.state("s1", saved("STARTED", 3, T0))
    assert (state.phase, state.day, state.read_at) == (FkPhase.STARTED, 3, T0)
    waiting = tracker.state("s1", saved("BEFORE_STARTING", 0, T0))
    assert (waiting.phase, waiting.day) == (FkPhase.WAITING, None)


def test_pause_and_resume_lines_are_newer_than_the_file() -> None:
    tracker, clock = tracked()
    file = saved("STARTED", 3, T0)
    clock.now = T0 + timedelta(minutes=1)
    feed(tracker, "[Fk] La partie est maintenant en pause.")
    paused = tracker.state("s1", file)
    assert (paused.phase, paused.day) == (FkPhase.PAUSED, 3)
    feed(tracker, "\x1b[0;33m[Fk] La partie §5reprend§6.\x1b[m")
    assert tracker.state("s1", file).phase is FkPhase.STARTED


def test_server_output_format() -> None:
    """Paper's standard output, which MineControl reads, is not its log file's format."""
    tracker, _ = tracked()
    tracker.line("s1", "[21:59:12 INFO]: [Fk] La partie §5reprend§6.")
    assert tracker.state("s1", None).phase is FkPhase.STARTED


def test_plugin_errors_tell_the_state() -> None:
    tracker, _ = tracked()
    feed(tracker, "[Fk] La partie est déjà en pause.")
    assert tracker.state("s1", None).phase is FkPhase.PAUSED
    feed(tracker, "[Fk] La partie n'est pas en pause.")
    assert tracker.state("s1", None).phase is FkPhase.STARTED
    feed(tracker, "[Fk] La partie n'a pas encore commencé.")
    assert tracker.state("s1", None).phase is FkPhase.WAITING


def test_a_newer_save_wins_over_an_older_line() -> None:
    tracker, _ = tracked()
    feed(tracker, "[Fk] La partie est maintenant en pause.")
    later = saved("STARTED", 4, T0 + timedelta(minutes=5))
    assert tracker.state("s1", later).phase is FkPhase.STARTED


def test_start_sent_by_minecontrol() -> None:
    tracker, clock = tracked()
    old = saved("BEFORE_STARTING", 0, T0 - timedelta(minutes=2))
    tracker.sent("s1", "start")
    state = tracker.state("s1", old)
    assert state.phase == FkPhase.WAITING and state.pending == "start"
    clock.now = T0 + timedelta(seconds=61)
    assert tracker.state("s1", old).phase == FkPhase.WAITING
    later = saved("STARTED", 1, clock.now)
    assert tracker.state("s1", later).pending is None
    clock.now += timedelta(seconds=1)
    tracker.sent("s1", "stop")
    assert tracker.state("s1", later).pending == "stop"
    assert tracker.state("s1", later).phase == FkPhase.STARTED


def test_an_unconfirmed_stop_stops_blocking_the_controls() -> None:
    tracker, clock = tracked()
    file = saved("STARTED", 2, T0 - timedelta(minutes=1))
    tracker.sent("s1", "stop")
    clock.now = T0 + timedelta(seconds=119)
    assert tracker.state("s1", file).pending == "stop"
    clock.now = T0 + timedelta(seconds=121)
    state = tracker.state("s1", file)
    assert (state.pending, state.phase) == (None, FkPhase.STARTED)  # never a confirmation


def test_confirmed_day_never_comes_from_chat_or_elapsed_time() -> None:
    tracker, clock = tracked()
    file = saved("STARTED", 2, T0)
    clock.now += timedelta(minutes=2)
    feed(tracker, "<Alice> [Fk] Jour 4", "Jour 4", "[Fk] Jour 0")
    tracker.line("s1", "[Alice] [Fk] Jour 4")
    assert tracker.state("s1", file).day == 2
    feed(tracker, "[Fk] Jour 3")
    clock.now += timedelta(seconds=2)
    feed(tracker, "[Fk] La partie est maintenant en pause.")
    state = tracker.state("s1", file)
    assert (state.day, state.day_source, state.phase) == (3, "console", FkPhase.PAUSED)
    assert state.read_at == T0 + timedelta(minutes=2)
    assert tracker.state("s1", saved("STARTED", 4, clock.now)).day == 4


def test_a_run_forgets_its_lines_once_over() -> None:
    tracker, _ = tracked()
    tracker.sent("s1", "start")
    tracker.end("s1")
    assert tracker.state("s1", None).phase is FkPhase.UNKNOWN
    tracker.sent("s1", "start")
    tracker.begin("s1")
    assert tracker.state("s1", None).phase is FkPhase.UNKNOWN


def test_ready_callback() -> None:
    seen: list[str] = []
    tracker, _ = tracked()
    tracker.on_ready = seen.append
    feed(tracker, 'Done (3.549s)! For help, type "help"')
    assert seen == ["s1"]


# ---------------------------------------------------------------- the launch


def test_the_refusal_of_a_second_start_tells_that_the_countdown_runs() -> None:
    tracker, clock = tracked()
    tracker.sent("s1", "start")
    clock.now += timedelta(seconds=1)
    feed(tracker, "[Fk] La partie est déjà commencée.")
    state = tracker.state("s1", None)
    assert (state.phase, state.pending) == (FkPhase.STARTING, None)
    assert tracker.launched("s1") == T0
    clock.now = T0 + COUNTDOWN
    assert tracker.state("s1", None).phase is FkPhase.STARTED


def test_a_save_made_during_the_countdown_does_not_hide_the_game() -> None:
    tracker, clock = tracked()
    file = saved("STARTING", 0, T0)
    assert tracker.state("s1", file).phase is FkPhase.STARTING
    clock.now += COUNTDOWN
    assert tracker.state("s1", file).phase is FkPhase.STARTED


def test_a_start_refused_later_leaves_the_state_as_it_is() -> None:
    tracker, _ = tracked()
    feed(tracker, "[Fk] La partie est déjà commencée.")
    assert tracker.state("s1", None).phase is FkPhase.STARTED  # nothing was known
    feed(tracker, "[Fk] La partie est maintenant en pause.", "La partie est déjà commencée.")
    assert tracker.state("s1", None).phase is FkPhase.PAUSED
    assert tracker.launched("s1") is None  # when it started stays unknown


def test_a_game_launched_by_someone_else() -> None:
    tracker, clock = tracked()
    clock.now += timedelta(seconds=2)
    tracker.launch("s1", T0)
    assert tracker.state("s1", None).phase is FkPhase.STARTING
    assert tracker.launched("s1") == T0
    tracker.end("s1")
    tracker.launch("s1", T0)  # its server just stopped
    assert tracker.launched("s1") is None
    assert tracker.state("s1", None).phase is FkPhase.UNKNOWN


# ---------------------------------------------------------------- deaths (ADR 0068)


def test_a_death_and_its_killer_are_heard() -> None:
    """Real lines of a game: the plugin prints every death, in English."""
    tracker, clock = tracked()
    tracker.line("s1", "[16:49:05 INFO]: [Fk] Aka2 was slain by Aka1")
    clock.now += timedelta(seconds=5)
    tracker.line("s1", "[16:49:10] [Server thread/INFO]: [Fk] Ki1 fell from a high place")
    assert tracker.falls("s1") == [
        FkFall("Aka2", "Aka1", T0),
        FkFall("Ki1", None, T0 + timedelta(seconds=5)),
    ]
    assert tracker.falls("other") == []


def test_the_colours_of_the_names_are_ignored() -> None:
    tracker, _ = tracked()
    tracker.line(
        "s1",
        "[16:49:06 INFO]: \x1b[38;5;7m[\x1b[38;5;5mFk\x1b[38;5;7m] \x1b[38;5;9mAka2"
        "\x1b[38;5;7m was slain by \x1b[38;5;9mAka1\x1b[0m",
    )
    assert tracker.falls("s1") == [FkFall("Aka2", "Aka1", T0)]


@pytest.mark.parametrize(
    ("message", "killer"),
    [
        ("was slain by Ao1 using [by Nemo]", "Ao1"),
        ("was shot by Ao1", "Ao1"),
        ("was killed by Ao1 using magic", "Ao1"),
        ("was impaled by Ao1 with [Trident]", "Ao1"),
        ("was struck by lightning while fighting Ao1", "Ao1"),
        ("walked into a cactus while trying to escape Ao1", "Ao1"),
        ("was killed while trying to hurt Ao1", "Ao1"),
        ("didn't want to live in the same world as Ao1", "Ao1"),
        ("walked into the danger zone due to Ao1", "Ao1"),
        ("died because of Ao1", "Ao1"),
        ("hit the ground too hard whilst trying to escape Ao1", "Ao1"),
        ("was burnt to a crisp whilst fighting Ao1 wielding [Arc]", "Ao1"),
        ("was slain by Cave Spider", None),
        ("was killed by [Intentional Game Design]", None),
        ("was squashed by a falling anvil", None),
        ("fell out of the world", None),
        ("drowned", None),
        ("blew up", None),
    ],
)
def test_the_killer_named_by_the_official_messages(message: str, killer: str | None) -> None:
    tracker, _ = tracked()
    feed(tracker, f"[Fk] Aka1 {message}")
    assert tracker.falls("s1") == [FkFall("Aka1", killer, T0)]


@pytest.mark.parametrize(
    "line",
    [
        "<Bob> [Fk] Aka2 was slain by Aka1",
        "Aka2 was slain by Aka1",  # not told by the plugin
        "[Fk] La partie reprend.",
        "[Fk] Aka2 has made the advancement [Stone Age]",
        "[Fk] Aka2 : was slain by Aka1",
        "[Rouge] Aka2 was slain by Aka1",
    ],
)
def test_what_is_not_a_death_of_the_game(line: str) -> None:
    tracker, _ = tracked()
    feed(tracker, line)
    assert tracker.falls("s1") == []


def test_deaths_are_forgotten_with_the_run() -> None:
    tracker, _ = tracked()
    feed(tracker, "[Fk] Aka2 was slain by Aka1")
    tracker.end("s1")
    feed(tracker, "[Fk] Aka2 was slain by Aka1")  # nothing is running
    assert tracker.falls("s1") == []
    tracker.begin("s1")
    assert tracker.falls("s1") == []


# ---------------------------------------------------------------- an order typed by someone


def orders(tracker: FkTracker) -> list[str]:
    heard: list[str] = []

    def order(server_id: str, at: datetime) -> None:
        assert at == tracker._clock()
        heard.append(server_id)

    tracker.on_order = order
    return heard


TYPED = "Aka1 issued server command: /fk game stop"


def test_a_stop_typed_twice_in_game_is_told_once() -> None:
    """The plugin wants the command twice within ten seconds."""
    tracker, clock = tracked()
    heard = orders(tracker)
    feed(tracker, TYPED)
    assert heard == []
    clock.now += timedelta(seconds=9)
    feed(tracker, TYPED)
    assert heard == ["s1"]
    feed(tracker, TYPED)  # a third one is the first of another pair
    assert heard == ["s1"]


def test_a_single_or_late_or_shared_stop_is_not_one() -> None:
    tracker, clock = tracked()
    heard = orders(tracker)
    feed(tracker, TYPED)
    clock.now += timedelta(seconds=11)
    feed(tracker, TYPED)
    feed(tracker, TYPED.replace("Aka1", "Ao1"))
    feed(tracker, "<Ao1> /fk game stop", "Ao1 issued server command: /fk game pause")
    assert heard == []


def test_a_start_typed_in_game_is_told_at_once() -> None:
    tracker, _ = tracked()
    heard = orders(tracker)
    feed(tracker, "Aka1 issued server command: /fk game start")
    feed(tracker, "Aka1 issued server command: /fallenkingdom:FK game Start ")
    feed(tracker, "<Ao1> /fk game start", "Ao1 issued server command: /fk game starterInv save")
    assert heard == ["s1", "s1"]


@pytest.mark.parametrize("action", ["start", "stop"])
def test_an_order_from_the_console_tab_is_enough_alone(action: str) -> None:
    tracker, _ = tracked()
    heard = orders(tracker)
    tracker.line("s1", f"> fk game {action}")
    assert heard == ["s1"]


@pytest.mark.parametrize("action", ["start", "stop"])
def test_an_order_of_the_app_is_not_someone_elses(action: Literal["start", "stop"]) -> None:
    tracker, _ = tracked()
    heard = orders(tracker)
    tracker.sent("s1", action)
    tracker.line("s1", f"> fk game {action}")
    tracker.line("s1", f"> fk game {action}")
    assert heard == []


def test_nothing_is_told_once_the_run_is_over() -> None:
    tracker, _ = tracked()
    heard = orders(tracker)
    tracker.end("s1")
    feed(tracker, TYPED, TYPED, "Aka1 issued server command: /fk game start")
    tracker.line("s1", "> fk game stop")
    assert heard == []


@pytest.mark.parametrize(
    ("line", "told"),
    [
        (
            "§cLa partie est déjà commencée, vous ne pouvez utiliser que§o show§c ou§o help§c.",
            "running",
        ),
        ("The game has already started, you only can use show or help.", "running"),
        ("§cL'espace doit être un nombre entier compris entre 1 et 10 inclus.", "none"),
        ("The offset must be an integer between 1 and 10.", "none"),
        ("La partie est déjà commencée.", None),
        ("<Bob> The offset must be an integer between 1 and 10.", None),
    ],
)
def test_the_answers_to_the_question_without_effect(line: str, told: str | None) -> None:
    assert game_told(f"[21:54:01] [Server thread/INFO]: {line}") == told
    assert game_told(f"\x1b[m[21:54:01 INFO]: {line}") == told


# ---------------------------------------------------------------- one game after another


def test_the_save_of_a_finished_game_no_longer_counts() -> None:
    tracker, clock = tracked()
    first = saved("STARTED", 4, T0)
    clock.now += timedelta(minutes=2)
    feed(tracker, "La partie n'a pas encore commencé.")  # the first game was stopped
    assert tracker.over("s1") == clock.now
    clock.now += timedelta(minutes=1)
    feed(tracker, "[Fk] La partie est maintenant en pause.")  # a second one runs
    state = tracker.state("s1", first)
    assert (state.phase, state.day) == (FkPhase.PAUSED, None)
    clock.now += timedelta(minutes=1)
    assert tracker.state("s1", saved("STARTED", 1, clock.now)).day == 1
    tracker.begin("s1")
    assert tracker.over("s1") is None


def test_the_plugin_saves_no_more_once_a_game_was_stopped() -> None:
    """Its stop cancels its own timer, which only comes back with the server."""
    tracker, clock = tracked()
    feed(tracker, "La partie n'a pas encore commencé.")  # a pause, asked too early
    assert tracker.state("s1", None).autosave is True
    tracker.sent("s1", "start")
    feed(tracker, "La partie est déjà commencée.")
    clock.now += timedelta(minutes=30)
    tracker.sent("s1", "stop")
    feed(tracker, "La partie n'a pas encore commencé.")
    state = tracker.state("s1", None)
    assert (state.phase, state.autosave) == (FkPhase.WAITING, False)
    assert tracker.launched("s1") is None
    tracker.sent("s1", "start")
    feed(tracker, "La partie est déjà commencée.")
    state = tracker.state("s1", None)
    assert (state.phase, state.autosave) == (FkPhase.STARTING, False)
    tracker.begin("s1")
    assert tracker.state("s1", None).autosave is True


def test_a_game_stopped_by_someone_else() -> None:
    tracker, clock = tracked()
    file = saved("STARTED", 4, T0 - timedelta(minutes=1))  # nothing was heard of it
    tracker.stopped("s1")
    state = tracker.state("s1", file)
    assert (state.phase, state.day, state.autosave) == (FkPhase.WAITING, None, False)
    assert tracker.over("s1") == clock.now
    tracker.end("s1")
    tracker.stopped("s1")  # its server just stopped
    assert tracker.over("s1") is None
    assert tracker.state("s1", file).autosave is True


def test_an_awaited_answer_still_tells_the_state() -> None:
    """The one who asked takes the line, the state it tells is kept."""
    tracker, _ = tracked()
    answers = tracker.expect("s1", lambda line: "heard" if "pas encore" in line else None)
    feed(tracker, "La partie n'a pas encore commencé.")
    assert answers.get_nowait() == "heard"
    assert tracker.state("s1", None).phase is FkPhase.WAITING
