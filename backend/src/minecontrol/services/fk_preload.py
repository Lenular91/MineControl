"""Areas loaded around the bases before a Fallen Kingdom game (ADR 0052).

The plugin teleports every player at once: the server then loads all the
bases in the same tick. ``forceload add`` answers once its chunks are loaded,
so MineControl loads them beforehand, a tile at a time. Pure functions: the
service sends the commands and waits for the answers.
"""

import re
from collections.abc import Collection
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
