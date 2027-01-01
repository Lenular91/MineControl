"""Elytra race, sixth map: the kingdom of Yomi, where the dead of the old tales go.

One lap: from the gate of the living under a broken red moon, down over the mountain of needles and the lake of blood,
through the mouth of a lantern that laughs, along the river of souls and before Enma, the judge; then between the ribs
of a skeleton as large as a castle: its last breath throws the riders back to the sky. Drawn around (0, 0), with
relief.py.
"""

import math

from jeux.elytres.merveilles import lotus
from outils.dessin import decor
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, isle, paste, pavilion, tree
from outils.dessin.plane import angle, great_gate, hoops, opened, stage
from outils.dessin.relief import ROUND, Sky, course, mist, shore, skin, smooth
from outils.dessin.sculpte import ball, bend, body, stand

PLACES = [
    (30, 281, -65, 0),
    (86, 0, -56, 1),
    (130, 0, -20, 0),
    (150, 0, 38, 2),
    (118, 0, 88, 1),
    (64, 0, 112, 2),
    (28, 0, 158, 0),
    (-24, 0, 186, 1),
    (-80, 0, 168, 2),
    (-106, 0, 116, 1),
    (-152, 0, 90, 2),
    (-192, 0, 46, 0),
    (-184, 0, -12, 1),
    (-144, 0, -52, 2),
    (-154, 0, -106, 1),
    (-112, 0, -154, 2),
    (-54, 0, -176, 0),
    (0, 0, -160, 1),
    (48, 0, -132, 2),
    (102, 0, -144, 0),
    (146, 0, -116, 1),
    (150, 0, -62, 2),
    (112, 0, -24, 0),
    (58, 0, -8, 0),
    (0, 0, 0, 4),
    (0, 146, 0, 4),
    (0, 184, 0, 4),
    (0, 222, 0, 4),
    (0, 257, 0, 4),
    (0, 274, 0, 5),
    (5, 289, -23, 0),
    (30, 285, -65, 1),
]
WAY = course(PLACES, 101)
FLOOR = 74
LAKE = (166, -4, 46)  # the lake of blood
NEEDLES = (196, 74)  # the mountain of needles
JUDGE = (-60, 66)  # where Enma sits
END = 234
decor.KINDS |= {
    "mort": ("pale_oak_wood", (("pale_oak_leaves", 0.5), ("cobweb", 0.1)), "crying_obsidian"),
    "sang": ("crimson_hyphae", (("nether_wart_block", 0.8), ("red_wool", 0.2)), "shroomlight"),
}
BONE = lambda x, y, z: pick(
    noise(x * 1.7 + 90, z * 1.7 + y + 300, 4, 1001) * 0.7 + 0.3 * hsh(x + y, z, 1002),
    ("bone_block", 0.4),
    ("white_terracotta", 0.26),
    ("smooth_sandstone", 0.2),
    ("calcite", 0.14),
)


# ---------------------------------------------------------------------- the land
def inside(x, z):
    return min(shore(x, z, 250, 15), END - max(abs(x), abs(z)))


def heights(sky):
    top = {}
    for x in range(-END, END + 1):
        for z in range(-END, END + 1):
            left = inside(x, z)
            if left <= 0:
                continue
            d, way, _ = sky.bed.get((x, z), (60, 160, 0))
            h = FLOOR + 14 * noise(x + 300, z + 300, 40, 1011) - 5 + 4 * noise(x + 90, z + 90, 11, 1012)
            # mountains of black rock where the way does not go, and all around
            far = smooth((d - 24) / 34)
            ridge = 1 - abs(2 * noise(x + 500, z + 500, 46, 1013) - 1)
            h += far * (20 + 95 * ridge**2 * (0.5 + noise(x + 40, z + 700, 60, 1014)))
            h += (FLOOR - h) * smooth((62 - math.hypot(x, z)) / 24)
            h += (FLOOR + 2 - h) * smooth((50 - math.dist((x, z), JUDGE)) / 16)
            a = math.dist((x, z), LAKE[:2])
            h += (FLOOR - 5 - h) * smooth((LAKE[2] + 10 - a) / 14)
            if left < 20:
                h += (FLOOR - 8 - h) * (1 - smooth(left / 20)) * 0.8
            top[x, z] = math.floor(min(h, way - 14 if d < 26 else 999))
    return top


def paint(x, y, z, depth, steep):
    q = noise(x + 60, z + 60, 13, 1021) * 0.75 + 0.25 * hsh(x, z, 1022)
    if depth == 0 and steep < 4:
        return pick(
            q, ("soul_soil", 0.3), ("crimson_nylium", 0.34), ("blackstone", 0.12), ("soul_sand", 0.24)
        )
    vein = abs(noise(x + 400, z + y * 1.4 + 400, 15, 1023) - 0.5)
    if vein < 0.016 and depth > 1:
        return "magma_block"
    return pick(
        noise(x + y + 100, z + y * 2 + 100, 7, 1024),
        ("blackstone", 0.34),
        ("basalt", 0.22),
        ("netherrack", 0.16),
        ("deepslate", 0.28),
    )


def lake(B, top):
    """Blood, that shines from below."""
    x0, z0, r = LAKE
    y = FLOOR - 3
    for a, b in ROUND(r + 9):
        c = x0 + a, z0 + b
        if c in top and top[c] < y:
            for k in range(top[c] + 1, y):
                B[c[0], k, c[1]] = "red_nether_bricks"
            wave = noise(a + 100, b + 100, 7, 1031)
            B[c[0], y, c[1]] = "red_stained_glass" if wave < 0.6 else "red_concrete"
            B[c[0], y - 1, c[1]] = "shroomlight" if hsh(a, b, 1032) < 0.04 else "red_concrete"
            top[c] = y
    for i in range(16):  # hands that ask for help
        a, d = i * 2.4, r * math.sqrt(hsh(i, 1, 1033)) * 0.9
        stand(
            B,
            hand(9 + int(9 * hsh(i, 2, 1033))),
            x0 + d * math.cos(a),
            y - 3,
            z0 + d * math.sin(a),
            360 * hsh(i, 3, 1033),
        )


def souls(B, top, sky):
    """The river of souls under the way, from the lake to the ribs: blue light, black stones, small lanterns."""
    n = len(sky.way)
    bed = {}
    for i in range(round(n * 0.27), n):
        x, y, z = sky.way[i]
        if math.hypot(x, z) < 24:
            break
        w = 6 + 3 * noise(i / 2, 3, 21, 1041)
        for a, b in ROUND(w):
            c = round(x) + a, round(z) + b
            if c in top:
                bed[c] = min(bed.get(c, 9), math.hypot(a, b) / w)
    for (x, z), t in bed.items():
        y = FLOOR - 4
        for k in range(y - 2, top[x, z] + 14):
            B.pop((x, k, z), None)
        shine = noise(x * 1.3 + 100, z * 1.3 + 100, 6, 1042)
        if t < 0.82:
            B[x, y, z] = (
                "light_blue_stained_glass"
                if shine < 0.6
                else "cyan_stained_glass"
                if shine < 0.8
                else "white_stained_glass"
            )
            B[x, y - 1, z] = (
                "sea_lantern"
                if hsh(x, z, 1043) < 0.1
                else "cyan_concrete"
                if shine < 0.5
                else "light_blue_concrete"
            )
        else:
            B[x, y, z] = B[x, y - 1, z] = "polished_blackstone"
        top[x, z] = y
    for (x, z), t in bed.items():  # its banks hold the land
        for a, b in decor.AROUND:
            c = x + a, z + b
            if c not in bed and c in top:
                for k in range(FLOOR - 6, top[c] + 1):
                    B.setdefault(
                        (c[0], k, c[1]), "blackstone" if hsh(c[0] + k, c[1], 1044) < 0.6 else "basalt"
                    )
    for (x, z), t in bed.items():
        if t < 0.7 and hsh(x, z, 1045) < 0.012:
            B[x, FLOOR - 3, z] = "ochre_froglight"
            B[x, FLOOR - 2, z] = "white_stained_glass" if hsh(z, x, 1045) < 0.6 else "orange_stained_glass"
    return set(bed)


# ---------------------------------------------------------------------- bones
def hand(high):
    """An arm of bones out of the ground."""
    D = {}
    r = high / 9
    body(D, bend([(0, -4, 0, r), (0, high * 0.6, r, r * 0.8)]), lambda c, t, up: BONE(*c))
    ball(D, 0, high * 0.68, r, r * 2, r * 2, r * 1.1, BONE)
    for n in range(-2, 3):
        x = n * r * 0.95
        body(
            D,
            bend(
                [
                    (x, high * 0.74, r, r * 0.45),
                    (x * 1.5, high * (0.96 - 0.03 * abs(n)), r * 0.6, r * 0.42),
                    (x * 1.6, high * (1.02 - 0.05 * abs(n)), r * 2.6, r * 0.4),
                ]
            ),
            lambda c, t, up: BONE(*c),
        )
    return D


def skeleton(B, sky):
    """The great skeleton, half out of the ground: one enters between its ribs and leaves before its face."""
    D = {}
    put = lambda line: body(D, line, lambda c, t, up: BONE(*c))
    back = lambda y: 22 + 5 * math.sin((y - 70) / 60)  # z of its spine
    for n, y in enumerate(range(66, 226, 8)):
        z = back(y)
        ball(D, 0, y, z, 5.4, 3.3, 4.6, BONE)
        ball(D, 0, y, z + 5, 1.6, 2.2, 3.6, BONE)
        for s in (-1, 1):
            ball(D, s * 6, y, z + 1, 2.6, 1.3, 1.6, BONE)
    for n, y in enumerate(range(92, 206, 16)):  # ribs: open in front where the riders come in
        grow = 1 - abs(y - 150) / 190
        rx, rz = 27 * grow, 23 * grow
        z0 = back(y)
        for s in (-1, 1):
            line = []
            for t in range(0, 29):
                a = math.radians(t * 5.6)
                line.append(
                    (
                        s * rx * math.sin(a),
                        y - 9 * math.sin(a * 0.9) - 0.08 * t,
                        z0 - rz + rz * math.cos(a),
                        2.7 - 0.045 * t,
                    )
                )
            put(bend(line, 1))
    for y in range(128, 200, 2):  # breastbone
        z = back(y) - 2 * 23 * (1 - abs(y - 150) / 190)
        ball(D, 0, y - 8, z + 0.4, 2.6, 1.6, 1.5, BONE)
    for s in (-1, 1):  # shoulders and arms, whose hands hold the ground
        put(bend([(0, 212, back(212) - 4, 3), (s * 20, 216, 6, 3.4), (s * 38, 212, 12, 5)], 1))
        put(bend([(s * 26, 214, 24, 3), (s * 30, 196, 30, 5), (s * 22, 180, 32, 4), (s * 14, 186, 31, 2)], 1))
    # one hand holds the ground; the other, open, reaches for those who fly away
    put(bend([(-39, 210, 12, 5.4), (-48, 176, 18, 4), (-54, 142, 20, 4.8)], 1))
    put(bend([(-54, 142, 20, 4.8), (-57, 112, 4, 3.4), (-55, 84, -10, 3.6)], 1))
    put(bend([(-57, 140, 22, 3), (-61, 112, 8, 2.4), (-59, 84, -8, 2.6)], 1))
    for n in range(5):
        u = -46 - 5 * n
        put(
            bend(
                [(-56, 82, -10, 3), (u, 80, -20, 1.9), (u - n + 2, 82, -30, 1.7), (u - n + 2, 74, -37, 1.4)],
                1,
            )
        )
    put(bend([(39, 210, 12, 5.4), (56, 190, 22, 4), (72, 176, 26, 4.8)], 1))
    put(bend([(72, 176, 26, 4.8), (80, 204, 18, 3.4), (84, 230, 10, 3.6)], 1))
    put(bend([(75, 176, 28, 3), (84, 204, 22, 2.4), (88, 230, 13, 2.6)], 1))
    ball(D, 86, 236, 9, 7, 6, 3.4, BONE)
    for n in range(-2, 3):
        u = 86 + 4.4 * n
        put(
            bend(
                [(u, 239, 9, 2), (u + 2.4 * n, 250 - abs(n), 6, 1.8), (u + 3 * n, 260 - 2 * abs(n), -1, 1.5)],
                1,
            )
        )
    # its head, bent over the riders who leave
    x, y, z = 0, 240, 30
    for p in range(-22, 23):
        for k in range(-20, 25):
            for q in range(-23, 24):
                far = math.sqrt((p / 20) ** 2 + ((k - 3) / 20) ** 2 + (q / 22) ** 2)
                if not 0.88 < far < 1.02 or k < -14:
                    continue
                eye = q < 0 and math.hypot(abs(p) - 8, (k + 1) * 1.1) < 5.4
                nose = q < 0 and abs(p) < 1 + (-3 - k) * 0.5 and -10 < k < -3
                if not eye and not nose:
                    D[x + p, y + k, z + q] = BONE(p, k, q)
    for s in (-1, 1):  # its eyes: two cold fires
        ball(D, s * 8, y - 1, z - 11, 3, 3, 2, "sea_lantern")
        ball(D, s * 8, y - 1, z - 12.6, 1.4, 1.4, 1, "light_blue_concrete")
        ball(D, s * 15, y - 9, z - 12, 3, 2.4, 6, BONE)
        put(
            bend(
                [
                    (s * 16, y - 8, z - 2, 2.6),
                    (s * 15, y - 21, z - 4, 2.8),
                    (s * 11, y - 26, z - 15, 2.6),
                    (0, y - 27, z - 19, 2.8),
                ],
                1,
            )
        )  # jaw
    for p in range(-11, 12):  # teeth
        a = p / 11 * 1.05
        c = 13 * math.sin(a), z - 19 * math.cos(a * 0.8)
        if p % 2:
            for k in range(4):
                D[round(c[0]), y - 14 - k, round(c[1])] = D[round(c[0] * 0.95), y - 24 + k, round(c[1])] = (
                    "quartz_block"
                )
        else:
            D[round(c[0]), y - 14, round(c[1])] = BONE(p, 0, 0)
    n = 0
    for c, b in D.items():
        if c not in sky.wide:
            if (
                b != "sea_lantern"
                and c[1] < 200
                and noise(c[0] * 1.2 + 100, c[2] + c[1] + 200, 7, 1051) > 0.78
            ):
                b = "crimson_hyphae"
            B[c] = b
        else:
            n += 1
    for i in range(46):  # souls that go up with the riders
        a, y = i * 2.4, 88 + i * 3.7
        r = 14 + 3 * hsh(i, 1, 1052)
        c = round(r * math.cos(a)), round(y), round(r * math.sin(a))
        for k, b in enumerate(("sea_lantern", "light_blue_stained_glass", "white_stained_glass")):
            if (c[0], c[1] + k, c[2]) not in B and (c[0], c[1] + k, c[2]) not in sky.wide:
                B[c[0], c[1] + k, c[2]] = b
    return n


# ---------------------------------------------------------------------- those who live there
def enma():
    """The judge of the dead, behind his desk: 78 blocks high; looks to v > 0."""
    D = {}

    def robe(x, y, z):
        if abs(x) < 5 and z > 0:
            return "gold_block" if abs(x) == 4 else "black_concrete"
        wave = (y + 3 * math.sin(x / 4)) % 11
        return (
            "gold_block"
            if wave < 1 and hsh(x // 2, y, 1061) < 0.7
            else ("crimson_planks" if hsh(x, y + z, 1062) < 0.4 else "red_nether_bricks")
            if y % 7
            else "red_concrete"
        )

    face = lambda x, y, z: "red_concrete" if hsh(x + y, z, 1063) < 0.75 else "red_terracotta"
    ball(D, 0, 20, 0, 27, 27, 18, robe, lambda x, y, z: y >= 0)
    ball(D, 0, 10, 4, 33, 12, 20, robe, lambda x, y, z: y >= 0)
    for s in (-1, 1):
        body(
            D,
            bend([(s * 20, 36, 0, 9), (s * 32, 26, 8, 9), (s * 24, 21, 24, 8)], 1),
            lambda c, t, up: "gold_block" if 0.9 < t < 0.94 else robe(*c),
        )
        ball(D, s * 21, 21, 31, 4, 4, 4, face)
    ball(D, 0, 53, 2, 14, 14, 12, face)
    for p in range(-15, 16):  # hat: 王 in gold
        for q in range(-8, 13):
            for k in range(62, 74):
                if (p / (13 + (k - 62) * 0.35)) ** 2 + ((q - 2) / 10) ** 2 <= 1:
                    D[p, k, q] = "gold_block" if k in (62, 73) else "black_concrete"
    for k, row in enumerate(("#####", "..#..", "#####", "..#..", "#####")):
        for p, c in enumerate(row):
            if c == "#":
                D[p - 2, 70 - k, 12] = D[p - 2, 70 - k, 11] = "gold_block"
    for s in (-1, 1):
        body(
            D,
            bend([(s * 13, 66, 2, 1.6), (s * 24, 70, 2, 1.4), (s * 29, 66, 2, 1)]),
            lambda c, t, up: "gold_block",
        )
        ball(D, s * 5.5, 55, 12, 3.4, 2.6, 2, "white_concrete")
        ball(D, s * 5, 55, 13.6, 1.2, 1.4, 1, "shroomlight")
        for t in range(9):  # brows, whiskers and beard, black
            ball(D, s * (2 + t), 58 + t * 0.6, 13 - t * 0.3, 1.1, 1.1, 1.1, "black_concrete")
            ball(D, s * (2 + t * 1.2), 47 - t * 0.5, 14 - t * 0.2, 1.4, 1.2, 1.2, "black_concrete")
        ball(D, s * 13, 53, 3, 2.6, 5, 3, face)
        D[s * 3, 44, 14] = D[s * 3, 45, 14] = "quartz_block"
    ball(D, 0, 51, 14, 2.6, 2.4, 2.4, face)
    for p in range(-6, 7):
        D[p, 45 - (abs(p) > 4), 13] = D[p, 44, 13] = "black_concrete" if p % 3 else "quartz_block"
    for p in range(-10, 11):
        for k in range(18 - abs(p)):
            ball(D, p, 41 - k, 12 - k * 0.12, 0.6, 0.6, 1.4, "black_concrete")
    for p in range(-36, 37):  # his desk
        for q in range(27, 42):
            D[p, 16, q] = "dark_oak_planks"
            if abs(p) > 32 or q > 38:
                for k in range(16):
                    if k in (0, 15) or abs(p) % 9 == 0 or q == 40:
                        D[p, k, q] = (
                            "stripped_mangrove_wood" if abs(p) % 9 == 0 or k in (0, 15) else "crimson_planks"
                        )
    for p in range(-12, 13):  # the book of the dead, a brush, a mirror
        for q in range(29, 38):
            D[p, 17 + (abs(p) > 1) - (abs(p) > 10), q] = (
                "black_concrete" if abs(p) > 2 and q % 2 == 0 and abs(p) < 10 else "white_terracotta"
            )
    body(
        D,
        bend([(26, 18, 33, 1.2), (30, 40, 31, 1)]),
        lambda c, t, up: "white_wool" if t < 0.2 else "stripped_bamboo_block",
    )
    for p, k in ROUND(8):
        D[-27 + p, 28 + k, 36] = (
            "gold_block"
            if p * p + k * k > 40
            else "light_blue_concrete"
            if noise(p + 50, k + 50, 4, 1064) < 0.5
            else "sea_lantern"
        )
    for k in range(17, 21):
        D[-27, k, 36] = "gold_block"
    return D


def laugh(B, sky):
    """A paper lantern as large as a house, that laughs: one flies into its mouth, and out behind."""
    k = min(range(len(sky.way)), key=lambda i: math.dist(sky.way[i][::2], (-128, 102)))
    x, y, z = sky.way[k]
    D = {}
    R, H = 24, 30
    for q in range(-R, R + 1):
        for p in range(-R, R + 1):
            for h in range(-H, H + 1):
                r = math.hypot(p, q)
                w = R * math.sqrt(max(0, 1 - (h / (H + 5)) ** 2.4 if h > 0 else 1 - (-h / (H + 5)) ** 2.4))
                if not w - 1.7 < r <= w + 0.3:
                    continue
                c = p, h + 4, q
                D[c] = (
                    "gold_block"
                    if h % 9 == 0
                    else "ochre_froglight"
                    if hsh(p // 2, h + q // 2, 1071) < 0.09
                    else "orange_wool"
                    if (h % 9) < 5
                    else "yellow_wool"
                )
                if q > 0:
                    for s in (-1, 1):  # its eyes, one larger than the other
                        e = math.hypot(p - s * 10, h - 14) / (6.4 if s > 0 else 5)
                        if e < 1:
                            D[c] = "black_concrete" if e < 0.42 else "white_concrete"
                        elif e < 1.25:
                            D[c] = "red_concrete"
                        if abs(h - 23 - 0.4 * (abs(p) - 10)) < 1.4 and 4 < abs(p) < 17:
                            D[c] = "black_concrete"
                    if abs(h + 4) < 13 and abs(p) < 17 and math.hypot(p / 17, (h + 4) / 13) < 1:
                        D[c] = "red_nether_bricks"
    for h, r in ((H + 4, 14), (H + 5, 14), (H + 6, 12), (-H + 4, 13), (-H + 3, 13)):
        for a, b in ROUND(r):
            D[a, h, b] = "black_concrete" if a * a + b * b < (r - 1) ** 2 else "gold_block"
    for s in (-1, 1):  # teeth over and under the way
        for p in (3, 7, 11):
            for h in range(4):
                D[s * p, 14 - h, 25 - p // 4] = "quartz_block"
    for t in range(40):  # its tongue hangs out
        w = 7 - t / 9
        for p in range(-math.ceil(w), math.ceil(w) + 1):
            if abs(p) <= w:
                D[
                    p + round(2 * math.sin(t / 6)),
                    -11 - max(0, t - 9) + round(1.4 * math.sin(t / 3)),
                    14 + min(t, 16) + max(0, 4 - abs(t - 14)) // 2,
                ] = "pink_concrete" if p else "magenta_concrete"
    for n in range(7):  # flames under it
        a = n * math.tau / 7
        for t in range(9):
            for p, q in ROUND(2.4 - t / 4):
                D[round(9 * math.cos(a)) + p, -H + 1 - t, round(9 * math.sin(a)) + q] = (
                    "light_blue_stained_glass" if t > 2 else "sea_lantern"
                )
    yaw = angle(sky.way[k + 8], sky.way[k - 8])  # it looks to those who come
    stand(B, D, x, round(y), z, yaw, sky.clear)
    return x, z


def ghost_umbrella(s):
    """An old umbrella with one eye, one leg and a long tongue."""
    D = {}
    paper = ("purple_wool", "red_wool", "brown_wool")[s % 3]
    for k in range(26):
        r = 12 * (1 - (k / 26) ** 1.2) + 0.6
        for a, b in ROUND(r):
            if a * a + b * b > (r - 1.4) ** 2 or k == 0:
                rib = (
                    int(math.atan2(b, a) * 12 / math.tau * 2) % 2 == 0 and r > 3 and hsh(a, k + b, 1081) < 0.5
                )
                D[a, 12 + k, b] = "stripped_dark_oak_wood" if rib else "white_wool" if k in (6, 7) else paper
    ball(D, 0, 22, 8, 4.6, 4.6, 3, "white_concrete")
    ball(D, 0, 22, 10.6, 2, 2.4, 1.4, "shroomlight")
    ball(D, 0, 22, 11.8, 1, 1.2, 1, "black_concrete")
    for p in range(-5, 6):
        D[p, 15 + abs(p) // 3, 11 - abs(p) // 3] = "black_concrete"
    for t in range(12):
        for p in (-1, 0, 1):
            D[p, 14 - t // 2 - (t > 7) * (t - 7), 11 + min(t, 6)] = "pink_concrete"
    for k in range(12):
        for a, b in ROUND(1.4):
            D[a, k, b] = "white_terracotta" if k > 1 else "stripped_mangrove_wood"
    for a in range(-3, 4):
        for b in range(-2, 6):
            D[a, 0, b] = "stripped_mangrove_wood"
    return D


def oni(colour):
    """A guard with his club, 40 high."""
    D = {}
    flesh = lambda x, y, z: f"{colour}_concrete" if hsh(x + y, z, 1091) < 0.7 else f"{colour}_terracotta"
    for s in (-1, 1):
        body(
            D, bend([(s * 5, 0, 0, 3), (s * 6, 8, 1, 3.4), (s * 4, 15, 0, 4)], 1), lambda c, t, up: flesh(*c)
        )
        ball(D, s * 5, 0, 2, 3.4, 1.6, 4.4, flesh)
    ball(D, 0, 24, 0, 9.4, 9, 6.4, flesh)
    ball(
        D,
        0,
        15,
        0,
        8.4,
        4,
        6,
        lambda x, y, z: "black_concrete" if (x + y + z) % 5 == 0 else "yellow_concrete",
    )
    body(D, bend([(-10, 29, 0, 3.4), (-16, 22, 3, 3), (-12, 18, 9, 2.6)], 1), lambda c, t, up: flesh(*c))
    body(D, bend([(10, 29, 0, 3.4), (17, 30, 2, 3), (17, 38, 5, 2.6)], 1), lambda c, t, up: flesh(*c))
    body(
        D,
        bend([(17, 34, 5, 1.4), (16, 44, 3, 2.6), (13, 58, -2, 3.8)], 1),
        lambda c, t, up: (
            "iron_block"
            if hsh(c[0] * 3 + c[1], c[2] * 5, 1092) < 0.2 and t > 0.3
            else "gray_concrete"
            if t > 0.3
            else "stripped_dark_oak_wood"
        ),
    )
    ball(D, 0, 37, 2, 6.4, 6, 5.6, flesh)
    for s in (-1, 1):
        body(
            D,
            bend([(s * 3.4, 42, 3, 1.5), (s * 5, 48, 4, 0.6)]),
            lambda c, t, up: "gold_block" if t > 0.4 else "bone_block",
        )
        D[s * 2, 38, 8] = D[s * 3, 38, 7] = "shroomlight"
        for t in range(4):
            D[s * (1 + t), 40 + t // 2, 8 - t // 2] = "black_concrete"
        D[s * 3, 34, 7] = D[s * 3, 35, 7] = "quartz_block"
    for p in range(-3, 4):
        D[p, 33, 7] = "black_concrete"
    for a, b in ROUND(6):
        for k in (41, 42):
            if hsh(a, b + k, 1093) < 0.7 and b < 3:
                D[a, k, b + 1] = "black_wool"
    return D


def moon(B):
    """The red moon, cracked, a part of it already gone."""
    x0, y0, z0, r = -150, 246, -168, 30
    for p in range(-r - 8, r + 9):
        for k in range(-r - 8, r + 9):
            for q in range(-r - 8, r + 9):
                far = math.sqrt(p * p + k * k + q * q)
                a, b, c = p, k, q
                piece = p * 0.7 + k * 0.6 + q * 0.4 > 15 + 3 * noise(p + 90, k + q + 90, 8, 1101)
                if piece:  # the part that has come loose
                    a, b, c = p - 5, k - 5, q - 3
                    far = math.sqrt(a * a + b * b + c * c)
                if not r - 2.4 < far <= r:
                    if not (far <= r and abs(a * 0.7 + b * 0.6 + c * 0.4 - 15) < 1.6):
                        continue
                    B[x0 + p, y0 + k, z0 + q] = "shroomlight" if hsh(p + k, q, 1102) < 0.5 else "magma_block"
                    continue
                crack = abs(noise(a * 1.3 + 200, b * 1.3 + c + 200, 14, 1103) - 0.5)
                sea = noise(a + 300, b + c * 0.7 + 300, 13, 1104)
                here = x0 + p, y0 + k, z0 + q
                if max(abs(here[0]), abs(here[2])) < 236 and here[1] < 293:
                    B[here] = (
                        "shroomlight"
                        if crack < 0.02
                        else "red_nether_bricks"
                        if sea > 0.62
                        else "red_concrete"
                        if sea > 0.4
                        else "red_terracotta"
                    )


def needles(B, top, sky):
    """The mountain of needles."""
    n = 0
    for i in range(520):
        a, d = math.tau * hsh(i, 1, 1111), 40 * math.sqrt(hsh(i, 2, 1111))
        x, z = round(NEEDLES[0] + d * math.cos(a)), round(NEEDLES[1] + d * math.sin(a))
        y = top.get((x, z))
        if y is None or inside(x, z) < 3:
            continue
        high = int(24 + 90 * smooth(1 - d / 44) * (0.6 + 0.6 * hsh(i, 3, 1111)))
        high = min(high, 291 - y)
        lean = (hsh(i, 4, 1111) - 0.5) * 0.18, (hsh(i, 5, 1111) - 0.5) * 0.18
        for k in range(-2, high):
            r = 2.1 * (1 - k / high)
            for p, q in ROUND(max(r, 0.4)):
                c = round(x + lean[0] * k) + p, y + k, round(z + lean[1] * k) + q
                if c not in sky.wide:
                    B[c] = (
                        "iron_block"
                        if k > high * 0.8
                        else "polished_deepslate"
                        if hsh(i, k // 5, 1112) < 0.5
                        else "polished_basalt"
                    )
        n += 1
    return n


def red_bridge(B, x0, z0, yaw, half, sky):
    """The bridge that every soul crosses once."""
    a = math.radians(yaw)
    ux, uz = math.cos(a), math.sin(a)
    for i in range(-2 * half, 2 * half + 1):
        d = i / 2
        y = FLOOR + 3 + round(9 * (1 - (d / half) ** 2))
        for w in range(-9, 10):
            p = w / 2
            c = round(x0 + d * ux - p * uz), y, round(z0 + d * uz + p * ux)
            if c in sky.wide:
                continue
            B[c] = "red_concrete" if abs(p) > 3.6 else "dark_oak_planks" if i // 2 % 4 else "crimson_planks"
            B[c[0], y - 1, c[2]] = "stripped_mangrove_wood"
            if abs(p) > 3.6:
                B[c[0], y + 1, c[2]] = "crimson_fence"
                if i % 14 == 0:
                    for k in (1, 2, 3):
                        B[c[0], y + k, c[2]] = "red_concrete"
                    B[c[0], y + 4, c[2]] = "gold_block"
            if i % 20 == 0 and abs(p) > 2.6:
                for k in range(FLOOR - 6, y - 1):
                    B[c[0], k, c[2]] = "stripped_mangrove_wood"


def lilies(B, top, sky, keep):
    """Red spider lilies, as tall as a door, in fields; dead trees; small fires of souls."""
    count = trees = 0
    for (x, z), y in sorted(top.items()):
        q = hsh(x, z, 1121)
        ground = B.get((x, y, z))
        if (
            ground not in ("soul_soil", "crimson_nylium", "soul_sand", "blackstone")
            or (x, y + 1, z) in B
            or not keep(x, z)
        ):
            continue
        field = noise(x + 150, z + 150, 17, 1122)
        if q < 0.05 and field > 0.5 and sky.far(x, z) < 45:
            h = 2 + int(3 * hsh(z, x, 1123))
            for k in range(1, h):
                B[x, y + k, z] = "mangrove_fence"
            B[x, y + h, z] = "red_wool" if q < 0.04 else "red_concrete"
            for a, b in decor.AROUND:
                B.setdefault(
                    (x + a, y + h + int(hsh(x + a, z + b, 1124) < 0.5), z + b), "red_stained_glass_pane"
                )
            count += 1
        elif 0.05 < q < 0.2 and ground == "crimson_nylium":
            B[x, y + 1, z] = "crimson_roots" if q < 0.17 else "crimson_fungus"
        elif 0.2 < q < 0.2025 and inside(x, z) > 14 and sky.far(x, z) > 13:
            kind = "sang" if field < 0.55 else "mort"
            tree(B, x, z, y, kind, ("moyen", "grand", "ancien")[int(3 * hsh(z, x, 1125))], 7, 1, sky.wide)
            trees += 1
        elif 0.21 < q < 0.2135:
            B[x, y, z] = "soul_soil"
            B[x, y + 1, z] = "soul_campfire[lit=true]" if q < 0.2115 else "soul_lantern"
    return count, trees


def wisps(B, sky, count=230):
    """Souls: small blue fires in the air."""
    put = 0
    for i in range(count):
        k = int(hsh(i, 1, 1131) * (len(sky.way) - 10))
        x, y, z = map(
            round,
            sky.beside(k, (14 + 34 * hsh(i, 2, 1131)) * (1 if i % 2 else -1), 40 * hsh(i, 3, 1131) - 18),
        )
        cells = {
            (0, 0, 0): "sea_lantern",
            (0, 1, 0): "light_blue_stained_glass",
            (0, 2, 0): "white_stained_glass",
        }
        if i % 3 == 0:
            cells |= {(a, 0, b): "light_blue_stained_glass" for a, b in decor.AROUND} | {
                (1, 3, 0): "white_stained_glass"
            }
        if (
            y < 292
            and max(abs(x), abs(z)) < 234
            and not any((x + a, y + h, z + b) in B or (x + a, y + h, z + b) in sky.wide for a, h, b in cells)
        ):
            B.update({(x + a, y + h, z + b): v for (a, h, b), v in cells.items()})
            put += 1
    return put


def threshold(B, sky):
    """The gate of the living, on its black isle: where the race starts."""
    pal = dict(
        turf=(("soul_soil", 0.4), ("crimson_nylium", 0.4), ("blackstone", 0.2)),
        soil=(("soul_soil", 0.6), ("netherrack", 0.4)),
        rock=(("blackstone", 0.5), ("basalt", 0.3), ("netherrack", 0.2)),
        deep=(("deepslate", 0.4), ("blackstone", 0.4), ("smooth_basalt", 0.2)),
        gem=("crying_obsidian", "shroomlight", "amethyst_cluster[facing=down]"),
    )
    y = 262
    T = isle(B, [(-10, -67, 21), (14, -65, 16), (-14, -82, 12)], y, 30, 9, pal)
    dark = {"deepslate_tiles": "polished_blackstone_bricks", "spruce_planks": "crimson_planks"}
    D = {c: dark.get(b, b) for c, b in pavilion(0, 6, 8, over=4).B.items()}
    paste(B, D, -14, -67, y=T[-14, -67] + 1)
    for x, z, size, kind in (
        (-28, -76, "grand", "sang"),
        (-24, -53, "grand", "mort"),
        (2, -82, "moyen", "sang"),
        (-1, -52, "moyen", "sang"),
    ):
        if (x, z) in T:
            tree(B, x, z, T[x, z], kind, size, 5, 1, sky.clear)
    gate(B, 5, T[5, -65] + 1, -65, 5, 9, 1)
    for x, z in ((1, -60), (1, -71)):
        for k in (1, 2, 3):
            B[x, T[x, z] + k, z] = "polished_blackstone"
        B[x, T[x, z] + 4, z] = "soul_lantern"
    for (x, z), k in T.items():
        if hsh(x, z, 1141) < 0.2 and (x, k + 1, z) not in B and B.get((x, k, z)) == "crimson_nylium":
            B[x, k + 1, z] = "crimson_roots"


def yomi(g):
    sky = Sky(WAY)
    sky.beds(lambda *a: 0)
    top = heights(sky)
    B = skin(top, paint, 60)
    lake(B, top)
    river = souls(B, top, sky)
    sharp = needles(B, top, sky)
    x, z = JUDGE
    for a, b in ROUND(48):  # his court
        c = x + a, z + b
        if c in top and c not in river and max(abs(a), abs(b)) < 40:
            for k in range(min(top[c], FLOOR) - 1, FLOOR + 3):
                B[c[0], k, c[1]] = "polished_blackstone_bricks"
            for k in range(FLOOR + 3, top[c] + 2):
                B.pop((c[0], k, c[1]), None)
            B[c[0], FLOOR + 2, c[1]] = "red_nether_bricks" if (a // 5 + b // 5) % 2 else "polished_blackstone"
            top[c] = FLOOR + 2
    k = min(range(len(sky.way)), key=lambda i: math.dist(sky.way[i][::2], (-106, 116)))
    look = math.degrees(math.atan2(-(sky.way[k][0] - x), sky.way[k][2] - z))
    stand(B, enma(), x, FLOOR + 3, z, look, sky.wide)
    kept = [(x, z, 42), (0, 0, 62)]
    lantern = laugh(B, sky)
    kept.append((*lantern, 26))
    bones = skeleton(B, sky)
    guards = 0
    for i, share in enumerate((0.2, 0.31, 0.4, 0.52, 0.6, 0.7, 0.78)):
        done = False
        for far in (26, 31, 36, 42):
            for side in (1, -1):
                k = int(share * len(sky.way))
                a, y, b = map(round, sky.beside(k, side * far))
                D = oni(("red", "blue", "green")[i % 3])
                if (
                    done
                    or (a, b) not in top
                    or (a, b) in river
                    or inside(a, b) < 16
                    or any(math.dist((a, b), t[:2]) < t[2] + 12 for t in kept)
                ):
                    continue
                y = max(top[a, b] + 1, y - 34)
                if not sky.free(D, a, y, b, 2):
                    continue
                r = 11
                for p, q in ROUND(r):  # each on his rock
                    for h in range(y - 1, max(top.get((a + p, b + q), y), 0), -1):
                        B[a + p, h, b + q] = "blackstone" if hsh(p + h, q, 1151) < 0.6 else "basalt"
                    for h in range(y, y + 40):
                        B.pop((a + p, h, b + q), None)
                t = sky.way[max(0, k - 24)]
                stand(B, D, a, y, b, math.degrees(math.atan2(-(t[0] - a), t[2] - b)), sky.wide)
                kept.append((a, b, 13))
                guards += 1
                done = True
    ghosts = 0
    for i, k in enumerate(range(90, len(sky.way) - 330, 88)):
        for far in (22, 27, 33, -22, -27, -33):
            a, y, b = sky.beside(k, far * (1 if i % 2 else -1), -14)
            D = ghost_umbrella(i)
            if (
                max(abs(a), abs(b)) > 218
                or not sky.free(D, a, y, b)
                or any(
                    (round(a) + p, round(y) + h, round(b) + q) in B
                    for p in (-12, 0, 12)
                    for h in (0, 14, 28, 38)
                    for q in (-12, 0, 12)
                )
            ):
                continue
            t = sky.way[k - 24]
            stand(B, D, a, y, b, math.degrees(math.atan2(-(t[0] - a), t[2] - b)), sky.wide)
            ghosts += 1
            break
    arches = 0
    for share in (0.345, 0.375, 0.47, 0.5, 0.565, 0.63, 0.66, 0.74):  # great gates over the river
        k = int(share * len(sky.way))
        a, y, b = map(round, sky.way[k])
        if y < 176 and (a, b) in top:
            E = {}
            great_gate(E, 0, 0, 0, 15, min(y - FLOOR + 24, 205), sky.yaw(k))
            if all((a + p, FLOOR - 4 + h, b + q) not in sky.clear for p, h, q in E):
                black = {
                    "red_concrete": "polished_blackstone",
                    "deepslate_tiles": "red_nether_bricks",
                    "polished_blackstone": "gold_block",
                    "ochre_froglight": "shroomlight",
                }
                B.update(
                    {
                        (a + p, FLOOR - 4 + h, b + q): black.get(v, v)
                        for (p, h, q), v in E.items()
                        if max(abs(a + p), abs(b + q)) < 236
                    }
                )
                arches += 1
    red_bridge(B, -168, -32, 45, 26, sky)
    red_bridge(B, 24, -146, 70, 26, sky)
    for i in range(34):  # hands out of the ground
        a, b = round(420 * hsh(i, 1, 1161)) - 210, round(420 * hsh(i, 2, 1161)) - 210
        high = 14 + int(26 * hsh(i, 3, 1161))
        if (
            (a, b) in top
            and (a, b) not in river
            and inside(a, b) > 14
            and all(math.dist((a, b), t[:2]) > t[2] + 8 for t in kept)
        ):
            stand(B, hand(high), a, top[a, b], b, 360 * hsh(i, 4, 1161), sky.wide)
            kept.append((a, b, high / 5))
    for i in range(12):  # white lotus on the river
        a, b = sorted(river)[int(hsh(i, 1, 1171) * len(river))]
        if math.hypot(a, b) > 40:
            lotus(B, a, b, FLOOR - 4, 4, i, sky.wide)
    moon(B)
    threshold(B, sky)
    flowers, trees = lilies(
        B,
        top,
        sky,
        lambda x, z: (x, z) not in river and all(math.dist((x, z), t[:2]) > t[2] for t in kept[:3]),
    )
    lights = wisps(B, sky)
    mist(B, 62)
    for c in sky.clear:
        B.pop(c, None)
    stage(B, 232)
    hoops(B, sky.way, sky.at, WAY, "crimson_planks", "shroomlight")
    print(
        f"yomi: {len(B)} blocks, {sharp} needles, {guards} guards, {ghosts} umbrellas, {arches} gates, {flowers} lilies,"
        f" {trees} trees, {lights} souls, {bones} bones in the way"
    )
    return opened(g, B, sky.way, sky.at, WAY, sky.clear, 66)
