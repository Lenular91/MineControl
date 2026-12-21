"""Read a bounded subset of Anvil/NBT. Never load game code, entity data or external chunks."""

import struct
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any, BinaryIO

MAX_CHUNK = 2 * 1024 * 1024
_FIXED = (0, 1, 2, 4, 8, 4, 8)
_KEYS = frozenset(
    (
        b"id Level sections Sections Y yPos Blocks Data Palette BlockStates block_states "
        b"palette data Name Heightmaps WORLD_SURFACE HeightMap xPos zPos"
    ).split()
)


class InvalidChunkError(ValueError):
    """Truncated, unreasonably large or unsupported data."""


class _Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.left = 80000

    def advance(self, n: int) -> int:
        start = self.pos
        if n < 0 or start + n > len(self.data):
            raise InvalidChunkError
        self.pos += n
        return start

    def string(self) -> bytes:
        n = struct.unpack_from(">H", self.data, self.advance(2))[0]
        start = self.advance(n)
        return self.data[start : start + n]

    def count(self) -> int:
        n = struct.unpack_from(">i", self.data, self.advance(4))[0]
        if n < 0:
            raise InvalidChunkError
        return int(n)

    def value(self, kind: int, depth: int, keep: bool) -> Any:
        self.left -= 1
        if depth > 32 or self.left < 0:
            raise InvalidChunkError
        if 1 <= kind <= 6:
            start = self.advance(_FIXED[kind])
            return int.from_bytes(self.data[start : self.pos], signed=True) if keep else None
        if kind in (7, 11, 12):
            n = self.count() * (1 if kind == 7 else 4 if kind == 11 else 8)
            start = self.advance(n)
            return self.data[start : self.pos] if keep else None
        if kind == 8:
            return self.string()
        if kind == 9:
            child = self.data[self.advance(1)]
            size = self.count()
            if 1 <= child <= 6:
                self.advance(size * _FIXED[child])
                return []
            if size > 8192 or (child == 0 and size):
                raise InvalidChunkError
            if keep:
                return [self.value(child, depth + 1, True) for _ in range(size)]
            for _ in range(size):
                self.value(child, depth + 1, False)
            return None
        if kind == 10:
            fields: dict[bytes, Any] = {}
            while child := self.data[self.advance(1)]:
                name = self.string()
                if keep and (name in _KEYS or name == b""):
                    fields[name] = self.value(child, depth + 1, True)
                else:
                    self.value(child, depth + 1, False)
            return fields
        raise InvalidChunkError

    def read(self) -> dict[bytes, Any]:
        if self.data[self.advance(1)] != 10:
            raise InvalidChunkError
        self.string()
        root: dict[bytes, Any] = self.value(10, 0, True)
        inner = root.get(b"Level", root)
        if not isinstance(inner, dict):
            raise InvalidChunkError
        return inner


def unpack(stream: BinaryIO, sector: int, sectors: int) -> bytes:
    if sector < 2 or not sectors:
        raise InvalidChunkError
    stream.seek(sector * 4096)
    header = stream.read(5)
    if len(header) != 5:
        raise InvalidChunkError
    length, codec = struct.unpack(">IB", header)
    if not 1 < length <= sectors * 4096 - 4:
        raise InvalidChunkError
    raw = stream.read(length - 1)
    if len(raw) != length - 1:
        raise InvalidChunkError
    if codec == 3:
        return raw
    if codec not in (1, 2):
        raise InvalidChunkError
    reader = zlib.decompressobj(31 if codec == 1 else 15)
    try:
        payload = reader.decompress(raw, MAX_CHUNK + 1)
    except zlib.error as exc:
        raise InvalidChunkError from exc
    if not reader.eof or len(payload) > MAX_CHUNK:
        raise InvalidChunkError
    return payload


def entries(path: Path) -> Iterator[tuple[int, int, int]]:
    with path.open("rb") as stream:
        index = stream.read(4096)
    if len(index) != 4096:
        raise InvalidChunkError
    for i, (loc,) in enumerate(struct.iter_unpack(">I", index)):
        if loc:
            yield i, loc >> 8, loc & 255


def chunk(stream: BinaryIO, sector: int, sectors: int) -> dict[bytes, Any]:
    return _Reader(unpack(stream, sector, sectors)).read()


# Block IDs before the Flattening. Keep construction and colour markers
# distinguishable even in upgraded worlds with untouched legacy chunks.
_OLD = {
    0: "air",
    1: "stone",
    2: "grass_block",
    3: "dirt",
    4: "cobblestone",
    5: "oak_planks",
    7: "bedrock",
    8: "water",
    9: "water",
    10: "lava",
    11: "lava",
    12: "sand",
    13: "gravel",
    17: "oak_log",
    18: "oak_leaves",
    20: "glass",
    22: "lapis_block",
    24: "sandstone",
    30: "cobweb",
    31: "short_grass",
    32: "dead_bush",
    37: "dandelion",
    38: "poppy",
    41: "gold_block",
    42: "iron_block",
    43: "stone_slab",
    44: "stone_slab",
    45: "bricks",
    47: "bookshelf",
    48: "mossy_cobblestone",
    49: "obsidian",
    50: "torch",
    53: "oak_stairs",
    54: "chest",
    56: "diamond_ore",
    57: "diamond_block",
    58: "crafting_table",
    60: "farmland",
    67: "cobblestone_stairs",
    78: "snow",
    79: "ice",
    80: "snow_block",
    81: "cactus",
    82: "clay",
    85: "oak_fence",
    87: "netherrack",
    89: "glowstone",
    98: "stone_bricks",
    106: "vine",
    109: "stone_brick_stairs",
    110: "mycelium",
    112: "nether_bricks",
    125: "oak_slab",
    126: "oak_slab",
    133: "emerald_block",
    134: "spruce_stairs",
    139: "cobblestone_wall",
    152: "redstone_block",
    155: "quartz_block",
    159: "terracotta",
    161: "acacia_leaves",
    162: "acacia_log",
    168: "prismarine",
    169: "sea_lantern",
    172: "terracotta",
    174: "packed_ice",
    175: "tall_grass",
    179: "red_sandstone",
    208: "dirt_path",
    213: "magma_block",
}
_COLOURS = [
    "white",
    "orange",
    "magenta",
    "light_blue",
    "yellow",
    "lime",
    "pink",
    "gray",
    "light_gray",
    "cyan",
    "purple",
    "blue",
    "brown",
    "green",
    "red",
    "black",
]
_DYED = {
    35: "wool",
    95: "stained_glass",
    159: "terracotta",
    160: "stained_glass_pane",
    171: "carpet",
    251: "concrete",
    252: "concrete_powder",
}
_AIR = frozenset(("air", "void_air", "cave_air", "structure_void"))


def _name(entry: Any) -> str:
    if isinstance(entry, dict):
        entry = entry.get(b"Name", entry.get(b"id", entry.get(b"")))
    if not isinstance(entry, bytes) or len(entry) > 256:
        raise InvalidChunkError
    return entry.removeprefix(b"minecraft:").decode("ascii", "replace")


class _Section:
    def __init__(self, section: dict[bytes, Any]):
        self.old = section.get(b"Blocks")
        self.colour = section.get(b"Data", b"")
        if self.old is not None:
            if (
                not isinstance(self.old, bytes)
                or len(self.old) != 4096
                or not isinstance(self.colour, bytes)
            ):
                raise InvalidChunkError
            return
        states = section.get(b"block_states", section)
        if not isinstance(states, dict):
            raise InvalidChunkError
        palette = states.get(b"palette", states.get(b"Palette", [b"air"]))
        if not isinstance(palette, list) or not 1 <= len(palette) <= 4096:
            raise InvalidChunkError
        self.names = [_name(entry) for entry in palette]
        self.bits = max(4, (len(self.names) - 1).bit_length())
        self.per_word = 64 // self.bits
        raw = states.get(b"data", states.get(b"BlockStates", b""))
        if not isinstance(raw, bytes) or len(raw) > 8192 or len(raw) % 8:
            raise InvalidChunkError
        self.words: tuple[int, ...] = struct.unpack(f">{len(raw) // 8}Q", raw)
        self.padded = len(self.words) == (4095 // self.per_word) + 1
        if not self.padded and len(self.words) != 64 * self.bits and len(self.names) != 1:
            raise InvalidChunkError

    def at(self, index: int) -> str:
        if self.old is not None:
            number = self.old[index]
            if number in _DYED and len(self.colour) == 2048:
                colour = (self.colour[index // 2] >> (index % 2 * 4)) & 15
                return f"{_COLOURS[colour]}_{_DYED[number]}"
            return _OLD.get(number, "other")
        if len(self.names) == 1:
            return self.names[0]
        if self.padded:
            word, slot = divmod(index, self.per_word)
            value = self.words[word] >> (slot * self.bits)
        else:
            word, shift = divmod(index * self.bits, 64)
            value = self.words[word] >> shift
            if shift + self.bits > 64:
                value |= self.words[word + 1] << (64 - shift)
        slot = value & ((1 << self.bits) - 1)
        if slot >= len(self.names):
            raise InvalidChunkError
        return self.names[slot]


def _heights(level: dict[bytes, Any], top: int) -> list[int]:
    legacy = level.get(b"HeightMap")
    if isinstance(legacy, bytes) and len(legacy) == 1024:
        return [v - 1 if 0 < v <= 256 else top for (v,) in struct.iter_unpack(">i", legacy)]
    tables = level.get(b"Heightmaps")
    if isinstance(tables, dict):
        heights = tables.get(b"WORLD_SURFACE")
        if isinstance(heights, bytes) and len(heights) == 296:
            words = struct.unpack(">37Q", heights)
            low = level.get(b"yPos", 0)
            if not isinstance(low, int) or not -128 <= low <= 127:
                raise InvalidChunkError
            return [low * 16 - 1 + ((words[i // 7] >> (9 * (i % 7))) & 511) for i in range(256)]
    return [top] * 256


def surface(level: dict[bytes, Any]) -> list[tuple[int, str]]:
    """One top block for each local z*16+x. Skip vertical sections that contain only air."""
    sections = level.get(b"sections", level.get(b"Sections", []))
    if not isinstance(sections, list) or len(sections) > 64:
        raise InvalidChunkError
    rows: dict[int, dict[bytes, Any]] = {}
    for section in sections:
        if not isinstance(section, dict):
            raise InvalidChunkError
        sy = section.get(b"Y")
        if not isinstance(sy, int) or not -128 <= sy <= 127:
            raise InvalidChunkError
        if b"Blocks" in section or b"Palette" in section or b"block_states" in section:
            rows[sy] = section
    if not rows:
        return []
    if all(b"Blocks" in row for row in rows.values()):
        # Pre-flattening HeightMap ignores snow, flags and other translucent
        # details. Inspect each column top-down with bounded 16-byte slices.
        old = [(sy, _Section(rows[sy])) for sy in sorted(rows, reverse=True)]
        legacy_result: list[tuple[int, str]] = []
        for i in range(256):
            for sy, legacy in old:
                if legacy.old is None:
                    continue
                column = legacy.old[i::256].rstrip(b"\x00")
                if column:
                    local = len(column) - 1
                    legacy_result.append((sy * 16 + local, legacy.at(local * 256 + i)))
                    break
            else:
                legacy_result.append((0, "air"))
        return legacy_result
    top = max(rows) * 16 + 15
    lower = min(rows) * 16
    heights = _heights(level, top)
    cache: dict[int, _Section] = {}
    result = []
    for i, y in enumerate(heights):
        y = min(y, top)
        while y >= lower:
            sy = y // 16
            if sy not in rows:
                y = sy * 16 - 1
                continue
            if sy not in cache:
                cache[sy] = _Section(rows[sy])
            section = cache[sy]
            if section.old is None and len(section.names) == 1 and section.names[0] in _AIR:
                y = sy * 16 - 1  # an empty section: skip its 16 layers at once
                continue
            block = section.at((y % 16) * 256 + i)
            if block not in _AIR:
                result.append((y, block))
                break
            y -= 1
        else:
            result.append((0, "air"))
    return result
