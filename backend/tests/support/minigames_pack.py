"""What the archive of the minigames holds, as it is shipped: never a smaller one."""

import gzip
import io
import json
import re
import struct
import zipfile
from collections.abc import Iterator, Sequence
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from minecontrol.services import minigames
from minecontrol.services.minigames import DATAPACK, minigames_bundle

WHOLE = minigames.BUNDLE  # as it is now: a test may put a smaller one in its place for a while


@cache
def shipped() -> zipfile.ZipFile:
    """That archive, opened once and only read: the list of its 10,000 files is long to go through,
    and its bytes are kept in memory rather than a file left open."""
    return zipfile.ZipFile(io.BytesIO(WHOLE.read_bytes()))


@cache
def _settings(end: str) -> Any:
    """The settings file of a plugin, as the bundle ships it."""
    archive = shipped()
    name = next(name for name in archive.namelist() if name.endswith(end))
    return yaml.safe_load(archive.read(name))


SHARED = re.compile(
    r'function minijeux:partage/([a-z0-9_]+)/([a-z0-9_/-]+) \{i:"([a-z0-9_]+)"([^}]*)\}$', re.M
)


@cache
def _data_pack() -> dict[str, str]:
    """The data pack as the game plays it: what the arenas of a game share is written once, as
    macros that take its name and its own numbers (ADR 0100). Here each arena has its own again."""
    pack = {k: v for k, v in _packed().items() if not k.startswith("function/partage/")}
    todo = [call for text in pack.values() for call in SHARED.findall(text)]
    for game, path, arena, more in todo:  # grows meanwhile: a shared function calls others
        given = {"i": arena, **dict(re.findall(r'([a-z]+):"([^"]*)"', more))}
        name = f"function/{path.replace('-', arena)}.mcfunction"
        if name not in pack:
            pack[name] = "".join(
                re.sub(r"\$\((\w+)\)", lambda m: given[m[1]], line[1:])  # noqa: B023
                if line.startswith("$")
                else line
                for line in _packed()[f"function/partage/{game}/{path}.mcfunction"].splitlines(True)
            )
            todo += SHARED.findall(pack[name])
    return {
        name: SHARED.sub(lambda call: f"function minijeux:{call[2].replace('-', call[3])}", text)
        for name, text in pack.items()
    }


@cache
def _packed() -> dict[str, str]:
    """The text files of the data pack, by their path in our namespace."""
    root = f"files/{DATAPACK}/data/minijeux/"
    archive = shipped()
    return {
        name.removeprefix(root): archive.read(name).decode("utf-8")
        for name in archive.namelist()
        if name.startswith(root) and name.endswith((".mcfunction", ".json"))
    }


class Blocks(Sequence[dict[str, Any]]):
    """{pos: [x, y, z], state: n} for each block of a structure, made when it is read. The 14
    million blocks of the maps are kept as the file writes them: as dictionaries, they take 4 GB."""

    ONE = struct.Struct(">11s3i8sic")
    HEADS = (b"\x09\x00\x03pos\x03\x00\x00\x00\x03", b"\x03\x00\x05state", b"\x00")

    def __init__(self, packed: bytes) -> None:
        self.packed = packed
        assert {(one[0], one[4], one[6]) for one in self.ONE.iter_unpack(packed)} == {self.HEADS}

    def __len__(self) -> int:
        return len(self.packed) // self.ONE.size

    def __iter__(self) -> Iterator[dict[str, Any]]:
        for _, x, y, z, _, state, _ in self.ONE.iter_unpack(self.packed):
            yield {"pos": [x, y, z], "state": state}

    def __getitem__(self, k: Any) -> Any:
        return list(self)[k]


@cache
def structure(name: str) -> dict[str, Any]:
    """What a structure of the data pack holds: NBT, compressed as the game writes it."""
    archive = shipped()
    packed = archive.read(f"files/{DATAPACK}/data/minijeux/structure/{name}.nbt")
    data = io.BytesIO(gzip.decompress(packed))

    def number(form: str) -> int:
        return int(struct.unpack(f">{form}", data.read(struct.calcsize(form)))[0])

    def text() -> str:
        return data.read(number("H")).decode("utf-8")

    def value(kind: int) -> Any:
        if kind == 3:
            return number("i")
        if kind == 8:
            return text()
        if kind == 9:
            child, count = number("b"), number("i")
            blocks = bytes(data.getbuffer()[data.tell() : data.tell() + 6]) == b"\x09\x00\x03pos"
            if child == 10 and blocks:  # all written alike: read at once, for speed
                return Blocks(data.read(Blocks.ONE.size * count))
            return [value(child) for _ in range(count)]
        assert kind == 10, kind
        fields = {}
        while child := number("b"):
            key = text()
            fields[key] = value(child)
        return fields

    assert number("b") == 10 and text() == ""
    found: dict[str, Any] = value(10)
    assert data.read() == b""
    return found


def drawing(name: str) -> Iterator[tuple[list[int], str]]:
    """The boxes of blocks of a map, x1 y1 z1 x2 y2 z2, in the order they are laid."""
    pack = _data_pack()
    parts = [n for n in pack if re.fullmatch(rf"function/pose/{name}_\d+\.mcfunction", n)]
    for part in sorted(parts, key=lambda n: int(re.findall(r"\d+", n)[-1])):
        for line in pack[part].splitlines():
            order, *words = line.split(" ")
            if order == "place":
                piece = words[1].removeprefix("minijeux:")
                assert re.fullmatch(rf"decor/{name}(/\d+)?", piece)
                corner = [int(n.lstrip("~") or 0) for n in words[2:5]]
                held = structure(piece)
                states = [
                    entry["Name"].removeprefix("minecraft:")
                    + (
                        f"[{','.join(f'{k}={v}' for k, v in entry['Properties'].items())}]"
                        if "Properties" in entry
                        else ""
                    )
                    for entry in held["palette"]
                ]
                for block in held["blocks"]:
                    spot = [low + n for low, n in zip(corner, block["pos"], strict=True)]
                    yield spot * 2, states[block["state"]]
            elif order in ("fill", "setblock"):
                count = 6 if order == "fill" else 3
                spot = [int(n.lstrip("~") or 0) for n in words[:count]]  # from the middle of a room
                yield (spot if count == 6 else spot * 2), " ".join(words[count:])


def _players_pack() -> bytes:
    name = minigames_bundle().properties["resource-pack"].rsplit("/", 1)[-1]
    return (Path(__file__).resolve().parents[3] / "resource-packs" / name).read_bytes()


def balconies() -> list[dict[str, Any]]:
    """What the server knows of each arena, in the order of their numbers: its id (i), the balcony
    (b), and the box its spectators stay in (x, y, z, l wide and h high)."""
    (names,) = re.findall(
        r"^data modify storage minijeux:veille noms set value (.*)$",
        _data_pack()["function/veille/remise.mcfunction"],
        re.M,
    )
    known: list[dict[str, Any]]
    nobody, *known = json.loads(names)
    assert nobody == {}  # 0 is the lobby
    return known


BUNDLE = minigames_bundle()


def _changes(path: str) -> dict[str, Any]:
    """What we change in the settings of a plugin."""
    changed: dict[str, Any] = {}
    for keys, value in next(patch for patch in BUNDLE.patches if patch.path == path).set:
        node = changed
        for key in keys[:-1]:
            node = node.setdefault(key, {})
        node[keys[-1]] = value
    return changed
