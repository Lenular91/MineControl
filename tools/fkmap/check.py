"""Checks of the finished map: can everything be walked, climbed and left, does anything leak, fall or burn."""

import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from blocks import parse
from grid import HALF, SEA, N, R, cell
from land import BASE, CELLAR, GROUND, PLOT

TOP = 134  # nobody walks above
PASS = ("water", "ladder", "vine", "end_portal", "nether_portal", "carpet", "torch", "sign", "sapling", "grass", "fern", "bush", "dandelion",
        "poppy", "orchid", "allium", "bluet", "tulip", "daisy", "lilac", "peony", "sunflower", "petals", "seagrass", "kelp", "cane", "wheat",
        "carrots", "potatoes", "stem", "brown_mushroom", "red_mushroom", "air", "rail", "wall_torch", "dripstone",
        "nether_wart")  # fmt: skip
FLOW = ("water", "seagrass", "kelp", "kelp_plant")
PORTALS = ((0, 73, 1), (0, 18, 3))  # to the Nether and to the End, under the great tree
FRONT = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}


def shape(state):
    """Halves of the block that stop a player, from the bottom: a fence also fills the half above it."""
    n, p = parse(state)
    if n in ("mushroom_stem", "grass_block", "nether_wart_block") or n.endswith("crimson_stem"):
        return 1, 1, 0
    if n == "lily_pad":
        return 1, 0, 0
    if n == "snow":
        return int(int(p.get("layers", 1)) > 3), 0, 0
    if n.endswith("_slab"):
        return (0, 1, 0) if p.get("type") == "top" else (1, 0, 0)
    if n.endswith(("_fence", "_wall", "_fence_gate")):
        return 1, 1, 1
    if n.endswith("_trapdoor"):
        return 1, 1, 0
    if any(n == k or n.endswith("_" + k) for k in PASS):
        return 0, 0, 0
    return 1, 1, 0


class Walk:
    """Every place where a player can stand, swim or climb, and the moves between them.

    Heights are counted in half blocks. A move goes one column aside: up one block, down three at most."""

    def __init__(self, a, states):
        a = a[:TOP]
        names = [parse(s)[0] for s in states]
        s = np.array([shape(x) for x in states], bool)
        hot = np.array([n in ("lava", "magma_block") for n in names])[a]
        wet = np.array([n in FLOW for n in names])[a]
        sea = wet[SEA] & (R > 120)  # nobody needs the depths of the open sea
        for y in range(SEA - 1, 0, -1):
            sea = sea & wet[y]
            if y < SEA - 3:
                wet[y] &= ~sea
        grip = np.array([n in ("ladder", "vine") for n in names])[a]
        occ = np.zeros((2 * TOP, N, N), bool)
        occ[0::2] = s[:, 0][a]
        occ[1::2] = s[:, 1][a]
        occ[2::2] |= s[:, 2][a[:-1]]
        up = np.zeros((2 * TOP, N, N), np.uint8)  # free halves above
        run = np.full((N, N), 12, np.uint8)
        for h in range(2 * TOP - 1, -1, -1):
            run = np.where(occ[h], 0, np.minimum(run + 1, 12)).astype(np.uint8)
            up[h] = run
        stand = np.zeros_like(occ)
        stand[1:] = occ[:-1] & (up[1:] >= 4)
        stand[0::2] &= ~hot
        stand[2::2] &= ~np.array([n == "lava" for n in names])[a[:-1]]
        swim = np.zeros_like(occ)
        swim[0::2] = (wet | grip) & (up[0::2] >= 4)
        node = stand | swim
        self.occ = occ
        self.key = np.flatnonzero(node)
        self.stand = stand.ravel()[self.key]
        self.n = len(self.key)
        self.moves(node.ravel(), up.ravel(), swim.ravel()[self.key])

    def moves(self, node, up, swim):
        plane = N * N
        x, z, here = self.key % N, self.key // N % N, up[self.key]
        src, dst = [], []
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            done = ~((x + dx >= 0) & (x + dx < N) & (z + dz >= 0) & (z + dz < N))
            for d in (2, 1, 0, -1, -2, -3, -4, -5, -6):
                to = self.key + d * plane + dz * N + dx
                i = np.flatnonzero(~done & (to >= 0) & (to < node.size))
                t = to[i]
                good = node[t] & (up[t] >= 4)
                good &= (here[i] >= d + 4) if d > 0 else (up[t] >= 4 - d)
                src.append(i[good].astype(np.int32))
                dst.append(np.searchsorted(self.key, t[good]).astype(np.int32))
                done[i[good]] = True
        for d in (2, -2):  # up and down in the water and on ladders
            i = np.flatnonzero(swim)
            t = self.key[i] + d * plane
            ok = (t >= 0) & (t < node.size)
            i, t = i[ok], t[ok]
            good = node[t]
            src.append(i[good].astype(np.int32))
            dst.append(np.searchsorted(self.key, t[good]).astype(np.int32))
        self.src = np.concatenate(src)
        self.dst = np.concatenate(dst)
        self.lists = [self.sorted(self.src, self.dst), self.sorted(self.dst, self.src)]

    def sorted(self, s, d):
        """Where the moves of each node begin, and the moves in that order."""
        first = np.concatenate([[0], np.cumsum(np.bincount(s, minlength=self.n))])
        return first, d[np.argsort(s, kind="stable")]

    def reach(self, start, back=False, within=None):
        """Steps from a node to every other one (or to it when going back); -1 when there is no way.

        ``within`` marks the nodes that may be used."""
        first, d = self.lists[back]
        steps = np.full(self.n, -1, np.int32)
        front = np.array([start])
        steps[front] = 0
        i = 0
        while len(front):
            i += 1
            count = first[front + 1] - first[front]
            at = np.repeat(first[front] - np.concatenate([[0], np.cumsum(count)[:-1]]), count) + np.arange(
                count.sum()
            )
            new = np.unique(d[at])
            new = new[(steps[new] < 0) & (within is None or within[new])]
            steps[new] = i
            front = new
        return steps

    def near(self, x, y, z, reach=0, below=2):
        """Nodes in a column or around it, close to the height y."""
        out = []
        for dx in range(-reach, reach + 1):
            for dz in range(-reach, reach + 1):
                for h in range(2 * (y - below), 2 * (y + 2) + 1):
                    k = h * N * N + (z + dz + HALF) * N + x + dx + HALF
                    i = np.searchsorted(self.key, k)
                    if i < self.n and self.key[i] == k:
                        out.append(int(i))
        return out

    def place(self, i):
        k = int(self.key[i])
        return k % N - HALF, k // (N * N) / 2, k // N % N - HALF

    def sees(self, eye, target):
        """Nothing solid between two points, the block of the target aside."""
        goal = [math.floor(v) for v in target]
        n = int(math.dist(eye, target) * 10)
        for i in range(1, n):
            x, y, z = (a + (b - a) * i / n for a, b in zip(eye, target, strict=True))
            if [math.floor(v) for v in (x, y, z)] != goal and self.occ[
                math.floor(2 * y), math.floor(z) + HALF, math.floor(x) + HALF
            ]:
                return False
        return True

    def before(self, x, y, z, facing, ok):
        """Places to stand in front of a chest and look at it, the best first."""
        fx, fz = FRONT[facing]
        found = []
        for i in self.near(x, y, z, 3, 1):
            a, h, b = self.place(i)
            far = math.hypot(a - x, b - z)
            if (
                not self.stand[i]
                or not ok[i]
                or far < 1
                or not self.sees((a + 0.5, h + 1.62, b + 0.5), (x + 0.5, y + 0.5, z + 0.5))
            ):
                continue
            aside = 1 - ((a - x) * fx + (b - z) * fz) / far  # 0 right in front
            found.append((round(aside * 2 + abs(far - 2) + abs(h - y), 3), (a, h, b)))
        return [place for _, place in sorted(found)]


def cellars(a, states, walk, ok):
    """Under each camp: thick rock for the chest rooms, then caves of the common network, to dig down to."""
    hollow = np.array([parse(s)[0] in ("air", "water", "lava") for s in states])
    x, z, h = walk.key % N, walk.key // N % N, walk.key // (N * N)
    below = ok & walk.stand & (h < 2 * CELLAR)
    wrong = []
    for k, (cx, cz) in enumerate(camps()):
        near = slice(cz + HALF - PLOT, cz + HALF + PLOT + 1), slice(cx + HALF - PLOT, cx + HALF + PLOT + 1)
        if hollow[a[CELLAR + 1 : GROUND - 3, near[0], near[1]]].any():
            wrong.append(f"a cave too close to camp {k}")
        here = below & (np.abs(x - HALF - cx) <= PLOT) & (np.abs(z - HALF - cz) <= PLOT)
        if here.sum() < 600:
            wrong.append(f"only {here.sum()} places in the caves under camp {k}")
    return wrong


def blocked(a, states, ramps):
    """The spiral ways that something drawn later has filled: each of their steps needs one free column."""
    solid = np.array([any(shape(x)) for x in states])
    wrong = []
    for ramp in ramps:
        steps = {}
        for x, z, step, e in ramp:
            y = math.ceil(e)
            free = not solid[a[y : y + 2, z + HALF, x + HALF]].any()
            steps[step] = steps.get(step, (False, 0))[0] or free, (x, y, z)
        shut = [place for free, place in steps.values() if not free]
        if shut:
            wrong.append(f"a spiral way is blocked at {len(shut)} steps, from {shut[0]}")
    return wrong


def detours(walk, trails, aside=6, above=5, few=3):
    """The ways on foot that cannot be followed in both directions without leaving them.

    One can always jump down a ledge. To climb it back there must be steps close to it. A lamp or a wall may
    stand on the line of a way: ``few`` places in a row are not a fault."""
    x, z, h = walk.key % N - HALF, walk.key // N % N - HALF, walk.key // (N * N) / 2
    wrong = []
    for name, places in trails:
        p = np.array(places)
        (x0, y0, z0), (x1, y1, z1) = p.min(0), p.max(0)
        box = (x >= x0 - aside) & (x <= x1 + aside) & (z >= z0 - aside) & (z <= z1 + aside)
        some = np.flatnonzero(box & (h >= y0 - above) & (h <= y1 + above))
        near = np.zeros(len(some), bool)
        for a, b, c in p:
            near |= (
                (np.abs(x[some] - a) <= aside)
                & (np.abs(z[some] - c) <= aside)
                & (np.abs(h[some] - b) <= above)
            )
        within = np.zeros(walk.n, bool)
        within[some[near]] = True
        start = walk.near(*places[0], 1, 1)
        if not start:
            wrong.append(f"{name} begins in the rock at {places[0]}")
            continue
        there, back = (walk.reach(start[0], way, within) >= 0 for way in (False, True))
        row = []
        for q in places:
            row = [] if any(there[i] and back[i] for i in walk.near(*q, 1, 1)) else [*row, q]
            if len(row) > few:
                wrong.append(f"{name} is cut at {row[0]}: no way there and back")
                break
    return wrong


def camps():
    return [cell(k, BASE, 0) for k in range(5)]


def loose(a, states):
    """What would move as soon as something touches it: sand in the air, water or lava with a hole beside it."""
    names = np.array([parse(s)[0] for s in states])
    sand = np.isin(names, ("sand", "red_sand", "gravel")) | np.char.endswith(names, "concrete_powder")
    still = np.array(
        [parse(s)[0] in ("water", "lava") and parse(s)[1].get("level", "0") == "0" for s in states]
    )
    soft = np.array(
        [
            n in ("air", "vine", "ladder", "grass", "fern", "snow") or n.endswith("carpet") or "torch" in n
            for n in names
        ]
    )
    out = []
    for y in range(1, 100):
        if not (sand[a[y]].any() or still[a[y]].any()):
            continue
        hang = sand[a[y]] & (soft | np.isin(names, ("water", "lava")))[a[y - 1]]
        leak = still[a[y]] & soft[a[y - 1]]
        for axis in (0, 1):
            for d in (1, -1):
                leak |= still[a[y]] & np.roll(soft[a[y]], d, axis)
        leak[0] = leak[-1] = False
        leak[:, 0] = leak[:, -1] = False
        out += [(int(x) - HALF, y, int(z) - HALF, states[a[y, z, x]]) for z, x in np.argwhere(hang | leak)]
    return out


ROOTED = ("grass", "fern", "bush", "dandelion", "poppy", "orchid", "allium", "bluet", "tulip", "daisy", "petals", "lilac", "peony", "sunflower",
          "carpet", "snow", "sugar_cane", "wheat", "carrots", "potatoes", "stem", "torch", "seagrass", "kelp", "kelp_plant", "azalea")  # fmt: skip


def floating(a, states):
    """Plants, snow and carpets that stand on nothing."""
    names = [parse(s)[0] for s in states]
    plant = np.array(
        [
            n in ROOTED
            or n != "grass_block"
            and n.endswith(tuple("_" + r for r in ROOTED))
            and n != "mushroom_stem"
            for n in names
        ]
    )
    none = np.array(
        [
            n in ("air", "water", "lava")
            or n.endswith(("_fence", "glass_pane"))
            or n in ("lantern", "soul_lantern")
            for n in names
        ]
    )
    upper = np.array(["half=upper" in s for s in states])
    out = []
    for y in range(1, a.shape[0]):
        bad = (plant & ~upper)[a[y]] & none[a[y - 1]]
        out += [(int(x) - HALF, y, int(z) - HALF, states[a[y, z, x]]) for z, x in np.argwhere(bad)]
    return out


BURNS = ("planks", "log", "wood", "leaves", "wool", "carpet", "fence", "stairs", "slab", "vine", "grass", "fern", "bush", "dandelion", "poppy",
         "orchid", "allium", "bluet", "tulip", "daisy", "petals", "lilac", "peony", "sunflower", "bamboo", "hay", "bookshelf", "azalea")  # fmt: skip
MINERAL = (
    "crimson",
    "stone",
    "brick",
    "andesite",
    "granite",
    "deepslate",
    "quartz",
    "prismarine",
    "grass_block",
)


def burning(a, states):
    """Wood, wool and plants that the lava could set on fire."""
    names = [parse(s)[0] for s in states]
    fuel = np.array([any(k in n for k in BURNS) and not any(k in n for k in MINERAL) for n in names])
    lava = np.array([n == "lava" for n in names])[a]
    top = int(np.nonzero(lava.any((1, 2)))[0].max()) + 4
    near = np.zeros_like(lava[:top])
    for dy in range(4):
        for dz in range(-3, 4):
            for dx in range(-3, 4):
                near[dy:] |= np.roll(lava[: top - dy], (dz, dx), (1, 2))
    return [
        (int(x) - HALF, int(y), int(z) - HALF, states[a[y, z, x]])
        for y, z, x in np.argwhere(near & fuel[a[:top]])
    ]


def inspect(path, states, spots):
    """All the checks for one version of the map: what is wrong, the steps to each chest, where to stand before it."""
    a = np.load(path, mmap_mode="r")
    a = np.ascontiguousarray(a[:150])
    wrong = [
        f"{kind} {place}"
        for kind, found in (
            ("moves", loose(a, states)),
            ("floats", floating(a, states)),
            ("burns", burning(a, states)),
        )
        for place in found
    ]
    walk = Walk(a, states)
    starts = [walk.near(x, GROUND + 1, z)[0] for x, z in camps()]
    with ThreadPoolExecutor(6) as pool:
        back = pool.submit(walk.reach, starts[0], True)
        steps = list(pool.map(walk.reach, starts))
    ok = (steps[0] >= 0) & (back.result() >= 0)
    wrong += cellars(a, states, walk, ok)
    ways, stands = {}, {}
    for name, x, y, z in spots:
        nodes = [i for i in walk.near(x, y, z, 2, 3) if ok[i]]
        ways[name] = [min((int(s[i]) for i in nodes), default=-1) for s in steps]
        facing = parse(states[a[y, z + HALF, x + HALF]])[1].get("facing", "north")
        stands[name] = walk.before(x, y, z, facing, ok)
        if not nodes or not stands[name]:
            wrong.append(f"nobody reaches {name}")
    for place in PORTALS:
        if not any(ok[i] for i in walk.near(*place, 1)):
            wrong.append(f"nobody reaches the portal {place}")
    stuck = int(((steps[0] >= 0) & ~ok).sum())
    return wrong, ways, stands, stuck
