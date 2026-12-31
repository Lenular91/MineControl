"""The blocks of an arena, read in the files of the test server: what a game left behind it shows here."""

import collections
import math
from pathlib import Path

from lab import IN, Arena, Lab
from protocol import Reader

from minecontrol.services import fk_anvil

Place = tuple[int, int, int]


def _section(section: dict) -> tuple[tuple[str, ...], tuple[int, ...]]:
    states = section.get("block_states") or {}
    palette = []
    for entry in states.get("palette", []):
        kept = ",".join(f"{k}={v}" for k, v in sorted(entry.get("Properties", {}).items()))
        palette.append(entry["Name"].removeprefix("minecraft:") + (f"[{kept}]" if kept else ""))
    return tuple(palette), states.get("data", ())


def blocks(section: tuple[tuple[str, ...], tuple[int, ...]]) -> list[str]:
    """The 4096 blocks of a section, in the order x, z, y."""
    palette, data = section
    if len(palette) < 2 or not data:
        return [palette[0] if palette else "air"] * 4096
    bits = max(4, math.ceil(math.log2(len(palette))))
    many, mask, found = 64 // bits, (1 << bits) - 1, []
    for word in data:
        for _ in range(many):
            found.append(palette[word & mask])
            word >>= bits
    return found[:4096]


def _runs(block: str) -> bool:
    """Air, or water on its way: only its sources stay, the rest comes and goes with the chunks."""
    return block == "air" or block.startswith("water[") and "level=0" not in block


class Map:
    """A picture of an arena at one moment. The world must have been saved (``saved``)."""

    def __init__(self, lab: Lab, arena: Arena, half: int = 100):
        folder = next((lab.home / "world").glob("**/arenes/region"))
        self.sections: dict[Place, tuple] = {}
        self.x = arena.x
        west, east = (arena.x - half) >> 4, (arena.x + half) >> 4
        north, south = -half >> 4, half >> 4
        for rx in range(west >> 5, (east >> 5) + 1):
            for rz in range(north >> 5, (south >> 5) + 1):
                path = folder / f"r.{rx}.{rz}.mca"
                if path.exists():
                    self._region(path, rx * 32, rz * 32, (west, east, north, south))

    def _region(self, path: Path, rx: int, rz: int, limits: tuple[int, int, int, int]) -> None:
        west, east, north, south = limits
        with path.open("rb") as stream:
            for index, sector, sectors in fk_anvil.entries(path):
                cx, cz = rx + index % 32, rz + index // 32
                if west <= cx <= east and north <= cz <= south:
                    chunk = Reader(fk_anvil.unpack(stream, sector, sectors)).file()
                    for section in chunk.get("sections", []):
                        self.sections[cx, section["Y"], cz] = _section(section)

    def find(self, block: str, low: int = -64, high: int = 320) -> list[Place]:
        """Where a block is, x from the middle of the arena."""
        found = []
        for (cx, cy, cz), section in self.sections.items():
            if high < cy * 16 or low > cy * 16 + 15 or not any(p.partition("[")[0] == block for p in section[0]):
                continue
            for k, name in enumerate(blocks(section)):
                y = cy * 16 + (k >> 8)
                if low <= y <= high and name.partition("[")[0] == block:
                    found.append((cx * 16 + (k & 15) - self.x, y, cz * 16 + (k >> 4 & 15)))
        return found

    def changes(self, other: "Map") -> dict[tuple[str, str], list[Place]]:
        """What is no longer the same in another picture: {(was, is): places}."""
        found: dict[tuple[str, str], list[Place]] = collections.defaultdict(list)
        for key in self.sections.keys() | other.sections.keys():
            one, two = (m.sections.get(key, (("air",), ())) for m in (self, other))
            if one == two:
                continue
            cx, cy, cz = key
            for k, (was, now) in enumerate(zip(blocks(one), blocks(two), strict=True)):
                if was != now and not (_runs(was) and _runs(now)):
                    place = (cx * 16 + (k & 15) - self.x, cy * 16 + (k >> 8), cz * 16 + (k >> 4 & 15))
                    found[was, now].append(place)
        return dict(found)


def saved(lab: Lab) -> None:
    lab("save-all flush")


def entities(lab: Lab, arena: Arena, half: int = 100) -> int:
    """Everything but the players, in the chunks that are loaded."""
    box = f"x={arena.x - half},y=-64,z={-half},dx={2 * half},dy=400,dz={2 * half}"
    return lab.many(f"@e[type=!player,{box}]", IN)
