"""What a server answers when it is asked how it feels (ADR 0104).

Every reader answers None when the text is not what it expects, never a zero: another
version may say it otherwise, or not at all.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

TICK_QUERY = "tick query"  # Minecraft 1.20.3 and later
TICK_TIMES = "mspt"  # Paper
HEAP = "tps mem"  # Paper
GAME_TIME = "time query gametime"
CHUNKS = "paper chunkinfo"

_COLOUR = re.compile(r"§.")
_N = r"(\d{1,9}(?:[.,]\d{1,6})?)"
_RATE = re.compile(rf"Target tick rate: {_N} per second")
_AVERAGE = re.compile(rf"Average time per tick: {_N} ?ms")
_PERCENTILES = re.compile(rf"P50: {_N} ?ms,? P95: {_N} ?ms,? P99: {_N} ?ms")
_TRIPLE = re.compile(rf"{_N}/{_N}/{_N}")
_HEAP = re.compile(r"Current Memory Usage: (\d{1,7})/(\d{1,7}) mb \(Max: (\d{1,7}) mb\)")
_TIME = re.compile(r"time is (\d{1,18})")
_WORLD = re.compile(r"^Chunks in (\S+):$")
_TOTAL = re.compile(r"Total: (\d+)")
_TICKING = re.compile(r"Entity ?Ticking: (\d+)", re.IGNORECASE)
_PASSED = re.compile(r"Test passed[.,] count: (\d+)", re.IGNORECASE)
_ARENA = re.compile(r'\bi: ?"([a-z0-9_]{1,40})"')
_MS = re.compile(r"\bms: ?(\d{1,9})\b")
_CONTENTS = re.compile(r"following contents: (\[.*\])\s*$", re.DOTALL)


class TickState(StrEnum):
    RUNNING = "running"
    FROZEN = "frozen"  # /tick freeze
    SPRINTING = "sprinting"  # /tick sprint


@dataclass(frozen=True, slots=True)
class Ticks:
    """The last hundred ones."""

    state: TickState
    target: float  # per second
    average_ms: float
    p95_ms: float
    p99_ms: float


@dataclass(frozen=True, slots=True)
class Heap:
    used: int  # bytes
    committed: int
    maximum: int


@dataclass(frozen=True, slots=True)
class WorldChunks:
    world: str
    loaded: int
    ticking: int | None


@dataclass(frozen=True, slots=True)
class Wake:
    arena: str
    ms: int


def _plain(text: str) -> str:
    return _COLOUR.sub("", text)


def _number(text: str) -> float:
    return float(text.replace(",", "."))


def read_ticks(text: str) -> Ticks | None:
    text = _plain(text)
    rate, average = _RATE.search(text), _AVERAGE.search(text)
    percentiles = _PERCENTILES.search(text)
    if rate is None or average is None or percentiles is None:
        return None
    state = TickState.RUNNING
    if "game is frozen" in text:
        state = TickState.FROZEN
    elif "game is sprinting" in text:
        state = TickState.SPRINTING
    return Ticks(
        state=state,
        target=_number(rate[1]),
        average_ms=_number(average[1]),
        p95_ms=_number(percentiles[2]),
        p99_ms=_number(percentiles[3]),
    )


def read_longest(text: str) -> tuple[float, float, float] | None:
    """The longest tick of the last 5 seconds, 10 seconds and minute."""
    found = _TRIPLE.findall(_plain(text).replace("avg/min/max", ""))
    if len(found) != 3:
        return None
    five, ten, minute = (_number(longest) for _, _, longest in found)
    return five, ten, minute


def read_heap(text: str) -> Heap | None:
    found = _HEAP.search(_plain(text))
    if found is None:
        return None
    used, committed, maximum = (int(value) * 2**20 for value in found.groups())
    return Heap(used, committed, maximum)


def read_game_time(text: str) -> int | None:
    found = _TIME.search(_plain(text))
    return None if found is None else int(found[1])


def read_chunks(text: str) -> list[WorldChunks] | None:
    """One line for each world, without the sum of all."""
    worlds: list[WorldChunks] = []
    lines = _plain(text).splitlines()
    for title, counts in pairwise(lines):
        world, total = _WORLD.match(title.strip()), _TOTAL.search(counts)
        if world is None or total is None:
            continue
        ticking = _TICKING.search(counts)
        worlds.append(
            WorldChunks(world[1], int(total[1]), None if ticking is None else int(ticking[1]))
        )
    return worlds or None


def read_count(text: str) -> int | None:
    """``execute if entity``: the test fails when there is nothing, which is a real zero."""
    text = _plain(text).strip()
    if text == "Test failed":
        return 0
    found = _PASSED.fullmatch(text)
    return None if found is None else int(found[1])


def read_score(text: str) -> int | None:
    found = re.search(r" has (-?\d{1,10}) \[", _plain(text))
    return None if found is None else int(found[1])


def _items(text: str) -> list[str] | None:
    found = _CONTENTS.search(_plain(text))
    if found is None:
        return None
    return re.findall(r"\{[^{}]*\}", found[1])


def read_arenas(text: str) -> list[str] | None:
    """``data get storage`` of a list of arenas; None: this server has no such list."""
    items = _items(text)
    if items is None:
        return None
    return [found[1] for item in items if (found := _ARENA.search(item))]


def read_wakes(text: str) -> list[Wake] | None:
    """Oldest first."""
    items = _items(text)
    if items is None:
        return None
    return [
        Wake(arena[1], int(ms[1]))
        for item in items
        if (arena := _ARENA.search(item)) and (ms := _MS.search(item))
    ]
