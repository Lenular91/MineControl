"""The lobby: an island with a plaza and a quarter for each family of games (QUARTERS), a pagoda, a tea house, islets.

A new game goes to the first free place of its family; until then, a free place is a small garden."""

import math
import random

from arenas import G, crystal, hsh, noise, pick
from pagoda import RED, Draw, pagoda, place, roof, turn

LOBES = (
    (0, 0, 56),
    (-38, -35, 29),
    (38, 6, 24),
    (0, -42, 22),
    (0, 40, 20),
    (-40, 24, 22),
    (34, 34, 20),
    (0, -52, 28),
    (50, -2, 18),
    (0, 42, 21),
)
PAG = (-37, -34)
TEA = (42, 8)
POOL = (0, -44)
# The duels share a court beside the plaza: a wrestling ring, and a gate on each of its four sides
COURT = (-26, 21)
GATES = [(-6, 0, 3), (0, 6, 2), (0, -6, 0), (6, 0, 1)]  # from its middle, and how each one is turned
PLAZA = [(-10, -20, 0), (10, -20, 0), (18, -14, 0), (-18, -14, 0)]  # around the north of the plaza
POOLSIDE = [(0, -65, 0), (-10, -63, 0), (10, -63, 0), (-19, -57, 0), (19, -57, 0)]  # behind the crystal pool
# The places of each family of games (arenas.FAMILIES): x, z, and how it is turned (0: its back to the north).
# Their order is the one in which new games take them.
QUARTERS = {
    "duel": [(COURT[0] + a, COURT[1] + b, n) for a, b, n in GATES] + [(-32, 6, 0), (-22, 7, 0), (-41, 26, 1)],
    "last": [*PLAZA, (16, 12, 0)],
    "course": [(10, 22, 0), (-10, 22, 0), (0, 54, 2), (-12, 47, 3), (12, 47, 1)],
    "secret": [(-12, -29, 0), (12, -29, 0), *POOLSIDE],
    "craft": [(43, -12, 0), (58, 6, 1), (58, -7, 1)],
}
# The games that keep a place of their own in their quarter, whatever comes before them in the list
HOME = {
    "towers": 4,
    "bateaux": 0,
    "dropper": 1,
    "jump": 2,
    "hanako": 0,
    "kamikakushi": 1,
    "murder": 2,
    "loup_garou": 3,
    "hide_seek": 4,
}
SITES = [site for quarter in QUARTERS.values() for site in quarter]
# The gate of each quarter: x, z, how it is turned, half its width, its height, the colour of its flags.
# The plaza is the quarter of the last one standing: one arrives there, it has no gate.
ENTRANCES = {
    "duel": (-15, 10, 1, 3, 8, "red"),
    "course": (0, 18, 0, 4, 10, "light_blue"),
    "secret": (0, -25, 0, 4, 10, "purple"),
    "craft": (21, 6, 1, 3, 8, "yellow"),
}
# Where the compass sets a player down in each quarter: x, z, and what they look at
ARRIVALS = {
    "duel": (-17, 12, 48),
    "last": (0, 9, 180),
    "course": (0, 20, 0),
    "secret": (0, -28, 180),
    "craft": (37, -5, -143),
}
FLAT = [
    (0, 0, 30),
    (*PAG, 25),
    (*TEA, 14),
    (*POOL, 12),
    (0, 30, 14),
    (0, 46, 12),
    (*POOL, 17),
    (0, -25, 9),
    (37, 32, 10),
    (-50, 33, 7),
    (52, -14, 7),
    (-59, 8, 6),
    (*COURT, 13),
] + [(x, z, 8) for x, z, _ in SITES]
RIVER = [
    (7, -42),
    (20, -41),
    (33, -33),
    (37, -20),
    (34, -8),
    (28, 3),
    (27, 13),
    (20, 22),
    (9, 29),
    (-4, 30),
    (-16, 32),
    (-27, 38),
    (-36, 43),
    (-50, 49),
    (-60, 53),
]


def spline(P, n=14):
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = (P[max(0, min(len(P) - 1, i + k))] for k in (-1, 0, 1, 2))
        for k in range(n):
            t = k / n
            out.append(
                tuple(
                    0.5
                    * (
                        2 * b[q]
                        + (c[q] - a[q]) * t
                        + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t
                        + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t**3
                    )
                    for q in range(len(b))
                )
            )
    return out + [tuple(P[-1])]


RP = spline(RIVER)
FLOW = ("pink_tulip", "allium", "white_tulip", "azure_bluet", "lily_of_the_valley")


def rock(B, x, y, z, r, s=0):
    for a in range(-r - 1, r + 2):
        for b in range(-r, r + 1):
            for c in range(-r - 1, r + 2):
                if (a / (r + 0.6)) ** 2 + (b / (r * 0.8 + 0.3)) ** 2 + (c / (r + 0.2)) ** 2 < 1 - 0.35 * hsh(
                    x + a + b * 9, z + c, s
                ):
                    B[x + a, y + b, z + c] = pick(
                        hsh(a + x, c + z + b * 5, s + 1),
                        ("andesite", 0.35),
                        ("stone", 0.3),
                        ("mossy_cobblestone", 0.22),
                        ("tuff", 0.13),
                    )


def island(B, lobes, top, depth, s=0, hill=None):
    xs = [l[0] for l in lobes]
    zs = [l[1] for l in lobes]
    R = max(l[2] for l in lobes) + 8
    T = {}
    for x in range(min(xs) - R, max(xs) + R + 1):
        for z in range(min(zs) - R, max(zs) + R + 1):
            t = -1
            for cx, cz, r in lobes:
                d = math.hypot(x - cx, z - cz)
                a = math.atan2(z - cz, x - cx)
                t = max(
                    t,
                    1
                    - d
                    / (
                        r * (0.9 + 0.18 * noise(math.cos(a) * 30 + 50 + cx, math.sin(a) * 30 + 50 + cz, 8, s))
                    ),
                )
            if t <= 0:
                continue
            T[x, z] = (top + (hill(x, z, t) if hill else 0), t)
    if hill:
        for _ in range(12):
            for (x, z), (y, t) in list(T.items()):
                m = min(T.get((x + a, z + b), (y, 0))[0] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if y > m + 1:
                    T[x, z] = (m + 1, t)
    for (x, z), (y0, t) in list(T.items()):
        up = y0 - top
        T[x, z] = y0
        stal = noise(x, z, 3.2, s + 9)
        low = (
            2
            + depth * (t**0.62) * (0.35 + 0.8 * noise(x, z, 9, s + 1))
            + (9 * (stal - 0.72) / 0.28 if stal > 0.72 else 0) * min(1, t * 4)
        )
        for y in range(top + up, int(top - low) - 1, -1):
            k = top + up - y
            r = hsh(x + y * 7, z - y * 13, s + 3)
            if k == 0:
                b = (
                    "grass_block"
                    if noise(x, z, 7, s + 6) < 0.66
                    else pick(r, ("moss_block", 0.8), ("grass_block", 0.2))
                )
            elif k < 2 + int(2 * hsh(x, z, s + 30)):
                b = "dirt" if r > 0.12 else "rooted_dirt"
            elif top - y < 10:
                b = pick(
                    noise(x + y, z - y, 4, s + 7) * 0.6 + r * 0.4,
                    ("stone", 0.42),
                    ("andesite", 0.2),
                    ("tuff", 0.2),
                    ("mossy_cobblestone", 0.18),
                )
            else:
                b = pick(
                    noise(x + y, z - y, 5, s + 8) * 0.6 + r * 0.4,
                    ("deepslate", 0.45),
                    ("tuff", 0.22),
                    ("cobbled_deepslate", 0.23),
                    ("smooth_basalt", 0.1),
                )
            B[x, y, z] = b
        yb = int(top - low) - 1  # below: glowing vines, crystals, roots
        q = hsh(x, z, s + 20)
        if q < 0.05 and t > 0.03:
            n = 2 + int(7 * hsh(x, z, s + 21))
            for k in range(n):
                B[x, yb - k, z] = (
                    "cave_vines_plant[berries=%s]" % ("true" if (k + x) % 2 else "false")
                    if k < n - 1
                    else "cave_vines[berries=true]"
                )
        elif q < 0.075 and t > 0.25:
            for k in range(2 + int(4 * hsh(x, z, s + 22))):
                B[x, yb - k, z] = pick(
                    hsh(x + k, z, s + 23), ("amethyst_block", 0.7), ("pearlescent_froglight", 0.3)
                )
                e = k
            B[x, yb - e - 1, z] = "amethyst_cluster[facing=down]"
        elif q < 0.12:
            B[x, yb, z] = "hanging_roots"
    return T


LOW = set()
LEAF = "cherry_leaves[persistent=true]"
WOOD = "cherry_wood"
PALE = "pale_oak_leaves[persistent=true]"
# The quarter of the mystery games, around the crystal pool: pale trees and blue flames instead of the cherries
DIM = lambda x, z: z < -26 and abs(x) < 34 + min(0, (z + 26) / 6) and not (x < -18 and z > -51)
TREES = {
    "petit": dict(h=5, r=3, b=2, th=0, lean=1.2),
    "moyen": dict(h=7, r=4, b=3, th=0, lean=2),
    "grand": dict(h=10, r=4, b=5, th=1, lean=2.5),
    "ancien": dict(h=12, r=5, b=6, th=1, lean=3),
    "penche": dict(h=7, r=4, b=3, th=0, lean=6),
    "pleureur": dict(h=9, r=4, b=4, th=1, lean=1, weep=6),
}


def cherry(B, x, z, y, kind, s=0, lamps=1, away=frozenset(), pale=False):
    """A cherry tree. Its branches are cut where they would enter the places « away »."""
    m = TREES[kind]
    rnd = random.Random(x * 911 + z * 37 + s)
    h = m["h"]
    an = rnd.random() * 6.28
    W = {}
    L = {}

    def wood(px, py, pz, r=0):
        c = (round(px), round(py), round(pz))
        W[c] = 1
        if r:
            for a, b in ((1, 0), (0, 1), (1, 1)):
                W[c[0] + a, c[1], c[2] + b] = 1

    def limb(p, q, bend, r=0):
        n = int(math.dist(p, q) * 2.2) + 1
        last = None
        for i in range(n + 1):
            t = i / n
            k = math.sin(t * math.pi) * bend
            c = (
                p[0] + (q[0] - p[0]) * t + math.cos(an + 1.6) * k,
                p[1] + (q[1] - p[1]) * t,
                p[2] + (q[2] - p[2]) * t + math.sin(an + 1.6) * k,
            )
            g = tuple(map(round, c))
            if last and sum(abs(g[j] - last[j]) for j in range(3)) > 1:  # no diagonal gaps
                w = list(last)
                for j in (1, 0, 2):
                    if sum(abs(g[e] - w[e]) for e in range(3)) > 1:
                        w[j] = g[j]
                        W[tuple(w)] = 1
            wood(*c, r if t < 0.55 else 0)
            last = g

    top = (x + math.cos(an) * m["lean"], y + h, z + math.sin(an) * m["lean"])
    limb((x, y, z), top, m["lean"] * 0.45, m["th"])
    for i in range(3 + 2 * m["th"]):  # roots
        a = an + i * 6.28 / (3 + 2 * m["th"]) + rnd.random() * 0.5
        for k in range(1, 3 + m["th"]):
            c = (
                round(x + 0.5 * m["th"] + math.cos(a) * (k + m["th"] * 0.6)),
                round(z + 0.5 * m["th"] + math.sin(a) * (k + m["th"] * 0.6)),
            )
            yy = y + 1 if k == 1 else y
            if B.get((c[0], y, c[1])) in ("grass_block", "moss_block", "dirt"):
                W[c[0], yy, c[1]] = 1
                W[c[0], y, c[1]] = 1
    tips = [(top, m["r"])]
    for i in range(m["b"]):
        a = an + 0.7 + i * 2.4
        t = 0.5 + 0.4 * i / m["b"]
        p = (
            x + (top[0] - x) * t + math.cos(an + 1.6) * math.sin(t * 3.14) * m["lean"] * 0.45,
            y + h * t,
            z + (top[2] - z) * t + math.sin(an + 1.6) * math.sin(t * 3.14) * m["lean"] * 0.45,
        )
        L_ = m["r"] * (0.95 + 0.4 * rnd.random())
        q = (p[0] + math.cos(a) * L_, p[1] + 1 + 2 * rnd.random(), p[2] + math.sin(a) * L_)
        limb(p, q, 0.5)
        tips.append((q, max(2, m["r"] - 1)))
    for (tx, ty, tz), r in tips:
        tx, ty, tz = round(tx), round(ty), round(tz)
        for a in range(-r - 1, r + 2):
            for c in range(-r - 1, r + 2):
                for b in range(-1, r):
                    e = (a * a + c * c) / ((r + 0.4) ** 2) + (b / (r * 0.62 + 0.2) if b > 0 else b * 1.2) ** 2
                    if e < 1 - 0.38 * hsh(tx + a + b * 31, tz + c, s):
                        L[tx + a, ty + b, tz + c] = 1
        for _ in range(r * (5 if m.get("weep") else 3)):  # hanging petals
            a = rnd.random() * 6.28
            ex, ez = round(tx + math.cos(a) * (r - 0.7)), round(tz + math.sin(a) * (r - 0.7))
            n = rnd.randint(1, m.get("weep", 2))
            for k in range(n + 1):
                if ty - 1 - k > y + 2:
                    L[ex, ty - 1 - k, ez] = 1
        L[tx, ty + 1, tz] = 2
    W = {c: 1 for c in W if c not in away}
    for c in L:
        if (
            c in away
            or any(abs(c[0] - a) <= r and abs(c[2] - b) <= r for a, b, r in ((*PAG, 16), (*TEA, 10)))
            or c[1] < G + (8 if (c[0], c[2]) in LOW else 0)
        ):
            continue
        B.setdefault(c, PALE if pale else LEAF if L[c] == 1 else "pearlescent_froglight")
    for c in W:
        B[c] = "pale_oak_wood" if pale else WOOD
    n = 0
    for a, b, c in sorted(W, key=lambda k: (k[1], hsh(k[0], k[2], 3))):  # lanterns under the branches
        if (
            n < lamps
            and b > y + 4
            and all((a, b - k, c) not in B for k in (1, 2, 3))
            and math.hypot(a - x, c - z) > 2
        ):
            B[a, b - 1, c] = "iron_chain"
            B[a, b - 2, c] = "soul_lantern[hanging=true]" if pale else "lantern[hanging=true]"
            n += 1


# None values are holes
def lamp(B, x, z, y, pale=False):
    """Stone lantern."""
    B[x, y, z] = "polished_andesite"
    B[x, y + 1, z] = "andesite_wall"
    if pale:
        B[x, y + 2, z] = "soul_lantern"
        return
    B[x, y + 2, z] = "ochre_froglight"
    B[x, y + 3, z] = "deepslate_tile_slab"
    for a, b, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
        B.setdefault((x + a, y + 2, z + b), f"dark_oak_trapdoor[open=true,facing={f}]")


def post(B, x, z, y, ew=False):
    B[x, y + 1, z] = "polished_blackstone"
    for k in (2, 3, 4):
        B[x, y + k, z] = "dark_oak_fence"
    B[x, y + 5, z] = "stripped_mangrove_log"
    B[x, y + 6, z] = "deepslate_tile_slab"
    for s in (-1, 1):
        c = (x, z + s) if ew else (x + s, z)
        B[c[0], y + 5, c[1]] = (
            "dark_oak_slab[type=top]" if 0 else "stripped_dark_oak_log[axis=%s]" % ("z" if ew else "x")
        )
        B[c[0], y + 4, c[1]] = "lantern[hanging=true]"


def torii(d, w, h, z=0, y=G):
    """Slender gate: thin posts on stone feet, a beam that rises towards its ends, a rope and lanterns."""
    for s in (-1, 1):
        d.p(s * w, y, z, "polished_blackstone")
        d.p(s * w, y + 1, z, "polished_blackstone")
        for q, f in ((1, "north"), (-1, "south")):
            d.p(s * w, y + 1, z + q, f"polished_blackstone_stairs[facing={f}]")
        d.p(s * (w + 1), y + 1, z, "polished_blackstone_stairs[facing=%s]" % ("west" if s > 0 else "east"))
        for k in range(2, h):
            d.p(s * w, y + k, z, RED)
        d.p(s * (w + 1), y + h - 2, z, "mangrove_stairs[facing=%s,half=top]" % ("west" if s > 0 else "east"))
    for a in range(-w + 1, w):
        d.p(a, y + h - 2, z, "stripped_mangrove_log[axis=x]")
    d.p(0, y + h - 1, z, "gold_block")
    for a in range(-w - 3, w + 4):
        k = abs(a) - (w - 1)  # half blocks gained towards the ends
        if k <= 0:
            d.p(a, y + h, z, "stripped_mangrove_log[axis=x]")
            d.p(a, y + h + 1, z, "deepslate_tile_slab")
        elif k <= 2:
            d.p(a, y + h, z, "stripped_mangrove_log[axis=x]")
            d.p(a, y + h + 1, z, "deepslate_tiles")
        else:
            d.p(a, y + h + (k > 2), z, "stripped_mangrove_log[axis=x]")
            d.p(a, y + h + 1 + (k > 2), z, "deepslate_tile_slab" if k == 3 else "deepslate_tiles")
            (
                d.p(a, y + h, z, "mangrove_stairs[facing=%s,half=top]" % ("west" if a > 0 else "east"))
                if k == 3
                else None
            )
    for a in range(-w + 1, w):
        d.p(a, y + h - 3, z, "iron_chain[axis=x]") if abs(a) > 1 and abs(a) < w - 1 else None
    for a in (-w + 1, w - 1):
        d.p(a, y + h - 3, z, "lantern[hanging=true]")


def gate(B, x, z, w, h, n=0):
    d = Draw()
    torii(d, w, h)
    for (a, y, b), k in d.B.items():
        for _ in range(n):
            a, b = -b, a
        B[x + a, y, z + b] = turn(k, n)


def entrance(B, x, z, n, w, h, dye):
    """The gate of a quarter, and a tall flag of its colour on both sides."""
    gate(B, x, z, w, h, n)
    d = Draw()
    for s in (-1, 1):
        for k in range(1, 8):
            d.p(s * (w + 2), G + k, 0, "polished_blackstone" if k == 1 else "dark_oak_fence")
        d.p(s * (w + 2), G, 0, "polished_blackstone")
        for k in (3, 5, 7):
            for b, side in ((1, "south"), (-1, "north")):
                d.p(s * (w + 2), G + k, b, f"{dye}_wall_banner[facing={side}]")
    for (a, y, b), k in d.B.items():
        for _ in range(n):
            a, b = -b, a
        B[x + a, y, z + b] = turn(k, n)


def nook(B, x, z, k):
    """A place without a game yet: a small garden to sit in, never an empty lot."""
    d = Draw()
    pale = DIM(x, z)
    paved(d, {"floor": "cobbled_deepslate"})
    for a in range(-1, 2):
        for b in range(-1, 2):
            if a or b:
                d.p(a, G + 1, b, "polished_andesite_slab")
    if k % 3 == 0:  # a dwarf tree
        d.p(0, G + 1, 0, "moss_block")
        d.p(0, G + 2, 0, "azalea" if pale else "flowering_azalea")
    elif k % 3 == 1:  # a basin
        d.p(0, G + 1, 0, "water_cauldron[level=3]")
    else:  # standing stones
        d.p(0, G + 1, 0, "mossy_cobblestone")
        d.p(0, G + 2, 0, "mossy_cobblestone_wall")
        d.p(1, G + 1, 0, "mossy_cobblestone")
    for b, side in ((-3, "north"), (3, "south")):  # two benches
        for a in (-1, 0, 1):
            d.p(a, G + 1, b, f"dark_oak_stairs[facing={side}]")
    for a, b in ((-3, -2), (3, 2)):
        d.p(a, G + 1, b, "andesite_wall")
        d.p(a, G + 2, b, "soul_lantern" if pale else "lantern")
    B.update({(x + a, y, z + b): block for (a, y, b), block in d.B.items()})


def room(x, z, n):
    """The place of a stand, up to the ends of its roof: nothing else may be there."""
    out = set()
    for a in range(-6, 7):
        for b in range(-5, 6):
            p, q = a, b
            for _ in range(n):
                p, q = -q, p
            out.update((x + p, G + k, z + q) for k in range(1, 14))
    return out


def stand(B, x, z, n, g):
    d = Draw()
    for a in range(-5, 6):
        for b in range(-4, 6):
            e = math.hypot(a, b * 0.95)
            if e <= 5.2:
                d.p(
                    a,
                    G,
                    b,
                    "polished_blackstone"
                    if e > 4.3
                    else "polished_andesite"
                    if e > 3.4
                    else (g["floor"] if g else "gray_concrete")
                    if e > 2.5
                    else "smooth_stone"
                    if e > 1.2
                    else "chiseled_deepslate",
                )
    torii(d, 3, 8, -3)
    glass = g["glass2"] if g else "gray_stained_glass"
    for a in range(-2, 3):
        for k in range(1, 6):
            d.p(a, G + k, -3, glass)
            d.p(
                a,
                G + k,
                -4,
                g["light"] if g else "gray_concrete" if (a, k) != (0, 3) else "pearlescent_froglight",
            )
            d.p(a, G + k, -5, "dark_oak_planks")
        d.p(a, G + 6, -4, "dark_oak_planks")
        d.p(a, G + 6, -5, "dark_oak_stairs[facing=south]")
    for a in (-3, 3):
        for k in range(1, 6):
            d.p(a, G + k, -4, "stripped_dark_oak_log")
        d.p(a, G + 6, -4, "dark_oak_slab")
    d.p(0, G + 1, 0, "chiseled_deepslate")
    for a, b, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
        d.p(a, G + 1, b, f"deepslate_tile_stairs[facing={f}]")
    for (a, y, b), k in d.B.items():
        for _ in range(n):
            a, b = -b, a
        B[x + a, y, z + b] = turn(k, n)


TOWER, LANDING = QUARTERS["duel"][4][:2], QUARTERS["course"][0][:2]
PIER = [(LANDING[0] + a, LANDING[1] + b) for a in (-1, 0, 1) for b in range(4, 11)]  # over the pond
SMALL = {TOWER, LANDING, *(QUARTERS[q][k][:2] for q, k in (("course", 1), ("secret", 0), ("secret", 1)))}
STANDS = set().union(
    *(
        room(x, z, n)
        if (x, z) not in SMALL
        else {(x + a, G + k, z + b) for a in range(-3, 4) for b in range(-3, 4) for k in range(1, 16)}
        for x, z, n in SITES
    ),
    {(x, G + k, z) for x, z in PIER for k in range(1, 16)},
)
FLOOR = {
    (COURT[0] + a, COURT[1] + b): math.hypot(a, b)
    for a in range(-12, 13)
    for b in range(-12, 13)
    if math.hypot(a, b) <= 11.4
}
STANDS |= {(x, G + k, z) for x, z in FLOOR for k in range(1, 14)}
# The best players of the evening, on both sides of the way to the red bridge: their ranking, their podium.
# First, second, third: aside from the middle, and the height of the feet.
BOARD, PODIUM, STEPS = (8, 15), (-8, 15), ((0, 3), (1.5, 2), (-1.5, 1.5))
STANDS |= {
    (s * x, G + k, z) for s in (-1, 1) for x in range(4, 14) for z in range(12, 17) for k in range(1, 10)
}


def paved(d, g):
    for a in range(-3, 4):
        for b in range(-3, 4):
            if abs(a) + abs(b) < 6:
                rim = max(abs(a), abs(b)) == 3 or abs(a) + abs(b) == 5
                d.p(
                    a,
                    G,
                    b,
                    g["floor"] if rim and (a + b) % 2 else "polished_andesite" if rim else "smooth_stone",
                )


def old_well(B, x, z, g):
    """The way to the Dropper: a covered well."""
    d = Draw()
    paved(d, g)
    for a in range(-2, 3):
        for b in range(-2, 3):
            if max(abs(a), abs(b)) == 2:
                corner = abs(a) == abs(b)
                d.p(a, G + 1, b, "polished_blackstone" if corner else "mossy_stone_brick_wall")
                if corner:
                    for k in range(2, 5):
                        d.p(a, G + k, b, RED)
            else:
                d.p(a, G, b, "water")
                d.p(a, G - 1, b, g["light"])
    for k in range(4):  # a roof with its corners turned up
        for a in range(-3 + k, 4 - k):
            for b in range(-3 + k, 4 - k):
                rim = max(abs(a), abs(b)) == 3 - k
                corner = abs(a) == abs(b) == 3
                d.p(a, G + 5 + k, b, "deepslate_tiles" if rim or k == 3 else "dark_oak_planks")
                if corner:
                    d.p(a, G + 6, b, "deepslate_tile_slab")
    d.p(0, G + 9, 0, "gold_block")
    for a, b in ((3, 3), (-3, 3), (3, -3), (-3, -3)):
        d.p(a, G + 4, b, "lantern[hanging=true]")
    B.update({(x + a, y, z + b): k for (a, y, b), k in d.B.items()})


def small_tower(B, x, z, g):
    """The way to The Towers: a slender pagoda, open, with its pool at the foot."""
    d = Draw()
    paved(d, g)
    for a in range(-1, 2):
        for b in range(-1, 2):
            d.p(a, G, b, "water")
            d.p(a, G - 1, b, g["light"])
    for n, (r, y) in enumerate(((2, G), (2, G + 4), (1, G + 8))):
        for a in (-r, r):
            for b in (-r, r):
                for k in range(1, 4):
                    d.p(a, y + k, b, "polished_blackstone" if (n, k) == (0, 1) else RED)
        for a in range(-r - 1, r + 2):  # the eaves, their corners turned up
            for b in range(-r - 1, r + 2):
                corner = abs(a) == abs(b) == r + 1
                d.p(a, y + 4, b, "deepslate_tiles" if max(abs(a), abs(b)) > r - 1 else "dark_oak_planks")
                if corner:
                    d.p(a, y + 5, b, "deepslate_tile_slab")
        if n < 2:
            for a in range(-r, r + 1):  # a railing for the floor above
                for b in range(-r, r + 1):
                    if max(abs(a), abs(b)) == r and n == 0 and abs(a) != abs(b):
                        d.p(a, y + 5, b, "mangrove_fence")
        if n:  # below, the item that names the game turns
            d.p(0, y + 3, 0, "lantern[hanging=true]")
    for a in range(-1, 2):
        for b in range(-1, 2):
            d.p(a, G + 13, b, "deepslate_tiles" if a or b else "gold_block")
    d.p(0, G + 14, 0, "gold_block")
    d.p(0, G + 15, 0, "lightning_rod[facing=up]")
    for a, b in ((3, 3), (-3, 3), (3, -3), (-3, -3)):
        d.p(a, G + 3, b, "lantern[hanging=true]")
    B.update({(x + a, y, z + b): k for (a, y, b), k in d.B.items()})


def small_school(B, x, z, g):
    """The way to Hanako: a corner of an old school, open to the east, with the red door of the third stall."""
    d = Draw()
    paved(d, g)
    post = "stripped_dark_oak_log"
    for b in range(-3, 4):
        for k in range(1, 5):
            d.p(-3, G + k, b, post if abs(b) == 3 or k == 4 else ("calcite", "diorite")[hsh(b, k, 7) < 0.3])
    for a in range(-2, 2):
        for b in (-3, 3):
            for k in range(1, 5):
                d.p(a, G + k, b, "spruce_planks" if k == 1 else post if a == 1 or k == 4 else "calcite")
    for k in (2, 3):
        for b in (-3, 3):
            d.p(-1, G + k, b, "light_gray_stained_glass")
    for k, half in ((1, "lower"), (2, "upper")):  # the only one that is not white
        d.p(-2, G + k, 0, f"mangrove_door[facing=east,half={half},hinge=left]")
        for b in (-1, 1):
            d.p(-2, G + k, b, "polished_andesite")
    for b in (-1, 0, 1):
        d.p(-2, G + 3, b, "polished_andesite_slab")
    for k in range(3):  # the roof
        for a in range(-4 + k, 4 - k):
            for b in range(-4 + k, 5 - k):
                d.p(a, G + 5 + k, b, "deepslate_tiles")
    d.p(0, G + 8, 0, "deepslate_tile_slab")
    d.p(0, G + 4, 0, "soul_lantern[hanging=true]")
    for b in (-3, 3):
        d.p(3, G + 1, b, "polished_blackstone")
        d.p(3, G + 2, b, "soul_lantern")
    B.update({(x + a, y, z + b): k for (a, y, b), k in d.B.items()})


def small_halt(B, x, z, g):
    """The way to Kamikakushi: a halt on a country line, open to the west, its rails under the moss."""
    d = Draw()
    paved(d, g)
    post = "stripped_dark_oak_log"
    for b in range(-3, 4):
        d.p(-3, G, b, "dark_oak_planks" if b % 2 else "gravel")
        for k in range(1, 5):
            d.p(
                3,
                G + k,
                b,
                post if abs(b) == 3 or k == 4 else "dark_oak_planks" if k < 3 else "spruce_planks",
            )
    for b in (-1, 0, 1):  # the bench where nobody waits
        d.p(2, G + 1, b, "dark_oak_stairs[facing=east]")
    d.p(2, G + 1, -2, "polished_blackstone_wall")
    d.p(2, G + 2, -2, "candle[candles=3,lit=true]")
    for b in (-3, 3):
        d.p(-1, G + 1, b, "polished_blackstone")
        for k in (2, 3, 4):
            d.p(-1, G + k, b, post)
        d.p(1, G + 1, b, "dark_oak_planks")
        d.p(1, G + 2, b, "dark_oak_fence")
    for k in range(3):  # the roof leans to the rails
        for a in range(-2 + 2 * k, 5 - (k == 2)):
            for b in range(-4 + k, 5 - k):
                d.p(a, G + 5 + k, b, "deepslate_tiles" if a > -2 + 2 * k or k == 2 else "deepslate_tile_slab")
    for b in (-2, 2):
        d.p(0, G + 4, b, "soul_lantern[hanging=true]")
    B.update({(x + a, y, z + b): k for (a, y, b), k in d.B.items()})


def small_landing(B, x, z, g):
    """The way to the boat race: a boathouse on the shore, its pier, and the ice that waits to be laid."""
    d = Draw()
    paved(d, g)
    beam = "stripped_dark_oak_log"
    for a in (-3, 3):
        for b in (-3, 3):
            for k in range(1, 6):
                d.p(a, G + k, b, "polished_blackstone" if k == 1 else RED)
    for a in range(-3, 4):
        for s in (-3, 3):
            d.p(a, G + 6, s, f"{beam}[axis=x]")
            d.p(s, G + 6, a, f"{beam}[axis=z]")
        if abs(a) < 3:  # the back, towards the garden
            for k in (1, 2, 5):
                d.p(3, G + k, a, "dark_oak_planks" if k < 3 else g["glass2"])
    for k in range(5):  # a small roof with four sides
        r = 4 - k
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if max(abs(a), abs(b)) == r or k == 0 and r - 1 <= max(abs(a), abs(b)):
                    d.p(
                        a,
                        G + 6 + k + (k == 0) * (max(abs(a), abs(b)) < 4),
                        b,
                        "deepslate_tile_slab" if k == 0 else "deepslate_tiles",
                    )
    d.p(0, G + 5, 0, None)
    for a, b in ((2, -2), (2, 2), (-2, -2)):
        d.p(a, G + 5, b, "lantern[hanging=true]")
        d.p(a, G + 6, b, f"{beam}[axis=x]")
    for a, k, b, ice in (
        (2, 1, -2, "blue_ice"),
        (2, 2, -2, "packed_ice"),
        (2, 1, -1, "packed_ice"),
        (2, 1, 2, "packed_ice"),
    ):
        d.p(a, G + k, b, ice)
    for b in range(4, 11):
        for a in (-1, 0, 1):
            d.p(a, G, b, "spruce_planks" if (a + b) % 2 else "stripped_spruce_wood")
            if a and b % 3 == 1:
                for k in (1, 2):
                    d.p(a, G - k, b, "stripped_dark_oak_wood")
    for a in (-1, 1):
        d.p(a, G + 1, 10, "dark_oak_fence")
        d.p(a, G + 2, 10, "lantern")
    B.update({(x + a, y, z + b): k for (a, y, b), k in d.B.items()})


def shelter(d, wall):
    """A small roof on two posts, as over the notice board of a village. wall: its blocks, by column and height."""
    for a in range(-3, 4):
        post = abs(a) == 3
        d.p(a, G + 6, 0, "stripped_mangrove_log[axis=x]")
        for k in range(1, 6):
            d.p(a, G + k, 0, ("polished_blackstone" if k == 1 else RED) if post else wall(a, k))
    for a in range(-4, 5):
        end = abs(a) == 4
        d.p(a, G + 7, 0, "deepslate_tiles")
        d.p(a, G + 8, 0, "polished_blackstone" if end else "polished_blackstone_slab")
        for b in (-1, 1):
            d.p(a, G + 6, b, "dark_oak_slab[type=top]" if a % 2 else "stripped_dark_oak_wood")
            d.p(a, G + 7, b, "deepslate_tiles" if end else "deepslate_tile_slab")
            d.p(a, G + 6 + end, 2 * b, "deepslate_tile_slab")
            if end:
                d.p(a, G + 6, 2 * b, "dark_oak_slab[type=top]")
    for a in (-4, 4):
        d.p(a, G + 5, -1, "lantern[hanging=true]")
        d.p(a, G + 9, 0, "polished_blackstone_wall")


def honours(B):
    """The ranking of the evening on a black board, and its podium before the striped curtain of ceremonies."""
    d = Draw(*BOARD)
    shelter(d, lambda a, k: "stripped_dark_oak_log[axis=x]" if k == 1 else "black_concrete")
    for a in range(-2, 3):  # paper windows hide its back
        for k in range(2, 6):
            d.p(a, G + k, 1, "birch_trapdoor[open=true,facing=south,half=bottom]")
    B.update(d.B)
    d = Draw(*PODIUM)
    shelter(d, lambda a, k: "white_wool" if a % 2 else "red_wool")
    for b in (-3, -2):
        d.p(0, G + 1, b, "polished_blackstone")
        d.p(0, G + 2, b, "gold_block")
        for a in (1, 2):
            d.p(a, G + 1, b, "iron_block")
            d.p(-a, G + 1, b, "waxed_cut_copper_slab")
    for a in (-1, 0, 1):
        for b in (-5, -4):
            d.p(a, G + 1, b, "red_carpet")
    B.update(d.B)


def court(B, there):
    cx, cz = COURT
    for (x, z), e in FLOOR.items():
        a, b, r = x - cx, z - cz, hsh(x, z, 45)
        if e > 10.6:
            continue
        if e <= 3.6:  # clay under sand, and the two lines where the fighters start
            line = abs(a) == 1 and abs(b) < 2
            B[x, G, z] = "white_concrete" if line else "smooth_sandstone"
        elif e <= 4.6:  # the rope of straw
            B[x, G, z] = f"stripped_bamboo_block[axis={'z' if abs(a) > abs(b) else 'x'}]"
        elif e > 9.7:
            B[x, G, z] = "polished_blackstone"
        else:
            B[x, G, z] = pick(
                r,
                ("polished_andesite", 0.34),
                ("stone_bricks", 0.36),
                ("smooth_stone", 0.18),
                ("andesite", 0.12),
            )
    for a in (-4, 4):
        for b in (-4, 4):
            lamp(B, cx + a, cz + b * 7 // 4, G)
            B[cx + a * 7 // 4, G, cz + b * 7 // 4] = "pearlescent_froglight"
    # a flag on both sides of each corner, where one comes in
    for a, b, dye in ((1, -1, "red"), (1, 1, "yellow"), (-1, 1, "lime"), (-1, -1, "blue")):
        for x, z, p, q in ((6 * a, 9 * b, 0, b), (9 * a, 6 * b, a, 0)):
            side = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}[p, q]
            for k in range(1, 7):
                B[cx + x, G + k, cz + z] = "dark_oak_fence" if k < 6 else "deepslate_tile_slab"
            for k in (3, 5):
                B[cx + x + p, G + k, cz + z + q] = f"{dye}_wall_banner[facing={side}]"
    for a, b, n in GATES:
        g = there[cx + a, cz + b]
        d = Draw()
        torii(d, 3, 7, -2)
        for s in range(-2, 3):
            for k in range(1, 5):
                d.p(s, G + k, -2, g["glass2"])
                d.p(s, G + k, -3, g["light"])
                d.p(s, G + k, -4, g["glass2"])  # seen from the plaza, two of them show their back
            d.p(s, G + 5, -3, "dark_oak_planks")
            d.p(s, G + 5, -4, "dark_oak_planks")
            d.p(s, G + 6, -3, "deepslate_tile_slab")
            d.p(s, G + 6, -4, "deepslate_tile_slab")
        for s in (-3, 3):
            for k in range(1, 6):
                d.p(s, G + k, -3, "stripped_dark_oak_log")
                d.p(s, G + k, -4, "stripped_dark_oak_log")
            d.p(s, G + 6, -3, "deepslate_tile_slab")
            d.p(s, G + 6, -4, "deepslate_tile_slab")
            d.p(s + (1 if s > 0 else -1), G + 4, -4, "lantern[hanging=true]")
            d.p(
                s + (1 if s > 0 else -1),
                G + 5,
                -4,
                f"dark_oak_stairs[facing={'west' if s > 0 else 'east'},half=top]",
            )
        d.p(0, G, 0, g["floor"])
        d.p(0, G + 1, 0, "chiseled_deepslate")
        for p, q, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
            d.p(p, G, q, g["floor"])
            d.p(p, G + 1, q, f"deepslate_tile_stairs[facing={f}]")
        for (p, y, q), k in d.B.items():
            for _ in range(n):
                p, q = -q, p
            B[cx + a + p, y, cz + b + q] = turn(k, n)


def bed(B, x, z, y, r, s):
    """Composed flower bed: a bush in the middle, rings of one flower each, moss around."""
    f = FLOW[s % 5]
    h = FLOW[(s + 2) % 5]
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            e = math.hypot(a, b) + 0.5 * hsh(a + x, b + z, s)
            c = (x + a, y, z + b)
            if e > r + 0.2 or B.get(c) not in ("grass_block", "moss_block") or (x + a, y + 1, z + b) in B:
                continue
            B[c] = "moss_block"
            B[x + a, y + 1, z + b] = (
                "flowering_azalea"
                if e < 0.9
                else "azalea"
                if e < 1.5
                else f
                if e < 2.4
                else h
                if e < r - 0.4
                else "moss_carpet"
            )


def teahouse(B, cx, cz):
    d = Draw()
    for x in range(-8, 9):
        for z in range(-8, 9):
            m = max(abs(x), abs(z))
            if m == 8 and min(abs(x), abs(z)) == 8:
                continue
            d.p(x, G, z, "stone_bricks")
            if m <= 7:
                d.p(
                    x,
                    G + 1,
                    z,
                    "stripped_spruce_log[axis=%s]" % ("x" if abs(z) == 7 else "z")
                    if m == 7
                    else "dark_oak_planks"
                    if m == 6
                    else "bamboo_mosaic"
                    if x % 3 and z % 3
                    else "stripped_bamboo_block[axis=x]",
                )
    F = G + 1
    for a in (-6, -2, 2, 6):
        for k in range(1, 6):
            d.four(a, F + k, 6, RED if k > 1 else "polished_blackstone")
        if abs(a) == 2:
            d.four(a, F + 5, 7, "dark_oak_stairs[facing=north,half=top]")
    for a in range(-6, 7):
        d.four(a, F + 6, 6, "stripped_dark_oak_log[axis=x]")
        if abs(a) not in (2, 6):
            d.four(a, F + 5, 6, "mangrove_planks" if abs(a) > 2 else "dark_oak_fence")
        if abs(a) > 2 and abs(a) < 6:
            d.four(a, F + 1, 6, "mangrove_fence")
    for a in range(-1, 2):
        d.four(a, G + 1, 8, "stone_brick_stairs[facing=north]")
        d.four(a, G, 8, "stone_bricks")
    roof(d, 9, 4, F + 6, (0, 0, 1, 2, 4, 6))
    for x in range(-5, 6):
        for z in range(-5, 6):
            if max(abs(x), abs(z)) <= 5:
                if x % 5 == 0 or z % 5 == 0:
                    d.p(x, F + 6, z, "stripped_dark_oak_log[axis=%s]" % ("z" if x % 5 == 0 else "x"))
                if max(abs(x), abs(z)) <= 4:
                    d.p(x, F + 7, z, "birch_planks" if abs(x) != 2 or abs(z) != 2 else "ochre_froglight")
    for a in range(-4, 5):  # clerestory and top roof
        for k in (8, 9):
            d.four(
                a,
                F + k,
                4,
                "stripped_dark_oak_log" if a in (-4, 0, 4) else "birch_trapdoor[open=true,facing=south]",
            )
    e = Draw()
    roof(e, 7, 0, F + 10, (0, 0, 1, 2, 4, 6, 8, 9))
    for k, b in e.B.items():
        d.B[k] = b
    t = max(y for (x, y, z) in e.B if (x, z) == (0, 0))
    d.p(0, t + 1, 0, "gold_block")
    d.p(0, t + 2, 0, "lightning_rod")
    # hearth, with its kettle
    for x in range(-1, 2):
        for z in range(-1, 2):
            d.p(x, F, z, "polished_blackstone" if (x, z) != (0, 0) else "campfire[lit=true]")
    d.p(0, G, 0, "hay_block" if 0 else "stone")
    d.p(0, F + 5, 0, "iron_chain")
    d.p(0, F + 4, 0, "iron_chain")
    d.p(0, F + 3, 0, "cauldron" if 0 else "lantern[hanging=true]")
    for a in (-1, 0, 1):
        d.four(a, F + 1, 2, "red_carpet" if a else "orange_carpet")
    for sx in (-4, 4):
        for sz in (-4, 4):
            d.p(sx, F + 1, sz, "spruce_slab[type=top]")
            d.p(sx + (1 if sx < 0 else -1), F + 1, sz, "spruce_slab[type=top]")
            d.p(sx, F + 2, sz, "flower_pot" if sx * sz > 0 else "potted_cherry_sapling")
            d.p(sx + (1 if sx < 0 else -1), F + 2, sz, "candle[candles=3,lit=true]")
            for dz in (-1, 1):
                for dx in (0, 1 if sx < 0 else -1):
                    d.p(sx + dx, F + 1, sz + dz, "pink_carpet")
            d.p(sx + (1 if sx > 0 else -1), F + 5, sz, "iron_chain")
            d.p(sx + (1 if sx > 0 else -1), F + 4, sz, "lantern[hanging=true]")
    for z in (-1, 0, 1):
        d.p(5, F + 1, z, "barrel[facing=west]")
        d.p(5, F + 2, z, ("decorated_pot", "brewing_stand", "potted_bamboo")[z + 1])
        d.p(5, F + 4, z, "dark_oak_shelf[facing=west]")
    place(B, d.B, cx, cz, 9)


def deckbridge(B, a, b, rail="mangrove_fence", w=1, sag=1.5):
    """Plank bridge between two points (x, y of the walking surface, z)."""
    n = int(math.hypot(b[0] - a[0], b[2] - a[2]) * 2)
    ux, uz = (b[0] - a[0]), (b[2] - a[2])
    L = math.hypot(ux, uz)
    ux /= L
    uz /= L
    H = {}
    for i in range(n + 1):
        t = i / n
        y = a[1] + (b[1] - a[1]) * t - math.sin(t * math.pi) * sag
        for k in range(-2 * (w + 1), 2 * (w + 1) + 1):
            c = (round(a[0] + (b[0] - a[0]) * t - uz * k / 2), round(a[2] + (b[2] - a[2]) * t + ux * k / 2))
            e = abs(k) / 2
            o = H.get(c)
            if o is None or e < o[1]:
                H[c] = (y, e, i)
    for (x, z), (y, e, i) in H.items():
        S = round(y * 2)
        B.get((x, S // 2 - (S % 2 == 0), z))
        if e <= w + 0.25:
            for k in range(1, 4):
                B.pop((x, (S + 1) // 2 - 1 + k, z), None)
            B[x, (S - 1) // 2, z] = "spruce_slab" if S % 2 else "spruce_slab[type=top]"
        elif e > w + 0.4:
            yy = (S - 1) // 2
            if (x, yy, z) in B and B[x, yy, z] in ("grass_block", "moss_block", "stone_bricks"):
                continue
            B[x, yy, z] = "stripped_dark_oak_wood"
            B[x, yy + 1, z] = rail
            if i % 16 == 0:
                B[x, yy + 2, z] = "lantern"


HOUSES = {  # the games with a building of their own; the others have a gate
    "dropper": old_well,
    "towers": small_tower,
    "hanako": small_school,
    "kamikakushi": small_halt,
    "bateaux": small_landing,
}


def settle(games):
    """The place of each game: its own one, or the first free one of its quarter."""
    out = {}
    for family, sites in QUARTERS.items():
        mine = [g["id"] for g in games if g["family"] == family]
        for k in [i for i in mine if i in HOME]:
            out[k] = sites[HOME[k]]
        for k in [i for i in mine if i not in HOME]:
            free = [site for site in sites if site not in out.values()]
            assert free, f"no place left for {k}: add one to QUARTERS"
            out[k] = free[0]
    return out


def hub(games):
    B = {}
    dr = lambda x, z: min(math.hypot(x - a, z - b) for a, b in RP[::3])

    def hill(x, z, t):
        f = min(
            [1]
            + [max(0, (math.hypot(x - a, z - b) - r) / 9) for a, b, r in FLAT]
            + [max(0, (dr(x, z) - 4.5) / 9)]
            + [max(0, (dp(x, z) - 3.5) / 8)]
        )
        return int(
            max(0, (noise(x, z, 12, 5) - 0.25) * 13 + 2.5 * (noise(x, z, 5, 6) - 0.5)) * f * min(1, t * 7)
            + 0.3
        )

    ring = [
        (POOL[0] + 13.2 * math.sin(math.radians(a)), POOL[1] + 13.2 * math.cos(math.radians(a)))
        for a in range(0, 361, 30)
    ]
    ROADS = [
        ([(-9, -6), (-24, -2), (-33, -8), (-37, -17)], 2.6),
        ([(12, 2), (22, 6), (33, 8)], 2.6),
        ([(0, 12), (0, 30), (0, 44), (0, 50)], 2.9),
        ([(2, 41), (16, 39), (30, 34)], 1.9),
        ([(-10, 47), (0, 46), (10, 47)], 1.9),
        ([(-24, -2), (-36, 6), (-46, 18), (-50, 33)], 1.9),
        ([(0, -14), (0, -24), (0, -32)], 2.9),
        (ring, 1.9),
        ([(-9, -29), (0, -29), (9, -29)], 1.9),
        ([(0, -56), (0, -61)], 2.2),
        *(([(s * 6, -56), (s * 9, -60)], 1.9) for s in (-1, 1)),
        *(([(s * 11, -51), (s * 18, -54)], 1.9) for s in (-1, 1)),
        ([(-24, -2), (-44, 0), (-59, 8)], 1.7),
        ([(33, 8), (35, -3), (43, -6), (51, -6), (52, -14)], 1.8),
        ([(50, -5), (55, 0), (55, 6)], 1.6),
        ([(-11, 8), (-15, 10), (-20, 15)], 2.4),
        ([(-32, 15), (-35, 11), (-37, 7)], 1.6),
        ([(-48, 25), (-44, 26)], 1.6),
        ([(1, 17), (5, 18), (8, 20)], 1.6),
        ([(-1, 17), (-5, 18), (-8, 20)], 1.6),
        ([(12, 7), (14, 10)], 1.6),
    ]
    RD = [p for r, _ in ROADS for p in spline(r, 8)]
    dp = lambda x, z: min(math.hypot(x - a, z - b) for a, b in RD)
    T = island(B, LOBES, G, 34, 0, hill)
    clear = lambda x, z, n=14: [B.pop((x, G + k, z), None) for k in range(1, n)]

    def flat(x, z):
        if (x, z) in T and T[x, z] > G:
            clear(x, z)
            T[x, z] = G

    # ---- river, pond and pool
    WAT = set()
    for i, (x, z) in enumerate(RP):
        w = 2.1 + 0.9 * noise(i, 3, 9, 77) + (3.6 if abs(x) < 12 and z > 20 else 0) * (1 - abs(x) / 12)
        for a in range(-9, 10):
            for b in range(-9, 10):
                c = (round(x) + a, round(z) + b)
                e = math.hypot(c[0] - x, c[1] - z)
                if c not in T:
                    continue
                if e <= w:
                    WAT.add(c)
                elif e <= w + 1.3 + hsh(*c, 60) and c not in WAT:
                    flat(*c)
                    B[c[0], G, c[1]] = pick(
                        hsh(*c, 61),
                        ("grass_block", 0.35),
                        ("moss_block", 0.3),
                        ("mossy_cobblestone", 0.2),
                        ("gravel", 0.15),
                    )
    for x in range(-9, 10):
        for z in range(-9, 10):
            if (
                math.hypot(x, z) + 1.2 * noise(x + 50, z + 50, 3, 62) < 8.6
                and (x + POOL[0], z + POOL[1]) in T
            ):
                WAT.add((x + POOL[0], z + POOL[1]))
    for x, z in WAT:
        flat(x, z)
        B[x, G, z] = "water"
        r = hsh(x, z, 63)
        for k in (1, 2):
            B[x, G - k, z] = (
                "sea_lantern"
                if k == 1 and r > 0.95
                else pick(r, ("gravel", 0.35), ("sand", 0.3), ("clay", 0.15), ("mossy_cobblestone", 0.2))
                if k == 1
                else "stone"
            )
        if r < 0.05 and any((x + a, z + b) not in WAT for a in (-2, 2) for b in (-2, 2)):
            B[x, G + 1, z] = "lily_pad"
        elif 0.05 < r < 0.062:
            B[x, G + 1, z] = "lily_pad"
        if not all((x + a, z + b) in T for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):  # falls into the void
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + a, z + b) not in T:
                    for k in range(0, 34):
                        if (x + a, G - k, z + b) not in B:
                            B[x + a, G - k, z + b] = "water[level=8]"
    for i in range(0, len(RP)):
        if hsh(i, 5, 64) > 0.86:
            x, z = RP[i]
            a = hsh(i, 6, 64) * 6.28
            c = (round(x + 3.6 * math.cos(a)), round(z + 3.6 * math.sin(a)))
            if c in T and not any(math.hypot(c[0] - p, c[1] - q) < r - 2 for p, q, r in FLAT):
                rock(B, c[0], G, c[1], 1, i)
    # ---- paths: irregular edges
    PATH = set()

    def path(pts, w=2.6):
        for i, (x, z) in enumerate(spline(pts, 24)):
            for a in range(-4, 5):
                for b in range(-4, 5):
                    c = (round(x) + a, round(z) + b)
                    e = math.hypot(c[0] - x, c[1] - z) + 1.1 * noise(c[0], c[1], 2.5, 70)
                    if e <= w + 0.6 and c in T and c not in WAT:
                        flat(*c)
                        clear(*c, 5) if B.get((c[0], G + 1, c[1]), "").startswith(("lily", "sand")) else None
                        if e <= w - 0.4 or c not in PATH:
                            B[c[0], G, c[1]] = (
                                pick(
                                    hsh(*c, 71),
                                    ("polished_andesite", 0.28),
                                    ("stone_bricks", 0.34),
                                    ("mossy_stone_bricks", 0.2),
                                    ("andesite", 0.18),
                                )
                                if e <= w - 0.4
                                else pick(
                                    hsh(*c, 72),
                                    ("cobbled_deepslate", 0.35),
                                    ("mossy_cobblestone", 0.3),
                                    ("coarse_dirt", 0.35),
                                )
                            )
                        PATH.add(c)

    for p, w in ROADS:
        path(p, w)
    # ---- plaza
    for x in range(-34, 35):
        for z in range(-28, 18):
            d = math.hypot(x, z)
            on = min(math.hypot(x - a * t, z - b * t) for a, b, _ in PLAZA for t in (0.55, 0.7, 0.85, 1.0))
            if (
                (
                    d <= 17.2
                    or on < 3.4
                    or (
                        math.hypot(x, z - 4) <= 24 and z < 4 and abs(math.degrees(math.atan2(x, 4 - z))) <= 56
                    )
                )
                and (x, z) in T
                and (x, z) not in WAT
            ):
                flat(x, z)
                PATH.add((x, z))
                B[x, G - 1, z] = "stone"
                r = hsh(x, z, 12)
                if d > 17.2:
                    B[x, G, z] = pick(
                        r, ("polished_andesite", 0.4), ("stone_bricks", 0.45), ("andesite", 0.15)
                    )
                    continue
                th = math.atan2(x, -z)
                p = (th / (2 * math.pi / 5) + 0.5) % 1 - 0.5
                q = abs(p) * 2  # q: 0 on the axis of a petal, 1 between two
                edge = 13.2 * (1 - q**2.3 * 0.66) * (1 - 0.13 * max(0, 1 - q * 6))
                u = edge - d
                if d > 16.2:
                    b = "polished_blackstone"
                elif d > 15.2:
                    b = (
                        "deepslate_tiles"
                        if int((th / math.pi * 180 + 360) % 360 / 6) % 2
                        else "polished_deepslate"
                    )
                elif d > 14.3:
                    b = "smooth_stone"
                elif u > 1.0 or d < 3.4:
                    s = d / 13 + 0.22 * (r - 0.5)
                    b = (
                        "magenta_terracotta"
                        if q < 0.09 and d < 8
                        else pick(
                            min(0.99, max(0, s)),
                            ("pink_terracotta", 0.36),
                            ("pink_concrete", 0.22),
                            ("pink_wool", 0.17),
                            ("cherry_planks", 0.25),
                        )
                    )
                elif u > 0:
                    b = "cherry_planks"
                else:
                    b = pick(
                        min(0.99, max(0, (-u / 7) + 0.3 * (r - 0.5))),
                        ("light_gray_concrete", 0.2),
                        ("smooth_stone", 0.3),
                        ("andesite", 0.25),
                        ("polished_andesite", 0.25),
                    )
                B[x, G, z] = b
    for i in range(20):
        a = math.radians(18 * i + 9)
        B[round(14.7 * math.sin(a)), G, round(-14.7 * math.cos(a))] = "pearlescent_froglight"
    for x in range(-4, 5):  # low fountain with a lotus
        for z in range(-4, 5):
            d = math.hypot(x, z)
            if d <= 3.6:
                if d > 2.7:
                    f = ("west" if x > 0 else "east") if abs(x) > abs(z) else ("north" if z > 0 else "south")
                    B[x, G + 1, z] = "polished_blackstone_slab" if (x + z) % 2 else "polished_blackstone_slab"
                else:
                    B[x, G - 1, z] = "prismarine_bricks" if d > 1 else "sea_lantern"
                    B[x, G - 2, z] = "stone"
                    B[x, G, z] = "water"  # sunk in the ground: a slab does not hold water
    B[0, G, 0] = "prismarine_bricks"
    B[0, G + 1, 0] = "pearlescent_froglight"
    B[0, G + 2, 0] = "amethyst_cluster[facing=up]"
    for a, b, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
        B[a, G + 1, b] = f"cherry_stairs[facing={f}]"
    for a in (-1, 1):
        for b in (-1, 1):
            B[a, G + 1, b] = "cherry_slab"
    for a in map(math.radians, (100, -74, -110)):
        post(B, round(19 * math.sin(a)), round(19 * math.cos(a)), G, True)
    # ---- buildings
    place(B, pagoda(), *PAG, 16)
    teahouse(B, *TEA)
    cz = POOL[1]
    crystal(B, 0, cz, G + 3, 26, 4)
    for i in range(9):
        a = math.radians(40 * i + 30)
        x, z = round((4.2 + i % 3) * math.cos(a)), cz + round((4.2 + i % 3) * math.sin(a))
        h = 2 + i % 4
        for k in range(-1, h):
            B[x, G + k, z] = "amethyst_block"
        B[x, G + h, z] = "amethyst_cluster[facing=up]"
    for z in range(22, 39):
        off = min(5, z - 21, 39 - z)
        S = 2 * (G + 1) + off
        for x in range(-3, 4):
            for k in range(1, 9):
                B.pop((x, G + k, z), None)
            if abs(x) < 3:
                B[x, (S - 1) // 2, z] = "mangrove_slab" if S % 2 else "mangrove_slab[type=top]"
            else:
                y = (S - 1) // 2
                B[x, y, z] = "stripped_mangrove_wood"
                B[x, y + 1, z] = "mangrove_fence" if z % 4 else RED
                (B.__setitem__((x, y + 2, z), "lantern") if z % 4 == 0 else None)
    for z in range(4, 13):  # small bridge to the tea house
        for x in range(23, 33):
            if (x, z) in WAT and 5 <= z <= 9:
                B[x, G + 1, z] = "spruce_slab" if 6 <= z <= 8 else "stripped_dark_oak_log[axis=x]"
                (B.__setitem__((x, G + 2, z), "mangrove_fence") if z in (5, 9) else None)
    for x in range(11, 17):  # another one where the river leaves the crystal pool
        for z in range(-50, -34):
            if (x, z) in WAT:
                B[x, G + 1, z] = "dark_oak_slab" if 12 <= x <= 15 else "stripped_dark_oak_log[axis=z]"
                (B.__setitem__((x, G + 2, z), "dark_oak_fence") if x in (11, 16) else None)
    for a in range(-7, 8):  # zen garden
        for b in range(-5, 6):
            c = (37 + a, 32 + b)
            if (a / 7.3) ** 2 + (b / 5.3) ** 2 > 1 or c not in T:
                continue
            flat(*c)
            clear(*c, 6)
            e = (a / 6.3) ** 2 + (b / 4.3) ** 2 > 1
            ring = min(math.hypot(a + 3, b + 1), math.hypot(a - 2, b - 1) * 1.05)
            PATH.add(c)
            B[c[0], G - 1, c[1]] = "stone"
            B[c[0], G, c[1]] = (
                "stripped_dark_oak_wood"
                if e
                else "smooth_sandstone"
                if int(ring * 1.0) % 2
                else "white_concrete_powder"
            )
    rock(B, 34, G + 1, 31, 1, 3)
    rock(B, 39, G + 1, 33, 1, 5)
    seen = lambda x, z, r: any(
        (x + a, z + b) in PATH or (x + a, z + b) in WAT for a in range(-r, r + 1) for b in range(-r, r + 1)
    )
    for c in FLOOR:
        assert c not in WAT, c
        flat(*c)
        PATH.add(c)
    gate(B, 0, 41, 3, 8)
    gate(B, -26, -3, 3, 8, 1)
    # ---- stands
    GAMES2 = {
        "tnt_run": ("shroomlight", "red_stained_glass"),
        "spleef": ("sea_lantern", "blue_stained_glass"),
        "jump": ("verdant_froglight", "lime_stained_glass"),
        "hide_seek": ("pearlescent_froglight", "magenta_stained_glass"),
        "dropper": ("sea_lantern", "blue_stained_glass"),
        "de_a_coudre": ("sea_lantern", "cyan_stained_glass"),
        "rush": ("shroomlight", "orange_stained_glass"),
        "tours": ("ochre_froglight", "yellow_stained_glass"),
        "towers": ("sea_lantern", "cyan_stained_glass"),
        "bateaux": ("sea_lantern", "light_blue_stained_glass"),
    }
    for g in games:
        g["light"], g["glass2"] = GAMES2.get(g["id"], ("pearlescent_froglight", g["glass"]))
    places = settle(games)
    there = {places[g["id"]][:2]: g for g in games}
    for c in STANDS:  # all of them first: they stand so close that one would cut the next
        B.pop(c, None)
    court(B, there)
    for k, (x, z, n) in enumerate(SITES):
        g = there.get((x, z))
        if g is None:
            nook(B, x, z, k)
        elif g["id"] in HOUSES:
            HOUSES[g["id"]](B, x, z, g)
        elif (x - COURT[0], z - COURT[1], n) not in GATES:
            stand(B, x, z, n, g)
    for x, z, n, w, h, dye in ENTRANCES.values():
        entrance(B, x, z, n, w, h, dye)
    honours(B)
    # ---- trees
    LOW.update(PATH)
    LOW.update(WAT)
    top = lambda x, z: T.get((x, z))
    KEEP = [(*PAG, 20), (*TEA, 14), (*POOL, 11), (0, 0, 21), (37, 32, 9), (*COURT, 14)] + [
        (x, z, 8) for x, z, _ in SITES
    ]
    placed = []

    def tree(x, z, k, l=1):
        y = top(x, z)
        if y is None or B.get((x, y, z)) not in ("grass_block", "moss_block") or (x, y + 1, z) in B:
            return False
        cherry(B, x, z, y, k, len(placed), l, STANDS, DIM(x, z))
        placed.append((x, z, k))
        return True

    for x, z, k in (
        (17, 21, "grand"),
        (-52, 24, "pleureur"),
        (18, -31, "moyen"),
        (-20, -53, "grand"),
        (20, 48, "penche"),
        (-20, 47, "penche"),
        (50, 24, "pleureur"),
        (-54, -14, "ancien"),
    ):
        tree(x, z, k, 2)
    rnd = random.Random(11)
    need = {"petit": 4.6, "moyen": 6, "grand": 7.5, "ancien": 8.5, "penche": 7, "pleureur": 7}
    for _ in range(2600):
        x, z = rnd.randint(-64, 66), rnd.randint(-80, 60)
        k = rnd.choice(("petit", "petit", "moyen", "moyen", "grand", "penche", "pleureur"))
        if (
            top(x, z) is None
            or any(math.hypot(x - a, z - b) < r for a, b, r in KEEP)
            or any(math.hypot(x - a, z - b) < need[k] + need[q] * 0.62 for a, b, q in placed)
            or seen(x, z, 3)
        ):
            continue
        if not all((x + a, z + b) in T for a in (-3, 3) for b in (-3, 3)) or math.hypot(x + 46, z - 10) < 9:
            continue
        tree(x, z, k)
        if len(placed) >= 52:
            break
    # ---- bamboo grove, rocks, beds, small plants
    for i in range(190):
        x, z = round(-46 + 10 * (hsh(i, 1, 51) - 0.5) * 2), round(10 + 11 * (hsh(i, 2, 51) - 0.5) * 2)
        y = top(x, z)
        if (
            y is None
            or (x, z) in PATH
            or (x, z) in WAT
            or B.get((x, y, z)) not in ("grass_block", "moss_block")
            or (x, y + 1, z) in B
        ):
            continue
        n = 7 + int(7 * hsh(i, 3, 51))
        B[x, y, z] = "podzol" if hsh(i, 4, 51) < 0.5 else "moss_block"
        for k in range(1, n + 1):
            if (x, y + k, z) in B:
                break
            B[x, y + k, z] = (
                "bamboo[age=1,leaves=large]"
                if k > n - 2
                else "bamboo[age=1,leaves=small]"
                if k > n - 5
                else "bamboo[age=1]"
            )
    n = 0
    for i in range(900):
        x, z = round(130 * (hsh(i, 1, 81) - 0.5)), round(124 * (hsh(i, 2, 81) - 0.5))
        y = top(x, z)
        if (
            y is None
            or B.get((x, y, z)) not in ("grass_block", "moss_block")
            or (x, y + 1, z) in B
            or seen(x, z, 2 if i % 3 else 3)
            or (x, G + 1, z) in STANDS
            or any(math.hypot(x - a, z - b) < 4 for a, b, _ in placed)
        ):
            continue
        if i % 3 == 0:
            rock(B, x, y, z, 1 + (i % 4 == 0), i)
            n += 1
        elif seen(x, z, 6) and not DIM(x, z):
            bed(B, x, z, y, 3 + (i % 2), i)
    for x, z in (
        (6, 22),
        (-6, 22),
        (6, 38),
        (-6, 38),
        (5, 50),
        (-5, 50),
        (-20, 4),
        (-30, 2),
        (17, 10),
        (-34, -12),
        (-40, -12),
        (-41, 6),
        (-46, 22),
        (30, 28),
        (16, 45),
        (-4, -20),
        (4, -20),
        (-4, -31),
        (4, -31),
        (-8, -36),
        (8, -36),
        (-15, -44),
        (-5, -59),
        (5, -59),
        (-14, -55),
        (14, -55),
        (55, 13),
        (39, -4),
        (47, -3),
        (32, 16),
        (-52, 4),
    ):
        for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0)):
            y = top(x + a, z + b)
            if (
                y is not None
                and (x + a, y + 1, z + b) not in B
                and (x + a, z + b) not in WAT
                and (x + a, z + b) not in PATH
            ):
                lamp(B, x + a, z + b, y, DIM(x, z))
                break
    for (x, z), y in T.items():
        if B.get((x, y, z)) not in ("grass_block", "moss_block") or (x, y + 1, z) in B:
            continue
        r = hsh(x, z, 31)
        c = noise(x, z, 5, 32)
        under = any(B.get((x, y + k, z)) == LEAF for k in range(3, 16))
        if DIM(x, z):  # no flower there but the ones that open at night
            B[x, y, z] = "podzol" if c > 0.62 else "pale_moss_block" if c < 0.42 else "grass_block"
            if r < 0.3:
                B[x, y + 1, z] = (
                    "open_eyeblossom" if r < 0.02 else "short_grass" if c > 0.42 else "pale_moss_carpet"
                )
            continue
        f = (
            ("pink_petals[flower_amount=%d]" % (1 + int(r * 997) % 4) if r < 0.42 else None)
            if under
            else "moss_carpet"
            if c > 0.68 and r < 0.5
            else "short_grass"
            if c < 0.3 and r < 0.35
            else "fern"
            if c < 0.36 and r < 0.12
            else "firefly_bush"
            if r < 0.006
            else None
        )
        if f:
            B[x, y + 1, z] = f
    # ---- islets
    ISL = []

    def isl(x, z, r, y, s):
        t = island(B, ((x, z, r), (x + r // 3, z - r // 4, r - 3)), y, 15, s)
        ISL.append(t)
        return t

    def deck(x, z, y, r, b="polished_andesite", e="deepslate_tiles"):
        for a in range(-r, r + 1):
            for c in range(-r, r + 1):
                h = math.hypot(a, c)
                if h <= r + 0.3:
                    B[x + a, y, z + c] = e if h > r - 0.7 else b
                    for k in range(1, 16):
                        B.pop((x + a, y + k, z + c), None)

    def pav(x, z, y, r, h, post=RED, R=None, floor="spruce_planks"):
        d = Draw()
        for a in range(-r, r + 1):
            for c in range(-r, r + 1):
                d.p(a, y, c, floor if max(abs(a), abs(c)) < r else "stripped_dark_oak_wood")
            if a in (-r, r):
                [d.four(a, y + k, r, post) for k in range(1, h)]
            d.four(a, y + h, r, "stripped_dark_oak_log[axis=x]")
        roof(d, (R or r + 2), 0, y + h, (0, 0, 1, 2, 4, 6, 8))
        t = max(q for (a, q, c) in d.B if (a, c) == (0, 0))
        d.p(0, t + 1, 0, "gold_block")
        for k, b in d.B.items():
            B[k[0] + x, k[1], k[2] + z] = b
        return t

    Y = G + 4
    isl(-66, 46, 10, Y, 51)
    deck(-66, 46, Y, 6)
    pav(-66, 46, Y, 3, 7)
    B[-66, Y + 7, 46] = "stripped_dark_oak_log[axis=x]"
    B[-66, Y + 6, 46] = "iron_chain"
    B[-66, Y + 5, 46] = "bell[attachment=ceiling]"
    cherry(B, -72, 40, Y, "penche", 91)  # bell
    deckbridge(B, (-50, G + 1, 34), (-60, Y + 1, 43))
    Y = G + 6
    isl(74, -26, 11, Y, 52)
    deck(76, -27, Y, 7, "polished_blackstone_bricks")
    pav(78, -28, Y, 3, 6, floor="crimson_planks")  # shrine
    B[78, Y + 1, -30] = "polished_blackstone_bricks"
    B[78, Y + 2, -30] = "gold_block"
    B[78, Y + 3, -30] = "amethyst_cluster[facing=up]"
    for a in (-1, 1):
        B[78 + a, Y + 1, -30] = "polished_blackstone_bricks"
        B[78 + a, Y + 2, -30] = "candle[candles=4,lit=true]"
    gate(B2 := {}, 70, -26, 2, 6, 1)
    B.update({(x, y + 6, z): b for (x, y, z), b in B2.items()})
    cherry(B, 75, -18, Y, "moyen", 92)
    deckbridge(B, (52, G + 1, -14), (67, Y + 1, -25))
    Y = G - 3
    isl(66, 44, 9, Y, 53)
    deck(66, 44, Y, 6, "stripped_spruce_wood")
    pav(66, 44, Y, 3, 6, "stripped_dark_oak_log")  # small tea house
    for a in (-1, 0, 1):
        B[66 + a, Y + 1, 44] = "spruce_slab[type=top]"
        B[66 + a, Y + 1, 42] = "pink_carpet"
        B[66 + a, Y + 1, 46] = "pink_carpet"
    B[66, Y + 2, 44] = "candle[candles=3,lit=true]"
    B[65, Y + 2, 44] = "flower_pot"
    cherry(B, 72, 39, Y, "petit", 93)
    Y = G + 7
    isl(-82, 2, 12, Y, 54)  # waterfall
    for a in range(-6, 7):
        for c in range(-6, 7):
            h = int(9 - 1.5 * math.hypot(a, c) + 2 * noise(a + 9, c + 9, 3, 8))
            for k in range(1, h + 1):
                B[-86 + a, Y + k, 2 + c] = pick(
                    hsh(a + k * 3, c - k, 9),
                    ("stone", 0.35),
                    ("andesite", 0.3),
                    ("mossy_cobblestone", 0.2),
                    ("moss_block", 0.15),
                )
    for x in range(-83, -73):  # wide fall over a ledge, into a pool
        for c in range(-3, 8):
            if x > -82:
                for k in range(1, 14):
                    B.pop((x, Y + k, c), None) if 0 <= c <= 4 or math.hypot(x + 78, c - 2) < 4 else None
                if math.hypot(x + 78, (c - 2) * 1.1) < 3.4:
                    B[x, Y, c] = "water"
                    B[x, Y - 1, c] = "gravel" if hsh(x, c, 7) < 0.8 else "sea_lantern"
                    B[x, Y - 2, c] = "stone"
                elif math.hypot(x + 78, (c - 2) * 1.1) < 4.6 and hsh(x, c, 8) < 0.6:
                    B[x, Y, c] = pick(hsh(x, c, 9), ("mossy_cobblestone", 0.5), ("andesite", 0.5))
    for c in range(0, 5):
        for x in (-83, -82):
            for k in range(1, 8):
                B[x, Y + k, c] = pick(
                    hsh(c + k * 3, x + k, 9), ("stone", 0.4), ("andesite", 0.35), ("mossy_cobblestone", 0.25)
                )
        B[-83, Y + 8, c] = "mossy_cobblestone"
        B[-82, Y + 8, c] = "water" if 1 <= c <= 3 else "andesite"
        B[-82, Y + 9, c] = B.get((-82, Y + 9, c), "moss_block") if c in (0, 4) else None
        if 1 <= c <= 3:
            B.pop((-82, Y + 9, c), None)
            for k in range(1, 9):
                B[-81, Y + k, c] = "water[level=8]"
    cherry(B, -80, -6, Y, "moyen", 94)
    J = [(-58, G + 1, 8), (-61, G + 2, 8), (-64, G + 3, 8), (-64, G + 4, 5), (-64, G + 5, 2), (-67, G + 6, 2)]
    for i, (x, y, z) in enumerate(J):
        for a in (0, 1):
            for c in (0, 1):
                B[x + a, y, z + c] = "cherry_planks" if i % 2 else "stripped_mangrove_wood"
        B[x, y - 1, z] = "pearlescent_froglight"
        B[x, y - 2, z] = "amethyst_cluster[facing=down]"
    Y = G + 15
    isl(34, -88, 11, Y, 55)
    deck(34, -88, Y, 7, "polished_deepslate")
    t = 0  # observatory
    for a in range(-5, 6):
        for c in range(-5, 6):
            h = math.hypot(a, c)
            if 4.4 < h <= 5.4:
                for k in range(1, 5):
                    B[34 + a, Y + k, -88 + c] = (
                        "stripped_dark_oak_log"
                        if (a * c == 0 or abs(a) == abs(c))
                        else "deepslate_tiles"
                        if k in (1, 4)
                        else "white_stained_glass"
                    )
            for k in range(0, 6):
                e = math.hypot(h, k)
                if 4.4 < e <= 5.5:
                    B[34 + a, Y + 5 + k, -88 + c] = (
                        "waxed_oxidized_cut_copper" if (a + c) % 4 else "waxed_weathered_cut_copper"
                    )
    for k in (1, 2, 3):
        for a in (-1, 0, 1):
            B.pop((34 + a, Y + k, -83), None)
            B.pop((34 + a, Y + k, -84), None)
    for i in range(6):
        B[34, Y + 2 + i, -88 - (i + 1) // 2] = "waxed_copper_block" if i % 2 == 0 else "waxed_cut_copper"
    B[34, Y + 1, -88] = "polished_blackstone"
    for i in range(3):
        [B.pop((34 + a, Y + 7 + i, -88 - 3 - j), None) for a in (-1, 0, 1) for j in range(3)]
    B[32, Y + 1, -86] = "lectern[facing=south]"
    B[37, Y + 1, -87] = "cartography_table"
    B[37, Y + 1, -89] = "bookshelf"
    B[31, Y + 1, -89] = "lantern"
    cherry(B, 40, -81, Y, "petit", 95)
    for k in [k for k, b in B.items() if b is None]:
        del B[k]
    for n, t in enumerate(ISL):  # islets: beds, rocks and moss, never bare lawns
        L_ = sorted(t, key=lambda c: hsh(*c, 90))
        k = 0
        for x, z in L_:
            y = t[x, z]
            if (
                k < 7
                and all((x + a, z + b) in t for a in (-2, 2) for b in (-2, 2))
                and all(
                    (x + a, y + 1, z + b) not in B
                    and B.get((x + a, y, z + b)) in ("grass_block", "moss_block")
                    for a in (-1, 0, 1)
                    for b in (-1, 0, 1)
                )
            ):
                k += 1
                bed(B, x, z, y, 3, k + n) if k % 3 else rock(B, x, y, z, 1, k + n)
        for (x, z), y in t.items():
            r = hsh(x, z, 91)
            if B.get((x, y, z)) in ("grass_block", "moss_block") and (x, y + 1, z) not in B:
                under = any(B.get((x, y + k, z)) == LEAF for k in range(3, 14))
                f = (
                    "pink_petals[flower_amount=3]"
                    if under and r < 0.45
                    else "short_grass"
                    if r < 0.16
                    else "moss_carpet"
                    if r < 0.26
                    else "fern"
                    if r < 0.3
                    else None
                )
                if f:
                    B[x, y + 1, z] = f
    return B, [places[g["id"]][:2] for g in games]
