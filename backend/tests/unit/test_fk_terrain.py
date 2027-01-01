"""Synthetic mixed-generation Java worlds. No server or downloaded map is needed."""

import base64
import io
import struct
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from minecontrol.services import fk_anvil, fk_terrain
from minecontrol.services.fk_terrain import BaseSite, distribute
from support.fallen_kingdom import Game
from support.fallen_kingdom import game as game
from support.plugins import _code


def _text(name: bytes) -> bytes:
    return struct.pack(">H", len(name)) + name


def _tag(code: int, name: bytes, data: bytes) -> bytes:
    return bytes([code]) + _text(name) + data


def _section(modern: bool) -> bytes:
    # Stone, a 9x9 meadow and a flag at the centre, all at the same height.
    layer = bytearray([1] * 256)
    for row in range(3, 12):
        layer[row * 16 + 3 : row * 16 + 12] = bytes([2]) * 9
    start = 7 * 16 + 7
    layer[start : start + 2] = bytes([3 if modern else 35]) * 2
    if not modern:
        return _tag(7, b"Blocks", struct.pack(">i", 4096) + layer + bytes(3840)) + _tag(
            7, b"Data", struct.pack(">i", 2048) + bytes([0xBB]) * 2048
        )
    palette = b"".join(
        _tag(8, b"id", _text(b"minecraft:" + n)) + b"\0"
        for n in (b"air", b"stone", b"grass_block", b"red_wool")
    )
    words = [sum(layer[i * 16 + j] << (j * 4) for j in range(16)) for i in range(16)]
    body = _tag(9, b"palette", struct.pack(">Bi", 10, 4) + palette)
    body += _tag(12, b"data", struct.pack(">i16Q", 256, *words) + bytes(240 * 8))
    return _tag(10, b"block_states", body + b"\0")


def _region(directory: Path, slots: tuple[int, ...] = (0, 4)) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    buf = bytearray(8192)
    for x in slots:
        section = _tag(1, b"Y", b"\x04") + _section(x != 0) + b"\0"
        data = _tag(3, b"xPos", struct.pack(">i", x)) + _tag(3, b"zPos", bytes(4))
        data += _tag(9, b"sections" if x else b"Sections", struct.pack(">Bi", 10, 1) + section)
        if not x:
            data = _tag(10, b"Level", data + b"\0")
        payload = zlib.compress(_tag(10, b"", data + b"\0"))
        struct.pack_into(">I", buf, 4 * x, len(buf) // 4096 * 256 + 1)
        buf.extend((struct.pack(">IB", len(payload) + 1, 2) + payload).ljust(4096, b"\0"))
    path = directory / "r.0.0.mca"
    path.write_bytes(buf)
    return path


def test_read_mixed_world_and_apply_all_centres(client: TestClient, game: Game) -> None:
    sid = game.server(players=6)
    game.service.split(sid, [3, 3])
    root = game.servers_dir / sid / "world"
    path = _region(root / "dimensions/minecraft/overworld/region")
    (root / "level.dat").write_bytes(b"untouched")
    before = path.read_bytes()
    url = f"/api/v1/servers/{sid}/fk"
    scan = client.get(url + "/terrain").json()
    assert scan["chunks"] == 2 and scan["skipped"] == 0 and not scan["clipped"]
    assert [(s["x"], s["z"], s["radius"], s["flag"]) for s in scan["assigned"]] == [
        (71, 7, 4, "rouge"),
        (7, 7, 4, "bleu"),
    ]
    with Image.open(io.BytesIO(base64.b64decode(scan["png"]))) as image:
        assert image.size == (100, 100)
        assert image.getpixel((4 - scan["x"], 4 - scan["z"])) == fk_terrain.colour("grass_block")
    assert client.get(url).json()["arena"] is None
    response = client.post(url + "/terrain/apply", json={"token": scan["token"]})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["arena"] == scan["proposed"]
    assert [(s["x"], s["z"], s["radius"], s["manual"], s["block"]) for s in data["teams"]] == [
        (71, 7, 4, True, None),
        (7, 7, 4, True, None),
    ]
    assert not game.sent and path.read_bytes() == before
    assert (root / "level.dat").read_bytes() == b"untouched"


def test_invalid_or_stale_plan_does_not_change_teams(client: TestClient, game: Game) -> None:
    sid = game.server(players=6)
    root = game.servers_dir / sid / "world"
    url = f"/api/v1/servers/{sid}/fk/terrain"
    assert client.get(url).status_code == 404
    path = _region(root / "region")
    (root / "level.dat").touch()
    game.service.split(sid, [3, 3])
    token = client.get(url).json()["token"]
    game.service.split(sid, [2, 2, 2])
    assert _code(client.post(url + "/apply", json={"token": token})) == "fk_scan_changed"
    assert client.get(url).json()["assigned"] == []
    assert len(game.row(sid).teams) == 3
    path.write_bytes(b"malformed")
    assert _code(client.get(url)) == "fk_bad_terrain"


def test_lone_building_and_isolated_bad_chunk(tmp_path: Path) -> None:
    path = _region(tmp_path / "region", (0,))
    buf = bytearray(path.read_bytes())
    struct.pack_into(">I", buf, 4, 0x4001)
    path.write_bytes(buf)
    scan = fk_terrain.survey(tmp_path, "island", ["rouge", "bleu"], None)
    assert (scan.chunks, scan.skipped) == (1, 1)
    assert not scan.sites and not scan.assigned and scan.proposed is None


def test_no_arbitrary_region_paths_or_oversized_chunks(tmp_path: Path) -> None:
    path = _region(tmp_path / "region")
    raw = zlib.compress(bytes(fk_anvil.MAX_CHUNK + 1))
    with pytest.raises(fk_anvil.InvalidChunkError):
        fk_anvil.unpack(io.BytesIO(bytes(8192) + struct.pack(">IB", len(raw) + 1, 2) + raw), 2, 1)
    with path.open("rb") as stream, pytest.raises(fk_anvil.InvalidChunkError):
        fk_anvil.chunk(stream, 1, 1)
    with pytest.raises(fk_anvil.InvalidChunkError):
        fk_anvil.surface(
            {
                b"sections": [
                    {b"Y": 0, b"block_states": {b"palette": [b"stone", b"air"], b"data": bytes(7)}}
                ]
            }
        )


def test_select_distant_bases_and_respect_flags() -> None:
    sites = [BaseSite(x, 0, 15, flag) for x, flag in ((-200, "bleu"), (0, "vert"), (100, "rouge"))]
    assert distribute(sites, ["rouge", "bleu"]) == [sites[2], sites[0]]
    assert distribute(sites, ["bleu", "rouge", "vert", "rose"]) == []


def test_half_generated_chunks_skip_empty_sections(monkeypatch: pytest.MonkeyPatch) -> None:
    # Chunks at the edge of what players explored have no height map yet.
    air = {b"block_states": {b"palette": [b"minecraft:air"]}}
    stone = {b"Y": 0, b"block_states": {b"palette": [b"minecraft:stone"]}}
    chunk = {b"sections": [stone, *({**air, b"Y": y} for y in range(1, 20))]}
    reads = 0
    original = fk_anvil._Section.at

    def counted(self: fk_anvil._Section, index: int) -> str:
        nonlocal reads
        reads += 1
        return original(self, index)

    monkeypatch.setattr(fk_anvil._Section, "at", counted)
    assert fk_anvil.surface(chunk) == [(15, "stone")] * 256
    assert reads == 256  # one block per column, not 300


def test_cherry_trees_are_pink() -> None:
    red, green, blue = fk_terrain.colour("cherry_leaves")
    assert red > blue > green
    assert fk_terrain.colour("oak_leaves") == (0x34, 0x5F, 0x40)
