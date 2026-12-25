"""Trees of the six gardens. Each model is drawn once, for both versions, then stamped where it grows.

Minecraft 1.8 has no pink, red, yellow or purple leaves: wool, clay and stained glass take their place.
"""

import math
import random

import numpy as np

from grid import HALF, H, N
from kit import mix
from scene import AIR, hsh

AROUND = ((1, 0), (-1, 0), (0, 1), (0, -1))
leaf = lambda name, old=None: (f"{name}_leaves[persistent=true]", old)

PINK_TOP = (
    (leaf("cherry", "pink_wool"), 6),
    (leaf("cherry", "pink_stained_glass"), 1.6),
    (leaf("cherry", "white_wool"), 1),
)
PINK_LOW = (
    (leaf("cherry", "pink_wool"), 4),
    (leaf("cherry", "pink_stained_glass"), 3.4),
    (leaf("cherry", "pink_terracotta"), 0.5),
)
SCARLET = (
    (("red_wool", None), 5),
    (("nether_wart_block", "red_wool"), 2),
    (("red_terracotta", None), 1.4),
    (("red_stained_glass", None), 1.2),
)
FLAME = (
    (("orange_wool", None), 4),
    (("orange_terracotta", None), 2),
    (("red_wool", None), 1.4),
    (("orange_stained_glass", None), 1.4),
)
AMBER = (
    (("orange_wool", None), 2),
    (("yellow_wool", None), 3),
    (("yellow_terracotta", None), 1.4),
    (("orange_stained_glass", None), 1),
)
GOLD = (
    (("yellow_wool", None), 6),
    (("yellow_stained_glass", None), 2),
    (("yellow_terracotta", None), 1.2),
    (("honeycomb_block", "orange_wool"), 0.5),
)
VIOLET = (
    (("purple_wool", None), 3),
    (("magenta_wool", None), 2.4),
    (("amethyst_block", "purple_stained_glass"), 2),
    (("purple_stained_glass", None), 1.4),
)
LILAC = (
    (("magenta_wool", None), 3),
    (("purple_stained_glass", None), 2),
    (leaf("cherry", "pink_wool"), 2),
    (("magenta_stained_glass", None), 1.4),
)

# wood, leaves above, leaves below, height, radius of the crowns, branches, thickness, lean, flatness, hanging
KINDS = {
    "sakura": (("cherry_wood", "dark_oak_wood"), PINK_TOP, PINK_LOW, 7, 4, 4, 0, 2.2, 0.62, 2),
    "sakura_grand": (("cherry_wood", "dark_oak_wood"), PINK_TOP, PINK_LOW, 11, 5, 7, 1, 3.2, 0.6, 3),
    "sakura_petit": (("cherry_wood", "dark_oak_wood"), PINK_TOP, PINK_LOW, 5, 3, 2, 0, 1.2, 0.66, 1),
    "erable": (("dark_oak_wood", None), SCARLET, SCARLET, 7, 4, 4, 0, 1.8, 0.7, 1),
    "erable_feu": (("dark_oak_wood", None), FLAME, FLAME, 8, 4, 5, 0, 2.2, 0.66, 1),
    "erable_ambre": (("dark_oak_wood", None), AMBER, FLAME, 6, 4, 3, 0, 1.6, 0.7, 1),
    "erable_grand": (("dark_oak_wood", None), SCARLET, FLAME, 12, 5, 7, 1, 2.6, 0.66, 2),
    "ginkgo": (("oak_wood", None), GOLD, GOLD, 9, 3, 5, 0, 0.8, 1.15, 1),
    "ginkgo_grand": (("oak_wood", None), GOLD, GOLD, 15, 4, 9, 1, 1.4, 1.1, 1),
    "ginkgo_petit": (("oak_wood", None), GOLD, GOLD, 6, 3, 2, 0, 0.6, 1.0, 0),
    "glycine": (("dark_oak_wood", None), VIOLET, LILAC, 7, 4, 5, 0, 2.6, 0.5, 6),
    "glycine_grande": (("dark_oak_wood", None), VIOLET, LILAC, 10, 5, 8, 1, 3.4, 0.5, 8),
    "glycine_rose": (("dark_oak_wood", None), LILAC, VIOLET, 6, 4, 3, 0, 2.0, 0.5, 5),
    "saule": (("oak_wood", None), ((leaf("oak"), 1),), ((leaf("oak"), 1),), 8, 4, 5, 0, 1.6, 0.6, 7),
    "chene": (("oak_wood", None), ((leaf("oak"), 1),), ((leaf("oak"), 1),), 7, 4, 4, 0, 1.4, 0.8, 1),
    "chene_noir": (("dark_oak_wood", None), ((leaf("dark_oak"), 1),), ((leaf("dark_oak"), 1),), 7, 4, 4, 0, 1.4, 0.7, 1),
    "bouleau": (("birch_wood", None), ((leaf("birch"), 1),), ((leaf("birch"), 1),), 8, 3, 3, 0, 0.8, 1.1, 0),
    "jungle": (("jungle_wood", None), ((leaf("jungle"), 1),), ((leaf("jungle"), 1),), 11, 4, 5, 0, 1.4, 0.6, 3),
}  # fmt: skip


def limb(wood, p, q, bend, side, thick=0):
    """Wood from p to q without a diagonal gap, bent towards the angle ``side``."""
    n = int(math.dist(p, q) * 2.2) + 1
    last = None
    for i in range(n + 1):
        t = i / n
        k = math.sin(t * math.pi) * bend
        c = (
            p[0] + (q[0] - p[0]) * t + math.cos(side) * k,
            p[1] + (q[1] - p[1]) * t,
            p[2] + (q[2] - p[2]) * t + math.sin(side) * k,
        )
        g = tuple(map(round, c))
        if last and sum(abs(g[j] - last[j]) for j in range(3)) > 1:
            w = list(last)
            for j in (1, 0, 2):
                if sum(abs(g[e] - w[e]) for e in range(3)) > 1:
                    w[j] = g[j]
                    wood.add(tuple(w))
        wood.add(g)
        if thick and t < 0.62:
            r = thick * (1 - t * 0.8)
            m = math.ceil(r)
            for a in range(-m, m + 1):
                for b in range(-m, m + 1):
                    if math.hypot(a, b) <= r + 0.2:
                        wood.add((g[0] + a, g[1], g[2] + b))
        last = g


def crown(leaves, x, y, z, r, seed, flat):
    m = r + 1
    up = max(2, math.ceil(r * flat))
    for a in range(-m, m + 1):
        for c in range(-m, m + 1):
            for b in range(-max(1, up - 2), up + 1):
                e = (a * a + c * c) / ((r + 0.4) ** 2) + (
                    b / (r * flat + 0.3) if b > 0 else b / max(1.0, r * flat * 0.6)
                ) ** 2
                if e < 1 - 0.4 * hsh(x + a + b * 31, z + c, seed):
                    leaves.add((x + a, y + b, z + c))


def broad(kind, seed):
    """A tree with a bent trunk, branches in a spiral, and a crown at the end of each."""
    wood_, top_, low_, h, r, n, thick, lean, flat, hang = KINDS[kind]
    rnd = random.Random(f"{kind}{seed}")
    h = h + rnd.randint(-1, 2 + thick)
    an = rnd.random() * 6.283
    side = an + 1.6
    W, L = set(), set()
    tip = (math.cos(an) * lean, h, math.sin(an) * lean)
    limb(W, (0, 0, 0), tip, lean * 0.45, side, thick)
    for i in range(3 + 2 * thick):  # roots
        a = an + i * 6.283 / (3 + 2 * thick) + rnd.random() * 0.5
        for k in range(1, 2 + thick * 2):
            W.add(
                (
                    round(math.cos(a) * (k + thick * 0.8)),
                    1 if k <= thick else 0,
                    round(math.sin(a) * (k + thick * 0.8)),
                )
            )
            W.add((round(math.cos(a) * (k + thick * 0.8)), 0, round(math.sin(a) * (k + thick * 0.8))))
    tips = [(tip, r)]
    for i in range(n):
        a = an + 0.7 + i * 2.4
        t = (0.42 if flat > 1 else 0.52) + (0.5 if flat > 1 else 0.4) * i / n
        k = math.sin(t * math.pi) * lean * 0.45
        p = (tip[0] * t + math.cos(side) * k, h * t, tip[2] * t + math.sin(side) * k)
        m = (r * (0.95 + 0.4 * rnd.random()) + thick) * (0.72 if flat > 1 else 1)
        q = (p[0] + math.cos(a) * m, p[1] + 1 + 2 * rnd.random(), p[2] + math.sin(a) * m)
        limb(W, p, q, 0.5, side)
        tips.append((q, max(2, r - 1)))
    for (x, y, z), rr in tips:
        x, y, z = round(x), round(y), round(z)
        crown(L, x, y, z, rr, seed, flat)
        if hang:
            for _ in range(rr * (6 if hang > 3 else 3)):
                a = rnd.random() * 6.283
                e = rr * (0.45 + 0.5 * rnd.random()) if hang > 3 else rr - 0.7
                ex, ez = round(x + math.cos(a) * e), round(z + math.sin(a) * e)
                for k in range(rnd.randint(1, hang) + 1):
                    if y - 1 - k > 2:
                        L.add((ex, y - 1 - k, ez))
    cells = {}
    peak = max(c[1] for c in L)
    for c in L:
        hue = top_ if (c[0], c[1] + 1, c[2]) not in L or c[1] > peak - 2 else low_
        cells[c] = mix(hsh(*c, seed, 71), *hue)
    for c in W:
        cells[c] = wood_
    return cells, W


def spire(seed, h, kind="spruce", wide=0.26):
    """A tall conifer whose tiers get smaller towards the top."""
    rnd = random.Random(f"spire{seed}{h}")
    cells = {}
    first = 2 + rnd.randint(0, 2)
    foliage = leaf(kind)
    for y in range(first, h + 2):
        t = (h + 1 - y) / (h - first + 1)
        r = 0.4 + h * wide * t * (1.0 if (y - first) % 3 == 0 else 0.62 if (y - first) % 3 == 1 else 0.8)
        m = math.ceil(r)
        for a in range(-m, m + 1):
            for b in range(-m, m + 1):
                if math.hypot(a, b) + 0.7 * hsh(a, y * 7 + b, seed, 72) <= r + 0.35:
                    cells[a, y, b] = foliage
    wood = {(0, y, 0) for y in range(h)}
    if h > 17:
        wood |= {(a, y, b) for y in range(h // 2) for a, b in ((1, 0), (0, 1), (1, 1))}
    for c in wood:
        cells[c] = (f"{kind}_wood", None)
    return cells, wood


def cloud_pine(seed, h=9):
    """A garden pine shaped by the wind, its branches cut into flat clouds."""
    rnd = random.Random(f"cloud{seed}")
    W, L = set(), set()
    an = rnd.random() * 6.283
    p = (0, 0, 0)

    def cloud(c, r):
        x, y, z = map(round, c)
        for a in range(-r - 1, r + 2):
            for b in range(-r - 1, r + 2):
                d = math.hypot(a, b) + 0.7 * hsh(x + a, z + b, seed, 73)
                if d < r + 0.5:
                    L.add((x + a, y, z + b))
                if d < r - 0.7:
                    L.add((x + a, y + 1, z + b))

    for i in range(4):
        a = an + (i % 2) * 2.6 + rnd.random() * 0.6
        q = (p[0] + math.cos(a) * 1.8, p[1] + h / 4, p[2] + math.sin(a) * 1.8)
        limb(W, p, q, 0.4, a)
        if i:
            b = a + math.pi + rnd.random() - 0.5
            n = 2.6 + (3 - i) * 1.1
            e = (q[0] + math.cos(b) * n, q[1] + 0.5, q[2] + math.sin(b) * n)
            limb(W, q, e, 0.2, b)
            cloud(e, 2 + (i < 3))
        p = q
    cloud((p[0], p[1] + 1, p[2]), 3)
    cells = {c: leaf("spruce") for c in L}
    cells.update({c: ("spruce_wood", None) for c in W})
    return cells, W


def bamboo(seed, tall=16, count=9):
    """A clump of giant canes."""
    rnd = random.Random(f"bamboo{seed}")
    cells, W = {}, set()
    spots = {(0, 0)}
    while len(spots) < count:
        spots.add((round(rnd.gauss(0, 2.4)), round(rnd.gauss(0, 2.4))))
    for x, z in spots:
        h = tall - rnd.randint(0, tall // 3)
        lean, a = rnd.random() * 2.2, rnd.random() * 6.283
        for y in range(h + 1):
            k = (y / h) ** 2.2 * lean
            c = (x + round(math.cos(a) * k), y, z + round(math.sin(a) * k))
            cells[c] = (
                ("bamboo_block[axis=y]", "lime_terracotta")
                if (y + x) % 4
                else ("stripped_bamboo_block[axis=y]", "green_terracotta")
            )
            W.add(c)
            if y > h * 0.55 and (y + x) % 2:
                for da, db in AROUND:
                    if rnd.random() < 0.5:
                        cells.setdefault((c[0] + da, y, c[2] + db), leaf("jungle"))
                        if rnd.random() < 0.35:
                            cells.setdefault((c[0] + 2 * da, y, c[2] + 2 * db), leaf("jungle"))
        cells.setdefault((c[0], h + 1, c[2]), leaf("jungle"))
    return cells, W


class Forest:
    """Keeps the models, and where nothing may grow."""

    def __init__(self, ground):
        self.g, self.s, self.p = ground, ground.s, ground.p
        self.taken = np.zeros((N, N), bool)
        self.models = {}
        self.count = {}

    def model(self, kind, seed):
        key = (kind, seed)
        if key not in self.models:
            if kind.startswith("sapin"):
                cells, wood = spire(seed, {"sapin": 12, "sapin_grand": 21, "sapin_petit": 8}[kind] + seed % 3)
            elif kind == "pin":
                cells, wood = cloud_pine(seed, 8 + seed % 4)
            elif kind.startswith("bambou"):
                cells, wood = bamboo(
                    seed, {"bambou": 15, "bambou_grand": 24}[kind], {"bambou": 8, "bambou_grand": 11}[kind]
                )
            else:
                cells, wood = broad(kind, seed)
            c = np.array(list(cells), int)
            ids = np.array([self.p(*b) for b in cells.values()], np.uint16)
            hard = np.array([k in wood for k in cells])
            self.models[key] = (c, ids, hard)
        return self.models[key]

    def keep(self, mask):
        self.taken |= mask

    def plant(self, kind, x, z, y=None, seed=None, force=False):
        """Stamp a tree whose foot stands on the ground."""
        g = self.g
        if y is None:
            y = int(g.top[z + HALF, x + HALF])
        c, ids, hard = self.model(kind, (seed if seed is not None else int(6 * hsh(x, z, 74))))
        xs, ys, zs = c[:, 0] + x + HALF, c[:, 1] + y + 1, c[:, 2] + z + HALF
        ok = (xs >= 0) & (xs < N) & (zs >= 0) & (zs < N) & (ys < H)
        xs, ys, zs, ids, hard = xs[ok], ys[ok], zs[ok], ids[ok], hard[ok]
        a = self.s.a
        free = a[ys, zs, xs] == AIR
        a[ys[free], zs[free], xs[free]] = ids[free]
        # the foot goes down to the ground on a slope
        foot = hard & (ys == y + 1)
        for i, j, b in zip(xs[foot], zs[foot], ids[foot], strict=True):
            for d in range(y, y - 5, -1):
                if a[d, j, i] != AIR:
                    break
                a[d, j, i] = b
        self.count[kind] = self.count.get(kind, 0) + 1
