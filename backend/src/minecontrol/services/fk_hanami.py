"""« Hanami, les cinq jardins »: the map shipped with MineControl (ADR 0067).

``tools/fkmap`` draws the world and writes one compressed file: the blocks for both
families of versions, the light of Minecraft 1.8, the biomes, the signs, the animals.
Here the file becomes a world for the version of the server. It is read one row of
chunks after the other: unpacked, it takes 110 MB. ``tools/fkmap/pack.py`` describes it.

Two formats are written: the one of Minecraft 1.8, and the one of Minecraft 1.20, that
every later version upgrades by itself. Nothing in between was tested: those are refused.
"""

import gzip
import json
import lzma
import math
import re
import struct
import time
import zlib
from array import array
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import IO, Any, Literal

from minecontrol.services import nbt
from minecontrol.services.errors import RuleViolationError, UnavailableError

ASSET = Path(__file__).resolve().parents[1] / "assets" / "hanami.xz"
NETHER = ASSET.with_name("hanami_nether.xz")
NAME = "Hanami, les cinq jardins"
CAPACITY = 5
RADIUS = 15  # the camps are drawn for bases of this radius
KEY = "hanami"  # among the maps the application proposes
SIZE = 30_000_000  # bytes of a world, at most
PREFIX = "FK_hanami_"  # of the folders of its worlds
_TEAMS = {"blue": "bleu", "red": "rouge", "green": "vert", "yellow": "jaune", "purple": "violet"}

_SECTIONS = 12  # drawn in each chunk, from y 0 to 191
_SURFACE = range(-4, 20)  # sections of a world since Minecraft 1.18
_BELOW = range(16)  # and of its Nether
_DATA_VERSION = 3463  # Minecraft 1.20
_FULL_LIGHT = 15
_STORED = 255  # the light of the section follows, it is not the same everywhere
_LIMIT = 512  # numbers of blocks
_WIDE = bytes([0] + [255] * 255)  # the mask of the numbers above 255

Edition = Literal["old", "recent"]


@dataclass(frozen=True, slots=True)
class Camp:
    color: str  # of its team, as the plugin calls it
    x: int
    z: int


@dataclass(frozen=True, slots=True)
class Spot:
    """A place prepared for a lock chest, and where to stand to look at it."""

    name: str
    x: int
    y: int
    z: int
    stand_x: float
    stand_y: float
    stand_z: float


@dataclass(frozen=True, slots=True)
class Plan:
    side: int  # of the world border, centred on 0,0
    camps: tuple[Camp, ...]
    spots: tuple[Spot, ...]


def edition(version: str) -> Edition | None:
    """The format for a Minecraft version, or None."""
    head = re.match(r"\d+(?:\.\d+)*", version)
    numbers = tuple(int(part) for part in head.group(0).split(".")) if head else ()
    if numbers[:2] == (1, 8):
        return "old"
    return "recent" if numbers >= (1, 20) else None


def _damaged() -> UnavailableError:
    return UnavailableError("fk_map_damaged", "The map file of MineControl is damaged.")


def is_world(name: str) -> bool:
    return name.casefold().startswith(PREFIX.casefold())


def plan() -> Plan:
    return _plan(ASSET)


@cache
def _plan(asset: Path) -> Plan:
    try:
        with lzma.open(asset) as stream:
            header = _Drawing(stream).header
        return Plan(
            side=int(header["border"]),
            camps=tuple(Camp(_TEAMS[color], x, z) for color, x, z in header["camps"]),
            spots=tuple(Spot(*spot) for spot in header["spots"]),
        )
    except (OSError, lzma.LZMAError, EOFError, LookupError, TypeError, ValueError) as exc:
        raise _damaged() from exc


def bases(colours: Sequence[str]) -> list[Camp]:
    """A camp for each team: the one of its colour, else the farthest from the others."""
    free = list(plan().camps)
    chosen: dict[int, Camp] = {}
    for i, colour in enumerate(colours):
        own = next((camp for camp in free if camp.color == colour), None)
        if own:
            chosen[i] = own
            free.remove(own)

    def distance(camp: Camp) -> float:
        taken = (math.hypot(camp.x - other.x, camp.z - other.z) for other in chosen.values())
        return min(taken, default=0)

    for i in range(len(colours)):
        if i not in chosen:
            chosen[i] = max(free, key=distance)
            free.remove(chosen[i])
    return [chosen[i] for i in range(len(colours))]


def check_version(version: str) -> Edition:
    kind = edition(version)
    if kind is None:
        raise RuleViolationError(
            "fk_hanami_version", "This map is made for Minecraft 1.8 and Minecraft 1.20 or later."
        )
    return kind


def build(version: str, target: Path) -> None:
    """Write the world in the folder ``target``, that does not exist yet."""
    kind = check_version(version)
    writer = _OldWorld if kind == "old" else _RecentWorld
    try:
        with lzma.open(ASSET) as stream:
            drawing = _Drawing(stream)
            world = writer(drawing)
            target.mkdir(parents=True)
            (target / "level.dat").write_bytes(gzip.compress(nbt.root({"Data": world.level()})))
            _write(target, drawing, world)
        with lzma.open(NETHER) as stream:
            drawing = _Drawing(stream)
            # where Minecraft keeps it; at the first start, Paper moves it where it wants
            _write(target / "DIM-1", drawing, writer(drawing, nether=True))
    except (lzma.LZMAError, EOFError, LookupError, TypeError, ValueError) as exc:
        raise _damaged() from exc


# ------------------------------------------------------------------------------------ the drawing
@dataclass(frozen=True, slots=True)
class _Section:
    """16 x 16 x 16 numbers of blocks, in the order y, z, x: a single one, or their bytes."""

    number: int
    low: bytes
    high: bytes  # empty when every number is below 256


@dataclass(frozen=True, slots=True)
class _Chunk:
    x: int
    z: int
    sections: list[_Section]
    lamps: list[int | bytes]  # light of the blocks: the same everywhere, or 2,048 bytes
    sky: list[int | bytes]
    biomes: bytes  # one for each square of 4 x 4 columns
    heights: bytes  # above the highest block that stops the light


class _Drawing:
    def __init__(self, stream: IO[bytes]) -> None:
        self._stream = stream
        self.header: dict[str, Any] = json.loads(
            self._take(int.from_bytes(self._take(4), "little"))
        )

    def _take(self, size: int) -> bytes:
        data = self._stream.read(size)
        if len(data) != size:
            raise EOFError
        return data

    def _light(self, count: int) -> list[int | bytes]:
        return [self._take(2048) if level == _STORED else level for level in self._take(count)]

    def chunks(self) -> Iterator[_Chunk]:
        side = int(self.header["chunks"])
        count = side * _SECTIONS
        for row in range(side):
            kinds = self._take(count)
            numbers = struct.unpack(f"<{count}H", self._take(2 * count))
            low = [self._take(4096) if kind else b"" for kind in kinds]
            high = [self._take(4096) if kind > 1 else b"" for kind in kinds]
            sections = [_Section(*parts) for parts in zip(numbers, low, high, strict=True)]
            lamps, sky = self._light(count), self._light(count)
            biomes, heights = self._take(16 * side), self._take(256 * side)
            for i in range(side):
                own = slice(i * _SECTIONS, (i + 1) * _SECTIONS)
                yield _Chunk(
                    i - side // 2,
                    row - side // 2,
                    sections[own],
                    lamps[own],
                    sky[own],
                    biomes[16 * i : 16 * i + 16],
                    heights[256 * i : 256 * i + 256],
                )

    def around(self, key: str, place: int) -> dict[tuple[int, int], list[Any]]:
        """What the header lists under ``key``, by chunk; x is at the index ``place``."""
        found: dict[tuple[int, int], list[Any]] = {}
        for item in self.header.get(key, []):
            found.setdefault((item[place] >> 4, item[place + 2] >> 4), []).append(item)
        return found


class _Table:
    """What each number of block becomes, one byte each."""

    def __init__(self, values: Sequence[int]) -> None:
        if len(values) > _LIMIT:
            raise ValueError("Too many blocks.")
        self.values = bytes(values).ljust(_LIMIT, b"\0")

    def read(self, section: _Section) -> bytes:
        out = section.low.translate(self.values[:256])
        if not section.high:
            return out
        a = int.from_bytes(out, "little")
        b = int.from_bytes(section.low.translate(self.values[256:]), "little")
        mask = int.from_bytes(section.high.translate(_WIDE), "little")
        return (a ^ ((a ^ b) & mask)).to_bytes(4096, "little")


# ------------------------------------------------------------------------------------- the files
class _Region:
    """A file of 32 x 32 chunks, each compressed at the start of a sector of 4 KB."""

    def __init__(self) -> None:
        self.index, self.data = bytearray(4096), bytearray()

    def add(self, x: int, z: int, fields: dict[str, object]) -> None:
        packed = zlib.compress(nbt.root(fields), 5)
        sectors = -(-(len(packed) + 5) // 4096)
        place = (2 + len(self.data) // 4096) << 8 | sectors
        struct.pack_into(">I", self.index, 4 * ((z & 31) * 32 + (x & 31)), place)
        self.data += struct.pack(">IB", len(packed) + 1, 2) + packed
        self.data += bytes(-len(self.data) % 4096)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        saved_at = struct.pack(">I", int(time.time())) * 1024
        path.write_bytes(self.index + saved_at + self.data)


def _write(target: Path, drawing: _Drawing, world: "_OldWorld | _RecentWorld") -> None:
    regions: dict[tuple[str, int, int], _Region] = {}
    for chunk in drawing.chunks():
        place = chunk.x >> 5, chunk.z >> 5
        for (_, _, z), _ in regions.items():
            if z != place[1]:  # its last row is written
                _save(target, regions)
                regions = {}
                break
        for folder, fields in world.files(chunk):
            regions.setdefault((folder, *place), _Region()).add(chunk.x, chunk.z, fields)
    _save(target, regions)


def _save(target: Path, regions: dict[tuple[str, int, int], _Region]) -> None:
    for (folder, x, z), region in regions.items():
        region.save(target / folder / f"r.{x}.{z}.mca")


def _spawner(kind: dict[str, object], beast: str) -> dict[str, object]:
    # Blazes fly away from the few blocks that Minecraft counts, and more keep coming. Theirs
    # count everything around the temple, so its two spawners stop together at about four.
    count, around, enough = (2, 16, 4) if beast == "blaze" else (4, 4, 6)
    return {
        **kind,
        "Delay": nbt.Short(20),
        "MinSpawnDelay": nbt.Short(200),
        "MaxSpawnDelay": nbt.Short(800),
        "SpawnCount": nbt.Short(count),
        "SpawnRange": nbt.Short(around),
        "MaxNearbyEntities": nbt.Short(enough),
        "RequiredPlayerRange": nbt.Short(16),
    }


def _line(text: str) -> str:
    return json.dumps({"text": text}, ensure_ascii=False)


def _beast(name: str, x: int, y: int, z: int) -> dict[str, object]:
    return {
        "id": name,
        "Pos": [x + 0.5, float(y), z + 0.5],
        "Motion": [0.0, 0.0, 0.0],
        "Rotation": [nbt.Float((x * 37 + z * 61) % 360), nbt.Float(0)],
        "Air": nbt.Short(300),
        "OnGround": nbt.Byte(1),
    }


def _level(header: dict[str, Any]) -> dict[str, object]:
    """What both formats write in level.dat."""
    x, y, z = header["arrival"]
    side = float(header["border"])
    return {
        "LevelName": NAME,
        "version": 19133,  # the Anvil format, in every version since
        "initialized": nbt.Byte(1),
        "LastPlayed": nbt.Long(int(time.time() * 1000)),
        "Time": nbt.Long(1000),
        "DayTime": nbt.Long(1000),
        "SpawnX": x,
        "SpawnY": y,
        "SpawnZ": z,
        "GameType": 0,
        "Difficulty": nbt.Byte(2),
        "hardcore": nbt.Byte(0),
        "allowCommands": nbt.Byte(0),
        "raining": nbt.Byte(0),
        "thundering": nbt.Byte(0),
        "clearWeatherTime": 0,
        "BorderCenterX": 0.0,
        "BorderCenterZ": 0.0,
        "BorderSize": side,
        "BorderSizeLerpTarget": side,
        "BorderSizeLerpTime": nbt.Long(0),
        "BorderSafeZone": 5.0,
        "BorderDamagePerBlock": 0.2,
        "BorderWarningBlocks": 5.0,
        "BorderWarningTime": 15.0,
        "GameRules": {"spawnRadius": "2"},
    }


# --------------------------------------------------------------------------------- Minecraft 1.8
def _halves(values: bytes) -> bytes:
    """Numbers below 16, two in each byte."""
    first, second = (int.from_bytes(part, "little") for part in (values[::2], values[1::2]))
    return (first | second << 4).to_bytes(len(values) // 2, "little")


def _shade(light: int | bytes) -> bytes:
    return bytes([light * 17]) * 2048 if isinstance(light, int) else light


class _OldWorld:
    def __init__(self, drawing: _Drawing, nether: bool = False) -> None:
        self.nether = nether
        self.header = drawing.header
        blocks = self.header["blocks"]
        self.numbers = [(int(number), int(data)) for _, number, data in blocks]
        self.ids = _Table([number for number, _ in self.numbers])
        self.data = _Table([data for _, data in self.numbers])
        self.biomes = [int(number) for _, number in self.header["biomes"]]
        self.tiles, self.beasts = drawing.around("tiles", 1), drawing.around("beasts", 1)

    def level(self) -> dict[str, object]:
        return {
            **_level(self.header),
            "RandomSeed": nbt.Long(0),
            "generatorName": "flat",
            "generatorVersion": 0,
            # past the border, the same sea without end
            "generatorOptions": "3;minecraft:bedrock,40*minecraft:stone,4*minecraft:sand,"
            "18*minecraft:water;0;",
            "MapFeatures": nbt.Byte(0),
        }

    def files(self, chunk: _Chunk) -> Iterator[tuple[str, dict[str, object]]]:
        place = chunk.x, chunk.z
        columns = b"".join(
            bytes(self.biomes[chunk.biomes[z // 4 * 4 + x // 4]] for x in range(16))
            for z in range(16)
        )
        yield (
            "region",
            {
                "Level": {
                    "xPos": chunk.x,
                    "zPos": chunk.z,
                    "LastUpdate": nbt.Long(0),
                    "InhabitedTime": nbt.Long(0),
                    "V": nbt.Byte(1),
                    "TerrainPopulated": nbt.Byte(1),
                    "LightPopulated": nbt.Byte(1),
                    "Biomes": columns,
                    "HeightMap": nbt.Ints(struct.pack(">256i", *chunk.heights)),
                    "Sections": list(self._sections(chunk)),
                    "Entities": [
                        _beast(kind.capitalize(), x, y, z)
                        for kind, x, y, z in self.beasts.get(place, [])
                    ],
                    "TileEntities": [
                        {**tile, "x": x, "y": y, "z": z}
                        for kind, x, y, z, detail in self.tiles.get(place, [])
                        if (tile := self._tile(kind, detail))
                    ],
                }
            },
        )

    def _sections(self, chunk: _Chunk) -> Iterator[dict[str, object]]:
        for y, section in enumerate(chunk.sections):
            number, data = self.numbers[section.number]
            lamps, sky = chunk.lamps[y], chunk.sky[y]
            open_air = self.nether or sky == _FULL_LIGHT
            if not section.low and not number and lamps == 0 and open_air:
                continue  # Minecraft works out by itself the light of open air
            shade = {} if self.nether else {"SkyLight": _shade(sky)}
            yield {
                "Y": nbt.Byte(y),
                "Blocks": self.ids.read(section) if section.low else bytes([number]) * 4096,
                "Data": _halves(self.data.read(section))
                if section.low
                else bytes([data * 17]) * 2048,
                "BlockLight": _shade(lamps),
                **shade,
            }

    @staticmethod
    def _tile(kind: str, detail: Any) -> dict[str, object] | None:
        match kind:
            case "sign":
                lines = {f"Text{i}": _line(text) for i, text in enumerate(detail, 1)}
                return {"id": "Sign", **lines}
            case "chest":
                return {"id": "Chest", "Items": []}
            case "furnace":
                return {"id": "Furnace", "Items": []}
            case "flower_pot":
                return {"id": "FlowerPot", "Item": 0, "Data": 0}
            case "end_portal":
                return {"id": "Airportal"}
            case "spawner":
                return _spawner(
                    {"id": "MobSpawner", "EntityId": str(detail).capitalize()}, str(detail)
                )
        return None  # barrels are bookshelves there


# ------------------------------------------------------------------------- Minecraft 1.20 and later
def _packed(low: bytes, high: bytes, bits: int) -> nbt.Longs:
    """Numbers of ``bits`` bits in words of 64 bits, none of them astride two words."""
    each = 64 // bits
    size = -(-len(low) // each) * 8
    words = 0
    for slot in range(each):
        spread = bytearray(size)
        for byte, plane in enumerate((low, high)):
            lane = plane[slot::each]
            spread[byte : byte + 8 * len(lane) : 8] = lane
        words |= int.from_bytes(spread, "little") << slot * bits
    out = array("Q", words.to_bytes(size, "little"))
    out.byteswap()
    return nbt.Longs(out.tobytes())


def _state(text: str) -> nbt.Raw:
    """« oak_sign[rotation=8] » as an entry of a palette."""
    name, _, properties = text.rstrip("]").partition("[")
    fields: dict[str, object] = {"Name": f"minecraft:{name}"}
    if properties:
        fields["Properties"] = dict(item.split("=") for item in properties.split(","))
    return nbt.compound(fields)


class _RecentWorld:
    def __init__(self, drawing: _Drawing, nether: bool = False) -> None:
        self.levels = _BELOW if nether else _SURFACE
        self.header = drawing.header
        self.states = [_state(str(name)) for name, _, _ in self.header["blocks"]]
        self.stone, self.air = _state("stone"), _state("air")
        self.solid = _Table([name != "air" for name, _, _ in self.header["blocks"]])
        self.biomes = [f"minecraft:{name}" for name, _ in self.header["biomes"]]
        self.tiles, self.beasts = drawing.around("tiles", 1), drawing.around("beasts", 1)

    def level(self) -> dict[str, object]:
        def noise(name: str, source: dict[str, object], settings: str) -> dict[str, object]:
            generator = {
                "type": "minecraft:noise",
                "biome_source": source,
                "settings": f"minecraft:{settings}",
            }
            return {"type": f"minecraft:{name}", "generator": generator}

        layers = (("bedrock", 1), ("stone", 104), ("sand", 4), ("water", 18))
        sea: dict[str, object] = {  # past the border, the same sea without end
            "biome": "minecraft:lukewarm_ocean",
            "features": nbt.Byte(0),
            "lakes": nbt.Byte(0),
            "layers": [{"block": f"minecraft:{b}", "height": h} for b, h in layers],
            "structure_overrides": [],
        }
        nether: dict[str, object] = {
            "type": "minecraft:multi_noise",
            "preset": "minecraft:nether",
        }
        return {
            **_level(self.header),
            "DataVersion": _DATA_VERSION,
            "Version": {
                "Id": _DATA_VERSION,
                "Name": "1.20",
                "Series": "main",
                "Snapshot": nbt.Byte(0),
            },
            "SpawnAngle": nbt.Float(0),
            "DragonFight": {"NeedsStateScanning": nbt.Byte(1), "DragonKilled": nbt.Byte(0)},
            "DataPacks": {"Enabled": ["vanilla"], "Disabled": []},
            "WorldGenSettings": {
                "seed": nbt.Long(0),
                "generate_features": nbt.Byte(0),
                "bonus_chest": nbt.Byte(0),
                "dimensions": {
                    "minecraft:overworld": {
                        "type": "minecraft:overworld",
                        "generator": {"type": "minecraft:flat", "settings": sea},
                    },
                    "minecraft:the_nether": noise("the_nether", nether, "nether"),
                    "minecraft:the_end": noise("the_end", {"type": "minecraft:the_end"}, "end"),
                },
            },
        }

    def files(self, chunk: _Chunk) -> Iterator[tuple[str, dict[str, object]]]:
        place = chunk.x, chunk.z
        used = sorted(set(chunk.biomes))
        biomes: dict[str, object] = {"palette": [self.biomes[i] for i in used]}
        if len(used) > 1:
            cells = bytes(used.index(cell) for cell in chunk.biomes) * 4
            biomes["data"] = _packed(cells, b"", (len(used) - 1).bit_length())
        sections: list[object] = []
        for y in self.levels:
            if y < 0:
                blocks: dict[str, object] = {"palette": [self.stone]}
            elif y >= _SECTIONS:
                blocks = {"palette": [self.air]}
            else:
                blocks = self._blocks(chunk.sections[y])
            sections.append({"Y": nbt.Byte(y), "block_states": blocks, "biomes": biomes})
        yield (
            "region",
            {
                "DataVersion": _DATA_VERSION,
                "xPos": chunk.x,
                "yPos": self.levels[0],
                "zPos": chunk.z,
                "Status": "minecraft:full",
                "LastUpdate": nbt.Long(0),
                "InhabitedTime": nbt.Long(0),
                "sections": sections,
                "Heightmaps": {"WORLD_SURFACE": self._surface(chunk)},
                "block_entities": [
                    {**tile, "x": x, "y": y, "z": z, "keepPacked": nbt.Byte(0)}
                    for kind, x, y, z, detail in self.tiles.get(place, [])
                    if (tile := self._tile(kind, detail))
                ],
            },
        )
        if place in self.beasts:
            yield (
                "entities",
                {
                    "DataVersion": _DATA_VERSION,
                    "Position": nbt.Ints(struct.pack(">2i", *place)),
                    "Entities": [
                        _beast(f"minecraft:{kind}", x, y, z) for kind, x, y, z in self.beasts[place]
                    ],
                },
            )

    def _surface(self, chunk: _Chunk) -> nbt.Longs:
        """The height above the highest block of each column, counted from the bottom."""
        heights = [0] * 256
        left = list(range(256))
        for y in reversed(range(_SECTIONS)):
            section = chunk.sections[y]
            if section.low:
                solid = self.solid.read(section)
            else:
                solid = self.solid.values[section.number : section.number + 1] * 4096
            if not left or not any(solid):
                continue
            under = []
            for i in left:
                top = solid[i::256].rfind(1)
                if top < 0:
                    under.append(i)
                else:
                    heights[i] = y * 16 + top + 1
            left = under
        above = [height - 16 * self.levels[0] for height in heights]
        return _packed(bytes(h & 255 for h in above), bytes(h >> 8 for h in above), 9)

    def _blocks(self, section: _Section) -> dict[str, object]:
        if not section.low:
            return {"palette": [self.states[section.number]]}
        if section.high:
            pairs = set(zip(section.low, section.high, strict=True))
            used = sorted(low | high << 8 for low, high in pairs)
        else:
            used = sorted(set(section.low))
        order = [0] * len(self.states)
        for i, number in enumerate(used):
            order[number] = i
        low = _Table([i & 255 for i in order]).read(section)
        high = _Table([i >> 8 for i in order]).read(section) if len(used) > 256 else b""
        bits = max(4, (len(used) - 1).bit_length())
        return {"palette": [self.states[n] for n in used], "data": _packed(low, high, bits)}

    @staticmethod
    def _tile(kind: str, detail: Any) -> dict[str, object] | None:
        match kind:
            case "sign":
                text = {
                    "messages": [_line(line) for line in detail],
                    "color": "black",
                    "has_glowing_text": nbt.Byte(0),
                }
                back = {**text, "messages": [_line("")] * 4}
                return {
                    "id": "minecraft:sign",
                    "front_text": text,
                    "back_text": back,
                    "is_waxed": nbt.Byte(1),
                }
            case "chest" | "furnace" | "barrel":
                return {"id": f"minecraft:{kind}", "Items": []}
            case "end_portal":
                return {"id": "minecraft:end_portal"}
            case "spawner":
                beast = {"entity": {"id": f"minecraft:{detail}"}}
                return _spawner({"id": "minecraft:mob_spawner", "SpawnData": beast}, str(detail))
        return None  # a flower pot is only a block there
