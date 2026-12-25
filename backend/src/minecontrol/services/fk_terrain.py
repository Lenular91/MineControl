"""Overworld relief and measured FK base positions. All coordinates refer to block centres."""

import base64
import io
import math
import re
import secrets
import struct
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import cast

from PIL import Image, ImageChops

from minecontrol.services import fk_anvil
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_maps import Arena
from minecontrol.services.worlds import active_terrain

_PALETTE = {
    "stone": "9193a0",
    "grass_block": "80af54",
    "short_grass": "80b052",
    "tall_grass": "78a94a",
    "grass": "80b052",
    "dirt": "916948",
    "coarse_dirt": "856350",
    "podzol": "685039",
    "farmland": "9d6d42",
    "dirt_path": "bb9559",
    "gravel": "968b8a",
    "cobblestone": "797876",
    "mossy_cobblestone": "738265",
    "snow": "e6f4ff",
    "snow_block": "f7fbff",
    "powder_snow": "d4e4ff",
    "water": "3873ba",
    "ice": "8cbbec",
    "packed_ice": "8db6de",
    "blue_ice": "719dd7",
    "sand": "e8d294",
    "red_sand": "bd692a",
    "lava": "ed631c",
    "obsidian": "2f253d",
    "netherrack": "762f30",
    "clay": "a1aabc",
    "bedrock": "484451",
    "bricks": "b76650",
    "glass": "b0d1db",
    "blue_terracotta": "504868",
    "cyan_terracotta": "565c69",
    "light_blue_terracotta": "7c7898",
    "wheat": "c7ab47",
    "cherry_leaves": "f0a8c4",
    "pink_petals": "e9a3c0",
    "sugar_cane": "96c66d",
    "cactus": "4a8435",
    "gold_block": "ffcd4e",
    "hay_block": "cdae39",
    "glowstone": "f6c463",
    "diamond_block": "55caca",
    "emerald_block": "27c683",
    "lapis_block": "2f5196",
    "redstone_block": "b52424",
    "air": "11121d",
}
_DYES = {
    "white": "f5f3ed",
    "black": "252530",
    "orange": "ed8b2f",
    "light_blue": "58afe8",
    "blue": "305ed1",
    "light_gray": "aca8a7",
    "gray": "454950",
    "pink": "ec8fbb",
    "green": "508445",
    "lime": "87c440",
    "cyan": "1c939c",
    "red": "de4243",
    "brown": "895134",
    "yellow": "fee055",
    "magenta": "c85ebe",
    "purple": "8f4bc4",
}
_MATERIALS = [
    ("leaves", "345f40"),
    ("moss", "68933e"),
    ("vine", "517a40"),
    ("flower", "87a952"),
    ("sandstone", "efcf94"),
    ("spruce", "77553b"),
    ("dark_oak", "523a29"),
    ("birch", "dab984"),
    ("oak", "b38753"),
    ("wood", "a47a54"),
    ("planks", "996939"),
    ("stone", "88868a"),
    ("quartz", "f2eade"),
    ("wool", "eee3d7"),
    ("deepslate", "4b4954"),
    ("terracotta", "b26e50"),
    ("prismarine", "559796"),
    ("ice", "98b5e7"),
    ("snow", "e6f4ff"),
    ("cherry", "deabaf"),
    ("mushroom", "bb644b"),
]


@lru_cache(maxsize=1024)
def colour(name: str) -> tuple[int, int, int]:
    shade = _PALETTE.get(name)
    if not shade:
        shade = next((v for k, v in _DYES.items() if name.startswith(k + "_")), None)
    if not shade:
        shade = next((v for k, v in _MATERIALS if k in name), "958076")
    return (int(shade[:2], 16), int(shade[2:4], 16), int(shade[4:], 16))


class Relief:
    def __init__(self, width: int, height: int, x: int, z: int):
        self.x = x
        self.z = z
        self.pixels = Image.new("RGB", (width, height), colour("air"))
        self.material = Image.new("L", (width, height))
        self.codes: dict[str, int] = {}
        self.level = Image.new("I", (width, height), -4096)

    def put(self, x: int, z: int, blocks: list[tuple[int, str]]) -> None:
        tile = Image.new("RGB", (16, 16))
        tile.putdata([colour(block) for y, block in blocks])
        offset = (x - self.x, z - self.z)
        self.pixels.paste(tile, offset)
        self.material.paste(
            Image.frombytes("L", (16, 16), bytes(self.code(block) for y, block in blocks)), offset
        )
        self.level.paste(
            Image.frombytes(
                "I",
                (16, 16),
                struct.pack("=256i", *(y if block != "air" else -4096 for y, block in blocks)),
            ),
            offset,
        )

    def code(self, block: str) -> int:
        if block in (
            "air",
            "water",
            "lava",
            "leaves",
            "void_air",
            "bedrock",
            "other",
        ) or block.endswith("_leaves"):
            return 0
        if block not in self.codes:
            if len(self.codes) >= 255:
                return 0
            self.codes[block] = len(self.codes) + 1
        return self.codes[block]

    def shaded(self) -> Image.Image:
        height = self.level.point(lambda v: v * 0.65 + 45).convert("L")
        north = ImageChops.offset(height, 1, 1)
        shade = ImageChops.subtract(height, north, scale=0.07, offset=128).point(
            lambda i: max(65, min(161, i))
        )
        return ImageChops.add(self.pixels, Image.merge("RGB", (shade, shade, shade)), offset=-128)


@dataclass(frozen=True)
class BaseSite:
    x: int
    z: int
    radius: int
    flag: str


_SEGMENT = re.compile(rb"([\x01-\xff])\1{8,400}")
_FLAGS = {
    "red": "rouge",
    "blue": "bleu",
    "green": "vert",
    "yellow": "jaune",
    "purple": "violet",
    "orange": "orange",
    "cyan": "cyan",
    "pink": "rose",
    "lime": "lime",
    "light_blue": "aqua",
    "white": "blanc",
}


def _flag(relief: Relief, x: int, z: int) -> str:
    colours = {
        code: _FLAGS.get(block.split("_wool")[0].split("_concrete")[0], "")
        for block, code in relief.codes.items()
        if code and block.endswith(("_wool", "_concrete"))
    }
    nearby = relief.material.crop((x - 3, z - 3, x + 4, z + 4))
    found = {
        colours[key]
        for n, key in (cast(list[tuple[int, int]], nearby.getcolors() or []))
        if n >= 2 and key in colours and colours[key]
    }
    return found.pop() if len(found) == 1 else ""


def detect(relief: Relief) -> list[BaseSite]:
    """Look for repeated square plots with straight, level, contrasting edges.

    Opposite edges must line up. The centre may have a mast, a chest or a
    structure. Require at least two matching footprints to avoid lone roofs.
    """
    raw = relief.material.tobytes()
    width, height = relief.material.size
    squares: dict[int, list[BaseSite]] = defaultdict(list)
    for row in range(1, height - 1):
        for run in _SEGMENT.finditer(raw, row * width, (row + 1) * width):
            left = run.start() - row * width
            length = run.end() - run.start()
            if length % 2 == 0 or length > 401 or left < 1 or left + length >= width:
                continue
            value = raw[run.start()]
            # A post can occupy both top corners, leaving the first full
            # horizontal scanline one block below the real perimeter.
            above = raw[run.start() - width : run.end() - width].count(value)
            start = row - int(above >= length * 0.85)
            bottom = start + length - 1
            right = left + length - 1
            if start < 1 or bottom + 1 >= height:
                continue
            if (
                raw[(start - 1) * width + left : (start - 1) * width + right + 1].count(value)
                > length // 3
            ):
                continue
            if raw[bottom * width + left : bottom * width + right + 1].count(value) < length * 0.85:
                continue
            if (
                raw[(bottom + 1) * width + left : (bottom + 1) * width + right + 1].count(value)
                > length // 3
            ):
                continue
            if any(
                raw[start * width + u : bottom * width + u + 1 : width].count(value) < length * 0.85
                for u in (left, right)
            ):
                continue
            if any(
                raw[start * width + u : bottom * width + u + 1 : width].count(value) > length // 3
                for u in (left - 1, right + 1)
            ):
                continue
            levels = relief.level
            corners = [
                cast(int, levels.getpixel((u, v))) for u in (left, right) for v in (start, bottom)
            ]
            if max(corners) - min(corners) > 1:
                continue
            radius = length // 2
            x, z = left + radius, start + radius
            bucket = squares[radius]
            if len(bucket) < 11 and not any(
                b.x == x + relief.x and b.z == z + relief.z for b in bucket
            ):
                bucket.append(BaseSite(x + relief.x, z + relief.z, radius, _flag(relief, x, z)))
    for radius in sorted(squares, reverse=True):
        group = squares[radius]
        if len(group) < 2 or len(group) > 10:
            continue
        if any(
            math.hypot(a.x - b.x, a.z - b.z) < radius * 4
            for i, a in enumerate(group)
            for b in group[:i]
        ):
            continue
        return sorted(group, key=lambda b: (-b.x, b.z))
    return []


@dataclass(frozen=True)
class Survey:
    token: str
    world: str
    x: int
    z: int
    size: int
    png: str
    chunks: int
    skipped: int
    clipped: bool
    sites: list[BaseSite]
    assigned: list[BaseSite]
    proposed: Arena | None


def distribute(sites: list[BaseSite], colours: list[str]) -> list[BaseSite]:
    if len(colours) < 2 or len(colours) > len(sites):
        return []

    def separation(points: tuple[BaseSite, ...]) -> float:
        return min(
            math.hypot(a.x - b.x, a.z - b.z) for i, a in enumerate(points) for b in points[:i]
        )

    # For fewer teams, favour distant bases over adjacent ones.
    options: list[tuple[BaseSite, ...]] = list(combinations(sites, len(colours)))
    best = max(options, key=separation)
    available = list(best)
    mapping: dict[int, BaseSite] = {}
    for i, flag in enumerate(colours):
        matched = next((site for site in available if site.flag and site.flag == flag), None)
        if matched:
            mapping[i] = matched
            available.remove(matched)
    return [mapping[i] if i in mapping else available.pop(0) for i in range(len(colours))]


def _region(root: Path) -> Path:
    for folder in ("dimensions/minecraft/overworld/region", "region"):
        directory = locate(root, folder)
        if directory.is_dir():
            return directory
    raise RuleViolationError("fk_no_terrain", "No saved overworld regions.")


_SIZE = 2048
_TIME_LIMIT = 40.0


def _read(directory: Path, area: Arena | None) -> tuple[Relief, int, int, bool]:
    files = []
    for i, path in enumerate(directory.iterdir()):
        if i >= 4096:
            raise RuleViolationError("fk_region_limit", "Too many region entries.")
        match = re.fullmatch(r"r\.(-?\d{1,5})\.(-?\d{1,5})\.mca", path.name)
        if match:
            files.append((int(match[1]), int(match[2]), path.name))
    if not files:
        raise RuleViolationError("fk_no_terrain", "No saved regions.")
    # A small off-centre build can live entirely outside the default crop.
    xs, zs, _ = zip(*files, strict=True)
    cx = area.x if area else 0
    cz = area.z if area else 0
    if not area:
        if max(xs) - min(xs) < 4:
            cx = (max(xs) + min(xs) + 1) * 256
        if max(zs) - min(zs) < 4:
            cz = (max(zs) + min(zs) + 1) * 256
    left = cx // 16 * 16 - _SIZE // 2
    top = cz // 16 * 16 - _SIZE // 2
    relief = Relief(_SIZE, _SIZE, left, top)
    chunks = skipped = compressed = 0
    clipped = False
    until = time.monotonic() + _TIME_LIMIT
    for rx, rz, name in files:
        if not (left - 512 < rx * 512 < left + _SIZE and top - 512 < rz * 512 < top + _SIZE):
            clipped = True
            continue
        path = locate(directory, name)
        try:
            index = list(fk_anvil.entries(path))
            with path.open("rb") as stream:
                for slot, sector, length in index:
                    x, z = rx * 512 + (slot % 32) * 16, rz * 512 + (slot // 32) * 16
                    if not (left <= x < left + _SIZE and top <= z < top + _SIZE):
                        clipped = True
                        continue
                    compressed += length * 4096
                    if time.monotonic() > until or compressed > 512 * 1024**2:
                        raise RuleViolationError("fk_region_limit", "Map read budget exceeded.")
                    try:
                        data = fk_anvil.chunk(stream, sector, length)
                        if data.get(b"xPos") != x // 16 or data.get(b"zPos") != z // 16:
                            raise fk_anvil.InvalidChunkError
                        blocks = fk_anvil.surface(data)
                        if blocks:
                            relief.put(x, z, blocks)
                            chunks += 1
                    except fk_anvil.InvalidChunkError:
                        skipped += 1
        except (OSError, fk_anvil.InvalidChunkError):
            skipped += 1
    return relief, chunks, skipped, clipped


def survey(root: Path, world: str, colours: list[str], area: Arena | None) -> Survey:
    try:
        relief, chunks, skipped, clipped = _read(_region(root), area)
    except OSError as exc:
        raise RuleViolationError("fk_no_terrain", "Cannot read this terrain.") from exc
    box = relief.level.point(lambda v: v + 4096).getbbox()
    if not box:
        raise RuleViolationError(
            "fk_bad_terrain" if skipped else "fk_no_terrain", "No readable terrain."
        )
    left, top, right, bottom = box
    side = max(100, right - left, bottom - top)
    x = relief.x + (left + right) // 2 - side // 2
    z = relief.z + (top + bottom) // 2 - side // 2
    png = io.BytesIO()
    relief.shaded().crop(
        (x - relief.x, z - relief.z, x - relief.x + side, z - relief.z + side)
    ).save(png, format="PNG", compress_level=2)
    sites = detect(relief)
    assigned = distribute(sites, colours)
    proposed = None
    if assigned:
        cx = x + side // 2
        cz = z + side // 2
        if abs(cx) <= 8:
            cx = 0
        if abs(cz) <= 8:
            cz = 0
        if max(abs(cx), abs(cz)) <= 29990000:
            proposed = Arena(
                x=cx,
                z=cz,
                side=side + 2 * max(abs(cx - x - side // 2), abs(cz - z - side // 2)) + 2,
                capacity=len(sites),
            )
    return Survey(
        secrets.token_hex(16),
        world,
        x,
        z,
        side,
        base64.b64encode(png.getvalue()).decode("ascii"),
        chunks,
        skipped,
        clipped,
        sites,
        assigned,
        proposed,
    )


def _identity(root: Path) -> tuple[int, int, int]:
    info = root.stat()
    # Do not use the modification time: running servers update the directory.
    return info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", 0)


class Atlas:
    """Keep only the last few plans in memory. An analysis has no side effects on the world."""

    def __init__(self) -> None:
        self._busy = threading.Lock()
        self._guard = threading.Lock()
        self._plans: dict[
            str, tuple[Path, tuple[int, int, int], list[tuple[str, str]], Survey]
        ] = {}

    def scan(
        self, sid: str, directory: Path, teams: list[tuple[str, str]], area: Arena | None
    ) -> Survey:
        if not self._busy.acquire(blocking=False):
            raise ConflictError("fk_scan_busy", "Another terrain scan is running.")
        try:
            world, root = active_terrain(directory)
            born = _identity(root)
            result = survey(root, world, [colour for _, colour in teams], area)
            if active_terrain(directory)[1] != root or _identity(root) != born:
                raise ConflictError("world_changed", "The active map changed.")
            with self._guard:
                self._plans.pop(sid, None)
                if len(self._plans) >= 4:
                    self._plans.pop(next(iter(self._plans)))
                self._plans[sid] = (root, born, teams, result)
            return result
        except OSError as exc:
            raise RuleViolationError("fk_no_terrain", "Cannot read the active map.") from exc
        finally:
            self._busy.release()

    def plan(self, sid: str, directory: Path, teams: list[tuple[str, str]], token: str) -> Survey:
        with self._guard:
            cached = self._plans.get(sid)
        if cached:
            root, born, roster, result = cached
            try:
                if (
                    token == result.token
                    and teams == roster
                    and result.assigned
                    and active_terrain(directory) == (result.world, root)
                    and _identity(root) == born
                ):
                    return result
            except OSError:
                pass
        raise ConflictError("fk_scan_changed", "Rescan the active map.")
