"""The drawings as structures: files that the server reads when it lays a map, then forgets.

A function stays in memory, line by line, for as long as the server runs: the 770,000 commands of all
the maps took more than a gigabyte of it, for something that serves once.
"""

import gzip
import json
import re
import struct
from pathlib import Path

DATA_VERSION = 4790  # that of GAME_VERSION; a later game converts the files when it reads them
BIG = 300  # a box of so many blocks stays a command: shorter than its blocks, and there are few of them
LAKE = 160  # the same for water and lava
PIECE = 60_000  # blocks in one file: the game holds about 400 bytes for each of them while it reads it


# What the game takes away when nothing holds it. A command lays it all the same, a structure does not:
# some hang from nothing on purpose, under a cloud or beside a path.
LAMPS = {"lantern", "soul_lantern"}
GROWS = {"pink_petals", "short_grass", "fern", "flowering_azalea", "azalea"}
SOIL = {"grass_block", "moss_block", "podzol", "coarse_dirt", "pale_moss_block"}
FULL = set(json.loads(Path(__file__).with_name("solid.json").read_text()))  # what a lantern can lean on


# What leans on the block beside it, or is half of something
SIDE = re.compile(
    r"^[^\[]*wall_|^(ladder|vine|lever|cocoa|bell|glow_lichen|tripwire_hook)\b|^\w*(_button|_bed|chest)\b"
    r"|^\w+(_cluster|_bud)\[.*facing=(north|south|east|west)"
)


def words(line):
    """(box, block, what follows) of a fill or setblock command."""
    name, *rest = line.split(" ")
    n = 6 if name == "fill" else 3
    box = [int(v) for v in rest[:n]]
    return (box if n == 6 else box * 2), rest[n], rest[n + 1 :]


def split(lines):
    """What stays a command, before and after the structure; and its blocks, by place.

    The large boxes come first: lanterns of the structure lean on them. Those of water come last: it would run
    out of a lake whose bed is not laid yet, and stay under it for ever.
    """
    before, blocks, wet, after = [], {}, [], []
    for line in lines:
        if not line.startswith(("fill ", "setblock ")):
            after.append(line)
            continue
        (x1, y1, z1, x2, y2, z2), block, more = words(line)
        size = (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1)
        if more or "{" in block:  # placed as it is, once all the rest is there
            after.append(line)
            continue
        flows = block in ("water", "lava")
        if size >= (LAKE if flows else BIG):
            (wet if flows else before).append(line)
            continue
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    assert (x, y, z) not in blocks, line  # drawn twice: the order would matter
                    blocks[x, y, z] = block
    name = lambda block: block.split("[")[0]
    boxes = [(box, name(block)) for box, block, _ in map(words, before + wet)]

    def at(x, y, z):
        """The block there: of the structure, or of the large boxes that are laid before it."""
        if (x, y, z) in blocks:
            return name(blocks[x, y, z])
        held = [
            b for (x1, y1, z1, x2, y2, z2), b in boxes if x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2
        ]
        return held[-1] if held else ""

    def loose(p, block):
        x, y, z = p
        kind = name(block)
        if kind in LAMPS:
            return at(x, y + (1 if "hanging=true" in block else -1), z) not in FULL
        if kind == "lily_pad":
            return True  # the water may come after the structure
        return kind == "dead_bush" or kind in GROWS and at(x, y - 1, z) not in SOIL

    alone = [(p, block) for p, block in blocks.items() if loose(p, block)]
    for p, _ in alone:
        del blocks[p]
    lone = [f"setblock {x} {y} {z} {block}" for (x, y, z), block in alone]
    return before, blocks, wet + lone + after


def cut(blocks):
    """(pieces, blocks laid one by one): slices along the longer side, never between a block and what it carries."""
    if len(blocks) <= PIECE:
        return [blocks], {}
    axis = max((0, 2), key=lambda k: max(p[k] for p in blocks) - min(p[k] for p in blocks))
    planes, held = {}, {}  # held: what leans on something, by plane
    for p, block in blocks.items():
        planes.setdefault(p[axis], {})[p] = block
        if SIDE.search(block):
            held.setdefault(p[axis], []).append(p)
    crossed = lambda k: len(held.get(k, ())) + len(held.get(k + 1, ()))  # by a cut after this plane
    pieces, lone, left = [], {}, sorted(planes)
    while left:
        size, ends = 0, []
        for n, k in enumerate(left, 1):
            size += len(planes[k])
            if size > PIECE:
                break
            ends.append((0 if n == len(left) else crossed(k), -n, size))
        far = [end for end in ends if end[2] > PIECE / 2 or -end[1] == len(left)] or ends
        cost, n, _ = min(far)  # where the fewest are parted; then as far as possible
        pieces.append({p: block for k in left[:-n] for p, block in planes[k].items()})
        if cost:
            lone |= {p: blocks[p] for k in (left[-n - 1], left[-n - 1] + 1) for p in held.get(k, ())}
        left = left[-n:]
    return [{p: block for p, block in piece.items() if p not in lone} for piece in pieces], lone


def witness(blocks):
    """A block that tells whether the piece was laid: a full one, that nothing changes afterwards."""
    return next((p, b) for p, b in sorted(blocks.items()) if b in FULL)


def drawn(lines):
    """What stays a command, before and after; for each piece its corner, its file and a block that tells it is there."""
    before, blocks, after = split(lines)
    pieces, lone = cut(blocks)
    one = [f"setblock {x} {y} {z} {block}" for (x, y, z), block in lone.items()]
    return before, [(*structure(piece), witness(piece)) for piece in pieces], one + after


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
