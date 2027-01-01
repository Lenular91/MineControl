"""The Fallen Kingdom map of Hanami, read from its drawing."""

import json
import lzma
from pathlib import Path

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


CAMPS = [["blue", 0, -300], ["red", 285, -93], ["green", 176, 243], ["yellow", -176, 243]]
