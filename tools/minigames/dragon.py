"""Elytra race, second map: the sea of the dragon, in a night of storm.

One lap: the temple in the clouds, the floating rocks, the great gate in the sea, the ghost fleet, the volcano
whose heat lifts the riders, the waterspouts; then up through the coils of a dragon that rises from the sea.
Drawn around (0, 0), as vallee.py.
"""

import math

import abysses
import tempete
from arenas import hsh, noise, pick
from decor import gate, lamp, paste, pavilion, pine
from decor import isle as rock
from plane import angle, around, curve, great_gate, hoops, opened, polar, stage, tube
from sculpte import stand

EDGE = 226
SEA = 84  # surface of the water
WAY = [
    (25, 72, 281, 0),
    (50, 104, 250, 1),
    (78, 136, 214, 0),
    (102, 166, 180, 1),
    (125, 186, 146, 0),
    (148, 190, 117, 2),
    (172, 188, 110, 1),
    (192, 186, 104, 2),
    (212, 190, 101, 2),
    (230, 192, 101, 3),
    (247, 190, 117, 3),
    (262, 182, 134, 0),
    (280, 166, 142, 2),
    (297, 150, 143, 3),
    (318, 140, 158, 0),
    (338, 138, 166, 1),
    (0, 148, 160, 2),
    (22, 150, 151, 1),
    (44, 134, 141, 2),
    (64, 100, 130, 1),
    (66, 55, 119, 0),
    (0, 0, 110, 4),
    (0, 0, 148, 4),
    (0, 0, 186, 4),
    (0, 0, 224, 4),
    (0, 0, 257, 4),
    (0, 0, 274, 5),
    (12, 24, 289, 0),
    (25, 72, 285, 1),
]
CLIFF = dict(  # wet black rocks
    turf=(("grass_block", 0.35), ("moss_block", 0.3), ("tuff", 0.35)),
    soil=(("dirt", 0.4), ("tuff", 0.6)),
    rock=(("deepslate", 0.4), ("tuff", 0.25), ("cobbled_deepslate", 0.2), ("smooth_basalt", 0.15)),
    deep=(("deepslate", 0.55), ("smooth_basalt", 0.3), ("cobbled_deepslate", 0.15)),
    vine=None,
    gem=("prismarine", "sea_lantern", "pointed_dripstone[vertical_direction=down]"),
)
BLACK = (("deepslate", 0.4), ("smooth_basalt", 0.22), ("cobbled_deepslate", 0.2), ("tuff", 0.18))


def sea(B):
    """Dark water, foam and swell, that falls into the void all around."""
    for x in range(-EDGE, EDGE + 1):
        for z in range(-EDGE, EDGE + 1):
            r = math.hypot(x, z)
            a = math.atan2(z, x)
            edge = EDGE * (0.95 + 0.05 * noise(math.cos(a) * 70 + 200, math.sin(a) * 70 + 200, 20, 3))
            if r > edge:
                continue
            if r > edge - 1.6:  # it falls into the void, over a lip of rock that holds the rest
                for k in range(SEA - 26 - int(14 * hsh(x, z, 5)), SEA + 1):
                    B[x, k, z] = pick(
                        noise(math.atan2(z, x) * 90 + 300, k / 5 + 60, 3, 6),
                        ("blue_stained_glass", 0.42),
                        ("light_blue_stained_glass", 0.3),
                        ("white_stained_glass", 0.16),
                        ("deepslate", 0.12),
                    )
                continue
            if r > edge - 3.4:
                for k in range(SEA - 3, SEA + 1):
                    B[x, k, z] = "dark_prismarine" if hsh(x, z, 7) < 0.6 else "deepslate"
                continue
            B[x, SEA - 2, z] = "dark_prismarine" if noise(x + 400, z + 400, 12, 4) > 0.35 else "deepslate"
            B[x, SEA - 1, z] = B[x, SEA, z] = "water"


def stack(B, cx, cz, r, top, s, clear):
    """A rock that stands in the sea: steep, layered, with a tuft of green and a pine."""
    T = {}
    for y in range(SEA - 2, top + 1):
        t = (y - SEA + 2) / (top - SEA + 2)
        here = r * (1 - 0.62 * t**1.4) * (0.84 + 0.3 * noise(y + 50, s * 9 + 50, 5, s))
        n = math.ceil(here + 2)
        for x in range(-n, n + 1):
            for z in range(-n, n + 1):
                q = here * (0.75 + 0.5 * noise(cx + x + 300, cz + z + y / 3 + 300, 5, s + 1))
                if math.hypot(x, z) <= q and (cx + x, y, cz + z) not in clear:
                    p = noise(x + z + 90, y * 2 + 90, 5, s + 2) * 0.6 + 0.4 * hsh(x + y, z - y, s)
                    B[cx + x, y, cz + z] = pick(p, *BLACK)
                    T[cx + x, cz + z] = y
    for (x, z), y in T.items():
        if y > SEA + 5 and hsh(x, z, s + 5) < 0.6:
            B[x, y, z] = "moss_block" if hsh(z, x, s) < 0.5 else "grass_block"
    x, z = max(T, key=lambda c: T[c])
    if top > SEA + 14:
        pine(B, x, z, T[x, z], 8, s, clear)


def ship(B, cx, cz, yaw, s):
    """An old ship with torn sails and blue flames; drawn along z, then turned to any side."""
    D = {}
    long = 15
    for q in range(-long, long + 1):
        t = abs(q) / long
        wide = 5 * (1 - t**2.4) + 0.4
        rise = round(5 * t**3) + (3 if q < -9 else 0)
        for k in range(-1, 5 + rise):
            w = wide * min(1, 0.55 + 0.16 * (k + 1))
            for p in range(-6, 7):
                if abs(p) <= w and (abs(p) > w - 1.2 or k in (0, 3) or k == 4 + rise and abs(p) > w - 1.2):
                    D[p, k, q] = "dark_oak_planks" if (k + q // 5) % 3 else "pale_oak_planks"
    for q, h in ((-6, 17), (4, 21)):
        for k in range(4, h):
            D[0, k, q] = "stripped_dark_oak_log"
        for k in range(8, h - 1):  # battened sails, with holes
            for p in range(-6, 7):
                if hsh(p * 3 + k, q + k * 5, s) > 0.24 and abs(p) <= 6 - (k > h - 5):
                    D[p, k, q + 1] = (
                        "stripped_dark_oak_log[axis=x]"
                        if k % 4 == 0
                        else "light_gray_wool"
                        if (p + k) % 5
                        else "red_wool"
                    )
        D[0, h, q] = "soul_lantern"
    for q in (-13, 13):
        for p in (-1, 1):
            D[p, 9 if q < 0 else 7, q] = "soul_lantern"
            D[p, 8 if q < 0 else 6, q] = "dark_oak_planks"
    a = math.radians(yaw)
    for x in range(-19, 20):
        for z in range(-19, 20):
            p, q = round(x * math.cos(a) + z * math.sin(a)), round(-x * math.sin(a) + z * math.cos(a))
            for k in range(-1, 22):
                b = D.get((p, k, q))
                if b and (k > 0 or (cx + x, SEA + k, cz + z) in B):
                    B[cx + x, SEA + k, cz + z] = b


def volcano(B, cx, cz, clear):
    """Its crater is a lake of fire, under the way."""
    rim, wide = SEA + 36, 21
    for x in range(-66, 67):
        for z in range(-66, 67):
            r = math.hypot(x, z)
            a = math.atan2(z, x)
            ridge = 1 + 0.16 * (noise(math.cos(a) * 20 + 60, math.sin(a) * 20 + 60, 5, 71) - 0.5)
            t = (r / ridge - wide) / 42
            if t > 1:
                continue
            top = rim - 4 * noise(x + 80, z + 80, 6, 72) - 40 * max(0, t) ** 0.8 if t > 0 else SEA + 22
            top = math.floor(top if t > 0 else max(SEA + 22, rim - 6 - (wide - r) * 3))
            flow = noise(math.cos(a) * 14 + 60, math.sin(a) * 14 + 60, 3, 73) > 0.72 and t > 0
            for y in range(max(SEA - 1, top - 5), top + 1):
                p = noise(x + y + 90, z + 90, 5, 74) * 0.6 + 0.4 * hsh(x + y, z, 75)
                B[cx + x, y, cz + z] = pick(
                    p, ("basalt", 0.3), ("blackstone", 0.35), ("smooth_basalt", 0.25), ("magma_block", 0.1)
                )
            if t <= 0 and top == SEA + 22:
                B[cx + x, top, cz + z] = B[cx + x, top - 1, cz + z] = "lava"
                B[cx + x, top - 2, cz + z] = "blackstone"
            elif flow:
                B[cx + x, top, cz + z] = (
                    "magma_block"
                    if hsh(x, z, 76) < 0.4
                    else "shroomlight"
                    if hsh(x, z, 77) < 0.2
                    else "orange_terracotta"
                )


def spout(B, cx, cz, top, s, clear):
    """A waterspout: ribbons of water that turn around each other, wider towards the clouds."""
    for y in range(SEA + 1, top):
        t = (y - SEA) / (top - SEA)
        r = 3 + 11 * t**1.8
        ox, oz = 4 * math.sin(t * 5 + s), 4 * math.cos(t * 4 + s)
        for k in range(5):
            a0 = k * math.tau / 5 + y / 6.5
            for j in range(int(r * 1.3)):
                a = a0 + j / r
                c = round(cx + ox + r * math.cos(a)), y, round(cz + oz + r * math.sin(a))
                if c not in clear:
                    q = hsh(c[0] + y, c[2], s)
                    B.setdefault(
                        c,
                        "light_blue_stained_glass"
                        if q < 0.5
                        else "white_stained_glass"
                        if q < 0.85
                        else "packed_ice",
                    )


def storm(B, clear):
    """Banks of black cloud, and lightning that has stopped on its way down."""
    for i in range(34):
        a, far, y = 360 * hsh(i, 1, 81), 120 + 100 * hsh(i, 2, 81), 214 + 46 * hsh(i, 3, 81)
        cx, _, cz = polar(a, far, 0)
        long, wide = 16 + 16 * hsh(i, 4, 81), 9 + 8 * hsh(i, 5, 81)
        for x in range(-34, 35):
            for z in range(-20, 21):
                t = 1 - (x / long) ** 2 - (z / wide) ** 2 - 0.8 * (noise(x + 80 + i, z + 80, 7, 82) - 0.4)
                if t <= 0:
                    continue
                for k in range(-round(2 * t), round(5 * t) + 1):
                    c = round(cx) + x, round(y) + k, round(cz) + z
                    if c not in clear and (k in (-round(2 * t), round(5 * t)) or t < 0.25):
                        B.setdefault(
                            c,
                            "gray_wool"
                            if hsh(x + k, z, 83) < 0.6
                            else "light_gray_wool"
                            if k > 2
                            else "black_wool",
                        )
        if i % 5 == 0:  # a flash
            x, y0, z = round(cx), round(y) - 3, round(cz)
            while y0 > SEA + 1:
                step = 4 + int(7 * hsh(x, y0, 84))
                dx, dz = (int(3 * hsh(y0, z, q)) - 1 for q in (85, 86))
                for k in range(step):
                    c = x + dx * k // 2, y0 - k, z + dz * k // 2
                    if c not in clear and c[1] > SEA:
                        B[c] = "sea_lantern" if k % 3 else "white_concrete"
                x, y0, z = x + dx * step // 2, y0 - step, z + dz * step // 2


# ---------------------------------------------------------------------- the dragon
TURNS = 4
COIL = 19.5  # from the middle to the line of its body
SCALES = (
    ("dark_prismarine", 0.4),
    ("prismarine_bricks", 0.28),
    ("warped_planks", 0.2),
    ("cyan_terracotta", 0.12),
)


def spine():
    """The line of its body, from the tail to the neck: (x, y, z, radius)."""
    points = [(70, 74, SEA - 9), (60, 60, SEA - 2), (50, 44, SEA + 7), (44, 30, SEA + 8)]
    line = [polar(a, r, y) for a, r, y in points]
    n = 14
    for i in range(1, TURNS * n - 3):
        line.append(polar(44 - 360 * i / n, COIL + 4 * max(0, 1 - i / 5), SEA + 8 + 41 * i / n))
    a = 44 - 360 * (TURNS * n - 4) / n
    y = line[-1][1]
    line += [polar(a - 14, COIL + 4, y + 9), polar(180, COIL + 9, y + 19), polar(180, COIL + 8, y + 30)]
    way, _ = curve(line)
    total = len(way)
    return [
        (*p, 5.2 * min(1, 0.25 + 2.4 * i / total) * (1 - 0.12 * max(0, i / total - 0.9) / 0.1))
        for i, p in enumerate(way)
    ]


def body(B, line):
    D = {}
    for i, (x, y, z, r) in enumerate(line):
        a, b = line[max(0, i - 2)], line[min(len(line) - 1, i + 2)]
        d = [q - p for p, q in zip(a[:3], b[:3])]
        n = math.dist(d, (0, 0, 0)) or 1
        d = [q / n for q in d]
        up = [-d[1] * d[0], 1 - d[1] * d[1], -d[1] * d[2]]  # the back, square to the line
        m = math.dist(up, (0, 0, 0)) or 1
        up = [q / m for q in up]
        w = math.ceil(r + 1)
        for p in range(-w, w + 1):
            for q in range(-w, w + 1):
                for k in range(-w, w + 1):
                    if abs(p * d[0] + k * d[1] + q * d[2]) > 0.8:
                        continue
                    far = math.sqrt(p * p + q * q + k * k)
                    if far > r + 0.3:
                        continue
                    c = math.floor(x) + p, math.floor(y) + k, math.floor(z) + q
                    back = (p * up[0] + k * up[1] + q * up[2]) / max(far, 0.5)
                    if far < r - 1.6:
                        D.setdefault(c, "dark_prismarine")
                    elif back < -0.62:
                        D[c] = "smooth_sandstone" if i % 4 else "yellow_terracotta"
                    else:
                        D[c] = (
                            "gold_block"
                            if back < -0.5
                            else pick(hsh(c[0] * 3 + c[1], c[2] - c[1], 91), *SCALES)
                        )
        if i % 3 == 0:  # its mane, a row of flames
            high = 2 + (i // 3) % 3
            for k in range(high + 1):
                s = r + k
                c = tuple(
                    math.floor(v)
                    for v in (x + up[0] * s - d[0] * k, y + up[1] * s - d[1] * k, z + up[2] * s - d[2] * k)
                )
                D.setdefault(
                    c,
                    "red_concrete" if k < high - 1 else "orange_concrete" if k < high else "ochre_froglight",
                )
    B.update(D)
    return line[-1]


def head(B, cx, cy, cz):
    """Looks to the north, its jaws open, over the shaft from which the riders come out."""
    D = {}

    def ball(x, y, z, rx, ry, rz, b):
        for p in range(-math.ceil(rx), math.ceil(rx) + 1):
            for k in range(-math.ceil(ry), math.ceil(ry) + 1):
                for q in range(-math.ceil(rz), math.ceil(rz) + 1):
                    if (p / rx) ** 2 + (k / ry) ** 2 + (q / rz) ** 2 <= 1.05:
                        c = round(x + p), round(y + k), round(z + q)
                        D[c] = b(*c) if callable(b) else b

    skin = lambda x, y, z: pick(hsh(x * 3 + y, z - y, 92), *SCALES)
    ball(0, 0, 0, 7, 6, 7, skin)  # skull
    ball(0, 0, -9, 5, 3.4, 8, skin)  # upper jaw
    ball(0, -7, -7, 4.2, 1.9, 8, skin)  # lower jaw, open
    ball(0, -5.4, -7, 3, 0.9, 7, "red_concrete")
    for z in range(-15, -3, 2):  # teeth
        w = round(4.4 * math.sqrt(max(0.1, 1 - ((z + 8) / 9) ** 2)))
        for s in (-1, 1):
            D[s * w, -3, z] = D[s * max(1, w - 1), -5, z] = "quartz_block"
    for s in (-1, 1):
        D[s * 2, 3, -16] = D[s * 3, 3, -15] = "gold_block"  # nostrils
        ball(s * 5, 3, -5, 2, 2, 2, "gold_block")
        ball(s * 6, 3, -6, 1.2, 1.3, 1.3, "pearlescent_froglight")
        for k in range(5):  # brow
            D[s * (3 + k), 6 + k // 2, -5 + k] = "red_concrete"
            D[s * (3 + k), 7 + k // 2, -4 + k] = "orange_concrete"
        for k in range(17):  # horns, then their branch
            x, y, z = s * (3 + k * 0.45), 5 + k * 0.62, 2 + k * 0.85
            for p in (0, 1):
                D[round(x) + p * s, round(y), round(z)] = D[round(x), round(y), round(z) + p] = (
                    "bone_block" if k < 13 else "quartz_block"
                )
            if 6 < k < 13:
                D[round(x + s * (k - 6)), round(y + k - 6), round(z - 2)] = "bone_block"
        for k in range(26):  # whiskers
            x, y, z = s * (4 + k * 0.55), -1 + 3.4 * math.sin(k / 4.2), -14 + k * 0.7
            for p in (0, 1):
                D[round(x), round(y) + p, round(z)] = "gold_block" if k % 5 else "ochre_froglight"
    for i in range(46):  # a mane of flames around the neck
        a, far = math.tau * hsh(i, 1, 93), 6 + 2 * hsh(i, 2, 93)
        if math.sin(a) < -0.75:
            continue
        for k in range(5 + int(6 * hsh(i, 3, 93))):
            x, y, z = (
                math.cos(a) * (far + k * 0.35),
                math.sin(a) * (far + k * 0.35),
                3 + k * 0.9 + 3 * hsh(i, 4, 93),
            )
            D[round(x), round(y), round(z)] = (
                "red_concrete" if k < 4 else "orange_concrete" if k < 8 else "yellow_concrete"
            )
    for (x, y, z), b in D.items():
        if cy + y < 319:
            B[math.floor(cx) + x, math.floor(cy) + y, math.floor(cz) + z] = b


GROUND = 262  # of the temple


def temple(B, clear):
    """Where the race starts and ends."""
    cx, cz, y = -8, -68, GROUND
    T = rock(B, [(cx, cz, 21), (cx + 16, cz + 2, 15), (cx - 4, cz - 14, 12)], y, 26, 5, CLIFF)
    paste(B, pavilion(0, 8, 8, over=3).B, cx - 6, cz, y=y + 1)
    top = max(k for (x, k, z) in B if (x, z) == (cx - 6, cz))
    paste(B, pavilion(0, 4, 6, over=2).B, cx - 6, cz, y=top - 4)  # a second roof, smaller
    for x, z in ((-26, -80), (-24, -54), (2, -84), (6, -50), (-8, -50)):
        if (x, z) in T:
            pine(B, x, z, T[x, z], 9, x, clear)
    for x, z in ((-2, -61), (-2, -75), (-22, -62), (-22, -74)):
        lamp(B, x, z, T.get((x, z), y))
    gate(B, 2, T.get((2, -65), y) + 1, -65, 4, 8, 1)


def dragon(g):
    way, at = curve([polar(a, r, y) for a, r, y, _ in WAY])
    table = around(way, 64 + 360)
    B = {}
    sea(B)
    clear = tube(way, lambda i: 9.0)
    wide = tube(way, lambda i: 10.4)
    line = spine()
    volcano(B, *(round(v) for v in polar(288, 158, 0)[::2]), clear)
    tempete.great_wave(B, table, SEA, 153, 171, wide, 222)
    lx, _, lz = map(round, polar(133, 150, 0))
    kx, _, kz = map(round, polar(201, 154, 0))
    gx, _, gz = polar(148, 190, 0)
    kept = [(lx, lz, 26), (kx, kz, 42), (gx, gz, 44)]
    arches = [(polar(a, far, y), yaw) for a, far, y, yaw in ((74, 104, 106, 20), (246, 84, 102, 75))]
    kept += [(x, z, 40) for (x, _, z), _ in arches]
    kept += [(x, z, 24) for x, _, z, _ in abysses.coils(SEA)[::5]]
    stack(B, lx, lz, 13, SEA + 14, 99, clear)
    tempete.lighthouse(B, lx, lz, SEA + 13)
    low = []
    for i in range(700):  # rocks in the sea
        a, far = 360 * hsh(i, 1, 61), 34 + 182 * math.sqrt(hsh(i, 2, 61))
        x, _, z = polar(a, far, 0)
        r, top = 5 + 9 * hsh(i, 3, 61), SEA + 6 + int(58 * hsh(i, 4, 61) ** 1.7)
        if any(
            (round(x + p), SEA + 1, round(z + q)) in B for p in range(-14, 15, 4) for q in range(-14, 15, 4)
        ):
            continue
        near = min(math.hypot(x - p[0], z - p[2]) + (60 if p[1] > top + 16 else 0) for p in way[::6])
        if near < r + 13 or far < 60 or 184 < a < 224 or 146 < a < 176 and far > 150:
            continue
        if any(math.hypot(x - p, z - q) < free for p, q, free in kept):
            continue
        stack(B, round(x), round(z), r, top, 100 + i, clear)
        low.append((round(x), round(z), r))
        if len(low) > 50:
            break
    skies = []
    for i in range(110):  # rocks in the sky, along the first dive and before the dragon
        a, far, y = (
            (30 + 130 * hsh(i, 1, 62) if i % 2 else 320 + 80 * hsh(i, 1, 62)),
            80 + 130 * hsh(i, 2, 62),
            128 + 110 * hsh(i, 3, 62),
        )
        x, _, z = polar(a, far, 0)
        near = min(math.dist((x, y, z), p) for p in way[::4])
        r = 6 + int(7 * hsh(i, 4, 62))
        if not r + 13 < near < 64 or any(
            (round(x + p), round(y + k), round(z + q)) in B
            for p in range(-16, 17, 4)
            for q in range(-16, 17, 4)
            for k in range(-16, 13, 4)
        ):
            continue
        T = rock(B, [(round(x), round(z), r)], round(y), r + 5, 200 + i, CLIFF)
        skies.append((round(x), T[round(x), round(z)], round(z), r))
        if r > 7:
            pine(B, round(x), round(z), T[round(x), round(z)], 8, i, clear)
        elif r > 5:
            lamp(B, round(x), round(z), T[round(x), round(z)])
    bridges = tempete.chains(B, skies, wide)
    for i, (a, far) in enumerate(((201, 154), (190, 214), (206, 218), (217, 158), (221, 214))):
        x, _, z = polar(a, far, 0)
        ship(B, round(x), round(z), a + 90 + 24 * hsh(i, 1, 63) - 12, i)
    tempete.kraken(B, kx, kz, SEA, wide)
    for i, a in enumerate(range(127, 143, 4)):  # gates that the sea has nearly swallowed
        far, _ = table[a * 2]
        x, _, z = map(round, polar(a, far, 0))
        k = min(range(len(way)), key=lambda j: math.dist(way[j][::2], (x, z)))
        great_gate(B, x, SEA - 4, z, 10, 17, angle(way[k - 8], way[k + 8]))
    storm(B, wide)
    for a, far, top in ((322, 178, 222), (351, 108, 216), (12, 190, 218)):
        x, _, z = polar(a, far, 0)
        spout(B, round(x), round(z), top, a, wide)
    k = (at[6] + at[7]) // 2  # a pierced rock over the way, two others on the open sea
    abysses.arch(B, way[k], angle(way[k - 6], way[k + 6]), SEA, wide, 1)
    for i, (middle, yaw) in enumerate(arches):
        abysses.arch(B, middle, yaw, SEA, wide, 2 + i)
    k = at[5]
    x, _, z = way[k]
    great_gate(B, round(x), SEA, round(z), 19, 52, angle(way[k - 8], way[k + 8]))
    tempete.drums(B, way, at[0] + 17, clear)
    k = (at[2] + at[3]) // 2
    stand(B, tempete.demon(), *way[k], angle(way[k + 6], way[k - 6]), clear)  # it looks at who comes
    tempete.whale(B, way, at[15] + 12, at[15] + 46, clear)
    tempete.swarm(B, way, wide)
    tempete.moon(B, 74, 214, 232, 25)
    tempete.buoys(B, way, SEA, clear)
    holy = abysses.shrines(B, low[::2], SEA, wide)
    abysses.serpent(B, SEA, wide)
    homes = abysses.town(
        B, SEA, wide | {(round(x), SEA + k, round(z)) for x, _, z, _ in line for k in (2, 5, 9)}
    )
    abysses.falls(B, skies, SEA, wide)
    broken = abysses.ruins(B, way, wide)
    lights = abysses.lanterns(B, way, wide)
    abysses.maelstrom(B, SEA)
    abysses.swell(B, SEA, EDGE, wide)
    abysses.reefs(B, SEA, EDGE)
    abysses.rim(B, SEA, EDGE, wide)
    print("  sea:", holy, "shrines,", homes, "houses,", broken, "ruins,", lights, "lanterns")
    for c in clear:
        B.pop(c, None)
    x, y, z, _ = body(B, line)
    head(B, x, y + 4, z - 3)
    temple(B, clear)
    for c in tube(way, lambda i: 8.0):
        B.pop(c, None)
    stage(B, GROUND - 30)
    hoops(B, way, at, WAY, "purple_concrete", "pearlescent_froglight")
    abysses.settle(B)
    cx = g["x"]
    g["storm"] = [
        (cx + round(x), SEA + 1, round(z)) for x, _, z in (polar(a, 214, 0) for a in range(20, 380, 45))
    ]
    print("dragon:", len(B), "blocks,", len(low), "rocks,", len(skies), "in the sky,", bridges, "bridges")
    return opened(g, B, way, at, WAY, clear, SEA + 1)
