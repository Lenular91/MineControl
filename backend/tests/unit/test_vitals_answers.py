"""What a real Paper 26.1.2 answered, and what must never be taken for an answer (ADR 0104)."""

import pytest

from minecontrol.services.vitals_answers import (
    Heap,
    TickState,
    Wake,
    WorldChunks,
    read_arenas,
    read_chunks,
    read_count,
    read_game_time,
    read_heap,
    read_longest,
    read_score,
    read_ticks,
    read_wakes,
)

TICK_QUERY = (
    "The game is running normallyTarget tick rate: 20.0 per second.\nAverage time per tick: "
    "6.7ms (Target: 50.0ms)Percentiles: P50: 0.8ms P95: 2.3ms P99: 396.4ms. Sample: 100"
)
HEAP = (
    "§6TPS from last 1m, 5m, 15m: §e17,7§r, §e17,7§r, §e17,7\n§6Current Memory Usage: "
    "§a636/1024 mb (Max: 2048 mb)\n§cWarning: §6Memory usage on modern garbage collectors"
)
MSPT = (
    "§6Server tick times §e(§7avg§e/§7min§e/§7max§e)§6 from last 5s§7,§6 10s§7,§6 1m§e:\n"
    "§6◴ §a6,7§7/§a0,4§7/§a9,5§e, §a6,7§7/§a0,4§7/§c398,0§e, §a6,7§7/§a0,4§7/§c1398,0\n"
)
CHUNKS = (
    "§9Chunks in §aminecraft:overworld§r:\n§9Total: §3306§9 Inactive: §30§9 Full: §366§9 "
    "Block Ticking: §358§9 Entity Ticking: §3182\n§9Chunks in §aminijeux:arenes§r:\n§9Total: "
    "§30§9 Inactive: §30§9 Full: §30§9 Block Ticking: §30§9 Entity Ticking: §30\n§9Chunks in "
    "§aall listed worlds§3:\n§9Total: §3306§9 Inactive: §30§9 Full: §366§9 Block Ticking: "
    "§358§9 Entity Ticking: §3182\n"
)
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
    assert read_arenas(STORAGE + '[{i: "jump"}, {i: "dropper_m2"}]') == ["jump", "dropper_m2"]
    assert read_arenas(STORAGE + "[]") == []
    assert read_wakes(STORAGE + '[{ms: 812, i: "jump"}, {i: "rush", ms: 95}]') == [
        Wake("jump", 812),
        Wake("rush", 95),
    ]


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "Unknown or incomplete command. See below for error\ntick query<--[HERE]",
        'Unknown command. Type "/help" for help.',
        "Found no elements matching eveillees",
        "Can't get value of mj_n for #x; none is set",
        "Incorrect argument for command",
    ],
)
def test_no_answer_is_never_a_zero(answer: str) -> None:
    readers = (
        read_ticks, read_longest, read_heap, read_game_time, read_chunks, read_count,
        read_score, read_arenas, read_wakes,
    )  # fmt: skip
    assert [reader(answer) for reader in readers] == [None] * len(readers)
