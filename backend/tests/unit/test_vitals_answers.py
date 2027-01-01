"""What a real Paper 26.1.2 answered, and what must never be taken for an answer (ADR 0104)."""

import pytest

from minecontrol.services.vitals_answers import (
    Heap,
    TickState,
    Wake,
    WorldChunks,
    read_arena,
    read_chunks,
    read_count,
    read_game_time,
    read_heap,
    read_longest,
    read_score,
    read_ticks,
    read_wake,
)
from support.vitals import CHUNKS, HEAP, MSPT, TICK_QUERY

STORAGE = "Storage minijeux:veille has the following contents: "


def test_ticks() -> None:
    ticks = read_ticks(TICK_QUERY)
    assert ticks is not None
    assert (ticks.state, ticks.target) == (TickState.RUNNING, 20.0)
    assert (ticks.average_ms, ticks.p95_ms, ticks.p99_ms) == (6.7, 2.3, 396.4)
    frozen = read_ticks(TICK_QUERY.replace("running normally", "frozen"))
    assert frozen is not None and frozen.state is TickState.FROZEN


def test_the_rest() -> None:
    assert read_longest(MSPT) == (9.5, 398.0, 1398.0)
    assert read_heap(HEAP) == Heap(636 * 2**20, 1024 * 2**20, 2048 * 2**20)
    assert read_game_time("The game time is 236773 tick(s)") == 236773
    assert read_game_time("The time is 5120") == 5120  # before 26.1
    assert read_chunks(CHUNKS) == [
        WorldChunks("minecraft:overworld", 306, 182),
        WorldChunks("minijeux:arenes", 0, 0),
    ]
    assert read_count("Test passed. Count: 106") == 106
    assert read_count("Test passed, count: 3") == 3
    assert read_count("Test failed") == 0
    assert read_score("#eveillees has 0 [mj_n]") == 0


def test_arenas_and_wakes() -> None:
    assert read_arena(STORAGE + '{i: "dropper_m2"}') == "dropper_m2"
    assert read_wake(STORAGE + '{ms: 812, i: "jump"}') == Wake("jump", 812)
    assert read_wake(STORAGE + '{i: "rush", ms: 95}') == Wake("rush", 95)


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "Unknown or incomplete command. See below for error\ntick query<--[HERE]",
        'Unknown command. Type "/help" for help.',
        "Found no elements matching eveillees",
        STORAGE + '[{i: "jump", ms: 640}, {i: "rush", ms: ...',
        "Can't get value of mj_n for #x; none is set",
        "Incorrect argument for command",
    ],
)
def test_no_answer_is_never_a_zero(answer: str) -> None:
    readers = (
        read_ticks, read_longest, read_heap, read_game_time, read_chunks, read_count,
        read_score, read_arena, read_wake,
    )  # fmt: skip
    assert [reader(answer) for reader in readers] == [None] * len(readers)
