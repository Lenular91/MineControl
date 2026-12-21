"""Short-lived player observations, exclusively from vanilla server replies."""

import math
import re
import threading
import time
from dataclasses import dataclass

# Only these two fields. Never ask for the whole player's NBT (inventory, etc.).
QUERIES = (
    "minecraft:execute as @a run data get entity @s Dimension",
    "minecraft:execute as @a run data get entity @s Pos",
)
_HEADER = re.compile(
    r"^\[\d{2}:\d{2}:\d{2}(?: INFO\]|\] \[Server thread/INFO\]): "
    r"([a-zA-Z0-9_]{3,16}) has the following entity data: (.{1,160})$",
    re.ASCII,
)
_DOUBLE = r"(-?\d{1,17}(?:\.\d{1,24})?(?:[eE][+-]?\d{1,3})?)[dD]"
_POS = re.compile(rf"\[{_DOUBLE}, *{_DOUBLE}, *{_DOUBLE}\]", re.ASCII)
_DIMENSION = re.compile(r'([\'"])([a-z0-9_.-]{1,32}:[a-z0-9_/.-]{1,64})\1')


@dataclass(frozen=True)
class PlayerLocation:
    dimension: str
    x: int
    y: int
    z: int


@dataclass(frozen=True)
class FkOnlinePlayer:
    name: str
    location: PlayerLocation | None


@dataclass(frozen=True)
class FkRoster:
    supported: bool
    players: list[FkOnlinePlayer] | None


class Sample:
    """One bounded batch per server run. Multiple viewers can share the batch."""

    def __init__(self, names: list[str]) -> None:
        self.started = time.monotonic()
        self._expected = {name.casefold() for name in names}
        self._worlds: dict[str, str] = {}
        self._points: dict[str, tuple[int, int, int]] = {}
        self._lock = threading.Lock()
        self._done = threading.Event()

    def feed(self, line: str) -> None:
        if self._done.is_set() or time.monotonic() - self.started > 1.5:
            return
        match = _HEADER.fullmatch(line)
        if not match or (name := match[1].casefold()) not in self._expected:
            return
        with self._lock:
            if dim := _DIMENSION.fullmatch(match[2]):
                self._worlds[name] = dim[2]
            elif pos := _POS.fullmatch(match[2]):
                x, y, z = (float(value) for value in pos.groups())
                if not (abs(x) <= 30_000_000 and abs(z) <= 30_000_000 and abs(y) <= 30_000_000):
                    return
                self._points[name] = (math.floor(x), math.floor(y), math.floor(z))
            if len(self._worlds) == len(self._points) == len(self._expected):
                self._done.set()

    def read(self) -> dict[str, PlayerLocation]:
        self._done.wait(max(0, self.started + 1.5 - time.monotonic()))
        with self._lock:
            self._done.set()
            return {
                name: PlayerLocation(self._worlds[name], *point)
                for name, point in self._points.items()
                if name in self._worlds
            }
