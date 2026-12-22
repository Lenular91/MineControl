"""Areas loaded around the bases before a Fallen Kingdom game (ADR 0052).

The plugin teleports every player at once: the server then loads all the
bases in the same tick. ``forceload add`` answers once its chunks are loaded,
so MineControl loads them beforehand, a tile at a time. Pure functions: the
service sends the commands and waits for the answers.
"""

import gzip
import re
import struct
import zlib
from collections.abc import Callable, Collection, Sequence
from pathlib import Path

from minecontrol.services import fk_anvil, fk_terrain
from minecontrol.services.errors import ServiceError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_console import _ANSI

Chunk = tuple[int, int]
Area = tuple[int, int, int, int]  # chunk coordinates x1, z1, x2, z2, both ends included

MIN_RADIUS = 2
MAX_RADIUS = 10  # chunks around a base; further ones reach the players gradually
MAX_CHUNKS = 4000
LOAD_SIDE = 8  # saved chunks: 64 per command
GENERATE_SIDE = 4  # chunks to create are slower: 16 per command (measured, ADR 0052)
RELEASE_SIDE = 16  # forceload takes 256 chunks at most

# Only the server's own line: neither a player's chat nor another operator's command.
_HEAD = r"(?:\[[^\]]*\] ?)+: (?:System chat: )?"
_ADDED = re.compile(
    _HEAD + r"(?:Marked (?:\d+ chunks|chunk \[-?\d+, ?-?\d+\]) in \S+ (?:from .+ )?"
    r"to be force loaded|No chunks were marked for force loading)"
)
_LISTED = re.compile(
    _HEAD + r"(?:No force loaded chunks were found in \S+"
    r"|(?:\d+ force loaded chunks were|A force loaded chunk was) found in \S+ at: (?P<at>.+))"
)
_POSITION = re.compile(r"\[(-?\d+), ?(-?\d+)\]")


def radius(view_distance: int, bases: int) -> int:
    """What a player sees from the base, less when there are many bases."""
    size = max(MIN_RADIUS, min(view_distance, MAX_RADIUS))
    while size > MIN_RADIUS and bases * (2 * size + 1) ** 2 > MAX_CHUNKS:
        size -= 1
    return size


def square(x: int, z: int, size: int) -> Area:
    """The chunks around a block position."""
    cx, cz = x >> 4, z >> 4
    return cx - size, cz - size, cx + size, cz + size


def chunks(area: Area) -> set[Chunk]:
    x1, z1, x2, z2 = area
    return {(x, z) for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)}


def tiles(area: Area, side: int, avoid: Collection[Chunk] = ()) -> list[Area]:
    """Cuts ``area`` in tiles of at most ``side`` chunks, without those to ``avoid``."""
    x1, z1, x2, z2 = area
    result: list[Area] = []
    for x in range(x1, x2 + 1, side):
        for z in range(z1, z2 + 1, side):
            tile = (x, z, min(x + side - 1, x2), min(z + side - 1, z2))
            if not any(tile[0] <= cx <= tile[2] and tile[1] <= cz <= tile[3] for cx, cz in avoid):
                result.append(tile)
            elif side > 1:
                result += tiles(tile, side // 2, avoid)
    return result


def _command(action: str, area: Area) -> str:
    x1, z1, x2, z2 = (int(value) * 16 for value in area)
    return f"forceload {action} {x1} {z1} {x2} {z2}"


def add(area: Area) -> str:
    return _command("add", area)


def remove(area: Area) -> str:
    return _command("remove", area)


def added(line: str) -> str | None:
    """The server's answer to ``add``: its chunks are loaded."""
    return "added" if _ADDED.fullmatch(_ANSI.sub("", line).strip()) else None


def listed(line: str) -> str | None:
    """The server's answer to ``forceload query``: the positions, "" when none."""
    match = _LISTED.fullmatch(_ANSI.sub("", line).strip())
    return None if match is None else match["at"] or ""


def forced(positions: str) -> set[Chunk]:
    return {(int(x), int(z)) for x, z in _POSITION.findall(positions)}


# ------------------------------------------------ 1.8 to 1.10, without forceload

MARKER = "MineControlFK"
_MARKER = f"@e[type=ArmorStand,name={MARKER}]"
_MAX_LEVEL = 8 * 1024**2


def spawn(root: Path) -> tuple[int, int, int] | None:
    """The world's spawn, where chunks always stay loaded, from level.dat."""
    try:
        with gzip.open(locate(root, "level.dat")) as stream:
            data = stream.read(_MAX_LEVEL)
    except (OSError, EOFError, zlib.error, ServiceError):
        return None
    found = []
    for name in (b"SpawnX", b"SpawnY", b"SpawnZ"):
        at = data.find(b"\x03\x00\x06" + name)  # an NBT int with this name
        if at < 0 or len(data) < at + 13:
            return None
        found.append(int(struct.unpack_from(">i", data, at + 9)[0]))
    return found[0], found[1], found[2]


def summon(x: int, y: int, z: int) -> str:
    tags = f'{{CustomName:"{MARKER}",NoGravity:1b,Invisible:1b,Marker:1b,Invulnerable:1b}}'
    return f"summon ArmorStand {x} {y} {z} {tags}"


def kill() -> str:
    return f"kill {_MARKER}"


def visit(chunk: Chunk) -> str:
    """Moves the marker: looking for its ground generates the chunk, even when
    the command then fails (over water, for instance)."""
    return f"spreadplayers {chunk[0] * 16 + 8} {chunk[1] * 16 + 8} 0 1 false {_MARKER}"


_SUMMON = re.compile(_HEAD + r"(?:(?P<done>Object successfully summoned)|Cannot summon .+)")
_VISIT = re.compile(
    _HEAD + r"(?:(?:Successfully spread|Could not spread) \d+ players around "
    r"(?P<x>-?\d+\.5),(?P<z>-?\d+\.5)(?: \(.*)?|(?P<lost>That entity cannot be found))"
)


def summoned(line: str) -> str | None:
    match = _SUMMON.fullmatch(_ANSI.sub("", line).strip())
    return None if match is None else "summoned" if match["done"] else "refused"


def visited(wanted: Sequence[Chunk]) -> Callable[[str], str | None]:
    """Reads the answers to a ``visit`` of each chunk: « done » once all came,
    « lost » when the marker was not there."""
    left = {(f"{x * 16 + 8.5}", f"{z * 16 + 8.5}") for x, z in wanted}
    lost = 0

    def read(line: str) -> str | None:
        nonlocal lost
        match = _VISIT.fullmatch(_ANSI.sub("", line).strip())
        if match is None:
            return None
        if match["lost"]:
            lost += 1
        else:
            left.discard((match["x"], match["z"]))
        if len(left) > lost:
            return None
        return "lost" if lost else "done"

    return read


def missing(root: Path, wanted: set[Chunk]) -> set[Chunk]:
    """The chunks absent from the saved world. Reads the region headers only."""
    try:
        directory = fk_terrain._region(root)
    except ServiceError:
        return set(wanted)
    saved: set[Chunk] = set()
    for rx, rz in {(x >> 5, z >> 5) for x, z in wanted}:
        try:
            path = locate(directory, f"r.{rx}.{rz}.mca")
            slots = list(fk_anvil.entries(path))
        except (OSError, ServiceError, fk_anvil.InvalidChunkError):
            continue
        saved |= {(rx * 32 + slot % 32, rz * 32 + slot // 32) for slot, _, _ in slots}
    return wanted - saved
