"""Makes the map ready for time to pass: Minecraft would soon change what is put right here.

Snow melts near a lamp, grass dies under a solid block, a flower falls when its ground is wrong.
All of it was seen on real servers, with players over the whole map and time sped up."""

import numpy as np

from blocks import legacy, parse
from check import shape
from light import dims, shines, whole
from scene import AIR

MELTS = 11  # snow goes when the light of the lamps is stronger
SOIL = (
    "grass_block",
    "dirt",
    "coarse_dirt",
    "podzol",
    "rooted_dirt",
    "moss_block",
    "mud",
    "mycelium",
    "farmland",
)
OLD_SOIL = (2, 3, 60)
PLANTS = (31, 37, 38, 175)  # grass, flowers and tall flowers of Minecraft 1.8


def melt(s):
    """Take away the snow that lies near a lamp."""
    snow = np.array([parse(new)[0] == "snow" for new, _ in s.p.pairs])[s.a]
    for side in (0, 1):
        light = whole(s.a, [pair[side] for pair in s.p.pairs], old=side == 1)[0]
        snow &= light <= MELTS
    lies = np.array([parse(new)[0] == "snow" for new, _ in s.p.pairs])[s.a]
    s.a[lies & ~snow] = AIR
    return int((lies & ~snow).sum())


def trim(s):
    """Make the deep snow thinner under low branches: a player would not fit by a few centimetres."""
    p, a = s.p, s.a
    deep = np.array(
        [n == "snow" and int(q.get("layers", 1)) > 2 for n, q in (parse(new) for new, _ in p.pairs)]
    )
    low = np.array([bool(shape(new)[0]) for new, _ in p.pairs])
    thin, done = p("snow[layers=2]"), 0
    for y in range(1, a.shape[0] - 2):
        here = deep[a[y]]
        if not here.any():
            continue
        roof = low[a[y + 2]]
        near = roof.copy()
        for axis in (0, 1):
            for d in (1, -1):
                near |= np.roll(roof, d, axis)
        a[y][here & near] = thin
        done += int((here & near).sum())
    return done


def plant(s):
    """Take away the plants on the wrong ground, and give the others a ground that suits both versions."""
    p, a = s.p, s.a
    turf = p("mycelium[snowy=false]", "grass_block")
    shrub = p("dead_bush", "grassy_bush")
    olds = [legacy(was) for _, was in p.pairs]
    news = [parse(new)[0] for new, _ in p.pairs]
    flower = np.array([n in PLANTS for n, _ in olds])
    soil = np.array([n in SOIL for n in news])
    old_soil = np.array([n in OLD_SOIL for n, _ in olds])
    fungus = np.array([n == 110 for n, _ in olds])
    bush = np.array([n == 32 for n, _ in olds])
    grass = np.array([n == 2 for n, _ in olds])
    upper = np.array([n == 175 and d >= 8 for n, d in olds])
    gone = 0
    for y in range(1, a.shape[0]):
        here, under = a[y], a[y - 1]
        wilts = flower[here] & ~upper[here] & ~(soil[under] & (old_soil | fungus)[under])
        under[flower[here] & fungus[under]] = turf
        above = a[min(y + 1, a.shape[0] - 1)]
        above[wilts & upper[above]] = AIR
        gone += int(wilts.sum())
        dry = bush[here] & grass[under]
        here[wilts] = AIR
        here[dry] = shrub
    return gone


def cover(s):
    """What grass becomes under a solid block, under water and under deep snow."""
    p, a = s.p, s.a
    states = [(parse(new), parse(was)) for new, was in p.pairs]
    white = np.array(
        [n == "snow_block" or n == "snow" and int(q.get("layers", 1)) > 1 for (n, q), _ in states]
    )
    dark = np.array(
        [
            n == "water"
            or dims(new) == 15
            or n.endswith("_slab")
            and q.get("type") != "top"
            or n.endswith("_stairs")
            and q.get("half") != "top"
            for ((n, q), _), (new, _) in zip(states, p.pairs, strict=True)
        ]
    )
    dark_before = np.array([dims(was) == 15 and not shines(was) for _, was in p.pairs])
    size, done = len(states), 0
    for i in range(size):
        (new, _), (was, _) = states[i]
        if new not in ("grass_block", "mycelium") and was not in ("grass_block", "mycelium"):
            continue
        lives = new in ("grass_block", "mycelium")
        for y in range(a.shape[0] - 1):
            here = a[y] == i
            if not here.any():
                continue
            zz, xx = np.nonzero(here)
            top = a[y + 1][zz, xx]
            for n, o in ((n, o) for n in ("dirt", "snow_block", None) for o in (True, False)):
                chosen = {"snow_block": white, "dirt": dark & ~white, None: ~dark & ~white}[n][top]
                chosen &= dark_before[top] == o
                state = n if n and lives else p.pairs[i][0]
                block = p(state, "dirt" if o and was in ("grass_block", "mycelium") else p.pairs[i][1])
                if block != i:
                    a[y][zz[chosen], xx[chosen]] = block
                    done += int(chosen.sum())
    return done
