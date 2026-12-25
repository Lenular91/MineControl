"""Writes the whole map in one compressed file: blocks of both families of versions, light of Minecraft 1.8, biomes.

The stream, little-endian, once decompressed (``services/fk_hanami.py`` reads it back):

- the length of the header on four bytes, then the header (JSON);
- for each row of chunks, from north to south, its sections of 16 blocks (12 for each chunk):
  their kinds (one byte: 0 a single block, 1 numbers on one byte, 2 on two bytes), the block of the uniform
  ones (two bytes each), the low bytes of the others (4096 each, in the order y, z, x), then the high bytes;
- the light of the blocks, then of the sky: one byte for each section (its level, or 255 when the 2048 bytes
  of its nibbles follow);
- the biomes (16 cells for each chunk) and the height of the light (256 bytes for each chunk).
"""

import json
import lzma

import numpy as np

from blocks import legacy, parse
from light import dims, whole

TILES = ("barrel", "furnace", "flower_pot")  # blocks that need a description of their own, always the same


def sections(a):
    """[row of chunks][chunk][section] -> 4096 values."""
    h, side = a.shape[0] // 16, a.shape[1] // 16
    return a.reshape(h, 16, side, 16, side, 16).transpose(2, 4, 0, 1, 3, 5).reshape(side, side * h, 4096)


def nibbles(part):
    return part[:, 0::2] | (part[:, 1::2] << 4)


def light(part):
    """One row of the light: a level for each section, and what is not uniform."""
    same = (part == part[:, :1]).all(1)
    return np.where(same, part[:, 0], 255).astype(np.uint8).tobytes() + nibbles(part[~same]).tobytes()


def furniture(a, pairs, tiles):
    """Everything Minecraft describes apart from the blocks: [kind, x, y, z, details]."""
    half = a.shape[1] // 2
    out = [
        [what["kind"], x, y, z, what.get("lines") or what.get("beast") or ""]
        for (x, y, z), what in tiles.items()
    ]
    for kind in TILES:
        numbers = [i for i, pair in enumerate(pairs) if parse(pair[0])[0] == kind]
        out += [
            [kind, int(x) - half, int(y), int(z) - half, ""] for y, z, x in np.argwhere(np.isin(a, numbers))
        ]
    return out


def squeeze(raw, quick=False):
    preset = 1 if quick else 9 | lzma.PRESET_EXTREME
    filters = [{"id": lzma.FILTER_LZMA2, "preset": preset, "dict_size": 32 << 20, "pb": 0}]
    return lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, filters=filters)


def pack(path, pairs, tiles, biomes, kinds, quick=False):
    """The rows of chunks of a world saved by numpy, compressed; and what the header must say about them."""
    a = np.load(path)
    side = a.shape[1] // 16  # chunks
    count = np.bincount(a.ravel(), minlength=len(pairs))
    order = [
        int(i) for i in np.argsort(-count, kind="stable") if count[i]
    ]  # the frequent blocks fit in one byte
    rank = np.zeros(len(pairs), np.uint16)
    rank[order] = np.arange(len(order))
    states = [pair[1] for pair in pairs]
    shade = np.array([dims(s, True) for s in states], bool)[a]
    top = np.where(shade.any(0), a.shape[0] - shade[::-1].argmax(0), 0).astype(np.uint8)
    blocks, lit, sky = sections(rank[a]), *(sections(v) for v in whole(a, states))
    header = {
        "chunks": side,
        "blocks": [[pairs[i][0], *legacy(pairs[i][1])] for i in order],
        "biomes": [list(kind) for kind in kinds],
        "tiles": furniture(a, pairs, tiles),
    }
    out = []
    for row in range(side):
        part = blocks[row]
        one = (part == part[:, :1]).all(1)
        wide = (part > 255).any(1) & ~one
        out += [
            np.where(one, 0, np.where(wide, 2, 1)).astype(np.uint8).tobytes(),
            np.where(one, part[:, 0], 0).astype("<u2").tobytes(),
            (part[~one] & 255).astype(np.uint8).tobytes(),
            (part[wide] >> 8).astype(np.uint8).tobytes(),
            light(lit[row]),
            light(sky[row]),
            biomes[row * 4 : row * 4 + 4].reshape(4, side, 4).transpose(1, 0, 2).tobytes(),
            top[row * 16 : row * 16 + 16].reshape(16, side, 16).transpose(1, 0, 2).tobytes(),
        ]
    return header, squeeze(b"".join(out), quick)


def write(path, header, rows):
    """The file: two streams end to end, that a reader sees as one. Returns its size."""
    text = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode()
    return path.write_bytes(squeeze(len(text).to_bytes(4, "little") + text) + rows)
