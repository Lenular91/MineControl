"""Elytra race, fifth map: the garden of the giant, where the riders are as small as bees.

One lap: from the nest of a sparrow in a cherry tree of two hundred blocks (a bonsai, for the giant), over the open
umbrella and the sunflowers, above the pond, through the handle of the teapot, past the cat that sleeps, between the
mushrooms and over the picnic; then the winds go up, round and round the bonsai. Drawn around (0, 0), with relief.py.
"""

import math

from jeux.elytres.merveilles import lotus, pads
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import lamp, paste, pavilion
from outils.dessin.plane import hoops, opened, stage
from outils.dessin.relief import EDGE, ROUND, Sky, course, mist, shore, smooth
from outils.dessin.sculpte import ball, bend, body, stand

PLACES = [
    (30, 281, -65, 0),
    (80, 0, -56, 1),
    (124, 0, -24, 0),
    (152, 0, 28, 2),
    (148, 0, 82, 1),
    (114, 0, 124, 0),
    (72, 0, 156, 2),
    (18, 0, 170, 1),
    (-36, 0, 160, 2),
    (-84, 0, 182, 0),
    (-134, 0, 158, 1),
    (-162, 0, 108, 2),
    (-188, 0, 56, 0),
    (-172, 0, 2, 1),
    (-186, 0, -52, 2),
    (-156, 0, -106, 0),
    (-108, 0, -142, 1),
    (-54, 0, -172, 2),
    (4, 0, -184, 0),
    (62, 0, -168, 1),
    (104, 0, -128, 2),
    (98, 0, -76, 0),
    (70, 103, -28, 3),
    (62, 122, 24, 3),
    (22, 142, 58, 3),
    (-28, 162, 52, 3),
    (-52, 182, 8, 3),
    (-28, 202, -36, 3),
    (24, 222, -42, 3),
    (62, 242, -6, 3),
    (54, 260, 46, 3),
    (8, 275, 68, 3),
    (-34, 287, 38, 0),
    (-14, 291, -14, 0),
    (30, 285, -65, 1),
]
WAY = course(PLACES, 101)
GROUND = 66
POND = (26, 128, 40)  # x, z, radius
POT = (5, 10)
NEST = (-7, -66)
GREEN = ("green_concrete", "lime_terracotta", "lime_concrete", "moss_block", "green_wool", "lime_wool")
mixed = lambda s, *kinds: lambda x, y, z: pick(hsh(x * 3 + y, z * 5 - y, s), *kinds)
SHELL = mixed(701, ("white_concrete", 0.7), ("quartz_block", 0.3))


def dome(D, x, y, z, rx, ry, rz, skin, thick=2.2, cut=lambda x, y, z: True):
    """The skin of a large ball, for nobody sees what is inside."""
    n = min(rx, ry, rz)
    for p in range(-math.ceil(rx), math.ceil(rx) + 1):
        for q in range(-math.ceil(rz), math.ceil(rz) + 1):
            left = 1 - (p / rx) ** 2 - (q / rz) ** 2
            if left < 0:
                continue
            for k in range(-math.ceil(ry * math.sqrt(left)), math.ceil(ry * math.sqrt(left)) + 1):
                far = math.sqrt((p / rx) ** 2 + (k / ry) ** 2 + (q / rz) ** 2)
                if 1 - thick / n <= far <= 1.02:
                    c = round(x + p), round(y + k), round(z + q)
                    if cut(*c):
                        D[c] = skin(*c) if callable(skin) else skin


# ---------------------------------------------------------------------- the land
def land(sky):
    B, top = {}, {}
    x0, z0, r0 = POND
    for x in range(-EDGE, EDGE + 1):
        for z in range(-EDGE, EDGE + 1):
            left = shore(x, z, EDGE + 4, 11)
            if left <= 0:
                continue
            wet = math.dist((x, z), (x0, z0)) - r0 * (0.86 + 0.3 * noise(x + 200, z + 200, 20, 702))
            h = GROUND + 7 * noise(x + 300, z + 300, 34, 703) - 3
            h += (GROUND - h) * smooth((14 - wet) / 12) if wet < 14 else 0
            if wet < 0:
                y = GROUND - 1
                B[x, y, z] = "water"
                B[x, y - 1, z] = "water"
                B[x, y - 2, z] = (
                    "sea_lantern" if hsh(x, z, 704) < 0.02 else "andesite" if hsh(x, z, 705) < 0.4 else "mud"
                )
                if wet > -1.5:
                    B[x, y, z] = B[x, y - 1, z] = "mud"
                top[x, z] = None
                continue
            y = round(h)
            top[x, z] = y
            q = noise(x + 60, z + 60, 11, 706) * 0.7 + 0.3 * hsh(x, z, 707)
            B[x, y, z] = pick(
                q, ("podzol", 0.3), ("grass_block", 0.22), ("moss_block", 0.26), ("coarse_dirt", 0.22)
            )
            B[x, y - 1, z] = B[x, y - 2, z] = "dirt"
            if left < 5:
                for k in range(y - 14 - int(8 * hsh(x, z, 708)), y - 1):
                    B[x, k, z] = (
                        "packed_mud" if (k + int(4 * noise(x + 50, z + 50, 9, 709))) % 5 else "rooted_dirt"
                    )
    return B, top


def blade(B, x, z, y, high, s, away):
    """One blade of grass, as tall as a house, that bends."""
    a, green = math.tau * hsh(s, 1, 711), GREEN[int(5 * noise(x + 90, z + 90, 26, 712)) % 6]
    lean = high * (0.18 + 0.3 * hsh(s, 2, 711))
    wide = 1.1 + high / 48
    for k in range(int(high * 1.15)):
        t = k / (high * 1.15)
        d, up = lean * t**2.2, high * (t - 0.22 * t**4)
        w = wide * (1 - t**2.4)
        cx, cy, cz = x + d * math.cos(a), y + up, z + d * math.sin(a)
        n = math.ceil(w)
        for p in range(-n, n + 1):
            if abs(p) <= w + 0.3:
                c = (
                    round(cx - p * math.sin(a)),
                    round(cy) + (abs(p) == n and n > 1),
                    round(cz + p * math.cos(a)),
                )
                if c not in away and c not in B and max(abs(c[0]), abs(c[2])) < 235:
                    B[c] = "lime_concrete" if p == 0 and wide > 1.7 else green
    return round(x + lean * math.cos(a)), round(y + high * 0.78), round(z + lean * math.sin(a))


def meadow(B, top, sky, low, keep):
    """Grass everywhere: high enough around the way to hide the horizon."""
    n = drops = 0
    for i in range(2600):
        x, z = round(2 * EDGE * hsh(i, 1, 713)) - EDGE, round(2 * EDGE * hsh(i, 2, 713)) - EDGE
        y = top.get((x, z))
        if y is None or not keep(x, z) or shore(x, z) < 6:
            continue
        d, up, _ = sky.bed.get((x, z), (60, 120, 0))
        cap = min(low.get((x + a, z + b), 999) for a in (-9, 0, 9) for b in (-9, 0, 9)) - 5 - y
        q = hsh(i, 3, 713)
        high = 12 + 34 * q
        if d < 48 and q > 0.45:
            high = up - y + 34 * hsh(i, 4, 713) - 12
        high = min(high, cap, 118)
        if high < 6:
            continue
        tip = blade(B, x, z, y, high, i, sky.wide)
        n += 1
        if i % 9 == 0:  # dew
            for a in (-1, 0, 1):
                for k in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        c = tip[0] + a, tip[1] + 3 + k, tip[2] + b
                        if abs(a) + abs(k) + abs(b) < 3 and c not in B and c not in sky.wide:
                            B[c] = "sea_lantern" if a == b == k == 0 else "light_blue_stained_glass"
            drops += 1
    return n


def small_things(B, top, sky, keep):
    """Clover, pebbles and petals: everything that lies on the ground of a garden, larger than a person."""
    for i in range(700):
        x, z = round(2 * EDGE * hsh(i, 1, 721)) - EDGE, round(2 * EDGE * hsh(i, 2, 721)) - EDGE
        y = top.get((x, z))
        if y is None or not keep(x, z, 4) or shore(x, z) < 10:
            continue
        kind = i % 4
        if kind == 0:  # clover
            h, r = 6 + int(9 * hsh(i, 3, 721)), 3 + 2 * hsh(i, 4, 721)
            for k in range(1, h):
                B.setdefault((x, y + k, z), "lime_terracotta")
            for n in range(3 + (i % 40 == 0)):
                a = n * math.tau / (3 + (i % 40 == 0)) + i
                for p, q in ROUND(r):
                    c = round(x + r * math.cos(a)) + p, y + h, round(z + r * math.sin(a)) + q
                    far = math.dist(c[::2], (x, z))
                    if c not in B and c not in sky.wide:
                        B[c] = (
                            "white_concrete"
                            if abs(far - r * 1.1) < 0.6
                            else "green_concrete"
                            if hsh(*c[::2], 5) < 0.7
                            else "green_wool"
                        )
        elif kind == 1:  # a petal that fell from the bonsai
            a = i * 1.7
            for p, q in ROUND(5):
                u, v = p * math.cos(a) + q * math.sin(a), -p * math.sin(a) + q * math.cos(a)
                if (u / 5) ** 2 + (v / 3) ** 2 <= 1 and not (u > 3.4 and abs(v) < 1):
                    c = x + p, y + 1 + round((u / 5) ** 2 * 2), z + q
                    B.setdefault(c, "pink_concrete" if u < 0 else "pink_wool" if u < 3 else "white_wool")
        elif kind == 2:  # a pebble
            r = 2 + 4 * hsh(i, 3, 722)
            stone = (
                (("andesite", 0.6), ("stone", 0.4)) if i % 8 == 2 else (("diorite", 0.7), ("calcite", 0.3))
            )
            ball(B, x, y, z, r * 1.3, r * 0.7, r, lambda a, b, c: pick(hsh(a + b, c, 723), *stone))
        else:  # a daisy
            h = 9 + int(14 * hsh(i, 3, 721))
            if any((x + a, y + h, z + b) in sky.wide for a in (-6, 6) for b in (-6, 6)):
                continue
            for k in range(1, h):
                B.setdefault((x, y + k, z), "lime_terracotta")
            for p, q in ROUND(5):
                r, a = math.hypot(p, q), math.atan2(q, p)
                if r < 1.6:
                    B[x + p, y + h + 1, z + q] = "yellow_concrete"
                elif math.cos(8 * a) > -0.35:
                    B.setdefault((x + p, y + h, z + q), "white_wool" if r < 4 else "white_concrete")


# ---------------------------------------------------------------------- the bonsai
def bonsai(B, sky):
    """A cherry tree in a blue pot; for the riders, a mountain."""
    x0, z0 = POT
    glaze = lambda x, y, z: pick(
        noise(x + y + 90, z + y * 2 + 300, 6, 731),
        ("blue_concrete", 0.46),
        ("lapis_block", 0.3),
        ("cyan_concrete", 0.24),
    )
    foot, rim = GROUND - 1, 99
    for y in range(foot, rim + 1):
        t = (y - foot) / (rim - foot)
        rx, rz = 33 + 11 * t**0.7, 25 + 9 * t**0.7
        if y > rim - 4:
            rx, rz = rx + 2.5, rz + 2.5
        for a in range(-math.ceil(rx), math.ceil(rx) + 1):
            for b in range(-math.ceil(rz), math.ceil(rz) + 1):
                e = (abs(a) / rx) ** 3.4 + (abs(b) / rz) ** 3.4
                if e > 1:
                    continue
                c = x0 + a, y, z0 + b
                if e > 0.8 or y == foot:
                    if y < foot + 5 and (abs(a) < 18 or abs(b) < 12):
                        continue  # it stands on four feet
                    B[c] = "gold_block" if y in (rim - 5, foot + 9) else glaze(*c)
                elif y == rim - 2:
                    hump = int(5 * noise(a + 200, b + 200, 12, 732) + 3 * (1 - e))
                    for k in range(hump + 1):
                        B[c[0], y + k, c[2]] = (
                            "moss_block" if k == hump and hsh(a, b, 733) < 0.8 else "coarse_dirt"
                        )
    soil = lambda x, z: next((y for y in range(rim + 9, rim - 4, -1) if (x, y, z) in B), rim - 2)
    bark = lambda c, t, up: (
        "moss_block"
        if up > 0.35 and noise(c[0] + 200, c[2] + c[1] + 200, 7, 734) > 0.6
        else pick(
            noise(c[0] * 1.5 + 90, c[1] * 0.4 + c[2] * 1.5 + 300, 4, 735),
            ("dark_oak_wood", 0.42),
            ("spruce_wood", 0.36),
            ("cherry_wood", 0.22),
        )
    )
    trunk = [
        (5, 97, 12, 17),
        (9, 106, 13, 13),
        (13, 122, 14, 11.5),
        (4, 142, 6, 10.5),
        (-7, 160, 6, 9.5),
        (2, 182, 13, 8.5),
        (9, 202, 10, 7.5),
        (4, 222, 3, 6.5),
        (0, 240, -4, 5),
    ]
    W = {}
    body(W, bend(trunk, 1.4), bark)
    for k in range(9):  # roots that hold the soil
        a, far = k * math.tau / 9 + 0.4 * hsh(k, 1, 736), 24 + 8 * hsh(k, 2, 736)
        body(
            W,
            bend(
                [
                    (5 + 9 * math.cos(a), 104, 12 + 8 * math.sin(a), 5.5),
                    (5 + 0.7 * far * math.cos(a), 100, 12 + 0.6 * far * math.sin(a), 3.6),
                    (5 + far * math.cos(a), 97, 12 + 0.75 * far * math.sin(a), 1.8),
                ],
                1,
            ),
            bark,
        )
    boughs = [  # (from, elbow, end, size of its cloud)
        ((11, 124, 14), (26, 131, 20), (36, 134, 24), 17),
        ((0, 146, 6), (-18, 150, -4), (-31, 150, -8), 17),
        ((-6, 163, 6), (4, 169, -14), (8, 172, -26), 15),
        ((2, 184, 13), (18, 187, 22), (30, 189, 26), 16),
        ((6, 196, 12), (-14, 201, 22), (-26, 203, 24), 16),
        ((8, 208, 8), (24, 212, 2), (33, 213, -2), 14),
        ((3, 224, 2), (-16, 227, 4), (-28, 228, 6), 15),
        ((1, 236, -2), (10, 240, 14), (13, 242, 24), 15),
        ((0, 240, -4), (0, 247, -6), (0, 250, -6), 19),
    ]
    clouds = []
    for n, (a, b, c, r) in enumerate(boughs):
        body(W, bend([(*a, 5), (*b, 3.6), (*c, 1.8)], 1), bark)
        clouds.append((*c, r))
        for k in range(5):
            t = k * math.tau / 5 + n
            clouds.append(
                (
                    c[0] + r * 0.72 * math.cos(t),
                    c[1] - 2 + 4 * hsh(n, k, 737),
                    c[2] + r * 0.72 * math.sin(t),
                    r * (0.5 + 0.2 * hsh(k, n, 738)),
                )
            )
    # the bough that holds the nest
    body(
        W,
        bend(
            [
                (1, 232, -2, 5.5),
                (-2, 243, -28, 4.6),
                (-5, 252, -50, 4),
                (-7, 256, -68, 3.4),
                (-10, 258, -88, 2),
                (-12, 262, -100, 1.2),
            ],
            1,
        ),
        bark,
    )
    for x, y, z, r in ((-13, 264, -104, 9), (-24, 253, -40, 8), (13, 250, -36, 8), (-6, 249, -86, 7)):
        clouds.append((x, y, z, r))
    B.update({c: b for c, b in W.items() if c not in sky.wide})
    for n, (x, y, z, r) in enumerate(clouds):
        h = r * 0.42
        for p in range(-math.ceil(r) - 1, math.ceil(r) + 2):
            for q in range(-math.ceil(r) - 1, math.ceil(r) + 2):
                for k in range(-math.ceil(h * 0.6), math.ceil(h) + 1):
                    far = math.sqrt((p * p + q * q) / (r * r) + (k / (h if k > 0 else h * 0.55)) ** 2)
                    c = round(x) + p, round(y) + k + 3, round(z) + q
                    rough = 0.24 * noise(c[0] * 1.3 + 90, c[2] * 1.3 + c[1] * 2 + 300, 4, 739)
                    if 0.55 < far + rough < 1.04 and c not in B and c not in sky.wide:
                        glow = hsh(c[0] + c[1], c[2], 740) < 0.012
                        B[c] = "pearlescent_froglight" if glow else "cherry_leaves[persistent=true]"
    # what the giant has put in the pot: a tiny house, for giants
    y = soil(-20, 2)
    for a in range(-6, 7):
        for b in range(-6, 7):
            for k in range(y - 3, y + 1):
                B[-20 + a, k, 2 + b] = "mossy_cobblestone"
    paste(B, pavilion(0, 5, 6, over=3).B, -20, 2, y=y + 1)
    for x, z in ((-14, -9), (31, 5), (28, -4)):
        lamp(B, x, z, soil(x, z))
    for x, y, z in ((39, 124, 24), (-34, 141, -12), (31, 178, 28)):  # wind chimes
        chime(B, x, y, z, sky)


def chime(B, x, y, z, sky):
    D = {}
    for k in range(1, 9):
        D[0, 5 + k, 0] = "red_concrete" if k < 3 else "iron_chain"
    dome(
        D,
        0,
        0,
        0,
        5.6,
        5.4,
        5.6,
        lambda a, k, b: (
            "red_stained_glass"
            if noise(a * 2 + 60, b * 2 + k * 2 + 60, 4, 741) > 0.66
            else "light_blue_stained_glass"
        ),
        1,
        lambda a, k, b: k > -5,
    )
    for k in range(-9, 1):
        D[0, k, 0] = "iron_chain" if k else "ochre_froglight"
    for k in range(-20, -9):
        for a in (-1, 0, 1):
            D[a, k, 0] = "white_wool" if k > -19 else "pink_wool"
    stand(B, D, x, y, z, 30, sky.wide)


def nest(B, sky):
    """Where the race starts: between three eggs, under the eye of the sparrow."""
    x0, z0 = NEST
    y0 = 262
    straw = lambda x, y, z: pick(
        hsh(x * 7 + y * 3, z * 5 + y, 751),
        ("spruce_wood", 0.24),
        ("dark_oak_wood", 0.2),
        ("hay_block", 0.34),
        ("stripped_spruce_wood", 0.22),
    )
    for a, b in ROUND(17.5):
        r = math.hypot(a, b)
        low, high = (
            (y0 - 5 + max(0, r - 8) * 0.35, y0)
            if r < 12.5
            else (y0 - 3, y0 + 2.4 * math.sin((r - 12.5) / 5 * math.pi) + 1)
        )
        if abs(b - 1) < 5 and a > 8:
            high = y0  # the way out, to the stage
        for y in range(round(low), round(high) + 1):
            B[x0 + a, y, z0 + b] = straw(a, y, b)
    for k in range(46):  # twigs that stick out
        a, r = k * math.tau / 46 + hsh(k, 1, 752), 15 + 2 * hsh(k, 2, 752)
        if abs(math.sin(a)) < 0.42 and math.cos(a) > 0:
            continue
        for t in range(6):
            c = (
                round(x0 + (r + t * 0.8) * math.cos(a + t * 0.05)),
                round(y0 + 1 + t * (0.8 * hsh(k, 3, 752) - 0.2)),
                round(z0 + (r + t * 0.8) * math.sin(a + t * 0.05)),
            )
            if c not in sky.clear:
                B[c] = "stripped_spruce_wood" if k % 2 else "dark_oak_wood"
    speck = lambda x, y, z: (
        "brown_terracotta"
        if hsh(x + y * 3, z - y, 753) < 0.09
        else "light_blue_concrete"
        if hsh(x, z + y, 754) < 0.7
        else "light_blue_wool"
    )
    for x, z, h in ((-15, -60, 6), (-13, -72, 6.4), (-4, -76, 5.4)):
        ball(B, x, y0 + h - 0.5, z, 4.2, h, 4.2, speck)
    D = sparrow()
    stand(B, D, x0 - 16, y0 + 2, z0 - 16, -48, sky.wide)
    for x, z in ((1, -59), (1, -72)):
        lamp(B, x, z, y0)


def sparrow():
    D = {}
    back = mixed(761, ("brown_concrete", 0.5), ("brown_wool", 0.3), ("dark_oak_wood", 0.2))
    belly = mixed(762, ("white_wool", 0.6), ("white_terracotta", 0.4))
    dome(D, 0, 9, 0, 7, 8, 9, lambda x, y, z: belly(x, y, z) if z > 1 and y < 14 else back(x, y, z))
    dome(
        D,
        0,
        19,
        4,
        6,
        5.6,
        6,
        lambda x, y, z: "brown_concrete" if y > 20 else "black_concrete" if y > 19 else belly(x, y, z),
    )
    for s in (-1, 1):
        ball(D, s * 5, 17, 6, 1.6, 1.6, 1.6, "black_concrete")
        D[s * 5, 20, 8] = D[s * 4, 20, 9] = "white_concrete"
        for k in range(1, 3):
            D[s * 3, k, 3] = "orange_concrete"
        ball(D, s * 7, 10, -2, 1.8, 5, 7, lambda x, y, z: "white_wool" if y == 12 else back(x, y, z))
    for k in range(4):
        for a in range(-2 + k // 2, 3 - k // 2):
            D[a, 18, 10 + k] = D[a // 2, 19, 10 + k] = "gray_concrete"
    for k in range(14):
        for a in range(-2, 3):
            D[a, 9 - k // 4, -9 - k] = back(a, k, 0)
    return D


# ---------------------------------------------------------------------- what the giant has left there
def teapot(B, sky):
    """A teapot of cast iron: the way goes between its lid and its handle."""
    k = min(range(len(sky.way)), key=lambda i: math.dist(sky.way[i][::2], (-134, 158)))
    x, y, z = sky.way[k]
    yaw = sky.yaw(k)
    y = round(y)
    high = y - 16 - GROUND
    iron = lambda a, k, b: (
        "gray_concrete"
        if hsh(a // 3, b // 3 + k // 3, 771) < 0.1
        else "deepslate_tiles"
        if (a // 2 + k // 2 + b // 2) % 3 == 0 and 20 < k < high - 24
        else "black_concrete"
    )
    D = {}
    r = 38
    dome(D, 0, high * 0.45, 0, r, high * 0.47, r, iron, 2.4)
    for q in range(high - 6, high - 2):
        for a, b in ROUND(15 if q < high - 3 else 12):
            D[a, q, b] = "gold_block" if a * a + b * b > 13.4**2 and q == high - 6 else "black_concrete"
    ball(D, 0, high + 0, 0, 3.4, 3, 3.4, "gold_block")
    for t in range(-6, 187, 1):  # its handle, across the way
        a = math.radians(t)
        for p in (-2, -1, 0, 1, 2):
            for e in (0, 1, 2):
                u, h = (25 + e) * math.cos(a), high + 16 + (25 + e) * math.sin(a)
                D[round(u), round(h), p] = (
                    "gold_block"
                    if e == 2 and abs(p) == 2
                    else "stripped_mangrove_wood"
                    if 40 < t < 140
                    else "black_concrete"
                )
    for s in (-1, 1):
        body(
            D,
            bend([(s * 26, high + 15, 0, 2.4), (s * 27, high - 4, 0, 2.6), (s * 22, high * 0.72, 0, 3)]),
            lambda c, t, up: "black_concrete",
        )
    line = bend(
        [
            (0, high * 0.42, 34, 8),
            (0, high * 0.6, 48, 6.5),
            (0, high * 0.86, 56, 5),
            (0, high * 0.92, 60, 4.4),
        ],
        1,
    )
    body(D, line, lambda c, t, up: "gold_block" if t > 0.96 else iron(*c))
    for n in range(4):  # steam
        for i in range(26):
            a, b = 5 * math.sin(i / 5 + n * 1.6), 62 + 3 * math.cos(i / 4 + n) + i / 3
            for p, q in ROUND(2.6 * (1 - i / 30)):
                D.setdefault((round(a) + p, round(high * 0.98) + i, round(b) + q), "white_stained_glass")
    stand(B, D, x, GROUND, z, yaw, sky.clear)
    return x, z


def cat():
    """A cat of three colours, asleep, its tail around it: ninety blocks from end to end."""
    D = {}

    def fur(x, y, z):
        q = noise(x + 200, z + y * 0.6 + 200, 19, 781)
        if y < 12:
            return SHELL(x, y, z)
        return (
            ("orange_wool" if hsh(x, y + z, 782) < 0.6 else "orange_concrete")
            if q > 0.6
            else ("black_wool" if hsh(x, y + z, 783) < 0.7 else "gray_wool")
            if q < 0.33
            else SHELL(x, y, z)
        )

    dome(D, 0, 20, 0, 40, 26, 29, fur, 2.4, lambda x, y, z: y >= 0)
    dome(D, -22, 22, -2, 24, 24, 27, fur, 2.4, lambda x, y, z: y >= 0)
    dome(D, 33, 19, 20, 19, 17, 17, fur, 2.4, lambda x, y, z: y >= 0)
    for s in (-1, 1):  # ears
        for k in range(15):
            w = 7 * (1 - k / 15)
            for p in range(-7, 8):
                if abs(p) <= w:
                    for q in (0, 1, 2):
                        D[33 + s * 11 + p + s * k // 5, 31 + k, 18 + q] = (
                            "pink_wool"
                            if q == 2 and abs(p) < w - 2
                            else "orange_wool"
                            if s > 0
                            else "black_wool"
                        )
        for t in range(9):  # an eye, closed
            u = 33 + s * (4 + t)
            for v in range(45, 20, -1):
                k = 20 - round(1.6 * math.sin(t / 8 * math.pi))
                if (u, k, v) in D:
                    D[u, k, v] = D[u, k - 1, v] = "black_concrete"
                    break
        for n in range(3):  # whiskers
            for t in range(16):
                D[33 + s * (9 + t), 14 - n * 2 + t * (1 - n) // 6, 35 - t // 3] = "white_concrete"
        dome(D, 33 + s * 5, 12, 35, 6, 4.6, 4.6, SHELL)
    ball(D, 33, 16, 37, 2.6, 1.6, 2, "pink_concrete")
    body(
        D,
        bend(
            [
                (-40, 8, -12, 7),
                (-44, 8, 12, 7),
                (-28, 8, 32, 7),
                (-2, 8, 37, 6.6),
                (14, 8, 38, 5.6),
                (20, 8, 38, 2.5),
            ],
            1,
        ),
        lambda c, t, up: "black_wool" if t > 0.8 else "orange_wool" if int(t * 14) % 3 == 0 else SHELL(*c),
    )
    ball(D, 26, 4, 36, 8, 4, 6, SHELL)
    for k in range(40):  # its collar and its bell
        a = k * math.tau / 40
        ball(
            D,
            24 + 4 * math.sin(a),
            18 + 17 * math.cos(a),
            14 - 13 * math.sin(a),
            1.6,
            1.6,
            1.6,
            "red_concrete",
            lambda x, y, z: y > 1,
        )
    return D


def umbrella():
    """A paper umbrella, open."""
    D = {}
    R, high = 46, 122
    for a, b in ROUND(R):
        r, t = math.hypot(a, b), math.atan2(b, a)
        rib = (t * 24 / math.tau) % 1
        sag = 1.6 * abs(math.sin(rib * math.pi)) * r / R
        y = round(high - 22 * (r / R) ** 1.25 - sag)
        edge = min(rib, 1 - rib) * r * math.tau / 24
        D[a, y, b] = (
            "white_wool"
            if 25 < r < 33
            else "black_concrete"
            if r > R - 1.5 or r < 5
            else "red_wool"
            if hsh(a, b, 791) < 0.7
            else "red_concrete"
        )
        if edge < 0.6:
            D[a, y - 1, b] = "stripped_bamboo_block"
            if 14 < r < 30:
                D[round(a), round(high - 38 + (r - 4) * 0.8), round(b)] = "stripped_bamboo_block"
    for y in range(-3, high + 6):
        for a, b in ROUND(2):
            D[a, y, b] = "stripped_dark_oak_wood" if y % 24 else "gold_block"
    for y in range(high - 40, high - 32):
        for a, b in ROUND(4):
            D[a, y, b] = "black_concrete"
    ball(D, 0, high + 5, 0, 2.6, 3, 2.6, "gold_block")
    return D


def toro():
    """A lantern of stone, with a real fire."""
    D = {}
    stone = mixed(
        801, ("stone_bricks", 0.3), ("andesite", 0.34), ("mossy_cobblestone", 0.18), ("stone", 0.18)
    )

    def slab(y1, y2, r1, r2, skin=stone, hollow=False):
        for y in range(y1, y2 + 1):
            r = r1 + (r2 - r1) * (y - y1) / max(1, y2 - y1)
            for a, b in ROUND(r * 1.16):
                six = max(abs(a), abs(a) * 0.5 + abs(b) * 0.866)
                if six <= r and (six > r - 2.4 or y in (y1, y2)):
                    D[a, y, b] = skin(a, y, b)

    slab(0, 6, 22, 21)
    slab(7, 10, 17, 14)
    slab(11, 46, 8, 7)
    slab(28, 31, 9, 9)
    slab(47, 52, 9, 19)
    slab(53, 56, 20, 20)
    box = lambda a, y, b: (
        "ochre_froglight"
        if 60 < y < 74 and min(abs((math.atan2(b, a) * 6 / math.tau) % 1 - 0.5), 1) < 0.26
        else stone(a, y, b)
    )
    slab(57, 77, 14, 14, box)
    slab(78, 82, 25, 27)
    slab(83, 94, 24, 9)
    for k in range(6):
        a = k * math.tau / 6 + math.pi / 6
        ball(D, 27 * math.cos(a), 84, 27 * math.sin(a), 2.6, 3.4, 2.6, stone)
    slab(95, 97, 8, 8)
    ball(D, 0, 103, 0, 6, 7, 6, stone)
    for c in [
        c
        for c in D
        if c[1] > 78
        and D[c] != "ochre_froglight"
        and hsh(c[0] // 2, c[2] // 2, 802) < 0.3
        and (c[0], c[1] + 1, c[2]) not in D
    ]:
        D[c] = "moss_block"
    return D


def mushroom(high, r, s):
    D = {}
    red = s % 3 != 2
    for y in range(-3, high + 1):
        w = r * 0.24 * (1.25 - 0.4 * min(1, (y + 3) / 20))
        for a, b in ROUND(w):
            if a * a + b * b > (w - 2) ** 2:
                D[a + round(3 * math.sin(y / 22 + s)), y, b] = (
                    "white_terracotta" if hsh(a + y, b, 811) < 0.2 else "white_wool"
                )
    x0 = round(3 * math.sin(high / 22 + s))
    for a, b in ROUND(r):
        far = math.hypot(a, b) / r
        y = high + round(r * 0.55 * (1 - far**2.3))
        dot = noise(a * 1.4 + 100 + 40 * s, b * 1.4 + 100, 6, 812) > 0.7
        for k in (0, -1, -2 if far > 0.7 else -1):
            D[x0 + a, y + k, b] = (
                ("white_wool" if dot else "red_concrete" if hsh(a, b, 813) < 0.7 else "red_wool")
                if red
                else ("brown_terracotta" if not dot else "brown_wool")
            )
        if far > 0.24:
            D[x0 + a, high - round(2 * (1 - far)), b] = (
                "ochre_froglight"
                if int(math.atan2(b, a) * r / 2.4) % 6 == 0
                else "white_terracotta"
                if int(math.atan2(b, a) * r / 2.4) % 2
                else "white_wool"
            )
    return D


def sunflower(high, r, s):
    """Its face to v > 0, a little up."""
    D = {}
    for y in range(-3, high):
        for a, b in ROUND(2.4):
            D[a + round(4 * math.sin(y / 40 + s)), y, b - 3] = (
                GREEN[0] if hsh(a + y, b, 821) < 0.6 else GREEN[1]
            )
    x0 = round(4 * math.sin(high / 40 + s))
    for n, y in enumerate(range(24, high - 20, 26)):  # leaves
        side = 1 if n % 2 else -1
        for t in range(18):
            w = 6 * math.sin(math.pi * (t + 1) / 19)
            for p in range(-math.ceil(w), math.ceil(w) + 1):
                if abs(p) <= w:
                    D[
                        round(4 * math.sin(y / 40 + s)) + side * (2 + t),
                        y + round(5 * math.sin(t / 7)),
                        p - 3,
                    ] = "green_concrete" if p else "lime_concrete"
    for p in range(-r, r + 1):
        for k in range(-r, r + 1):
            far, a = math.hypot(p, k), math.atan2(k, p)
            if far > r:
                continue
            seed = r * 0.5
            lift = round(-k * 0.35)
            if far < seed:
                q = "brown_concrete" if (round(far + a * 3) + round(far - a * 3)) % 3 else "black_concrete"
                D[x0 + p, high + k, 1 + lift] = q if far > 2 else "ochre_froglight"
                D[x0 + p, high + k, lift] = D[x0 + p, high + k, lift - 1] = "green_concrete"
            elif (
                math.cos(a * 14) > -0.5 + 1.2 * (far - seed) / r
                or math.cos(a * 14 + 1.6) > 0.2 + (far - seed) / r
            ):
                D[x0 + p, high + k, lift + (far < r * 0.8)] = (
                    "yellow_concrete" if hsh(p, k, 822) < 0.6 else "yellow_wool"
                )
    return D


def hydrangea(high, r, s):
    D = {}
    a1, a2 = (
        ("light_blue_wool", "blue_wool"),
        ("pink_wool", "magenta_wool"),
        ("purple_wool", "light_blue_wool"),
    )[s % 3]
    for y in range(-3, high):
        for a, b in ROUND(2):
            D[a, y, b] = "green_concrete"
    for k in range(6):
        a = k * math.tau / 6
        for t in range(int(r * 1.5)):
            w = r * 0.4 * math.sin(math.pi * (t + 1) / (r * 1.5 + 1))
            for p in range(-math.ceil(w), math.ceil(w) + 1):
                if abs(p) <= w:
                    D[
                        round(t * math.cos(a) - p * math.sin(a)),
                        high - 4 - round(t * t / r / 4),
                        round(t * math.sin(a) + p * math.cos(a)),
                    ] = "green_wool" if p else "lime_concrete"
    bloom = lambda x, y, z: (
        "white_wool"
        if (x + 2 * z + y) % 5 == 0
        else a1
        if noise(x + 100, z + y + 100, 5, 831 + s) < 0.55
        else a2
    )
    dome(D, 0, high + r * 0.5, 0, r, r * 0.8, r, bloom, 1.6)
    return D


# ---------------------------------------------------------------------- its picnic
def dango():
    D = {}
    for n, skin in enumerate(
        (
            mixed(841, ("lime_wool", 0.6), ("lime_terracotta", 0.4)),
            SHELL,
            mixed(842, ("pink_wool", 0.6), ("pink_concrete", 0.4)),
        )
    ):
        dome(D, 0, 28 + 21 * n, 0, 12, 11.4, 12, skin)
        ball(D, -5, 34 + 21 * n, 8, 2.4, 1.6, 1.6, "white_concrete")
    for y in range(-3, 92):
        for a, b in ROUND(1.6):
            D[a, y, b] = "stripped_bamboo_block"
    return D


def onigiri():
    D = {}
    for y in range(44):
        w = 25 * (1 - (y / 47) ** 1.5) + 2
        for a in range(-math.ceil(w), math.ceil(w) + 1):
            for b in range(-8, 9):
                round_ = max(0, abs(a) - w + 4) ** 2 + max(0, abs(b) - 5) ** 2 + max(0, 3 - y) ** 2
                if round_ <= 16 and (abs(b) > 5 or abs(a) > w - 3 or y < 2 or y > 40):
                    nori = abs(a) < 11 and y < 25
                    D[a, y, b] = (
                        ("black_concrete" if hsh(a, y, 851) < 0.8 else "green_terracotta")
                        if nori
                        else "white_wool"
                        if hsh(a + y, b, 852) < 0.6
                        else "snow_block"
                    )
    for s in (-1, 1):  # it is happy to be eaten
        ball(D, s * 6, 30, 8, 1.4, 2, 1, "black_concrete")
        ball(D, s * 10, 27, 8, 1.8, 1, 1, "pink_concrete")
    for a in range(-2, 3):
        D[a, 27 - (abs(a) < 2), 9] = "black_concrete"
    return D


def teacup():
    D = {}
    for y in range(27):
        r = 13 + 4 * min(1, y / 8)
        for a, b in ROUND(r):
            if a * a + b * b > (r - 2) ** 2 or y < 2:
                D[a, y, b] = (
                    "cyan_terracotta"
                    if hsh(a + y, b, 861) < 0.4
                    else "cyan_concrete"
                    if y < 20
                    else "white_terracotta"
                )
            elif y == 21:
                D[a, y, b] = "lime_concrete" if noise(a + 90, b + 90, 5, 862) < 0.6 else "lime_terracotta"
    for y in range(22, 30):  # the stem that brings luck
        D[4, y, 3] = "stripped_birch_wood"
    for n in range(3):
        for k in range(30):
            for p, q in ROUND(2 * (1 - k / 34)):
                D.setdefault(
                    (
                        round(4 * math.sin(k / 4 + 2 * n)) + 4 * n - 4 + p,
                        23 + k,
                        round(3 * math.cos(k / 5 + n)) + q,
                    ),
                    "white_stained_glass",
                )
    return D


def daruma():
    D = {}

    def skin(x, y, z):
        if z > 6 and (x / 11) ** 2 + ((y - 24) / 9) ** 2 < 1:
            for s in (-1, 1):
                d = math.hypot(x - s * 5, y - 25)
                if d < 3.4:
                    return (
                        "black_concrete" if d < 1.6 and s > 0 else "white_concrete"
                    )  # one eye: a wish is waiting
                if abs(y - 30 + abs(x - s * 6) * 0.4) < 1 and abs(x) > 1:
                    return "black_concrete"
            return "black_concrete" if y < 18 and abs(x) < 6 and (x + y) % 2 == 0 else "white_terracotta"
        if z > 4 and (abs(abs(x) - 9 + (y - 9) * 0.3) < 1.2 or abs(x) < 1.2) and 4 < y < 14:
            return "gold_block"
        return "red_concrete" if hsh(x + y, z, 871) < 0.7 else "red_wool"

    dome(D, 0, 18, 0, 17, 19, 16, skin)
    return D


def temari():
    D = {}

    def skin(x, y, z):
        a, up = math.atan2(z, x), math.asin(max(-1, min(1, (y - 15) / 15.5)))
        star = abs(math.sin(4 * a)) * 0.9
        if abs(up) < 0.12:
            return "gold_block"
        if abs(up) > star + 0.3:
            return "magenta_wool" if up > 0 else "light_blue_wool"
        if abs(up) > star + 0.12:
            return "white_wool"
        return "purple_wool" if int(a * 8 / math.tau * 2) % 2 else "red_wool"

    dome(D, 0, 15, 0, 15, 15, 15, skin)
    return D


def cloth(B, top, x0, z0, half):
    """The cloth on the grass, red and white."""
    for a in range(-half, half + 1):
        for b in range(-half, half + 1):
            x, z = x0 + a, z0 + b
            y = top.get((x, z))
            if y is None:
                continue
            for k in range(GROUND - 3, y + 9):
                B.pop((x, k, z), None)
            fold = round(1.5 * noise(x + 100, z + 100, 16, 881))
            edge = max(abs(a), abs(b)) > half - 3
            B[x, GROUND + fold, z] = "white_wool" if edge or (a // 6 + b // 6) % 2 else "red_wool"
            B[x, GROUND + fold - 1, z] = B[x, GROUND + fold - 2, z] = "dirt"
            top[x, z] = GROUND + fold


# ---------------------------------------------------------------------- the small people of the garden
def butterfly(size, colours):
    """Its wings half raised; flies to v > 0."""
    D = {}
    main, edge, dots = colours
    for side in (-1, 1):
        for u in range(1, size + 1):
            for v in range(-size, size + 1):
                t = u / size
                upper = -0.1 * size + 0.25 * u <= v <= 0.35 * size + 0.55 * size * t**0.6 * (1.25 - t) * 1.4
                lower = (
                    -0.75 * size * math.sin(math.pi * min(1, t * 1.25)) <= v < -0.1 * size + 0.25 * u
                    and t < 0.8
                )
                if not (upper or lower):
                    continue
                here = lambda p, q: (
                    0 < p <= size
                    and (
                        -0.1 * size + 0.25 * p
                        <= q
                        <= 0.35 * size + 0.55 * size * (p / size) ** 0.6 * (1.25 - p / size) * 1.4
                        or (
                            -0.75 * size * math.sin(math.pi * min(1, p / size * 1.25))
                            <= q
                            < -0.1 * size + 0.25 * p
                            and p / size < 0.8
                        )
                    )
                )
                rim = not all(here(u + a, v + b) for a, b in ((1, 0), (0, 1), (0, -1)))
                spot = (
                    math.hypot(u - size * 0.55, v - size * 0.4) < size * 0.14
                    or math.hypot(u - size * 0.4, v + size * 0.3) < size * 0.11
                )
                D[side * u, round(u * 0.55), v] = edge if rim else dots if spot else main
    body(
        D,
        bend([(0, 0, -size * 0.5, 0.8), (0, 0, 0, 1.4), (0, 0.5, size * 0.4, 1.6)]),
        lambda c, t, up: "black_concrete",
    )
    for s in (-1, 1):
        for t in range(size // 2):
            D[s * (1 + t // 2), 1 + t // 2, round(size * 0.4) + t] = "black_concrete"
    return D


def dragonfly(colour):
    D = {}
    body(
        D,
        bend([(0, 0, -22, 0.9), (0, 0, -4, 1.1), (0, 0, 0, 2.2), (0, 0, 5, 2.2)]),
        lambda c, t, up: "black_concrete" if c[2] % 5 == 0 and c[2] < -3 else colour,
    )
    for s in (-1, 1):
        ball(D, s * 2, 1, 8, 2, 2, 2, "verdant_froglight")
        for wing in (0, 1):
            for t in range(20):
                w = 1.2 + 1.6 * math.sin(math.pi * min(1, (t + 2) / 21))
                for p in range(-2, 3):
                    if abs(p) <= w:
                        D[s * (2 + t), 2 + t // 7, 4 - 5 * wing + p + (t // 6) * (1 - 2 * wing)] = (
                            "red_concrete"
                            if t == 17 and p > 0
                            else "light_blue_stained_glass"
                            if (t + p) % 4
                            else "white_stained_glass"
                        )
    return D


def bee():
    D = {}
    ball(
        D,
        0,
        0,
        0,
        5,
        5,
        7,
        lambda x, y, z: (
            "black_concrete"
            if z % 5 in (0, 1)
            else "yellow_concrete"
            if hsh(x, y + z, 891) < 0.6
            else "yellow_wool"
        ),
    )
    ball(D, 0, 0, 8, 3.4, 3.4, 3, "black_concrete")
    for s in (-1, 1):
        D[s * 2, 1, 11] = D[s * 3, 1, 10] = "white_concrete"
        for a, b in ROUND(5):
            if a * a / 25 + b * b / 9 <= 1:
                D[s * (5 + a), 6 + abs(a + 5) // 4, b] = "white_stained_glass"
        for t in range(4):
            D[s * (1 + t // 2), 3 + t, 9 + t // 2] = "black_concrete"
    return D


def ladybird():
    D = {}
    dome(
        D,
        0,
        0,
        0,
        7,
        6,
        8,
        lambda x, y, z: (
            "black_concrete"
            if x == 0 or z > 5 or noise(abs(x) * 2 + 50, z * 2 + 50, 5, 901) > 0.66
            else "red_concrete"
        ),
        2,
        lambda x, y, z: y >= 0,
    )
    ball(D, 0, 2, 8, 3.4, 3, 3, "black_concrete")
    for s in (-1, 1):
        D[s * 3, 3, 10] = D[s * 3, 4, 9] = "white_concrete"
        for z in (-4, 0, 4):
            D[s * 7, 0, z] = D[s * 8, -1, z] = "black_concrete"
    return D


def snail():
    D = {}
    skin = mixed(911, ("packed_mud", 0.6), ("mud_bricks", 0.2), ("white_terracotta", 0.2))
    body(
        D,
        bend([(0, 2, -26, 1.5), (0, 4, -12, 5), (0, 5, 8, 6), (0, 9, 20, 5), (0, 17, 26, 5)], 1),
        lambda c, t, up: skin(*c),
    )
    for s in (-1, 1):
        body(D, bend([(s * 2, 20, 28, 1.2), (s * 5, 30, 32, 1)]), lambda c, t, up: "packed_mud")
        ball(D, s * 5, 31, 32, 1.8, 1.8, 1.8, "black_concrete")
    for p in range(-17, 18):
        for k in range(-17, 18):
            r, a = math.hypot(p, k), math.atan2(k, p)
            if r <= 17:
                w = round(8.5 * math.sqrt(max(0, 1 - (r / 18.5) ** 2)))
                line = (r / 5.2 + a / math.tau) % 1
                for q in range(-w, w + 1):
                    if abs(q) > w - 2 or r > 15:
                        D[q, 22 + k, -6 + p] = (
                            "brown_concrete"
                            if line < 0.22
                            else "orange_terracotta"
                            if line < 0.6
                            else "yellow_terracotta"
                        )
    return D


def frog():
    D = {}
    green = mixed(921, ("lime_concrete", 0.5), ("lime_wool", 0.3), ("green_concrete", 0.2))
    dome(
        D,
        0,
        10,
        0,
        13,
        11,
        14,
        lambda x, y, z: "white_wool" if z > 4 and y < 11 else green(x, y, z),
        2.2,
        lambda x, y, z: y >= 0,
    )
    for s in (-1, 1):
        ball(D, s * 7, 20, 7, 4, 4, 4, green)
        ball(D, s * 7.6, 21, 9.4, 2.6, 2.6, 2.4, "yellow_concrete")
        for k in (-1, 0, 1):
            D[round(s * 7.6) + k, 21, 12] = "black_concrete"
        ball(D, s * 13, 6, -5, 5, 7, 9, green, lambda x, y, z: y >= 0)
        ball(D, s * 10, 1, 13, 4, 1.4, 4, green, lambda x, y, z: y >= 0)
    for a in range(-9, 10):
        for z in range(16, 4, -1):
            y = 13 - round(1.6 * math.cos(a / 9 * 1.5))
            if (a, y, z) in D:
                D[a, y, z] = "black_concrete"
                break
    return D


def carp():
    D = {}
    white = mixed(931, ("white_concrete", 1.0))
    line = bend(
        [
            (4 * math.sin(t / 7), 0, 18 - t, 0.8 + 4.4 * math.sin(math.pi * min(1, (t + 4) / 40) ** 0.7))
            for t in range(0, 37, 3)
        ],
        1,
    )
    body(
        D,
        line,
        lambda c, t, up: (
            ("orange_concrete" if noise(c[0] + 60, c[2] + 60, 9, 932) > 0.55 else white(*c))
            if up > -0.2
            else "white_concrete"
        ),
    )
    for t in range(9):
        for w in range(-t, t + 1):
            D[round(4 * math.sin(37 / 7)) + w, 0, -18 - t] = (
                "orange_concrete" if abs(w) > t // 2 else "white_concrete"
            )
    return D


def fluff(B, sky, count=110):
    """Seeds of dandelion that fly with the riders."""
    put = 0
    for i in range(count):
        k = int(hsh(i, 1, 941) * (len(sky.way) - 20))
        x, y, z = map(
            round, sky.beside(k, (15 + 26 * hsh(i, 2, 941)) * (1 if i % 2 else -1), 34 * hsh(i, 3, 941) - 12)
        )
        cells = {(0, -k, 0): "stripped_birch_wood" for k in range(1, 6)} | {
            (0, -6, 0): "brown_concrete",
            (0, 0, 0): "white_wool",
        }
        cells |= {
            (a, 1, b): "white_stained_glass"
            for a, b in ROUND(3)
            if (a * b == 0 or abs(a) == abs(b)) and (a or b)
        }
        if y < 292 and not any(
            (x + a, y + k, z + b) in B or (x + a, y + k, z + b) in sky.wide for a, k, b in cells
        ):
            B.update({(x + a, y + k, z + b): v for (a, k, b), v in cells.items()})
            put += 1
    return put


def hedge(B, top, sky):
    """Bamboo around the garden: nobody sees where it ends."""
    n = 0
    for i in range(150):
        a, r = i * math.tau / 150 + 0.03 * hsh(i, 1, 951), EDGE - 20 + 9 * hsh(i, 2, 951)
        x, z = round(r * math.cos(a)), round(r * math.sin(a))
        y = top.get((x, z))
        high = int(
            70 + 110 * noise(math.cos(a) * 60 + 100, math.sin(a) * 60 + 100, 18, 952) + 30 * hsh(i, 3, 951)
        )
        w = 2.3 + hsh(i, 4, 951)
        if y is None or any(
            (x + p, k, z + q) in sky.wide for p in (-4, 4) for q in (-4, 4) for k in range(y, y + high, 5)
        ):
            continue
        old = i % 5 == 0
        for k in range(-2, high):
            node = k % 17 == 0
            for p, q in ROUND(w + (0.6 if node else 0)):
                if p * p + q * q > (w - 1.4) ** 2:
                    B[x + p, y + k, z + q] = (
                        "lime_concrete" if node else ("yellow_terracotta" if old else GREEN[(i + p) % 2])
                    )
            if node and k > 30:
                for m in range(3):
                    t = m * 2.1 + k
                    for d in range(16):
                        for e in range(-1, 2):
                            if abs(e) <= 1.6 * math.sin(math.pi * (d + 1) / 17):
                                c = (
                                    round(x + (3 + d) * math.cos(t) - e * math.sin(t)),
                                    y + k + 3 - d * d // 22,
                                    round(z + (3 + d) * math.sin(t) + e * math.cos(t)),
                                )
                                if c not in sky.wide and max(abs(c[0]), abs(c[2])) < 236:
                                    B.setdefault(c, GREEN[(m + i) % 6])
        n += 1
    return n


def geant(g):
    sky = Sky(WAY)
    sky.beds(lambda *a: 0)
    low = {}
    for x, y, z in sky.wide:
        low[x, z] = min(y, low.get((x, z), 999))
    B, top = land(sky)
    taken = [(*POT, 54), (POND[0], POND[1], POND[2] + 6)]
    held = []

    def put(D, x, z, yaw=None, y=None, room=None, to=None):
        """Something of the giant's; it looks to the way unless told."""
        far = max(math.hypot(a, b) for a, _, b in D)
        if yaw is None:
            k = sky.bed.get((x, z), (0, 0, 0))[2] - 26
            a, _, b = to or sky.way[max(0, k)]
            yaw = math.degrees(math.atan2(-(a - x), b - z))
        y = top.get((x, z), GROUND) + 1 if y is None else y
        if not sky.free(D, x, y, z, 3):
            held.append((x, z))
        stand(B, D, x, y, z, yaw, sky.wide)
        taken.append((x, z, room or far * 0.8))

    pot = teapot(B, sky)
    taken.append((*pot, 44))
    put(cat(), -112, -8, 62, GROUND, 52)
    put(umbrella(), 166, -84, 0, GROUND, 8)
    put(toro(), -62, -104, 0, GROUND, 24)
    x0, z0 = 56, -118  # the picnic, inside the last bend
    cloth(B, top, x0, z0, 42)
    for D, a, b in (
        (onigiri(), -2, -14),
        (dango(), -26, 16),
        (teacup(), 20, 14),
        (daruma(), -30, -22),
        (temari(), 6, 28),
    ):
        put(D, x0 + a, z0 + b, y=GROUND + 1)
    taken.append((x0, z0, 58))
    for n, (x, z, h, r) in enumerate(
        (
            (-150, -58, 66, 21),
            (-128, -88, 44, 15),
            (-197, -117, 80, 20),
            (-86, -186, 58, 19),
            (-22, -152, 46, 16),
            (-140, -168, 70, 20),
            (-112, -110, 30, 10),
            (33, -210, 52, 14),
        )
    ):
        put(mushroom(h, r, n), x, z, 0)
    for n, (x, z, h) in enumerate(
        (
            (112, 34, 128),
            (96, 64, 148),
            (122, 84, 116),
            (186, 62, 150),
            (188, 20, 128),
            (84, 98, 122),
            (150, 136, 120),
        )
    ):
        put(sunflower(h, 19 + n % 3, n), x, z, room=10)
    for n, (x, z, h) in enumerate(
        (
            (190, -28, 96),
            (174, 104, 84),
            (112, 168, 88),
            (-196, 100, 74),
            (-206, -4, 58),
            (-120, 96, 62),
            (-90, 84, 44),
            (-92, 128, 52),
            (-60, 100, 48),
        )
    ):
        put(hydrangea(h, 17 + 3 * (n % 3), n), x, z, 0, room=14)
    put(snail(), -150, 44, 160)
    put(snail(), 30, -156, 60)
    # the pond
    x0, z0, _ = POND
    for i, (a, b, r) in enumerate(((-16, 10, 9), (14, -16, 8), (20, 14, 10), (-20, -14, 7))):
        lotus(B, x0 + a, z0 + b, GROUND - 1, r, i, sky.wide)
    for i, (a, b, r) in enumerate(
        ((-2, 22, 9), (2, -2, 8), (-8, -26, 7), (28, -2, 7), (-28, 0, 8), (6, 30, 5))
    ):
        pads(B, x0 + a, z0 + b, GROUND - 1, r, i * 1.3)
    stand(B, frog(), x0 - 2, GROUND, z0 + 22, 200, sky.wide)
    for i, (a, b) in enumerate(((-12, -4), (12, 4), (4, -28), (30, 16))):
        for (u, k, v), b_ in carp().items():
            t = i * 1.9
            c = (
                round(x0 + a + u * math.cos(t) - v * math.sin(t)),
                GROUND - 1 + min(k, 1),
                round(z0 + b + u * math.sin(t) + v * math.cos(t)),
            )
            if k >= 0 and B.get(c) in (None, "water"):
                B[c] = b_
    bonsai(B, sky)
    nest(B, sky)
    keep = lambda x, z, more=0: all(math.dist((x, z), t[:2]) > t[2] + more for t in taken)
    culms = hedge(B, top, sky)
    small_things(B, top, sky, keep)
    blades = meadow(B, top, sky, low, keep)
    flying = 0
    wings = (
        ("orange_concrete", "black_concrete", "yellow_concrete"),
        ("light_blue_concrete", "blue_concrete", "white_concrete"),
        ("magenta_concrete", "purple_concrete", "pink_concrete"),
        ("yellow_concrete", "orange_concrete", "white_concrete"),
        ("white_concrete", "light_gray_concrete", "black_concrete"),
    )
    first = next(i for i, p in enumerate(sky.way) if p[1] < 104)
    for i, k in enumerate(range(50, len(sky.way) - 60, 38)):
        kind = i % 5
        D = (
            dragonfly(("red_concrete", "blue_concrete")[i // 5 % 2])
            if kind == 1
            else bee()
            if kind == 3
            else butterfly(13 + 3 * (i % 3), wings[i // 2 % 5])
        )
        for far, up in ((24, 4), (30, 10), (24, 16), (34, -4), (40, 6)):
            x, y, z = sky.beside(k, far if i % 2 or k > first else -far, up)
            cells = [
                (round(x) + a, round(y) + b, round(z) + c)
                for a in (-15, -8, 0, 8, 15)
                for b in (0, 6)
                for c in (-15, -8, 0, 8, 15)
            ]
            if (
                y < 284
                and not any(c in B for c in cells)
                and sky.free(D, x, y, z, 3)
                and max(abs(x), abs(z)) < 215
            ):
                stand(B, D, x, y, z, sky.yaw(k), sky.wide)
                flying += 1
                break
    bugs = 0
    for i in range(40):
        x, z = round(400 * hsh(i, 1, 961)) - 200, round(400 * hsh(i, 2, 961)) - 200
        if (
            top.get((x, z))
            and keep(x, z, 8)
            and shore(x, z) > 20
            and sky.free(ladybird(), x, top[x, z] + 1, z)
        ):
            stand(B, ladybird(), x, top[x, z] + 1, z, 360 * hsh(i, 3, 961), sky.wide)
            bugs += 1
    seeds = fluff(B, sky)
    mist(B, 58)
    for c in sky.clear:
        B.pop(c, None)
    stage(B, 232)
    hoops(B, sky.way, sky.at, WAY, "pink_concrete", "pearlescent_froglight")
    print(
        f"geant: {len(B)} blocks, {blades} blades of grass, {culms} bamboos, {flying} in the air, {bugs} ladybirds,"
        f" {seeds} seeds; cut by the way: {held}"
    )
    return opened(g, B, sky.way, sky.at, WAY, sky.clear, 72)
