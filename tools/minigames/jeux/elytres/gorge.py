"""Elytra race, third map: the gorge of the maples, on a morning of autumn.

One lap: down from a shrine in the clouds over red forests, into a canyon that a river has cut deeper and deeper,
under its hanging bridges, past the fox with nine tails; at the end of a tunnel, a round chasm where the river
falls, whose wind throws the riders out of the ground. Drawn around (0, 0), with relief.py.
"""

import math

from outils.dessin import decor
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, isle, lamp, paste, pavilion, petals, pine, tree
from outils.dessin.ornements import crane
from outils.dessin.plane import hoops, opened, stage, tube
from outils.dessin.relief import ROUND, Sky, bore, bridge, course, lanterns, mist, shore, skin, smooth
from outils.dessin.sculpte import ball, bend, body, stand

WELL = (-108, -92)  # the round chasm
MOUTH, RIM = 14.5, 197  # its radius, and the ground around it
PLACES = [
    (30, 281, -65, 0),
    (78, 0, -66, 1),
    (116, 0, -92, 0),
    (150, 0, -116, 2),
    (180, 0, -76, 0),
    (170, 0, -26, 1),
    (122, 0, -6, 2),
    (84, 0, 26, 0),
    (100, 0, 76, 1),
    (152, 0, 84, 2),
    (180, 0, 120, 0),
    (140, 0, 154, 1),
    (88, 0, 134, 2),
    (58, 0, 88, 0),
    (14, 0, 72, 1),
    (-14, 0, 118, 2),
    (-10, 0, 170, 0),
    (-58, 0, 196, 1),
    (-102, 0, 158, 2),
    (-88, 0, 104, 0),
    (-66, 0, 56, 1),
    (-98, 0, 12, 2),
    (-150, 0, 26, 0),
    (-190, 0, -14, 1),
    (-184, 0, -70, 2),
    (-152, 0, -104, 0),
    (*WELL[:1], 0, *WELL[1:], 4),
    (*WELL[:1], 140, *WELL[1:], 4),
    (*WELL[:1], 178, *WELL[1:], 4),
    (*WELL[:1], 204, *WELL[1:], 5),
    (-126, 222, -38, 3),
    (-94, 242, 10, 3),
    (-42, 260, 30, 3),
    (2, 276, 10, 0),
    (30, 285, -65, 1),
]
WAY = course(PLACES, 97)
STRATA = (  # from the bottom of the canyon to its rim
    "deepslate",
    "tuff",
    "stone",
    "andesite",
    "granite",
    "terracotta",
    "packed_mud",
    "orange_terracotta",
    "terracotta",
    "white_terracotta",
    "yellow_terracotta",
    "orange_terracotta",
    "granite",
)
FOX = (30, 14)
END = 236
# leaves of autumn: the biome gives its orange to those of the oak
decor.KINDS |= {
    "momiji": (
        "dark_oak_wood",
        (("oak_leaves", 0.5), ("red_wool", 0.3), ("orange_wool", 0.2)),
        "ochre_froglight",
    ),
    "or": (
        "pale_oak_wood",
        (("yellow_wool", 0.42), ("oak_leaves", 0.33), ("orange_wool", 0.25)),
        "ochre_froglight",
    ),
    "braise": (
        "mangrove_wood",
        (("red_wool", 0.46), ("oak_leaves", 0.34), ("red_terracotta", 0.2)),
        "shroomlight",
    ),
}


def heights(sky, last):
    """The plateau, its peaks in the east, and what the river has taken away."""

    def cut(y, d, i):
        wall = 2.6 + 1.5 * hsh(i // 24, 5, 501)
        return y - 21 + max(0, d - 12) * wall - (5 if d < 12 else 0)

    low = sky.beds(cut, last)
    top = {}
    for x in range(-END, END + 1):
        for z in range(-END, END + 1):
            # the land follows the canyon where it leaves the round
            left = max(shore(x, z), min(50 - sky.far(x, z), END - max(abs(x), abs(z))))
            if left <= 0:
                continue
            east = smooth((x - 40) / 120) * smooth((40 - z) / 110)
            h = 180 + 34 * noise(x + 500, z + 500, 58, 502) + 48 * east * noise(x + 90, z + 90, 40, 503)
            h += 7 * noise(x + 300, z + 300, 13, 504)
            well = math.dist((x, z), WELL)
            h += (RIM - h) * smooth((52 - well) / 22)  # flat around the chasm
            fox = math.dist((x, z), FOX)
            h += (186 - h) * smooth((44 - fox) / 16)
            deep = low.get((x, z), 999)
            if well < 40:  # its walls stay whole: one comes in by a tunnel
                deep = 999
            if deep < h:
                ragged = 5 * (noise(x + 700, z + 700, 9, 505) - 0.5)
                h = min(h, max(deep + ragged * smooth((sky.far(x, z) - 12) / 6), 70))
                if sky.far(x, z) > 13:  # the beds of rock stand out as steps
                    h = h * 0.35 + 0.65 * (6 * math.floor(h / 6) + 1)
            if left < 24:
                h = h * smooth(left / 24) + 74 * (1 - smooth(left / 24))
            top[x, z] = math.floor(h)
    return top


def paint(top, sky):
    def rock(x, y, z):
        bend = 9 * noise(x + 300, z + 300, 60, 511) + 1.6 * noise(x * 2 + 300, z * 2 + y, 7, 512)
        n = (y + bend - 74) / 10.5
        return STRATA[max(0, min(len(STRATA) - 1, int(n)))]

    def block(x, y, z, depth, steep):
        moss = noise(x * 1.2 + 90, y * 1.5 + z + 300, 8, 513)
        if depth == 0 and steep < 4:
            if sky.far(x, z) < 13 and y < 165:
                return pick(hsh(x, z, 514), ("tuff", 0.4), ("coarse_dirt", 0.25), ("mossy_cobblestone", 0.35))
            return ("podzol", "grass_block", "grass_block", "moss_block")[
                int(4 * noise(x + 40, z + 40, 9, 515))
            ]
        if depth < 3 and steep < 4:
            return "dirt"
        return "moss_block" if moss > 0.74 else rock(x, y, z)

    return block


def river(B, top, sky, last):
    """The bottom of the canyon: each step of its bed is a fall."""
    bed, level = {}, 999
    for i in range(last // 3, last):
        x, _, z = sky.way[i]
        c = round(x), round(z)
        level = min(level, min(top.get((c[0] + a, c[1] + b), 999) for a, b in ROUND(4)) - 1)
        for a, b in ROUND(4 + 1.5 * noise(i, 0, 17, 521)):
            bed.setdefault((c[0] + a, c[1] + b), 4 * (level // 4) + 1)
    for (x, z), y in bed.items():
        if (x, z) not in top or math.dist((x, z), WELL) < 26:
            continue
        for k in range(y + 1, top[x, z] + 1):
            B.pop((x, k, z), None)
        low = min(y, *(bed.get((x + a, z + b), y) for a, b in decor.AROUND))
        for k in range(low, y + 1):
            B[x, k, z] = "water"
        for a, b in (*decor.AROUND, (0, 0)):
            c = x + a, z + b
            for k in range(low - 2, (low if c == (x, z) else y + 1)):
                if B.get((c[0], k, c[1])) != "water" and bed.get(c, -1) < k:
                    B.setdefault(
                        (c[0], k, c[1]), "mossy_cobblestone" if hsh(x + k, z, 522) < 0.4 else "stone"
                    )
        B[x, low - 1, z] = "andesite" if hsh(x, z, 523) < 0.5 else "stone"
        top[x, z] = y
    return set(bed)


def falls(B, top, sky, last):
    """From the plateau into the canyon, on both sides: glass and ice, for real water would not stay thin on the rock."""
    put = 0
    for i in range(last // 3, last - 60, 15):
        side = 1 if hsh(i, 5, 533) < 0.5 else -1
        spots = [sky.beside(i, side * far / 2) for far in range(24, 84)]
        rim = next(
            (n for n, (x, y, z) in enumerate(spots) if top.get((round(x), round(z)), 0) > y + 16), None
        )
        if rim is None:
            continue
        a, wide = math.radians(sky.yaw(i)), 2 + int(3 * hsh(i, side, 534))
        for w in range(-2 * wide, 2 * wide + 1):
            p, q = -math.sin(a) * w / 2, math.cos(a) * w / 2
            line = [(round(x + p), round(z + q)) for x, _, z in spots[: rim + 1 + int(3 * hsh(w, i, 535))]]
            for c, d in zip(line, line[1:]):
                for y in range(top.get(c, 999) + 1, top.get(d, 0) + 2):
                    if (c[0], y, c[1]) not in sky.clear:
                        t = noise(w * 1.3 + 50, y / 5 + i * 3, 2, 532)
                        B[c[0], y, c[1]] = (
                            "white_stained_glass"
                            if t > 0.6
                            else "light_blue_stained_glass"
                            if t > 0.25
                            else "packed_ice"
                        )
        put += 1
    return put


def chasm(B, top, sky):
    """The tunnel, then the round chasm: its falls, its vines and its lights."""
    first = next(i for i, p in enumerate(sky.way) if math.dist(p[::2], WELL) < 46 and p[1] < 110)
    end = next(i for i in range(first, len(sky.way)) if math.dist(sky.way[i][::2], WELL) < 2)
    cave = tube(sky.way[first - 14 : end + 1], lambda i: 12 + 3 * noise(i, 3, 9, 541))
    well = {
        (WELL[0] + a, y, WELL[1] + b)
        for y in range(80, RIM + 8)
        for a, b in ROUND(MOUTH + 3 * noise(y, 7, 11, 542) + max(0, y - RIM + 5) * 0.6)
    }
    rock = lambda c: pick(
        noise(c[0] + c[1] + 90, c[2] + c[1] * 2 + 300, 6, 543),
        ("moss_block", 0.36),
        ("stone", 0.2),
        ("tuff", 0.2),
        ("deepslate", 0.24),
    )
    inside = cave | well
    bore(B, inside, rock, keep=lambda c: c[1] < RIM - 1 and math.dist(c[::2], WELL) < 62)
    for a, b in ROUND(18):  # a pool at the bottom
        c = WELL[0] + a, 80, WELL[1] + b
        if c in well:
            B[c] = "water"
            B[c[0], 79, c[2]] = "sea_lantern" if hsh(a, b, 544) < 0.05 else "moss_block"
    for k in range(9):  # the falls hold to the wall, and leave the middle to the riders
        a = k * math.tau / 9 + 0.5 * hsh(k, 1, 545)
        wide = 1 + int(2.6 * hsh(k, 2, 545))
        for y in range(82, RIM):
            r = MOUTH + 3 * noise(y, 7, 11, 542) - 0.6
            for w in range(-wide * 2, wide * 2 + 1):
                t = a + w / 2 / r
                c = round(WELL[0] + r * math.cos(t)), y, round(WELL[1] + r * math.sin(t))
                if c in well and math.dist(c[::2], WELL) > 9.6:
                    q = noise(w * 1.7 + 50 + k * 9, y / 4 + 60, 2, 546)
                    B[c] = "white_stained_glass" if q > 0.6 else "light_blue_stained_glass"
    for i in range(150):  # lights in the moss
        a, y = math.tau * hsh(i, 1, 547), 84 + int(108 * hsh(i, 2, 547))
        r = MOUTH + 3 * noise(y, 7, 11, 542) + 1
        c = round(WELL[0] + r * math.cos(a)), y, round(WELL[1] + r * math.sin(a))
        if c in B:
            B[c] = "verdant_froglight" if i % 3 else "ochre_froglight"
    return inside


def kitsune():
    """The fox with nine tails: seated, its tails open behind it as a fan of fire. 62 blocks high; looks to v > 0."""
    D = {}
    fur = lambda x, y, z: pick(
        hsh(x * 3 + y, z * 5 - y, 551), ("white_concrete", 0.55), ("snow_block", 0.3), ("quartz_block", 0.15)
    )
    for k in range(9):
        a = math.radians(-76 + 19 * k)
        far = 40 - 4 * abs(k - 4) * 0.4
        line = [
            (3 * math.sin(a), 6, -7, 3),
            (0.45 * far * math.sin(a), 6 + 0.5 * far * math.cos(a), -15, 4.6),
            (0.95 * far * math.sin(a), 8 + 0.95 * far * math.cos(a), -17 + abs(k - 4), 5.4),
            (1.22 * far * math.sin(a), 10 + 1.32 * far * math.cos(a), -13, 1.2),
        ]
        tip = lambda c, t, up: (
            "orange_concrete"
            if 0.62 < t < 0.76 + 0.05 * hsh(c[0], c[1], 552)
            else "red_concrete"
            if t >= 0.76
            else fur(*c)
        )
        body(D, bend(line), tip)
    for s in (-1, 1):
        ball(D, s * 7, 7, -1, 6, 7.5, 8, fur)  # haunches
        ball(D, s * 7.5, 2, 6, 3, 2, 5, fur)
        for y in range(1, 20):  # front legs
            ball(D, s * 4, y, 9 - y * 0.12, 2.3, 1, 2.3, fur)
        ball(D, s * 4, 1.5, 11, 2.6, 1.6, 3.2, fur)
    ball(D, 0, 14, 0, 8.5, 12, 8, fur)
    ball(D, 0, 22, 4, 7.6, 7.5, 6, fur)
    for k in range(26):  # a rope of the shrines around its neck
        a = k * math.tau / 26
        ball(D, 8 * math.sin(a), 27 - 2 * math.cos(a), 4 + 6.6 * math.cos(a), 1.2, 1.2, 1.2, "gold_block")
    ball(D, 0, 22, 11, 2.4, 2.6, 2.4, "ochre_froglight")  # and its bell
    ball(D, 0, 34, 5, 7, 6.4, 6.6, fur)
    ball(D, 0, 32, 12, 3, 2.6, 5.5, fur)  # muzzle
    ball(D, 0, 33, 17.5, 1.2, 1.1, 1, "black_concrete")
    for s in (-1, 1):
        for k in range(13):  # ears
            w = 3.2 * (1 - k / 13)
            for p in range(-math.ceil(w), math.ceil(w) + 1):
                if abs(p) <= w + 0.3:
                    for q in (0, 1, 2):
                        D[round(s * (4.6 + k * 0.2)) + p, 39 + k, 3 + q] = (
                            "red_concrete"
                            if q == 2 and abs(p) < w - 0.8
                            else "black_concrete"
                            if k > 9
                            else fur(p, k, q)
                        )
        for k in range(5):  # eyes painted in red, half closed
            D[s * (2 + k), 35 + k // 2, 11 - (k > 2) - (k > 3)] = "red_concrete"
        for k in (0, 1):
            D[s * (3 + k), 35, 11 - k] = "gold_block"
        for k in range(4):
            D[s * (4 + k // 2), 31 - k // 3, 12 - k] = "red_concrete"
    for p, q in ((0, 41), (0, 42), (0, 43), (-1, 42), (1, 42)):
        D[p, q - 2, 10 - (q - 40) // 2] = "red_concrete"
    return D


def altar(B, top, sky):
    """The fox on its terrace of stone, gates and lanterns at its feet."""
    x, z = FOX
    y = max(top[x + a, z + b] for a, b in ROUND(20)) + 1
    for a, b in ROUND(27):
        c = x + a, z + b
        r = math.hypot(a, b)
        for k in range(top.get(c, y) - 1, y + 1):
            B[c[0], k, c[1]] = "stone_bricks" if hsh(a + k, b, 561) < 0.72 else "mossy_stone_bricks"
        for k in range(y + 1, y + 14):
            B.pop((c[0], k, c[1]), None)
        B[c[0], y, c[1]] = (
            "polished_andesite"
            if r > 25 or abs(r - 20) < 0.7
            else "red_terracotta"
            if r < 20 and int(r) % 5 == 4
            else "stone_bricks"
        )
        top[c] = y
    k = min(range(300, 760), key=lambda i: math.dist(sky.way[i][::2], FOX))
    yaw = math.degrees(math.atan2(-(sky.way[k][0] - x), sky.way[k][2] - z))
    stand(B, kitsune(), x, y + 1, z, yaw, sky.wide)
    a = math.radians(yaw)
    fx, fz = -math.sin(a), math.cos(a)
    for d in range(16, 27, 5):
        for s in (-1, 1):
            lamp(B, round(x + fx * d + fz * 9 * s), round(z + fz * d - fx * 9 * s), y)


def cliffs(B, top, sky, last):
    """Shrines on stilts that hold to the walls of the canyon, and gates along its rim."""
    put = 0
    for n, i in enumerate(range(last // 3 + 8, last - 50, 34)):
        for side in (1, -1) if n % 2 else (-1, 1):
            r = 5 + n % 2
            D = pavilion(0, r, 6, over=3).B
            y = round(sky.way[i][1]) - 5 + 4 * (n % 3)
            spot = None
            for far in range(17, 44):
                x, _, z = map(round, sky.beside(i, side * far))
                if y - 2 < top.get((x, z), 0) < y + 34 and sky.free(D, x, y, z, 3):
                    spot = x, z
                    break
            if not spot:
                continue
            x, z = spot
            for a in range(-r - 1, r + 2):
                for b in range(-r - 1, r + 2):
                    for k in range(y, y + 16):
                        B.pop((x + a, k, z + b), None)
                    B[x + a, y - 1, z + b] = "stripped_dark_oak_wood"
                    if abs(a) in (1, r) and abs(b) in (1, r):
                        for k in range(y - 2, max(top.get((x + a, z + b), 0), y - 40), -1):
                            B[x + a, k, z + b] = "stripped_mangrove_log"
            paste(B, D, x, z, y=y)
            put += 1
            break
    red = 0
    for i in range(40, last - 80, 17):
        for side in (-1, 1):
            x, _, z = map(round, sky.beside(i, side * (30 + 8 * hsh(i, side + 3, 571))))
            y = top.get((x, z), 0)
            flat = all(abs(top.get((x + a, z + b), 0) - y) < 2 for a, b in ((-4, 0), (4, 0), (0, 4), (0, -4)))
            if (
                y > 150
                and flat
                and all((x + a, y + k, z) not in sky.wide for a in (-6, 0, 6) for k in (2, 10))
            ):
                turn = abs(math.sin(math.radians(sky.yaw(i)))) > 0.7
                gate(B, x, y + 1, z, 4, 8, 1 if turn else 0)
                red += 1
    return put, red


def forest(B, top, sky, wet, away):
    count = 0
    for (x, z), y in sorted(top.items()):
        q = hsh(x, z, 581)
        ground = B.get((x, y, z))
        if (x, z) in wet or ground not in ("grass_block", "moss_block", "podzol") or (x, y + 1, z) in B:
            continue
        if math.dist((x, z), WELL) < 20 or math.dist((x, z), FOX) < 33 or shore(x, z) < 12:
            continue
        thick = noise(x + 200, z + 200, 24, 582)
        if q < 0.0034 + 0.009 * max(0, thick - 0.35):
            kind = ("momiji", "braise", "or", "momiji", "or")[int(5 * noise(x + 400, z + 80, 30, 583))]
            size = ("moyen", "grand", "grand", "ancien")[int(4 * hsh(z, x, 584))]
            if hsh(z, x, 585) < 0.12:
                pine(B, x, z, y, 9, 2, away)
            else:
                tree(B, x, z, y, kind, size, 3, int(count % 4 == 0), away)
            count += 1
        elif 0.3 < q < 0.42:
            B[x, y + 1, z] = petals("leaf_litter", x, z, 4)
        elif 0.42 < q < 0.47:
            B[x, y + 1, z] = "short_grass" if q < 0.455 else "fern"
    return count


def start(B, sky):
    """The shrine in the clouds, among maples: where the race starts and ends."""
    pal = decor.GARDEN | dict(turf=(("podzol", 0.4), ("grass_block", 0.4), ("moss_block", 0.2)), vine=None)
    y = 262
    T = isle(B, [(-10, -68, 21), (14, -65, 16), (-14, -82, 13)], y, 28, 7, pal)
    paste(B, pavilion(0, 7, 8, over=4).B, -13, -68, y=T[-13, -68] + 1)
    for x, z, size, kind in (
        (-28, -78, "grand", "braise"),
        (-25, -56, "grand", "momiji"),
        (2, -82, "moyen", "or"),
        (-2, -52, "moyen", "momiji"),
        (-12, -88, "moyen", "or"),
    ):
        if (x, z) in T:
            tree(B, x, z, T[x, z], kind, size, 5, 1, sky.clear)
    for x, z in ((1, -60), (1, -72)):
        lamp(B, x, z, T[x, z])
    gate(B, 5, T[5, -65] + 1, -65, 5, 9, 1)
    for (x, z), k in T.items():
        if hsh(x, z, 591) < 0.3 and (x, k + 1, z) not in B and B.get((x, k, z)) in ("podzol", "grass_block"):
            B[x, k + 1, z] = petals("leaf_litter", x, z, 6)


def geese(B, sky, last):
    """Paper cranes that fly with the riders, in the colours of the forest."""
    put = 0
    for i, k in enumerate(range(40, last - 90, 46)):
        side = 1 if i % 2 else -1
        for n in range(3):
            x, y, z = sky.beside(max(6, k - 8 * n), side * (17 + 9 * n), 4 + 5 * n)
            D = crane(9 - 2 * n, ("red_concrete", "orange_concrete", "gold_block")[(i + n) % 3])
            cells = [
                (round(x) + a, round(y) + b, round(z) + c)
                for a in (-7, 0, 7)
                for b in (0, 5)
                for c in (-7, 0, 7)
            ]
            if y < 300 and not any(c in B for c in cells):
                stand(B, D, x, y, z, sky.yaw(k), sky.wide)
                put += 1
    return put


def gorge(g):
    sky = Sky(WAY)
    end = next(i for i, p in enumerate(sky.way) if math.dist(p[::2], WELL) < 3 and p[1] < 120)
    top = heights(sky, end - 40)
    B = skin(top, paint(top, sky))
    wet = river(B, top, sky, end - 50)
    inside = chasm(B, top, sky)
    altar(B, top, sky)
    veils = falls(B, top, sky, end)
    shrines, gates = cliffs(B, top, sky, end)
    bridges = sum(
        bridge(B, top, sky, k, 14 + 2 * (n % 3), "spruce_planks", "dark_oak_fence", "lantern")
        for n, k in enumerate(range(end // 3, end - 70, 34))
    )
    trees = forest(B, top, sky, wet, sky.clear | inside)
    birds = geese(B, sky, end)
    lights = lanterns(
        B, sky, 260, 595, ("orange_stained_glass", "red_stained_glass", "yellow_stained_glass"), 205, 290
    )
    mist(B, 70)
    start(B, sky)
    for c in sky.clear:
        B.pop(c, None)
    stage(B, 232)
    hoops(B, sky.way, sky.at, WAY, "red_concrete", "ochre_froglight")
    print(
        f"gorge: {len(B)} blocks, {veils} falls, {shrines} shrines, {gates} gates, {bridges} bridges, {trees} trees,"
        f" {birds} cranes, {lights} lanterns"
    )
    return opened(g, B, sky.way, sky.at, WAY, sky.clear, 72)
