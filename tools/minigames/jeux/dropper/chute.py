"""How hard is each well of the Dropper? A simulated good player falls many times through them.

They see about a second and a half ahead, react in 0.15 s and aim almost well. What counts is their share of
falls that end in the water, on a well they do not know: real players also learn it, fall after fall.

From tools/minigames: python -m jeux.dropper.chute [level, from 1] [number of drawings to compare for each well]
"""

import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor

from jeux.dropper import puits as P
from jeux.dropper.niveaux import LEVELS

LOOK, REACT, EVERY = 30, 3, 3  # ticks
MISS, AIM = 0.15, 0.12  # blocks, radians
STILL = (0.0, 0.0)
WAYS = [(STILL, 1)] + [
    ((math.cos(i * math.tau / 8), math.sin(i * math.tau / 8)), hold) for i in range(8) for hold in (3, 8, 15)
]


def cell(x, z):
    return round((x + 0.5) / P.GRID), round((z + 0.5) / P.GRID)


def step(s, d):
    vx, vz = s[2] * 0.91 + d[0] * P.PULL, s[3] * 0.91 + d[1] * P.PULL
    return s[0] + vx, s[1] + vz, vx, vz


def choice(s, t, plan, seen, rnd):
    """The key to hold: the one that keeps the player alive the longest, as far as they see."""
    x, z = s[0] + rnd.gauss(0, MISS), s[1] + rnd.gauss(0, MISS)
    end = min(len(seen), t + LOOK)
    best = (-99.0, STILL)
    for d, hold in WAYS:
        q, live = (x, z, s[2], s[3]), 0
        for k in range(end - t):
            q = step(q, plan[k] if k < REACT else d if k < REACT + hold else STILL)
            if cell(q[0], q[1]) in seen[t + k]:
                break
            live += 1
        else:
            live += 5
        score = live - math.hypot(q[0], q[1]) * (0.6 if end == len(seen) else 0.12) + rnd.gauss(0, 0.3)
        best = max(best, (score, d))
    a = rnd.gauss(0, AIM)
    (dx, dz), c, e = best[1], math.cos(a), math.sin(a)
    return dx * c - dz * e, dx * e + dz * c


def lands(shut, seen, water, rnd):
    """One fall, from anywhere in the opening."""
    s = (rnd.uniform(-3.5, 3.5), rnd.uniform(-3.5, 3.5), 0.0, 0.0)
    plan = [STILL] * REACT
    for t, here in enumerate(shut):
        if t % EVERY == 0:
            plan += [choice(s, t, plan, seen, rnd)] * EVERY
        s = step(s, plan.pop(0))
        if cell(s[0], s[1]) in here:
            return False
    return math.hypot(s[0], s[1]) < water + 0.3


def share(level, k, seed, falls=200):
    """The share of falls that end in the water; None for a drawing the build would refuse."""
    L = LEVELS[level - 1]
    B, way = P.well(L, k, seed)
    if B is None or not P.passes(B, L, k, way):
        return k, seed, None
    room = P.cells(L)
    shut, seen = list(P.layers(B, 0, room)), list(P.layers(B, 0.1, room))
    rnd = random.Random(5)
    return k, seed, sum(lands(shut, seen, L.wells[k].water, rnd) for _ in range(falls)) / falls


if __name__ == "__main__":
    level = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    wells = LEVELS[level - 1].wells
    tried = [range(int(sys.argv[2])) if len(sys.argv) > 2 else [w.seed] for w in wells]
    jobs = [(level, k, seed) for k, seeds in enumerate(tried) for seed in seeds]
    with ProcessPoolExecutor(8) as pool:
        for k, seed, value in pool.map(share, *zip(*jobs)):
            print(wells[k].name, seed, "-" if value is None else f"{value:.1%}", flush=True)
