"""Fallen Kingdom: the game's state, from the plugin's save file and real console lines."""

from datetime import UTC, datetime, timedelta

from minecontrol.services.fk_console import FkPhase, FkSaved, FkTracker, read_save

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
    assert (state.phase, state.day) == (FkPhase.STARTING, None)
    # The plugin's start sequence is over after about 40 s.
    clock.now = T0 + timedelta(seconds=61)
    assert tracker.state("s1", old).phase is FkPhase.STARTED
    tracker.sent("s1", "stop")
    assert tracker.state("s1", old).phase is FkPhase.WAITING
    tracker.sent("s1", "pause")  # its answer comes from the console
    assert tracker.state("s1", old).phase is FkPhase.WAITING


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
