"""Boat race, sixth track: the Milky Way, a road of rainbow over the stars (pistes.py).

Between the bends there is no curb, and nothing below. Around it: the moon and its rabbit, a ringed world, the
train of the galactic night, and the two stars that the magpies bring together one night a year.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, isle, lamp, pavilion, pine, tree
from outils.dessin.formes import line
from outils.dessin.pistes import HALF, ROOM, SOUTH, START, Track, Y, lay, moved, spline
from outils.dessin.sculpte import ball, disc, stand

LINE = [
    (50, 74), (28, 74), (0, 74), (-28, 74), (-58, 76), (-82, 64), (-84, 40), (-64, 30), (-38, 32), (-14, 42),
    (12, 48), (36, 42), (44, 22), (30, 6), (4, 6), (-22, 10), (-48, 6), (-72, 2), (-86, -16), (-82, -40),
    (-62, -52), (-38, -46), (-18, -30), (4, -20), (22, -30), (24, -54), (36, -76), (60, -80), (74, -64),
    (62, -44), (54, -22), (70, -6), (86, 14), (85, 44), (72, 68),
]  # fmt: skip
BOOSTS = ((40, 90), (238, 270), (404, 446), (806, 830))
BANDS = ("red", "orange", "yellow", "lime", "light_blue", "blue", "purple")
ISLES = (  # x, z, radius, how far under the way, what stands there
    (-60, 52, 8, 0, "tanabata"),
    (-8, 24, 9, 0, "tanabata"),
    (62, 24, 8, 0, "pin"),
    (-36, -14, 11, 0, "orihime"),
    (-62, -18, 9, 0, "cerisier"),
    (2, -48, 10, 0, "hikoboshi"),
    (44, -58, 7, 0, "tanabata"),
    (90, -40, 9, 3, "cerisier"),
    (-40, -78, 12, 4, "temple"),
    (18, 26, 7, 2, "pin"),
)
PAPER = ("red_wool", "yellow_wool", "lime_wool", "light_blue_wool", "pink_wool", "white_wool", "magenta_wool")
RAIL = [(-104, 34), (-70, 14), (-34, 20), (-2, -4), (34, -8), (70, -34), (104, -30)]


def aside(T, x, z):
    """How far from the line, with a sign: one side of the road or the other."""
    i = T.index(x, z)
    (p, q), (a, b) = T.way[i], T.heading(i)
    return (x - p) * -b + (z - q) * a


def road(B, T, ground):
    bends = [any(T.turns((i + k) % T.long) for k in range(-9, 10, 3)) for i in range(T.long)]
    near = {(x + a, z + b) for x, z in ground for a in (-1, 0, 1) for b in (-1, 0, 1)}
    T.open = {c for c in T.edge if not bends[T.index(*c)] and c not in near}

    def curb(x, z, i):
        lit = (
            "pearlescent_froglight" if i % 7 == 0 else "magenta_concrete" if i // 3 % 2 else "white_concrete"
        )
        return "crying_obsidian" if i % 7 == 0 else "purple_concrete", lit

    T.pave(B, lambda x, z, i, kind: "blue_ice" if kind == "fast" else "ice", curb)
    for x, z in T.ice:  # the rainbow, seen through the ice
        i, d = T.index(x, z), aside(T, x, z)
        band = BANDS[min(6, max(0, int((d + HALF) / (2 * HALF + 0.2) * 7)))]
        B[x, Y - 1, z] = "pearlescent_froglight" if hsh(x, z, 1001) < 0.05 else f"{band}_concrete"
        if (x, z) not in ground:
            B.pop((x, Y - 2, z), None)
            if T.far(x, z) < -3.5 and i % 6 < 2:
                B[x, Y - 2, z] = "end_stone_bricks"


def bamboo(B, x, z, y, s, away):
    """The bamboo of the seventh night: each strip of paper is a wish."""
    D = {}
    h = 13 + s % 4
    for k in range(1, h + 1):
        c = x + round(2.4 * (k / h) ** 2), y + k, z
        D[c] = "bamboo_block"
        if k > 4 and k % 2:
            for j in range(3):
                a = j * math.tau / 3 + k
                for r in (1, 2, 3):
                    leaf = c[0] + round(r * math.cos(a)), c[1] + (r == 2), c[2] + round(r * math.sin(a))
                    D.setdefault(leaf, "moss_block" if r < 3 else "azalea_leaves[persistent=true]")
                tip = c[0] + round(3 * math.cos(a)), c[1] - 1, c[2] + round(3 * math.sin(a))
                for n in range(2):
                    D.setdefault((tip[0], tip[1] - n, tip[2]), PAPER[(k + j + s) % 7])
    lay(B, D, away)


def isles(B, T):
    """Small lands of the sky. Returns their ground at the level of the way."""
    ground = set()
    pal = dict(
        turf=(("moss_block", 0.5), ("grass_block", 0.5)),
        soil=(("dirt", 1.0),),
        rock=(("end_stone", 0.4), ("calcite", 0.25), ("amethyst_block", 0.35)),
        deep=(("amethyst_block", 0.45), ("purpur_block", 0.35), ("crying_obsidian", 0.2)),
        vine=None,
        gem=("amethyst_block", "pearlescent_froglight", "amethyst_cluster[facing=down]"),
    )
    starts = [(START + 22, SOUTH, 13), (START, SOUTH, 14), (ROOM[0], 86, 13), (START + 34, SOUTH, 11)]
    tops = [isle(B, starts, Y, 17, 1010, pal, rough=0.1)]
    for n, (x, z, r, down, _) in enumerate(ISLES):
        tops.append(isle(B, [(x, z, r)], Y - down, 11, 1011 + n, pal))
    for top in tops:
        ground |= {c for c, y in top.items() if y > Y - 3}
    return tops, ground


def moon(B, x, y, z, r, away):
    """Full, with the rabbit that pounds the rice in it: it looks to the south."""
    D = {}

    def skin(a, b, c):
        u, v = a / r, b / r
        shape = (
            math.hypot(u + 0.1, (v + 0.22) / 1.25) < 0.26  # body
            or math.hypot(u - 0.08, v - 0.18) < 0.17  # head
            or math.hypot((u - 0.0 + (v - 0.45) * 0.3) / 0.06, (v - 0.48) / 0.2) < 1  # ears
            or math.hypot((u - 0.17 + (v - 0.45) * 0.1) / 0.06, (v - 0.48) / 0.2) < 1
            or abs(u - 0.46) < 0.12
            and -0.55 < v < -0.24  # mortar
            or abs(u - 0.42) < 0.035
            and -0.24 < v < 0.14  # pestle
            or 0.12 < u < 0.44
            and abs(v + 0.02) < 0.04  # arms
        )
        if c > 0 and shape:
            return "light_gray_concrete"
        return (
            "pearlescent_froglight"
            if hsh(a + b * 3, c, 1021) < 0.12
            else "ochre_froglight"
            if hsh(a, b + c, 1022) < 0.5
            else "smooth_quartz"
        )

    ball(D, 0, 0, 0, r, r, r, skin)
    inner = {c for c in D if math.dist(c, (0, 0, 0)) < r - 2.2}
    lay(B, moved({c: b for c, b in D.items() if c not in inner}, x, y, z), away)


def world(B, x, y, z, r, blocks, ring, away):
    """A planet in bands, with or without a ring."""
    D = {}
    ball(
        D,
        x,
        y,
        z,
        r,
        r,
        r,
        lambda a, b, c: blocks[int(b * 0.8 + 2 * noise(a + 200, c + 200, 7, 1031)) % len(blocks)],
    )
    if ring:
        w = round(r * 2.1)
        for a in range(-w, w + 1):
            for c in range(-w, w + 1):
                d = math.hypot(a, c) / r
                if 1.35 < d < 2.05 and not 1.62 < d < 1.7:
                    D[x + a, y + round(a * 0.35 + c * 0.12), z + c] = ring[int(d * 9) % len(ring)]
    inner = {c for c in D if math.dist(c, (x, y, z)) < r - 2}
    lay(B, {c: b for c, b in D.items() if c not in inner}, away)


def star(r, block="gold_block"):
    """Five points, standing."""
    D = {}

    def inside(p, k):
        far, a = math.hypot(p, k), math.atan2(p, k)
        t = abs((a * 5 / math.tau) % 1 - 0.5) * 2  # 1 on a point
        return far <= r * (0.42 + 0.58 * t**1.5)

    for z in (0, 1):
        disc(
            D,
            0,
            0,
            r,
            z,
            lambda p, k: (
                ("ochre_froglight" if math.hypot(p, k) < r * 0.3 else block) if inside(p, k) else None
            ),
        )
    return D


def train(B, away):
    """The night train of the galaxy, on rails of light, high over the road."""
    way, y = spline(RAIL, loop=False), Y + 21
    n = len(way)
    at = lambda i: way[min(max(i, 0), n - 1)]
    D = {}
    for i in range(4, n - 4):
        (p, q), (r, s) = at(i - 3), at(i + 3)
        m = math.dist((p, q), (r, s))
        a, b = (r - p) / m, (s - q) / m
        x, z = way[i]

        def put(side, up, block):
            for e in (0, 0.5):
                D[round(x - b * side + a * e), y + up, round(z + a * side + b * e)] = block

        for side in (-2, 2):
            put(side, 0, "gold_block" if i % 3 else "ochre_froglight")
        if i % 4 == 0:
            for side in (-1, 0, 1):
                put(side, 0, "light_blue_stained_glass")
        head = n - 40 - i  # blocks behind the front
        if head < 0 or head > 92:
            continue
        if head < 20:  # the engine
            for side in range(-2, 3):
                for up in range(1, 6):
                    if math.hypot(side, up - 3) <= 2.5 and head < 14 or head >= 14 and up < 6:
                        gold = head in (3, 8, 13)
                        put(side, up, "gold_block" if gold else "black_concrete")
            if head >= 14:
                for side in range(-3, 4):
                    put(side, 6, "red_concrete")
            if head in (4, 5):
                for side in (-1, 0, 1):
                    for up in (6, 7, 8):
                        put(side, up, "black_concrete" if up < 8 else "gold_block")
            if head == 0:
                put(0, 3, "ochre_froglight")
                put(0, 2, "ochre_froglight")
            if 0 < head < 14 and head % 4 == 1:
                for side in (-3, 3):
                    put(side, 1, "red_concrete")
        elif (head - 20) % 18 > 1:  # three and a bit cars
            k = (head - 20) % 18
            for side in range(-2, 3):
                put(side, 1, "red_concrete")
                put(side, 6, "polished_blackstone")
                if abs(side) == 2 or k in (2, 17):
                    for up in (2, 3, 4, 5):
                        window = up in (3, 4) and k % 4 and abs(side) == 2
                        put(
                            side,
                            up,
                            "yellow_stained_glass"
                            if window
                            else "blue_concrete"
                            if up != 5
                            else "gold_block",
                        )
                elif side == 0:
                    put(side, 5, "ochre_froglight")
        else:
            put(0, 1, "black_concrete")
    lay(B, D, away)
    x, z = at(n - 45)
    for k in range(34):  # its smoke is made of stars
        c = round(x - k * 1.1), y + 9 + round(k * 0.42 + 1.5 * math.sin(k)), round(z + k * 0.35)
        ball(
            D,
            *c,
            1 + k / 13,
            1 + k / 15,
            1 + k / 13,
            lambda a, b, e: (
                ("white_stained_glass", "pink_stained_glass", "pearlescent_froglight")[
                    int(9 * hsh(a + b, e, 1041)) % 3
                ]
                if hsh(a, b + e, 1042) < 0.36
                else None
            ),
        )
    lay(B, {c: b for c, b in D.items() if b}, away)


def magpies(B, p, q, away):
    """The bridge of birds between the two stars."""
    n = round(math.dist(p, q))
    D = {}
    for k in range(n * 2 + 1):
        t = k / (2 * n)
        x, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        y = Y + 5 + 14 * math.sin(math.pi * t) ** 0.7
        m = math.dist(p, q)
        a, b = (q[0] - p[0]) / m, (q[1] - p[1]) / m
        for side in (-1, 0, 1):
            D[round(x - b * side), round(y), round(z + a * side)] = (
                "black_concrete" if (k // 2 + side) % 3 else "white_concrete"
            )
        if k % 7 == 0:  # a bird that opens its wings
            for s in (-1, 1):
                for r in range(2, 6):
                    c = round(x - b * s * r), round(y + (r - 1) * 0.6), round(z + a * s * r)
                    D[c] = (
                        "white_concrete" if r in (3, 4) else "blue_concrete" if r == 5 else "black_concrete"
                    )
        if k % 9 == 0:
            D[round(x), round(y) - 1, round(z)] = "ochre_froglight"
    lay(B, D, away)


def sky(B, away):
    """Stars everywhere, clouds of colour, and the swan, the lyre and the eagle."""
    for n in range(620):
        x, z = 196 * hsh(n, 1, 1051) - 98, 196 * hsh(n, 2, 1051) - 98
        y = Y - 44 + 168 * hsh(n, 3, 1051)
        if abs(y - Y) < 11:
            continue
        c = round(x), round(y), round(z)
        if c not in away and c not in B:
            B[c] = ("sea_lantern", "ochre_froglight", "pearlescent_froglight")[n % 3]
            if n % 9 == 0:
                for a, b, e in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                    B.setdefault((c[0] + a, c[1] + b, c[2] + e), "white_stained_glass")
    for n in range(20):  # nebulae
        x, z = 170 * hsh(n, 1, 1052) - 85, 170 * hsh(n, 2, 1052) - 85
        y = Y + (-34 - 8 * hsh(n, 3, 1052) if n % 2 else 74 + 20 * hsh(n, 3, 1052))
        col = ("purple", "magenta", "blue", "pink", "light_blue")[n % 5]
        for a in range(-17, 18):
            for b in range(-11, 12):
                t = 1 - (a / 17) ** 2 - (b / 11) ** 2 - 1.3 * (noise(a + 90 + n * 40, b + 90, 5, 1053) - 0.35)
                if t > 0 and hsh(a + n, b, 1054) < 0.3 + 0.5 * t:
                    c = round(x + a), round(y + 4 * (noise(a + 60, b + 60, 6, n) - 0.5) * t), round(z + b)
                    if max(abs(c[0]), abs(c[2])) < 99:
                        B.setdefault(c, f"{col}_stained_glass")
    figures = (
        (
            (-70, 66, 40),
            (-52, 74, 28),
            (-36, 80, 14),
            (-20, 84, 2),
            (-52, 74, 28),
            (-62, 82, 8),
            (-52, 74, 28),
            (-36, 70, 44),
        ),
        ((60, 72, 60), (70, 78, 48), (62, 86, 40), (52, 80, 52), (60, 72, 60)),
        ((20, 70, -60), (34, 78, -50), (48, 74, -40), (34, 78, -50), (30, 90, -36)),
    )
    for figure in figures:
        for p, q in zip(figure, figure[1:]):
            D = {}
            line(D, (p[0], Y + p[1], p[2]), (q[0], Y + q[1], q[2]), 0.5, "white_stained_glass")
            lay(B, D, away)
        for x, y, z in figure:
            ball(B, x, Y + y, z, 1.4, 1.4, 1.4, "sea_lantern")


def galaxie(g):
    """The blocks; fills ``g`` with what the rules need."""
    T = Track(LINE, boosts=BOOSTS)
    B = {}
    tops, ground = isles(B, T)
    road(B, T, ground)
    spots = T.gates()
    T.line(B)
    over = T.over()
    for i in spots[1:]:
        (x, z), (a, b) = T.way[i], T.heading(i)
        x, z, turned = round(x), round(z), abs(a) > abs(b)
        gate(B, x, Y + 1, z, 8, 9, 1 if turned else 0)
        for s in (-8, 8):  # its feet stand on two crystals
            D = {}
            ball(D, x + (0 if turned else s), Y - 3, z + (s if turned else 0), 1.6, 4, 1.6, "amethyst_block")
            lay(
                B,
                {c: k for c, k in D.items() if (c[0], c[2]) not in T.ice and T.far(c[0], c[2]) >= 1.2},
                over,
            )
    for (x, z, r, down, kind), top in zip(ISLES, tops[1:]):
        y = Y - down
        if kind == "tanabata":
            for n, (a, b) in enumerate(((0, 0), (-4, 3), (3, -4))):
                if (x + a, z + b) in top and T.far(x + a, z + b) > 4:
                    bamboo(B, x + a, z + b, y, n + x, over)
        elif kind in ("orihime", "hikoboshi"):
            red = "red_concrete" if kind == "orihime" else "blue_concrete"
            D = pavilion(0, 4, 6, post=red, over=2).B
            lay(B, moved(D, x, y + 1, z), over)
        elif kind == "temple":
            lay(B, moved(pavilion(0, 5, 7, over=3).B, x, y + 1, z), over)
        elif kind == "pin":
            pine(B, x, z, y, 9, x, over)
        else:
            tree(B, x, z, y, "cerisier", "grand", x, 2, over)
        for a, b in ((r - 3, 0), (3 - r, 0)):
            if (x + a, z + b) in top and T.far(x + a, z + b) > 2 and (x + a, y + 1, z + b) not in B:
                lamp(B, x + a, z + b, y)
    magpies(B, ISLES[3][:2], ISLES[5][:2], over)
    moon(B, 8, Y + 58, -84, 19, over)
    world(
        B,
        -78,
        Y + 46,
        -78,
        10,
        ("orange_terracotta", "yellow_terracotta", "white_terracotta", "brown_terracotta"),
        ("smooth_sandstone", "birch_planks", "yellow_stained_glass"),
        over,
    )
    world(
        B,
        80,
        Y + 42,
        80,
        9,
        ("blue_concrete", "cyan_concrete", "light_blue_concrete", "white_concrete"),
        None,
        over,
    )
    world(B, -30, Y - 40, 40, 14, ("red_terracotta", "magenta_terracotta", "pink_terracotta"), None, over)
    world(
        B,
        44,
        Y - 38,
        -14,
        11,
        ("lime_concrete", "green_concrete", "cyan_concrete"),
        ("light_blue_stained_glass", "sea_lantern", "white_stained_glass"),
        over,
    )
    train(B, over)
    for n in range(26):  # large stars beside the road
        i = (20 + n * T.long // 26) % T.long
        (x, z), (a, b) = T.way[i], T.heading(i)
        s = 1 if n % 2 else -1
        far = 15 + 7 * hsh(n, 1, 1061)
        c = round(x - b * far * s), Y + 5 + round(13 * hsh(n, 2, 1061)), round(z + a * far * s)
        r = 3 + round(2 * hsh(n, 3, 1061))
        near = any(
            (c[0] + p, c[1] + k, c[2] + q) in B for p in (-r, 0, r) for k in (-r, 0, r) for q in (-r, 0, r)
        )
        if max(abs(c[0]), abs(c[2])) < 92 and T.far(c[0], c[2]) > r + 2 and not near:
            stand(
                B,
                star(r, ("gold_block", "yellow_concrete")[n % 2]),
                *c,
                math.degrees(math.atan2(-a, b)),
                over,
            )
    D = {}  # a comet
    for k in range(56):
        c = 78 - k * 0.9, Y + 66 + k * 0.34, 10 + k * 0.62
        if k < 3:
            ball(
                D,
                *c,
                4,
                4,
                4,
                lambda a, b, e: pick(
                    hsh(a, b + e, 1071), ("packed_ice", 0.4), ("sea_lantern", 0.4), ("white_concrete", 0.2)
                ),
            )
        else:
            r = 3.6 * (1 - k / 60)
            ball(
                D,
                *c,
                r,
                r,
                r,
                lambda a, b, e: "light_blue_stained_glass" if hsh(a + b, e, 1072) < 0.4 else None,
            )
    lay(B, {c: b for c, b in D.items() if b}, over)
    sky(B, over)
    return T.finish(B, g, spots)


if __name__ == "__main__":
    galaxie(dict(x=0, map="Voie lactée", glass="light_blue_stained_glass"))
