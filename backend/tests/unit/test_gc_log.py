"""The pauses of Java's memory cleaner, from the log it writes (ADR 0104)."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from minecontrol.services.gc_log import FILE, GcLog, prepare, read_pause
from support.links import link

AT = datetime.fromisoformat("2026-12-31T12:00:00.000+01:00")
MIB = 2**20


def _line(seconds: int, kind: str, sizes: str = "512M->200M(1024M)", ms: str = "12.345") -> str:
    at = (AT + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.000%z")
    return f"[{at}] GC({seconds}) Pause {kind} {sizes} {ms}ms\n"


YOUNG = "Young (Normal) (G1 Evacuation Pause)"


def test_a_pause_is_read() -> None:
    pause = read_pause(_line(3, YOUNG).strip())
    assert pause is not None
    assert (pause.after, pause.committed, pause.ms) == (200 * MIB, 1024 * MIB, 12.345)
    assert (pause.at, pause.full) == (AT + timedelta(seconds=3), False)
    full = read_pause(_line(3, "Full (G1 Compaction Pause)").strip())
    assert full is not None and full.full


@pytest.mark.parametrize(
    "line",
    [
        "[2026-12-31T12:00:00.000+0100] Using G1",
        "[2026-12-31T12:00:00.000+0100] GC(4) Concurrent Mark Cycle 52.126ms",
        "Pause Young 1M->1M(1M) 1ms",
        "",
    ],
)
def test_what_does_not_stop_the_game_is_no_pause(line: str) -> None:
    assert read_pause(line) is None


def test_the_log_is_read_as_it_grows(tmp_path: Path) -> None:
    log = GcLog(tmp_path)
    assert log.read() is None  # no file: not « no pause »
    (tmp_path / "logs").mkdir()
    file = tmp_path / FILE
    first, second = _line(0, YOUNG), _line(5, YOUNG, ms="30.000")
    file.write_text(first + second[:20], encoding="utf-8", newline="\n")
    assert [pause.ms for pause in log.read() or []] == [12.345]
    with file.open("a", encoding="utf-8", newline="\n") as more:
        more.write(second[20:])
    assert [pause.ms for pause in log.read() or []] == [30.0]
    assert log.read() == []
    # Java begins another file, with a line at the end of the older one
    with file.open("a", encoding="utf-8", newline="\n") as more:
        more.write(_line(1000, YOUNG, ms="7.000"))
    file.replace(file.with_name(file.name + ".0"))
    file.write_text(_line(1001, "Full (Allocation)", ms="99.000"), encoding="utf-8", newline="\n")
    assert [pause.ms for pause in log.read() or []] == [7.0, 99.0]

    summary = log.summary(AT + timedelta(seconds=1002))
    assert (summary.pauses, summary.full, summary.longest_ms) == (4, 1, 99.0)
    assert (summary.recent_pauses, summary.recent_total_ms) == (2, 106.0)
    later = log.summary(AT + timedelta(hours=3))
    assert (later.recent_pauses, later.recent_average_ms, later.recent_longest_ms) == (
        0,
        None,
        None,
    )


def test_the_options_follow_java(tmp_path: Path) -> None:
    assert prepare(tmp_path, 8) == ()  # it would refuse to start
    assert prepare(tmp_path, 11) == (
        "-Xlog:gc:file=logs/minecontrol-gc.log:time:filecount=1,filesize=2M",
    )
    assert prepare(tmp_path, 25)[1:] == ("-Xlog:async",)
    (tmp_path / FILE).write_text("the last run")
    prepare(tmp_path, 25)
    assert not (tmp_path / FILE).exists()


def test_a_log_that_cannot_be_written_never_stops_a_server(tmp_path: Path) -> None:
    blocked, linked, outside = (tmp_path / name for name in ("blocked", "linked", "outside"))
    for folder in (blocked, linked, outside):
        folder.mkdir()
    (blocked / "logs").write_text("a file")
    assert prepare(blocked, 25) == ()
    link(outside, linked / "logs")
    assert prepare(linked, 25) == ()
    assert list(outside.iterdir()) == []
