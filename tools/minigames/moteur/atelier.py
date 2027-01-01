"""The drawings of the arenas, and the commands that lay them, made on several processors at once."""

import sys
from concurrent.futures import ProcessPoolExecutor

from jeux.cles import found
from outils.pleins import FULL
from outils.regles import duels

LATE = (
    "lantern",
    "candle",
    "carpet",
    "petals",
    "tulip",
    "allium",
    "bluet",
    "lily",
    "short_grass",
    "fern",
    "firefly",
    "bush",
    "leaf_litter",
    "hanging_moss",
    "azalea",
    "banner",
    "vines",
    "hanging_roots",
    "cluster",
    "rod",
    "pot",
    "bell",
    "water",
    "lava",
    "light[",
)


def commands(B, base):
    """Few fill commands: hidden blocks get one material, then equal blocks are merged into boxes."""
    # half a bed alone goes, and falling water spreads: these are placed without waking their neighbours
    strict = lambda b: " strict" if "_bed[" in b or "water[level" in b else ""
    clear = lambda b: b.split("[")[0].split("{")[0] not in FULL
    hid = lambda x, y, z: all(
        (n in B and not clear(B[n]))
        for n in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1))
    )
    # but for the iron that a beacon needs under it, and what players break
    kept = {"iron_block", *duels.PLACED}
    C = {k: (base if b not in kept and not clear(b) and hid(*k) else b) for k, b in B.items()}
    done = set()
    out = ([], [], [], [])
    for k in sorted(C, key=lambda k: (k[1], k[2], k[0])):
        if k in done:
            continue
        x, y, z = k
        b = C[k]
        same = lambda c: C.get(c) == b and c not in done
        x2 = x
        while same((x2 + 1, y, z)) and x2 - x < 60:
            x2 += 1
        z2 = z
        while z2 - z < 60 and all(same((i, y, z2 + 1)) for i in range(x, x2 + 1)):
            z2 += 1
        y2 = y
        while y2 - y < 7 and all(same((i, y2 + 1, j)) for i in range(x, x2 + 1) for j in range(z, z2 + 1)):
            y2 += 1
        done.update((i, m, j) for i in range(x, x2 + 1) for m in range(y, y2 + 1) for j in range(z, z2 + 1))
        n = b.split("[")[0]
        w = (
            0
            if n in FULL
            else 3
            if "vines" in n or n == "amethyst_cluster" and "down" in b
            else 2
            if any(q in b for q in LATE) or n in ("bamboo",)
            else 1
        )
        out[w].append(
            f"setblock {x} {y} {z} {b}{strict(b)}"
            if (x, y, z) == (x2, y2, z2)
            else f"fill {x} {y} {z} {x2} {y2} {z2} {b}{strict(b)}"
        )
    out[3].sort(key=lambda c: -int(c.split()[2]))  # vines hang from the block above
    return out[0] + out[1] + out[2] + out[3]


def one(g):
    """The blocks of an arena, their commands, and what its drawing adds to « g »."""
    B = found(g["draw"])(g)
    copy = "of" in g and "level" not in g  # a room of a duel: the commands of the first one serve
    return B, [] if copy else commands({**B, **g.get("bridge", {})}, g["rock"][0][0]), g


def spread(work, items):
    """What « work » returns for each item, over eight processes."""
    main = sys.modules["__main__"]
    path = main.__dict__.pop("__file__", None)  # or each worker would run the whole script again
    try:
        with ProcessPoolExecutor(8) as pool:
            return list(pool.map(work, items))
    finally:
        if path:
            main.__file__ = path


def make(arenas):
    """(blocks, commands) by arena; fills each « g » with the places the rules need."""
    made = spread(one, arenas)
    for g, (_, _, told) in zip(arenas, made):
        g.clear()
        g.update(told)
    return tuple({g["id"]: made[k][n] for k, g in enumerate(arenas)} for n in (0, 1))
