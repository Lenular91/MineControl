"""The Jump: a timed climb around a mountain, from a pond to a small pagoda, drawn around (0, 0).

The path is a list of pads placed one after the other along a spiral: each one is moved until the gap
from the last one is the wanted share of what a sprinting player can jump. ``check`` then proves that
every jump is possible and that nothing is in the way, or stops the build.
"""

import itertools
import math
import random

from arenas import hsh, noise, pick
from hub import LEAF, bed, rock, torii
from hub import cherry as lobby_cherry
from pagoda import RED, Draw, roof, turn

Y0 = 84  # floor of the start
WATER = Y0 - 3
R = 33  # radius of the path
WAIT = (0, Y0 + 22, 57)  # where players wait and watch
START = (0, 10, 29, 37)  # x1, x2, z1, z2
AIR = ("light[", "pink_petals", "short_grass", "fern", "moss_carpet")
# name, pads' look, share of the longest jump, chance of a one block pad, chance of a fence post
SECTIONS = [
    ("L'étang", "stone", 0.66, 0.25, 0.0),
    ("Les bambous", "bamboo", 0.74, 0.35, 0.15),
    ("Les cerisiers", "cherry", 0.80, 0.45, 0.0),
    ("Les toits", "roof", 0.82, 0.45, 0.15),
    ("Les lanternes", "lamp", 0.84, 0.55, 0.0),
    ("Le vieux temple", "temple", 0.86, 0.55, 0.2),
    ("Le ciel", "sky", 0.88, 0.65, 0.2),
]
MARGIN = 0.3  # never closer than that to the longest jump
THIN = 0.375  # a fence post fills a quarter of its block, and stands half a block higher


def reach(rise, room=1.0):
    """Longest gap, edge to edge, of a sprinting jump that lands ``rise`` higher, after a run on ``room``."""
    v, run = 0.0, room + 0.6  # half a player over each edge
    while run > 0:
        v = v * 0.546 + 0.1274
        run -= v
    vy, y, x = 0.42, 0.0, 0.0
    for t in range(1, 40):
        v = v * 0.546 + 0.3274 if t == 1 else v * (0.546 if t == 2 else 0.91) + 0.02548
        if vy < 0 and y + vy < rise:
            return x + v + 0.6
        x += v
        y += vy
        vy = (vy - 0.08) * 0.98
    raise AssertionError(rise)


class Stop:
    """Something to stand on: its cells, and the height of its floor (a post is half a block up)."""

    def __init__(self, cells, y, thin=False):
        self.cells, self.y, self.thin = cells, y, thin
        self.floor = y + 0.5 * thin

    def limit(self, other):
        return reach(other.floor - self.floor, 0.25 if self.thin else 1.0) - MARGIN


def gap(a, b, p=None, q=None):
    """Shortest distance between two stops, or between two of their cells."""
    less = 1 - THIN * (a.thin + b.thin)
    return min(
        math.hypot(max(0, abs(x - i) - less), max(0, abs(z - j) - less))
        for x, z in ([p] if p else a.cells)
        for i, j in ([q] if q else b.cells)
    )


def pad(kind, i, n, size):
    """Blocks of a pad around its middle, and the cells players stand on (at height 0)."""
    B = {}
    long = [(0, 0), (1, 0), (-1, 0)] if n % 2 == 0 else [(0, 0), (0, 1), (0, -1)]
    square = [(0, 0), (1, 0), (0, 1), (1, 1)]
    axis = "x" if n % 2 == 0 else "z"
    cells = [(0, 0)] if size in ("one", "thin") else square if i % 2 else long
    post = size == "thin"
    if kind == "stone":
        for x, z in cells:
            B[x, 0, z] = "polished_andesite" if hsh(x + i * 7, z, 1) < 0.65 else "mossy_cobblestone"
        for k in range(1, 9):
            B[0, -k, 0] = "mossy_cobblestone" if k % 3 else "andesite"
    elif kind == "bamboo":
        for x, z in cells:
            B[x, 0, z] = "bamboo_fence" if post else "bamboo_mosaic" if len(cells) > 1 else "bamboo_block"
        for k in range(1, 5):
            B[0, -k, 0] = "bamboo_block"
    elif kind == "cherry":
        for x, z in cells:
            B[x, 0, z] = "cherry_planks" if len(cells) == 4 else f"cherry_log[axis={axis}]"
        B[0, -1, 0] = "cherry_wood"
        for x, z in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if hsh(x + i, z, 5) < 0.7:
                B[x, -1, z] = LEAF
        B[0, -2, 0] = "lantern[hanging=true]"
    elif kind == "roof":
        for x, z in cells:
            B[x, 0, z] = (
                "mangrove_fence"
                if post
                else "deepslate_tiles"
                if len(cells) != 3
                else f"stripped_mangrove_log[axis={axis}]"
            )
            B[x, -1, z] = "mangrove_planks"
        B[0, -2, 0] = "lantern[hanging=true]"
    elif kind == "lamp":
        for x, z in cells:
            B[x, 0, z] = "shroomlight" if (x + z) % 2 == 0 else "dark_oak_planks"
        B[0, -1, 0] = "dark_oak_planks"
        B[0, -2, 0] = "iron_chain"
    elif kind == "temple":
        for x, z in cells:
            B[x, 0, z] = (
                "nether_brick_fence" if post else "polished_blackstone" if i % 3 else "red_nether_bricks"
            )
        for k in range(1, 4):
            B[0, -k, 0] = "red_nether_bricks" if k < 3 else "nether_brick_fence"
    else:  # nothing pale: the sky behind is
        for x, z in cells:
            B[x, 0, z] = (
                "mangrove_fence"
                if post
                else ("amethyst_block", "purpur_block", "red_nether_bricks", "waxed_cut_copper")[i % 4]
            )
        B[0, -1, 0] = "polished_blackstone" if post else "iron_chain"
        B[0, -2, 0] = "lantern[hanging=true]"
    return B, cells


def island(B, x, y, z, r):
    """A floating garden; returns the cells one can stand on."""
    out = []
    for a in range(-r - 1, r + 2):
        for b in range(-r - 1, r + 2):
            d = math.hypot(a, b)
            if d > r + 0.4:
                continue
            out.append((x + a, z + b))
            deep = round((r + 1 - d) * (1.0 + 0.8 * hsh(x + a, z + b, 2)))
            for k in range(deep + 1):
                B[x + a, y - k, z + b] = (
                    ("moss_block" if hsh(a + x, b + z, 3) < 0.5 else "grass_block")
                    if k == 0
                    else "dirt"
                    if k == 1
                    else pick(
                        hsh(x + a + k, z + b, 4), ("stone", 0.5), ("tuff", 0.3), ("mossy_cobblestone", 0.2)
                    )
                )
    return out


def cherry(B, x, z, y, kind, s=0):
    """The lobby's trees; drawn far away, because over the lobby some places must stay free of leaves."""
    far = 1000
    T = {
        (a + far, b + far, c): n for (a, b, c), n in B.items() if abs(a - x) < 4 and abs(c - z) < 4 and b == y
    }
    ground = set(T)
    lobby_cherry(T, x + far, z, y + far, kind, s)
    for (a, b, c), n in T.items():
        if (a, b, c) not in ground or n == "cherry_wood":
            k = (a - far, b - far, c)
            B[k] = n if n == "cherry_wood" else B.get(k, n)


def round_cells(x, z, r):
    n = range(-r, r + 1)
    return [(x + a, z + b) for a in n for b in n if math.hypot(a, b) <= r + 0.4]


def quarter(phi):
    """The quarter turn a gate needs so that the path at that angle goes through it."""
    return 1 if abs(math.cos(phi)) > abs(math.sin(phi)) else 0


def gate(B, x, y, z, w, h, n):
    d = Draw()
    torii(d, w, h, 0, y)
    for (a, b, c), k in d.B.items():
        if k.startswith("iron_chain"):
            continue  # too short a rope on small gates
        for _ in range(n):
            a, c = -c, a
        B[x + a, b, z + c] = turn(k, n)


class Spiral:
    """The way of the path around a mountain. ``phi``, how far along, grows by a quarter turn in each section."""

    sections = SECTIONS
    start = ((5, 33), [(x, z) for x in range(START[0], START[1] + 1) for z in range(START[2], START[3] + 1)])
    pad = staticmethod(pad)
    radius = R
    inner = 16  # radius at the end of the last section, near the summit
    seed = 1000
    far = 80  # how far ahead the next pad is looked for
    ease = 0.2  # how much shorter the first jump after a stage may be
    rise = 0.62  # chance for a pad to be one block higher than the last one
    veer = 1  # how far from the middle of its gate the way may leave a stage
    seeds = ()  # the seed kept for each section, once known: the search is long
    strict = False  # refuse a section with a shortcut, where the way passes near itself

    def goal(self, s):
        return (s + 1) * math.pi / 2

    def ahead(self, s):
        """Which way the path goes when it leaves stage ``s + 1``."""
        goal = self.goal(s)
        return round(-math.cos(goal)), round(-math.sin(goal))

    def quarter(self, phi):
        return quarter(phi)

    def heading(self, phi):
        return round(-math.cos(phi)), round(-math.sin(phi))

    def at(self, s, phi, side):
        r = self.radius
        if s + 1 == len(self.sections):
            r = r - (r - self.inner) * max(0, phi - self.goal(s) + math.pi / 2) / (math.pi / 2)
        return round(-(r + side) * math.sin(phi)), round((r + side) * math.cos(phi))

    def stages(self, s):
        """Where the stage at the end of a section can stand, best first."""
        goal, ahead = self.goal(s), self.ahead(s)
        for along in range(-3, 4):
            for r in (self.radius + k for k in (0, 1, -1, 2, -2)):
                yield (
                    round(-r * math.sin(goal)) + ahead[0] * along,
                    round(r * math.cos(goal)) + ahead[1] * along,
                )


def section(way, rnd, s, path, phi, ground):
    """One try at a section after ``path``: its [(section, middle, stop, blocks)] and the angle, or None."""
    _, kind, share, single, post = way.sections[s]
    final = s + 1 == len(way.sections)
    goal = way.goal(s)
    path = path[-2:]
    old = len(path)
    for i in range(24):
        last, before = path[-1][2], path[-2][2] if len(path) > 1 else None
        if final and i > 6 and not last.thin:
            up = Stop(ground, last.y + 1)
            early = way.strict and before.floor >= last.floor and gap(before, up) <= before.limit(up) + MARGIN
            if 1.8 <= gap(last, up) <= last.limit(up) and not early:
                return path[old:], phi
        if not final and phi > goal - 0.4 and not last.thin:
            for c in way.stages(s):
                stop = Stop(round_cells(*c, 5), last.y)
                if 2.0 <= gap(last, stop) <= last.limit(stop) and gap(before, stop) > 4.3:
                    return [*path[old:], (s, c, stop, {})], goal
        if phi > goal + 0.25:
            return None
        fresh = i == 0 and s > 0  # just after a stage: straight on, through its gate
        size = "wide"
        if i:
            roll = rnd.random()
            size = "thin" if roll < post and not last.thin else "one" if roll < post + single else "wide"
        y = last.y + (1 if last.thin else 0 if size == "thin" else int(rnd.random() < way.rise))
        options = []
        for k in range(8, way.far):
            angle = phi + k * 0.004
            for side in (0, 1, -1, 2, -2, 3, -3)[: 5 if final and not way.strict else 7]:
                c = way.at(s, angle, side)
                if fresh:
                    away = (c[0] - path[-1][1][0], c[1] - path[-1][1][1])
                    came = way.heading(phi)
                    if abs(away[0] * came[1] - away[1] * came[0]) > way.veer:
                        continue
                B, cells = way.pad(kind, i, way.quarter(angle) + 1, size)
                here = Stop([(c[0] + a, c[1] + b) for a, b in cells], y, size == "thin")
                d, most = gap(last, here), last.limit(here)
                if not share * (most + MARGIN) - (way.ease if fresh else 0.2) <= d <= most:
                    continue
                if before and gap(before, here) < 4.3:
                    continue  # no pad can be skipped
                options.append((abs(d - share * (most + MARGIN) - 0.2) + 0.12 * abs(side), angle, c, here, B))
        if not options:
            return None
        _, phi, c, here, B = min(options, key=lambda o: o[:3])
        path.append((s, c, here, B))
    return None


def course(way, ground):
    """[(section, middle, stop, blocks)], the checkpoints and the last angle; always the same course."""
    middle, floor = way.start
    first = Stop(floor, Y0)

    def climb(s, path, phi):
        """The rest of the course from section ``s``, taking another way when one leads nowhere."""
        if s == len(way.sections):
            return path, phi
        tries = (
            (section(way, random.Random(way.seed * s + seed), s, path, phi, ground), seed)
            for seed in (way.seeds[s : s + 1] or range(150))
        )
        tries = (t for t in tries if t[0] and not (way.strict and skips(path + t[0][0])))
        found = sorted(  # one or two posts where they are wanted, and as many jumps as possible
            itertools.islice(tries, 8),
            key=lambda f: (-min(2, sum(p[2].thin for p in f[0][0])), -len(f[0][0])),
        )
        for (more, end), seed in found:
            rest = climb(s + 1, path + more, end)
            if rest:
                kept.insert(0, seed)
                return rest
        return None

    kept = []
    path, phi = climb(0, [(0, middle, first, {})], 0.0)
    if way.strict and not way.seeds:
        print("seeds to keep:", tuple(kept))
    checks = [(x, stop.y, z) for _, (x, z), stop, blocks in path if not blocks]
    return path, checks, phi


def summit(B, y, phi, top):
    """Round garden with the finish gate, a three storey pagoda and an old cherry tree."""
    for x in range(-top - 1, top + 2):
        for z in range(-top - 1, top + 2):
            d = math.hypot(x, z)
            if d <= top + 0.4:
                B[x, y, z] = (
                    "polished_andesite"
                    if d > top - 1
                    else "smooth_stone"
                    if d < 6.5 and (x + z) % 2
                    else "polished_andesite"
                    if d < 6.5
                    else "moss_block"
                    if noise(x + 50, z + 50, 4, 8) > 0.45
                    else "grass_block"
                )
                B[x, y - 1, z] = "stone"
    d = Draw()
    f = y
    for w in (4, 3, 2):
        for a in range(-w, w + 1):
            for k in range(1, 5):
                post = abs(a) == w
                d.four(a, f + k, w, RED if post else "stripped_birch_wood" if k in (1, 4) else None)
                if not post and k in (2, 3):
                    d.four(a, f + k, w, "birch_trapdoor[open=true,facing=south,half=bottom]")
        for a in range(-w, w + 1):
            for b in range(-w, w + 1):
                d.p(a, f + 5, b, "ochre_froglight" if (a, b) == (0, 0) else "dark_oak_planks")
        roof(d, w + 2, w, f + 5, (0, 0, 1, 2, 4, 6))
        f += 6
    roof(d, 4, 0, f, (0, 0, 2, 4, 6))
    for k in range(3, 7):
        d.p(0, f + k, 0, "gold_block" if k == 6 else "waxed_cut_copper")
    d.p(0, f + 7, 0, "lightning_rod")
    B.update(d.B)
    out = (-math.sin(phi), math.cos(phi))  # towards the end of the path
    cherry(B, round(-out[0] * 9), round(-out[1] * 9), y, "moyen", 3)
    for a in range(0, 360, 6):  # railing, open where the path arrives
        t = math.radians(a)
        x, z = round(top * math.sin(t)), round(top * math.cos(t))
        if x * out[0] + z * out[1] < top * 0.8 and (x, y, z) in B:
            B.setdefault((x, y + 1, z), "polished_blackstone_wall" if a % 30 == 0 else "mangrove_fence")
            if a % 30 == 0:
                B[x, y + 2, z] = "lantern"


def mountain(B, y1, top):
    """Steep rock with mossy ledges, a pond all around and a rocky underside."""
    edge = 45
    for x in range(-edge - 4, edge + 5):
        for z in range(-edge - 4, edge + 5):
            d = math.hypot(x, z)
            a = math.atan2(z, x)
            lim = edge + 3 * noise(math.cos(a) * 20 + 60, math.sin(a) * 20 + 60, 5, 1)
            if d > lim:
                continue
            t = 1 - d / lim
            shore = d > lim - 3 - 2 * noise(x + 80, z + 80, 5, 2)
            floor = WATER if shore else WATER - 2
            low = floor - 2 - int(20 * t**0.6 * (0.5 + 0.7 * noise(x + 90, z + 90, 8, 3)))
            for y in range(low, floor + 1):
                B[x, y, z] = (
                    ("moss_block" if hsh(x, z, 6) < 0.35 else "grass_block")
                    if y == floor and shore
                    else pick(hsh(x, z, 7), ("sand", 0.5), ("gravel", 0.25), ("clay", 0.25))
                    if y == floor
                    else pick(
                        noise(x + y + 99, z - y + 99, 5, 8) * 0.6 + hsh(x + y, z - y, 9) * 0.4,
                        ("deepslate", 0.4),
                        ("tuff", 0.3),
                        ("stone", 0.3),
                    )
                )
            if not shore:
                B[x, WATER - 1, z] = B[x, WATER, z] = "water"
                if d > 25 and hsh(x, z, 10) < 0.05:
                    B[x, WATER + 1, z] = "lily_pad"
    for y in range(WATER - 2, y1):
        t = (y - WATER) / (y1 - WATER)
        base = 21 + (top - 21) * max(0, t) ** 0.7
        for x in range(-27, 28):
            for z in range(-27, 28):
                d = math.hypot(x, z)
                a = math.atan2(z, x)
                n = noise(math.cos(a) * 14 + 40, math.sin(a) * 14 + 40 + (y // 6) * 4, 5, 11) - 0.5
                if d <= base + 10 * n * min(1, (1 - t) * 4):
                    B[x, y, z] = pick(
                        noise(x + 70 + y, z + 70 - y, 5, 12) * 0.6 + hsh(x + y * 7, z - y * 3, 13) * 0.4,
                        ("stone", 0.38),
                        ("andesite", 0.24),
                        ("tuff", 0.2),
                        ("mossy_cobblestone", 0.18),
                    )
    ledges = [
        k
        for k, b in B.items()
        if WATER < k[1] < y1 - 1 and (k[0], k[1] + 1, k[2]) not in B and b != "lily_pad"
    ]
    for x, y, z in ledges:
        q = hsh(x, z, y)
        B[x, y, z] = "moss_block"
        f = (
            "azalea"
            if q < 0.06
            else "flowering_azalea"
            if q < 0.12
            else "fern"
            if q < 0.2
            else "pink_petals[flower_amount=3]"
            if q < 0.42
            else "lantern"
            if q > 0.95
            else None
        )
        if f:
            B[x, y + 1, z] = f
    k = 0  # small cherry trees where a ledge is wide enough
    for x, y, z in sorted(ledges, key=lambda c: hsh(c[0], c[2], c[1])):
        flat = all(B.get((x + a, y, z + b)) in ("moss_block", "grass_block") for a in (0, 1) for b in (0, 1))
        if k < 10 and flat and all(math.dist((x, y, z), t) > 11 for t in TREES):
            B.pop((x, y + 1, z), None)
            TREES.append((x, y, z))
            cherry(B, x, z, y, "petit", k)
            k += 1
    spots = 0  # shore: trees, rocks and flower beds
    for a in range(0, 360, 24):
        x, z = round(44 * math.cos(math.radians(a))), round(44 * math.sin(math.radians(a)))
        if B.get((x, WATER, z)) in ("moss_block", "grass_block"):
            spots += 1
            if spots % 3 == 0:
                cherry(B, x, z, WATER, "moyen", spots)
            elif spots % 3 == 1:
                rock(B, x, WATER + 1, z, 1, spots)
            else:
                bed(B, x, z, WATER, 2, spots)


TREES = []


def lodge(B):
    """Open pavilion facing the mountain, for those who wait or watch."""
    cx, y, cz = WAIT[0], WAIT[1] - 1, WAIT[2]
    island(B, cx, y - 1, cz, 9)
    d = Draw(cx, cz)
    for x in range(-8, 9):
        for z in range(-4, 5):
            rim = abs(x) == 8 or abs(z) == 4
            d.p(x, y, z, "dark_oak_planks" if rim else "bamboo_mosaic")
            if rim:
                corner = abs(x) in (0, 8) and abs(z) == 4 or abs(x) == 4 and abs(z) == 4
                for k in range(1, 6):
                    d.p(x, y + k, z, RED if corner and x else "pink_stained_glass" if k == 1 else "barrier")
            d.p(x, y + 6, z, "ochre_froglight" if x in (-4, 0, 4) and z == 0 else "dark_oak_planks")
    for x in range(-10, 11):
        for z in range(-6, 7):
            m = min(10 - abs(x), 6 - abs(z))
            d.p(
                x, y + 6 + m // 2, z, "deepslate_tiles" if m % 2 else "deepslate_tile_slab"
            ) if m < 2 else None
            d.p(
                x, y + 7 + (m - 2) // 2, z, "deepslate_tiles" if m % 2 else "deepslate_tile_slab"
            ) if m >= 2 else None
    for x in (-10, 10):
        for z in (-6, 6):
            d.p(x, y + 7, z, "deepslate_tile_slab")
            d.p(x, y + 5, z, "lantern[hanging=true]")
    B.update(d.B)


def start(B):
    x1, x2, z1, z2 = START
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            rim = x in (x1, x2) or z in (z1, z2)
            B[x, Y0, z] = (
                "polished_blackstone"
                if rim
                else "cherry_planks"
                if (x // 2 + z // 2) % 2
                else "bamboo_mosaic"
            )
            B[x, Y0 - 1, z] = "dark_oak_planks"
            if rim and x != x1:
                B[x, Y0 + 1, z] = "mangrove_fence"
                for k in range(2, 6):
                    B[x, Y0 + k, z] = "barrier"
    for x in (x1 + 1, x2 - 1):
        for z in (z1 + 1, z2 - 1):
            for y in range(WATER - 1, Y0 - 1):
                B[x, y, z] = RED
    for z in (z1, z2):
        for x in (x2, x2 - 5):
            B[x, Y0 + 1, z] = RED
            B[x, Y0 + 2, z] = "lantern"
    gate(B, x1, Y0, (z1 + z2) // 2, 4, 8, 1)


def shutter():
    """The glass that holds everyone until the start."""
    x1, _, z1, z2 = START
    return (x1, Y0 + 1, z1 + 1, x1, Y0 + 4, z2 - 1)


def crossing(B, a, b):
    """The shortest clear jump from one stop to the next, as (distance, from, to), or None."""
    most = a.limit(b)
    low, high = a.floor, b.floor

    def clear(p, q):
        for k in range(21):
            for ox in (-0.31, 0.31):
                for oz in (-0.31, 0.31):
                    x = math.floor(p[0] + 0.5 + (q[0] - p[0]) * k / 20 + ox)
                    z = math.floor(p[1] + 0.5 + (q[1] - p[1]) * k / 20 + oz)
                    for y in range(math.floor(max(low, high)) + 1, math.floor(low) + 5):
                        if not B.get((x, y, z), "light[").startswith(AIR):
                            return False
        return True

    steps = sorted((gap(a, b, p, q), p, q) for p in a.cells for q in b.cells)
    return next(((d, p, q) for d, p, q in steps if d <= most and clear(p, q)), None)


def check(B, path, finish):
    """Every jump, one after the other: near enough, and nothing in the way."""
    stops = [p[2] for p in path] + [finish]
    hardest = 0.0
    for i, (a, b) in enumerate(zip(stops, stops[1:], strict=False)):
        assert b.floor - a.floor <= 1 and all((x, b.y, z) in B for x, z in b.cells), ("no floor", i + 1)
        found = crossing(B, a, b)
        assert found, ("no way", i, a.cells[0], b.cells[0])
        hardest = max(hardest, found[0] / (a.limit(b) + MARGIN))
    return hardest


def skips(path, finish=None):
    """Pairs of stops where a jump would leave out what stands between them: there must be none."""
    stops = [p[2] for p in path] + [finish] * (finish is not None)
    return [
        (i, j)
        for i, a in enumerate(stops)
        for j, b in enumerate(stops[i + 2 :], i + 2)
        if b.floor - a.floor <= 1.25 and gap(a, b) <= a.limit(b) + MARGIN
    ]


def lay(B, path, away, light=12):
    """The pads, once the air around the path is free; nothing is cut where ``away`` says no."""
    tight = {}
    for _, _, stop, _ in path[1:]:
        for x, z in stop.cells:
            for a in range(-2, 3):
                for b in range(-2, 3):
                    for k in range(1, 6):
                        if away(x + a, z + b):
                            B.pop((x + a, stop.y + k, z + b), None)
    for _, c, stop, blocks in path[1:]:
        for (a, k, b), n in blocks.items():
            tight[c[0] + a, stop.y + k, c[1] + b] = n
        if blocks:
            tight[c[0], stop.y + 2, c[1]] = f"light[level={light}]"
    for (x, y, z), n in tight.items():
        if B.get((x, y, z)) not in ("sand", "gravel", "clay"):
            B[x, y, z] = n


def rules(g, way, path, checks):
    """The checkpoints: where one comes back to, which way one looks, and how low is a fall."""
    cx = g["x"]
    g["checks"], g["landings"] = [], []
    for k, (x, y, z) in enumerate(checks):
        first = next(i for i, p in enumerate(path) if p[1] == (x, z)) + 1
        xs, zs = zip(*path[first - 1][2].cells)
        g["landings"].append((cx + min(xs), min(zs), max(xs) - min(xs), max(zs) - min(zs)))
        floor = min(p[2].y for p in path if p[0] == k)
        if k:  # behind the gate, looking through it
            ahead = way.heading(way.goal(k - 1))
            x, z = x - 2 * ahead[0], z - 2 * ahead[1]
        to = path[first][1]
        g["checks"].append(
            (cx + x, y + 1, z, round(math.degrees(math.atan2(x - to[0], to[1] - z))), min(floor, y) - 1)
        )


def jump(g):
    """The blocks; fills ``g`` with what the rules need."""
    if g.get("level", 1) > 1:
        from parcours import parcours  # it is made with what is here

        return parcours(g)
    TREES.clear()
    top = 13
    way = Spiral()
    path, checks, phi = course(way, round_cells(0, 0, top))
    y1 = path[-1][2].y + 1
    B = {}
    mountain(B, y1, top)
    summit(B, y1, phi, top)
    stages = [p for p in path[1:] if not p[3]]
    for k, (_, (x, z), stop, _) in enumerate(stages):
        island(B, x, stop.y, z, 5)
        d = math.hypot(x, z)
        tx, tz = round(x * (1 + 8 / d)), round(z * (1 + 8 / d))
        island(B, tx, stop.y, tz, 3)
        cherry(B, tx, tz, stop.y, "petit", k)
    lay(B, path, lambda x, z: math.hypot(x, z) > top + 0.5)
    for k, (_, (x, z), stop, _) in enumerate(stages):  # a wide gate, open towards the next pad
        gate(B, x, stop.y, z, 4, 8, k % 2)
    start(B)
    lodge(B)
    out = (-math.sin(phi), math.cos(phi))
    n = quarter(phi + math.pi / 2)  # the last jump goes inwards
    ex, ez = path[-1][1]  # in front of the last pad
    gate(B, round(out[0] * 10) if n else ex, y1, ez if n else round(out[1] * 10), 3, 9, n)
    ground = [(x, z) for x, z in round_cells(0, 0, top) if (x, y1 + 1, z) not in B]
    hardest = check(B, path, Stop(ground, y1))
    cx = g["x"]
    rules(g, way, path, checks)
    assert max(p[2].floor for p in path) < y1  # standing that high means being on the summit
    g["finish"] = (cx, y1 + 1, 0, top + 2)  # its rim included
    g["shutter"] = tuple(v + cx * (i in (0, 3)) for i, v in enumerate(shutter()))
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["starts"] = [(cx + x, Y0 + 1, z) for z in (30, 32, 34, 36) for x in (2, 4, 6, 8, 9)]
    print(
        f"jump: {len(path) - 1} pads, {sum(p[2].thin for p in path)} posts, {y1 - Y0} up, {math.degrees(phi):.0f} degrees, hardest {hardest:.0%}"
    )
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


if __name__ == "__main__":
    jump(dict(x=0))
