"""The map shipped with MineControl: a tiny drawing written in both formats, then read back."""

import gzip
import json
import lzma
import struct
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from minecontrol.services import fk_anvil, fk_hanami
from minecontrol.services.errors import RuleViolationError, UnavailableError
from minecontrol.services.map_export import TERRAIN
from minecontrol.services.world_archive import check_level

STONE, AIR, SIGN, CHEST, SPAWNER, LOG, WIRE = range(7)
TABLE: list[list[object]] = [
    ["stone", 1, 0],
    ["air", 0, 0],
    ["oak_sign[rotation=8]", 63, 8],
    ["chest[facing=north]", 54, 2],
    ["spawner", 52, 0],
    ["stripped_dark_oak_log[axis=x]", 162, 5],
    ["andesite_wall[east=none,north=low,south=none,up=true,west=none]", 139, 0],
    *([f"filler_{i}", 1 + i % 190, i % 16] for i in range(7, 400)),
]
ASSETS = Path(fk_hanami.__file__).parents[1] / "assets"
Blocks = dict[tuple[int, int, int], int]


def drawing(path: Path, blocks: Blocks, **more: object) -> Path:
    """2 x 2 chunks, stone below y 16 and air above, in the format of tools/fkmap/pack.py."""
    header = {
        "chunks": 2,
        "blocks": TABLE,
        "biomes": [["lukewarm_ocean", 0], ["cherry_grove", 1]],
        "tiles": [],
        "beasts": [],
        "camps": [],
        "spots": [],
        "arrival": [0, 70, -90],
        "border": 1000,
        **more,
    }
    text = json.dumps(header).encode()
    out: list[bytes | bytearray] = [len(text).to_bytes(4, "little"), text]
    for cz in (-1, 0):
        kinds, uniform, low, high = bytearray(), bytearray(), bytearray(), bytearray()
        for cx in (-1, 0):
            for sy in range(12):
                ground = STONE if sy == 0 else AIR
                values = [
                    blocks.get((cx * 16 + x, sy * 16 + y, cz * 16 + z), ground)
                    for y in range(16)
                    for z in range(16)
                    for x in range(16)
                ]
                kind = 0 if len(set(values)) == 1 else 2 if max(values) > 255 else 1
                kinds.append(kind)
                uniform += (values[0] if kind == 0 else 0).to_bytes(2, "little")
                low += bytes(v & 255 for v in values) if kind else b""
                high += bytes(v >> 8 for v in values) if kind == 2 else b""
        out += [kinds, uniform, low, high]
        # block light: a gradient in the second section of the first chunk, dark elsewhere
        out += [bytes([0, 255, *[0] * 10] + [0] * 12), bytes([0x21]) * 2048]
        # sky light: none in the ground, full above
        out += [bytes([0] + [15] * 11) * 2]
        out += [bytes([0, 1] * 8) * 2, bytes([16]) * 512]  # biomes, then the height of the light
    path.write_bytes(lzma.compress(b"".join(out[:2])) + lzma.compress(b"".join(out[2:])))
    return path


def nbt(data: bytes) -> dict[str, Any]:
    """Every tag of an uncompressed NBT file."""
    at = 0

    def take(layout: str) -> Any:
        nonlocal at
        values = struct.unpack_from(">" + layout, data, at)
        at += struct.calcsize(">" + layout)
        return values[0] if len(values) == 1 else values

    def text() -> str:
        size = take("H")
        return bytes(take(f"{size}s")).decode() if size else ""

    def value(kind: int) -> Any:
        match kind:
            case 1 | 2 | 3 | 4 | 5 | 6:
                return take("bhiqfd"[kind - 1])
            case 7:
                return take(f"{take('i')}s")
            case 8:
                return text()
            case 9:
                child, size = take("bi")
                return [value(child) for _ in range(size)]
            case 10:
                fields = {}
                while child := take("b"):
                    name = text()
                    fields[name] = value(child)
                return fields
            case 11 | 12:
                size, letter = take("i"), "iq"[kind - 11]
                return [take(letter) for _ in range(size)]
        raise AssertionError(kind)

    assert take("b") == 10
    assert text() == ""
    result: dict[str, Any] = value(10)
    assert at == len(data)
    return result


def chunk(folder: Path, x: int, z: int) -> dict[str, Any]:
    path = folder / f"r.{x >> 5}.{z >> 5}.mca"
    assert path.stat().st_size % 4096 == 0
    slots = {slot: (sector, count) for slot, sector, count in fk_anvil.entries(path)}
    with path.open("rb") as stream:
        return nbt(fk_anvil.unpack(stream, *slots[(z & 31) * 32 + (x & 31)]))


def nibble(data: bytes, index: int) -> int:
    return data[index // 2] >> (index % 2 * 4) & 15


def recent_block(chunk: dict[str, Any], x: int, y: int, z: int) -> dict[str, Any]:
    [section] = [s for s in chunk["sections"] if s["Y"] == y >> 4]
    palette = section["block_states"]["palette"]
    if len(palette) == 1:
        return dict(palette[0])
    bits = max(4, (len(palette) - 1).bit_length())
    word, slot = divmod((y & 15) * 256 + (z & 15) * 16 + (x & 15), 64 // bits)
    number = (section["block_states"]["data"][word] >> slot * bits) % (1 << bits)
    return dict(palette[number])


SCENE: Blocks = {
    (-16, 20, -16): SIGN,
    (-1, 20, -1): CHEST,
    (-3, 17, -2): SPAWNER,
    (5, 40, 6): LOG,
    (6, 40, 6): WIRE,
}
THINGS: dict[str, object] = {
    "tiles": [
        ["sign", -16, 20, -16, ["", "Château", "du « Givre »", ""]],
        ["chest", -1, 20, -1, ""],
        ["spawner", -3, 17, -2, "zombie"],
        ["barrel", 3, 20, 4, ""],
        ["flower_pot", 3, 21, 4, ""],
        ["furnace", 4, 20, 4, ""],
        ["end_portal", 5, 20, 4, ""],
    ],
    "beasts": [["cow", 5, 16, -7]],
}


@pytest.mark.parametrize(
    ("version", "edition"),
    [
        ("1.8.8", "old"),
        ("1.8.9", "old"),
        ("1.20", "recent"),
        ("1.21.8", "recent"),
        ("26.1.2", "recent"),
        ("26.3-rc-1", "recent"),
        ("1.7.10", None),
        ("1.9", None),
        ("1.12.2", None),
        ("1.19.4", None),
        ("", None),
    ],
)
def test_the_versions_it_is_written_for(version: str, edition: str | None) -> None:
    assert fk_hanami.edition(version) == edition


@pytest.fixture(autouse=True)
def nether(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The Nether has its own file: a tiny one too, with a blaze spawner."""
    tiles = [["spawner", -3, 17, -2, "blaze"]]
    path = drawing(tmp_path / "nether.xz", {(-3, 17, -2): SPAWNER}, tiles=tiles)
    monkeypatch.setattr(fk_hanami, "NETHER", path)
    return path


def test_other_versions_are_refused(tmp_path: Path) -> None:
    with pytest.raises(RuleViolationError) as error:
        fk_hanami.build("1.16.5", tmp_path / "main")
    assert error.value.code == "fk_hanami_version"
    assert not (tmp_path / "main").exists()


def test_a_world_of_minecraft_1_8(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fk_hanami, "ASSET", drawing(tmp_path / "map.xz", SCENE, **THINGS))
    fk_hanami.build("1.8.8", tmp_path / "main")
    files = sorted(
        p.relative_to(tmp_path / "main").as_posix() for p in tmp_path.glob("main/**/*.*")
    )
    assert files == [
        *(f"DIM-1/region/r.{x}.{z}.mca" for x, z in ((-1, -1), (-1, 0), (0, -1), (0, 0))),
        "level.dat",
        *(f"region/r.{x}.{z}.mca" for x, z in ((-1, -1), (-1, 0), (0, -1), (0, 0))),
    ]
    root = chunk(tmp_path / "main/region", -1, -1)
    assert set(root) == {"Level"}
    level = root["Level"]
    assert (level["xPos"], level["zPos"]) == (-1, -1)
    assert level["TerrainPopulated"] == level["LightPopulated"] == 1
    # what holds nothing but the light of the sky is left out
    sections = {s["Y"]: s for s in level["Sections"]}
    assert set(sections) == {0, 1}
    assert sections[0]["Blocks"] == bytes([1]) * 4096
    assert sections[0]["SkyLight"] == bytes(2048)
    air = sections[1]
    at = 4 * 256  # y 20, z -16, x -16
    assert (air["Blocks"][at], nibble(air["Data"], at)) == (63, 8)
    assert (air["Blocks"][at + 255], nibble(air["Data"], at + 255)) == (54, 2)
    assert Counter(air["Blocks"])[0] == 4093
    assert air["BlockLight"] == bytes([0x21]) * 2048
    assert air["SkyLight"] == bytes([255]) * 2048
    assert level["HeightMap"] == [16] * 256
    assert level["Biomes"] == bytes([0] * 4 + [1] * 4 + [0] * 4 + [1] * 4) * 16
    tiles = {t["id"]: t for t in level["TileEntities"]}
    assert set(tiles) == {"Sign", "Chest", "MobSpawner"}
    assert [tiles["Sign"][key] for key in "xyz"] == [-16, 20, -16]
    assert json.loads(tiles["Sign"]["Text2"]) == {"text": "Château"}
    assert json.loads(tiles["Sign"]["Text3"]) == {"text": "du « Givre »"}
    assert tiles["MobSpawner"]["EntityId"] == "Zombie"
    assert crowd(tiles["MobSpawner"]) == (4, 4, 6)  # as in any world
    assert level["Entities"] == []

    # a barrel is a bookshelf there, and holds nothing
    assert {t["id"] for t in chunk(tmp_path / "main/region", 0, 0)["Level"]["TileEntities"]} == {
        "FlowerPot",
        "Furnace",
        "Airportal",
    }
    [cow] = chunk(tmp_path / "main/region", 0, -1)["Level"]["Entities"]
    assert cow["id"] == "Cow"
    assert cow["Pos"] == [5.5, 16.0, -6.5]


def test_a_recent_world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fk_hanami, "ASSET", drawing(tmp_path / "map.xz", SCENE, **THINGS))
    fk_hanami.build("26.1.2", tmp_path / "main")
    names = [p.relative_to(tmp_path / "main").as_posix() for p in tmp_path.glob("main/**/*.*")]
    assert all(name == "level.dat" or TERRAIN.fullmatch(name) for name in names)
    assert sorted(n for n in names if n.startswith("entities")) == ["entities/r.0.-1.mca"]

    level = chunk(tmp_path / "main/region", -1, -1)
    assert (level["DataVersion"], level["xPos"], level["yPos"], level["zPos"]) == (3463, -1, -4, -1)
    assert level["Status"] == "minecraft:full"
    assert [s["Y"] for s in level["sections"]] == list(range(-4, 20))
    assert recent_block(level, -16, -64, -16) == {"Name": "minecraft:stone"}
    assert recent_block(level, -16, 15, -16) == {"Name": "minecraft:stone"}
    assert recent_block(level, -16, 16, -16) == {"Name": "minecraft:air"}
    assert recent_block(level, -16, 319, -16) == {"Name": "minecraft:air"}
    assert recent_block(level, -16, 20, -16) == {
        "Name": "minecraft:oak_sign",
        "Properties": {"rotation": "8"},
    }
    biomes = level["sections"][7]["biomes"]
    assert biomes["palette"] == ["minecraft:lukewarm_ocean", "minecraft:cherry_grove"]
    assert biomes["data"] == [int("10" * 32, 2) - (1 << 64)]
    tiles = {t["id"]: t for t in level["block_entities"]}
    assert set(tiles) == {"minecraft:sign", "minecraft:chest", "minecraft:mob_spawner"}
    lines = [json.loads(line) for line in tiles["minecraft:sign"]["front_text"]["messages"]]
    assert lines == [{"text": t} for t in ("", "Château", "du « Givre »", "")]
    assert tiles["minecraft:mob_spawner"]["SpawnData"] == {"entity": {"id": "minecraft:zombie"}}

    # without the height of the ground, the application would read the sky layer by layer
    heights = {}
    for x, z in ((-1, -1), (0, 0)):
        path = tmp_path / f"main/region/r.{x}.{z}.mca"
        slots = {slot: (sector, count) for slot, sector, count in fk_anvil.entries(path)}
        with path.open("rb") as stream:
            data = fk_anvil.chunk(stream, *slots[(z & 31) * 32 + (x & 31)])
        heights[x] = fk_anvil._heights(data, 319)
    assert (heights[-1][0], heights[-1][255], heights[-1][14 * 16 + 13]) == (20, 20, 17)
    assert Counter(heights[-1])[15] == 253
    assert (heights[0][6 * 16 + 5], heights[0][0]) == (40, 15)

    other = chunk(tmp_path / "main/region", 0, 0)
    assert recent_block(other, 5, 40, 6)["Properties"] == {"axis": "x"}
    assert recent_block(other, 6, 40, 6)["Properties"]["north"] == "low"
    # a flower pot is only a block in these versions
    assert {t["id"] for t in other["block_entities"]} == {
        "minecraft:barrel",
        "minecraft:furnace",
        "minecraft:end_portal",
    }
    beasts = chunk(tmp_path / "main/entities", 0, -1)
    assert (beasts["DataVersion"], beasts["Position"]) == (3463, [0, -1])
    [cow] = beasts["Entities"]
    assert (cow["id"], cow["Pos"]) == ("minecraft:cow", [5.5, 16.0, -6.5])


def crowd(cage: dict[str, Any]) -> tuple[int, int, int]:
    """How many at once, how far around, and how many are enough there."""
    return cage["SpawnCount"], cage["SpawnRange"], cage["MaxNearbyEntities"]


def test_the_nether_of_each_format(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Kept in the folder that Minecraft reads by itself; Paper moves it where it wants."""
    monkeypatch.setattr(fk_hanami, "ASSET", drawing(tmp_path / "map.xz", {}))
    for version in ("1.8.8", "26.1.2"):
        fk_hanami.build(version, tmp_path / version)
    old = chunk(tmp_path / "1.8.8/DIM-1/region", -1, -1)["Level"]
    # no sky there: Minecraft 1.8 would read the wrong light
    assert all("SkyLight" not in section for section in old["Sections"])
    [cage] = old["TileEntities"]
    assert (cage["id"], cage["EntityId"]) == ("MobSpawner", "Blaze")
    assert crowd(cage) == (2, 16, 4)
    recent = chunk(tmp_path / "26.1.2/DIM-1/region", -1, -1)
    # this dimension goes from 0 to 255
    assert recent["yPos"] == 0
    assert [s["Y"] for s in recent["sections"]] == list(range(16))
    assert recent_block(recent, -3, 17, -2) == {"Name": "minecraft:spawner"}
    assert recent["Heightmaps"]["WORLD_SURFACE"][0] & 511 == 16
    [cage] = recent["block_entities"]
    assert cage["SpawnData"] == {"entity": {"id": "minecraft:blaze"}}
    assert crowd(cage) == (2, 16, 4)


@pytest.mark.parametrize("distinct", [2, 16, 17, 40, 70, 390])
def test_many_blocks_in_a_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, distinct: int
) -> None:
    """Every width of the packed numbers, and numbers that do not fit in one byte."""
    first = len(TABLE) - distinct
    scene: Blocks = {
        (i % 16, 32 + i // 256, i // 16 % 16): first + i * 7 % distinct for i in range(4096)
    }
    monkeypatch.setattr(fk_hanami, "ASSET", drawing(tmp_path / "map.xz", scene))
    for version in ("1.8.8", "1.20.6"):
        fk_hanami.build(version, tmp_path / version)
    recent = chunk(tmp_path / "1.20.6/region", 0, 0)
    [old] = [s for s in chunk(tmp_path / "1.8.8/region", 0, 0)["Level"]["Sections"] if s["Y"] == 2]
    for i, ((x, y, z), number) in enumerate(scene.items()):
        name, block, data = TABLE[number]
        if i % 5 == 0:
            assert recent_block(recent, x, y, z)["Name"] == "minecraft:" + str(name).split("[")[0]
        assert (old["Blocks"][i], nibble(old["Data"], i)) == (block, data)


def test_where_the_game_begins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fk_hanami, "ASSET", drawing(tmp_path / "map.xz", {}))
    for version in ("1.8.8", "1.21.4"):
        fk_hanami.build(version, tmp_path / version)
        path = tmp_path / version / "level.dat"
        check_level(path)
        data = nbt(gzip.decompress(path.read_bytes()))["Data"]
        assert [data[f"Spawn{axis}"] for axis in "XYZ"] == [0, 70, -90]
        assert (data["version"], data["GameType"]) == (19133, 0)
        assert data["GameRules"]["spawnRadius"] == "2"
        if version == "1.8.8":
            # beyond the map: the same sea, flat and without villages
            assert (data["generatorName"], data["MapFeatures"]) == ("flat", 0)
            assert data["generatorOptions"].endswith("18*minecraft:water;0;")
            assert "WorldGenSettings" not in data
        else:
            assert (data["DataVersion"], data["Version"]["Id"]) == (3463, 3463)
            assert "DragonFight" in data  # else an error in the console
            dimensions = data["WorldGenSettings"]["dimensions"]
            assert set(dimensions) == {
                "minecraft:overworld",
                "minecraft:the_nether",
                "minecraft:the_end",
            }
            layers = dimensions["minecraft:overworld"]["generator"]["settings"]["layers"]
            assert sum(layer["height"] for layer in layers) == 62 + 64 + 1


def test_a_damaged_file_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = drawing(tmp_path / "map.xz", SCENE).read_bytes()
    broken = tmp_path / "broken.xz"
    monkeypatch.setattr(fk_hanami, "ASSET", broken)
    for data in (whole[: len(whole) // 2], b"not a map", lzma.compress(b"\x02\0\0\0{}")):
        broken.write_bytes(data)
        with pytest.raises(UnavailableError):
            fk_hanami.build("1.8.8", tmp_path / "main")


CAMPS = [["blue", 0, -300], ["red", 285, -93], ["green", 176, 243], ["yellow", -176, 243]]


def test_a_camp_for_each_team(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fk_hanami, "ASSET", drawing(tmp_path / "map.xz", {}, camps=CAMPS))

    def chosen(*colours: str) -> list[str]:
        return [camp.color for camp in fk_hanami.bases(colours)]

    assert chosen("rouge", "bleu") == ["rouge", "bleu"]
    # no camp of its colour: the farthest one
    assert chosen("rose", "rouge") == ["jaune", "rouge"]
    assert chosen("vert", "rose", "vert") == ["vert", "bleu", "rouge"]


def shipped(asset: Path) -> dict[str, Any]:
    with lzma.open(asset) as stream:
        return dict(fk_hanami._Drawing(stream).header)


def test_the_nether_that_is_shipped() -> None:
    header = shipped(ASSETS / "hanami_nether.xz")
    cages = [tile for tile in header["tiles"] if tile[0] == "spawner"]
    assert [tile[4] for tile in cages] == ["blaze"] * 10
    assert all((tile[1] ** 2 + tile[3] ** 2) ** 0.5 < 60 for tile in cages)
    names = {str(name).split("[")[0] for name, _, _ in header["blocks"]}
    assert {"nether_portal", "nether_wart", "soul_sand", "bedrock"} <= names
    for writer in (fk_hanami._OldWorld, fk_hanami._RecentWorld):
        with lzma.open(ASSETS / "hanami_nether.xz") as stream:
            whole = fk_hanami._Drawing(stream)
            world = writer(whole, nether=True)
            written = [folder for part in whole.chunks() for folder, _ in world.files(part)]
        assert written == ["region"] * 32 * 32


def test_a_farm_beside_each_camp() -> None:
    cages = [tile for tile in shipped(ASSETS / "hanami.xz")["tiles"] if tile[0] == "spawner"]
    for camp in fk_hanami.plan().camps:
        for beast in ("cow", "chicken"):
            [far] = [
                max(abs(x - camp.x), abs(z - camp.z))
                for _, x, _, z, kind in cages
                if kind == beast and abs(x - camp.x) < 60 and abs(z - camp.z) < 60
            ]
            assert fk_hanami.RADIUS + 5 < far < 40  # out of the base, close to it


def test_the_map_that_is_shipped() -> None:
    plan = fk_hanami.plan()
    assert [camp.color for camp in plan.camps] == ["bleu", "rouge", "vert", "jaune", "violet"]
    assert len({(camp.x, camp.z) for camp in plan.camps}) == fk_hanami.CAPACITY == 5
    assert all(290 < (camp.x**2 + camp.z**2) ** 0.5 < 310 for camp in plan.camps)
    half = plan.side // 2
    assert all(max(abs(camp.x), abs(camp.z)) + fk_hanami.RADIUS < half for camp in plan.camps)
    assert len(plan.spots) == len({spot.name for spot in plan.spots}) == 48
    for spot in plan.spots:
        assert max(abs(spot.x), abs(spot.z)) < half
        # the plugin takes the chest that the master looks at, ten blocks away at most
        eye = (spot.stand_x, spot.stand_y + 1.62, spot.stand_z)
        chest = (spot.x + 0.5, spot.y + 0.5, spot.z + 0.5)
        assert sum((a - b) ** 2 for a, b in zip(eye, chest, strict=True)) < 36
