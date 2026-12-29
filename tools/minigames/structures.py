"""The drawings as structures: files that the server reads when it lays a map, then forgets.

A function stays in memory, line by line, for as long as the server runs: the 770,000 commands of all
the maps took more than a gigabyte of it, for something that serves once.
"""

import gzip
import struct

DATA_VERSION = 4790  # that of GAME_VERSION; a later game converts the files when it reads them
BIG = 64  # a box of so many blocks stays a command: shorter than its blocks, and there are few of them


# What the game takes away when nothing holds it. A command lays it all the same, a structure does not:
# some hang from nothing on purpose, under a cloud or beside a path.
HUNG = {"lantern", "soul_lantern", "lily_pad", "dead_bush"}
GROWS = {"pink_petals", "short_grass", "fern", "flowering_azalea", "azalea"}
SOIL = {"grass_block", "moss_block", "podzol", "coarse_dirt", "pale_moss_block"}


def words(line):
    """(box, block, what follows) of a fill or setblock command."""
    name, *rest = line.split(" ")
    n = 6 if name == "fill" else 3
    box = [int(v) for v in rest[:n]]
    return (box if n == 6 else box * 2), rest[n], rest[n + 1 :]


def split(lines):
    """What stays a command, before and after the structure; and its blocks, by place.

    The large boxes come first, water included: lanterns and lily pads of the structure lean on them.
    """
    before, blocks, after = [], {}, []
    for line in lines:
        if not line.startswith(("fill ", "setblock ")):
            after.append(line)
            continue
        (x1, y1, z1, x2, y2, z2), block, more = words(line)
        size = (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1)
        if more or "{" in block:  # placed as it is, once all the rest is there
            after.append(line)
            continue
        if size >= BIG:
            before.append(line)
            continue
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    assert (x, y, z) not in blocks, line  # drawn twice: the order would matter
                    blocks[x, y, z] = block
    name = lambda block: block.split("[")[0]
    alone = [
        (p, block)
        for p, block in blocks.items()
        if name(block) in HUNG
        or name(block) in GROWS
        and name(blocks.get((p[0], p[1] - 1, p[2]), "")) not in SOIL
    ]
    for p, _ in alone:
        del blocks[p]
    lone = [f"setblock {x} {y} {z} {block}" for (x, y, z), block in alone]
    return before, blocks, lone + after


def drawn(lines):
    """What stays a command, before and after; the corner of the structure, and its file."""
    before, blocks, after = split(lines)
    return before, *structure(blocks), after


def text(value):
    data = value.encode()
    return struct.pack(">H", len(data)) + data


def state(block):
    """A block as in a palette: « oak_log[axis=x] »."""
    name, _, props = block.partition("[")
    out = b"\x08" + text("Name") + text(f"minecraft:{name}")
    if props:
        out += b"\x0a" + text("Properties")
        for pair in props.rstrip("]").split(","):
            key, value = pair.split("=")
            out += b"\x08" + text(key.strip()) + text(value.strip())
        out += b"\x00"
    return out + b"\x00"


def structure(blocks):
    """(corner, file) of the blocks."""
    low = tuple(min(p[i] for p in blocks) for i in range(3))
    size = tuple(max(p[i] for p in blocks) - low[i] + 1 for i in range(3))
    palette = sorted(set(blocks.values()))
    number = {block: k for k, block in enumerate(palette)}
    ints = lambda *values: b"\x03" + struct.pack(f">i{len(values)}i", len(values), *values)
    head, middle = b"\x09" + text("pos") + b"\x03\x00\x00\x00\x03", b"\x03" + text("state")
    out = [b"\x0a", text(""), b"\x09", text("size"), ints(*size)]
    out += [b"\x09", text("entities"), b"\x00\x00\x00\x00\x00"]
    out += [b"\x09", text("blocks"), b"\x0a", struct.pack(">i", len(blocks))]
    for (x, y, z), block in sorted(blocks.items(), key=lambda b: (number[b[1]], b[0][1], b[0][2], b[0][0])):
        at = struct.pack(">3i", x - low[0], y - low[1], z - low[2])
        out.append(head + at + middle + struct.pack(">i", number[block]) + b"\x00")
    out += [b"\x09", text("palette"), b"\x0a", struct.pack(">i", len(palette)), *map(state, palette)]
    out += [b"\x03", text("DataVersion"), struct.pack(">i", DATA_VERSION), b"\x00"]
    return low, gzip.compress(b"".join(out), 9, mtime=0)
