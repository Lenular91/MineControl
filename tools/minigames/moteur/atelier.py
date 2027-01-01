"""The drawings of the arenas: their blocks, the commands and the structures that lay them, on several processors.

A drawing is heavy: the process that made it keeps its blocks for itself, and only gives what the rest of the build asks
for. What it gives is also what the cache keeps.
"""

import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from pathlib import Path

from moteur import structures
from moteur.plan import Plan, found
from outils.blocs import FULL, PLACED, redrawn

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
    kept = {"iron_block", *PLACED}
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


class Map:
    """What is known of a map once it is drawn."""

    def __init__(self, made):
        self.told = made["told"]  # what its drawing adds to the sheet, for the rules
        self.count = Counter(made["count"])  # block -> how many
        self.names = sorted({block.split("[")[0] for block in self.count})
        self.top = made["top"]
        self.mark = made["mark"]  # of a fight: the same for two rooms with the same blocks, wherever they are
        self.cells = made["cells"]  # what a fight draws again before each game
        self.laid = made["laid"]  # commands, structures, commands: see structures.drawn


def mark(B, x0):
    """A checksum of the blocks, wherever the arena stands."""
    return sha256(repr([(x - x0, y, z, b) for (x, y, z), b in sorted(B.items())]).encode()).hexdigest()


def one(job):
    """The map of a plan, in plain values: see Map."""
    draw, plan, fights = job
    plan = Plan(plan)
    B = found(draw)(plan)
    copy = "of" in plan and "level" not in plan  # a room of a duel: the commands of the first one serve
    lines = [] if copy else commands({**B, **plan.get("bridge", {})}, plan["rock"][0][0])
    return {
        "told": dict(plan),
        "count": dict(Counter(B.values())),
        "top": max(y for _, y, _ in B),
        "mark": mark(B, plan["x"]) if fights else "",
        "cells": redrawn(B) if fights else {},
        "laid": None if copy else structures.drawn(lines + plan.get("copy", [])),
    }


ROOT = Path(__file__).resolve().parents[1]
# Python trusts a compiled copy (.pyc) when its source has the same size and the same date, in seconds: a block changed
# for another of the same length right after a build would draw the old map. So the processes that draw read no copy.
# Run as a text, first thing in each of them: a function of ours would be loaded from its own copy.
SOURCES_ONLY = "import os, sys; sys.dont_write_bytecode, sys.pycache_prefix = True, os.path.abspath(os.devnull)"


class Watch:
    """The files that a drawing opens. Python can never take such a watch off: it is put in the processes that draw
    for the cache, and nowhere else, and it notes nothing between two drawings."""

    def __init__(self):
        self.files = None
        sys.addaudithook(self.note)

    def note(self, event, args):
        """Python opens the sources by itself: « watched » counts the modules apart."""
        if self.files is not None and event == "open" and isinstance(args[0], str):
            if not args[0].endswith(".py"):
                self.files.add(args[0])

    def __enter__(self):
        self.files = set()
        return self.files

    def __exit__(self, *_):
        self.files = None


the_watch = cache(Watch)  # one for each process, when the first drawing asks for it


def watched(job):
    """The same, with the files of ours that were read on the way: the cache must know every one of them."""
    fresh = sys.pycache_prefix == os.path.abspath(os.devnull)
    assert fresh, "this process may run old compiled copies: see SOURCES_ONLY"
    loaded = set(sys.modules)
    with the_watch() as opened:
        made = one(job)
    files = {getattr(sys.modules[name], "__file__", None) for name in set(sys.modules) - loaded} | opened
    files = {Path(file).resolve() for file in files if file}
    return made, sorted(str(file) for file in files if file.is_relative_to(ROOT))


def make(arenas, fights, lobby, keeper=None):
    """(maps by arena, blocks of the lobby, its places, its structures). Fills each « g » with the places the rules need.

    fights: the arenas whose map is drawn again before each game. lobby: draws it, here, while the others work.
    keeper: the cache of the maps (cache.py), or nothing.
    """
    jobs = {g["id"]: (g["draw"], dict(Plan(g)), g in fights) for g in arenas}
    made = {name: kept for name, job in jobs.items() if keeper and (kept := keeper.get(name, job))}
    # The large ones take a minute: started last, everybody would wait for them
    large = lambda name: (-jobs[name][1]["half"], name)
    main = sys.modules["__main__"]
    path = main.__dict__.pop("__file__", None)  # or each worker would run the whole script again
    try:
        with ProcessPoolExecutor(8, initializer=exec, initargs=(SOURCES_ONLY,)) as pool:
            asked = {
                name: pool.submit(watched if keeper else one, jobs[name])
                for name in sorted(jobs.keys() - made.keys(), key=large)
            }
            blocks, spots = lobby()
            laid = pool.submit(structures.drawn, commands(blocks, "stone"))
            for name, future in asked.items():
                made[name] = future.result()
                if keeper:
                    made[name], read = made[name]
                    keeper.put(name, jobs[name], made[name], read)
            laid = laid.result()
    finally:
        if path:
            main.__file__ = path
    for g in arenas:
        g.update(made[g["id"]]["told"])
    return {g["id"]: Map(made[g["id"]]) for g in arenas}, blocks, spots, laid
