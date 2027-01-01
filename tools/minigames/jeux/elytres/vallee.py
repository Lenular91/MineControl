"""Elytra race, first map: the valley of the cherry trees, around a sacred mountain at sunset.

One lap: the pagoda in the clouds, the snowy shoulder of the mountain, the gorge and its falls, the cherry
forest, the bamboos, the lake and its lantern village, the crystal cave; then the shaft of the crater throws
the riders back to the top. Drawn around (0, 0); the ground is shaped around the way (plane.py).
"""

import math

from jeux.elytres import merveilles
from outils.dessin import ornements
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import bamboos, petals, pine, spin, tree
from outils.dessin.maisons import AZAL, BOOK, CUSH, LANT, WOOL, house
from outils.dessin.maisons import Y as FLOOR
from outils.dessin.pagoda import pagoda
from outils.dessin.plane import angle, around, curve, great_gate, hoops, opened, polar, stage, tube
from outils.dessin.sculpte import stand

EDGE = 226  # radius of the land
LAKE = 92  # surface of the water
SHAFT = 9.5  # radius of the chimney of the crater
RIM = 262  # height of the crater
# (degrees from the north, radius, height, what happens there): 0 only bends the way, 1 a ring, 2 a golden
# ring, 3 a rising wind, 4 the same straight up
WAY = [
    (25, 72, 281, 0),
    (55, 92, 264, 1),
    (90, 96, 250, 0),
    (125, 98, 237, 2),
    (160, 100, 225, 1),
    (195, 102, 213, 0),
    (230, 106, 202, 2),
    (265, 114, 190, 1),
    (298, 134, 177, 0),
    (327, 162, 165, 2),
    (350, 182, 156, 1),
    (12, 190, 149, 0),
    (32, 190, 143, 2),
    (54, 186, 137, 1),
    (74, 188, 131, 0),
    (92, 190, 126, 2),
    (112, 186, 121, 1),
    (132, 184, 117, 2),
    (152, 188, 113, 1),
    (172, 186, 111, 2),
    (192, 184, 109, 1),
    (210, 168, 108, 2),
    (224, 132, 108, 2),
    (228, 95, 107, 0),
    (222, 55, 106, 0),
    (0, 0, 104, 4),
    (0, 0, 146, 4),
    (0, 0, 184, 4),
    (0, 0, 222, 4),
    (0, 0, 257, 4),
    (0, 0, 274, 5),
    (12, 24, 289, 0),
    (25, 72, 285, 1),
]
CAVE = 210 + 360  # from there the way leaves the lake for the mountain
# Under the way, by degree along it: how far below the ground lies, and how high the sides rise
GROUND = (
    (25, 80, 0),
    (90, 46, 0),
    (125, 24, 6),
    (150, 22, 22),
    (230, 22, 30),
    (285, 24, 26),
    (300, 26, 10),
    (312, 40, 4),
    (345, 28, 6),
    (392, 25, 8),
    (430, 24, 9),
    (450, 29, 5),
    (468, 37, 0),
    (520, 29, 0),
    (558, 25, 0),
    (570, 20, 3),
)
smooth = lambda t: max(0.0, min(1.0, t)) ** 2 * (3 - 2 * max(0.0, min(1.0, t)))


def between(table, a):
    for (p, *u), (q, *v) in zip(table, table[1:]):
        if a <= q:
            t = max(0.0, (a - p) / (q - p))
            return [i + (j - i) * t for i, j in zip(u, v)]
    return list(table[-1][1:])


def cone(r):
    return 100 + 162 * max(0.0, 1 - max(0, r - 13) / 150) ** 1.6


def heights(way):
    """{(x, z): (height of the ground, degree along the way, distance to it)}."""
    table = around(way, CAVE)
    first, last = min(table), max(table)
    T = {}
    for x in range(-EDGE - 6, EDGE + 7):
        for z in range(-EDGE - 6, EDGE + 7):
            r = math.hypot(x, z)
            a = math.degrees(math.atan2(x, -z)) % 360
            edge = EDGE * (
                0.93
                + 0.09
                * noise(math.cos(math.radians(a)) * 90 + 200, math.sin(math.radians(a)) * 90 + 200, 26, 3)
            )
            if r > edge:
                continue
            total = weight = 0.0
            close = None
            for turn in (a - 360, a, a + 360):
                k = min(max(round(turn * 2), first), last)
                off = abs(turn - k / 2)
                rr, y = table[k]
                d = math.hypot(r - rr, off * math.pi / 180 * r)
                clear, wall = between(GROUND, k / 2)
                side = wall * smooth((d - 9) / 9) * (1 - 0.8 * smooth((d - 24) / 26))
                w = 1 / (d + 3) ** 3
                total += w * (y - clear + side)
                weight += w
                if close is None or d < close[1]:
                    close = (k / 2, d, y)
            deg, d, y = close
            h = total / weight
            rough = 13 * (noise(x + 500, z + 500, 34, 11) - 0.5) + 5 * (noise(x + 500, z + 500, 11, 12) - 0.5)
            h += rough * smooth((d - 8) / 22)
            c = cone(r) + 9 * (noise(x + 300, z + 300, 17, 13) - 0.5) * smooth((r - 20) / 30)
            h = max(h, c) if d > 14 else max(h, min(c, y - 15))
            if 462 < deg < 566 and h < 104:  # the lake, with a few islets
                shore = smooth((deg - 462) / 12) * smooth((566 - deg) / 9) * smooth((edge - r - 9) / 9)
                bed = 84 + 13 * max(0, noise(x + 700, z + 700, 15, 15) - 0.62) * smooth((d - 13) / 8) / 0.38
                h = h * (1 - shore) + bed * shore if d < 34 or h < 97 else h
            if (
                414 < deg < 470 and d > 19 and r < 172 and h > LAKE + 3
            ):  # rice fields, one step above the other
                h = 4 * math.floor(h / 4) + 0.5
            out = (edge - r) / 26  # the land ends in the clouds
            if out < 1:
                h = min(h, h * smooth(out) + 78 * (1 - smooth(out))) + 5 * noise(x + 90, z + 90, 9, 14) * (
                    1 - out
                )
            T[x, z] = (h, deg, d)
    return T


def surface(T):
    """The skin of the land: what can be seen of it, and no more."""
    B, top = {}, {}
    for (x, z), (h, deg, d) in T.items():
        top[x, z] = math.floor(h)
    for (x, z), y in top.items():
        _, deg, d = T[x, z]
        r = math.hypot(x, z)
        near = [top.get((x + a, z + b), 60) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        low = min(*near, y - 1)
        steep = y - min(near)
        q = noise(x + 400, z + 400, 13, 21)
        snow = r < 150 and y > 172 + 26 * q
        for k in range(y, max(low, 62) - 1, -1):
            p = hsh(x + k * 7, z - k * 3, 22)
            w = noise(x + z, k * 2.5 + 300, 7, 23) * 0.8 + p * 0.2  # beds of rock
            green = noise(x * 1.3 + 90, k * 1.6 + z + 300, 8, 25)  # and what grows on them
            rock = pick(w, ("stone", 0.42), ("andesite", 0.2), ("tuff", 0.2), ("calcite", 0.18))
            if snow and (k == y and steep < 5 or green > 0.42):
                b = "packed_ice" if green > 0.86 else "snow_block"
            elif snow:
                b = rock
            elif k == y and steep < 4 and y < 190:
                if y <= LAKE and r < EDGE * 0.86 and 455 < deg < 572:
                    b = "sand" if p < 0.6 else "gravel"
                elif 410 < deg < 460 and d < 40:
                    b = "podzol" if q > 0.5 else "moss_block"
                else:
                    b = "moss_block" if q > 0.55 else "grass_block"
            elif k > y - 2 and steep < 2 and y < 190:
                b = "dirt"
            elif y < 190 and green > (0.4 if k == y else 0.56):
                b = "moss_block"
            else:
                b = rock
            B[x, k, z] = b
        rice = 414 < deg < 470 and d > 19 and r < 172 and y > LAKE + 3 and y % 4 == 0
        if rice and all(top.get((x + a, z + b), 0) == y for a in (-1, 0, 1) for b in (-1, 0, 1)):
            B[x, y, z] = "water"
            B[x, y - 1, z] = "mud"
        if y < LAKE and 455 < deg < 572 and r < EDGE - 6 and d < 60:
            for k in range(y + 1, LAKE + 1):
                B[x, k, z] = "water"
    return B, top


def river(B, top, way, at):
    """Under the way, from the gorge to the lake: each step of its bed is a fall."""
    bed, level = {}, 999
    for x, y, z in way[at[4] : at[17]]:
        cx, cz = math.floor(x), math.floor(z)
        level = min(level, min(top.get((cx + a, cz + b), 999) for a in (-2, 0, 2) for b in (-2, 0, 2)) - 1)
        if level < LAKE:
            break
        wide = 4 if level < 150 else 3
        for a in range(-wide, wide + 1):
            for b in range(-wide, wide + 1):
                if a * a + b * b <= wide * wide + 1:
                    bed.setdefault((cx + a, cz + b), level)
    for (x, z), y in bed.items():
        if (x, z) not in top:
            continue
        near = [bed.get((x + a, z + b), y) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        for k in range(y + 1, top[x, z] + 1):
            B.pop((x, k, z), None)
        low = min(*near, y)
        for k in range(low, y + 1):
            B[x, k, z] = "water"
        for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            for k in range(low - 2, y + (0 if not a and not b else 1)):
                if bed.get((x + a, z + b), k - 1) < k or not a and not b and k < low:
                    if B.get((x + a, k, z + b)) != "water" and (a or b or k < low):
                        B.setdefault(
                            (x + a, k, z + b), "mossy_cobblestone" if hsh(x + k, z, 24) < 0.4 else "stone"
                        )
        top[x, z] = y
    return set(bed)


# On the lake: (degrees, radius, quarter turns, half width, half depth, floor above)
HOMES = [
    (486, 206, 3, 5, 4, 0),
    (497, 168, 1, 6, 4, 2),
    (504, 207, 3, 6, 4, 1),
    (513, 166, 1, 5, 4, 0),
    (521, 208, 3, 5, 4, 2),
    (530, 164, 1, 6, 4, 1),
    (538, 206, 3, 5, 4, 1),
    (547, 160, 1, 5, 4, 2),
]


def village(B, way, at):
    """Houses on piles, their jetties, boats and hundreds of paper lanterns over the water."""
    for i, (a, far, _, hw, hd, up) in enumerate(HOMES):
        x, _, z = polar(a, far, 0)
        x, z = round(x), round(z)
        side = 1 if far < 185 else -1  # the door looks at the water in the middle
        n = [0, 1, 2, 3][round((math.degrees(math.atan2(x * side, -z * side)) % 360) / 90) % 4]
        n = (n + 2) % 4
        D = spin(house(hw, hd, up, (LANT, BOOK, WOOL, CUSH, AZAL), 60 + i), n)
        low = LAKE + 2 - FLOOR
        for (p, y, q), b in D.items():
            B[x + p, y + low, z + q] = b
        for p in (-hw, 0, hw):
            for q in (-hd, 0, hd):
                u, v = (p, q) if n % 2 == 0 else (q, p)
                for y in range(80, LAKE + 2):
                    B[x + u, y, z + v] = "stripped_dark_oak_log"
        for p in range(-hw - 3, hw + 4):  # a deck all around
            for q in range(-hd - 4, hd + 5):
                u, v = (p, q) if n % 2 == 0 else (q, p)
                if (x + u, LAKE + 1, z + v) not in B or B[x + u, LAKE + 1, z + v] == "water":
                    B[x + u, LAKE + 1, z + v] = "dark_oak_planks" if (p + q) % 5 else "spruce_planks"
                if abs(p) == hw + 3 and q % 4 == 0:
                    B[x + u, LAKE + 2, z + v] = "dark_oak_fence"
                    B[x + u, LAKE + 3, z + v] = "lantern"
    for i, a in enumerate(range(470, 562, 7)):  # small boats with a lantern
        x, _, z = map(round, polar(a, 186 + 9 * math.sin(i * 2.4), 0))
        if B.get((x, LAKE, z)) == "water" and (x, LAKE + 1, z) not in B:
            for q in range(-2, 3):
                for p in (-1, 0, 1):
                    if abs(q) < 2 or not p:
                        B[x + p, LAKE + 1, z + q] = "spruce_slab" if p or abs(q) == 2 else "dark_oak_slab"
            B[x, LAKE + 2, z] = "spruce_fence"
            B[x, LAKE + 3, z] = "lantern"


def lanterns(B, clear):
    """Paper lanterns that rise over the lake: small balloons of light, away from the way."""
    for i in range(150):
        a, far = 466 + 98 * hsh(i, 1, 61), 150 + 66 * hsh(i, 2, 61)
        x, y, z = map(round, polar(a, far, LAKE + 16 + 62 * hsh(i, 3, 61) ** 1.4))
        cells = [(x + p, y + k, z + q) for p in (0, 1) for k in (0, 1, 2) for q in (0, 1)]
        if any(c in B or c in clear for c in cells):
            continue
        for c in cells:
            B[c] = (
                "ochre_froglight" if c[1] == y else "orange_stained_glass" if i % 3 else "red_stained_glass"
            )


def heart(B, way, at):
    """The crystal cave, and the chimney that goes up through the mountain."""
    mouth = way[at[22] : at[25] + 1]
    glow = (
        ("amethyst_block", 0.36),
        ("calcite", 0.2),
        ("smooth_basalt", 0.28),
        ("pearlescent_froglight", 0.05),
    )
    gems = (*glow, ("purple_stained_glass", 0.08))
    inside = tube(mouth, lambda i: 12.5 + 3 * noise(i, 0, 9, 31))
    shaft = tube([(0, y, 0) for y in range(98, RIM + 12)], lambda i: SHAFT + max(0, (i - 150) / 5))
    wall = lambda x, y, z: pick(
        noise(x + y, z + y * 2 + 300, 5, 32) * 0.84 + hsh(x + y * 5, z - y, 33) * 0.16, *gems
    )
    for c in inside | shaft:
        for n in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            for k in (1, 2):
                q = c[0] + n[0] * k, c[1] + n[1] * k, c[2] + n[2] * k
                far = math.hypot(q[0], q[2])
                if (
                    q not in inside
                    and q not in shaft
                    and (far < 128 or q in B)
                    and (far > 20 or q[1] < RIM - 2 or q in B)
                ):
                    B[q] = wall(*q)
    for c in inside | shaft:
        B.pop(c, None)
    for k in range(8):  # veins of light that climb with the riders
        for y in range(94, RIM - 4):
            a = k * math.tau / 8 + y / 26
            for far in (SHAFT, SHAFT + 1):
                x, z = round(far * math.cos(a)), round(far * math.sin(a))
                if (x, y, z) in B:
                    B[x, y, z] = "pearlescent_froglight" if k % 2 else "amethyst_block"
    return inside | shaft


ISLE = 246  # its ground: the pagoda just fits under the top of the world, and its stage is at its third floor


def isle(B):
    """The pagoda in the clouds: where the race starts and ends."""
    cx, cz, y = 0, -66, ISLE
    T = {}
    for x in range(-34, 35):
        for z in range(-34, 35):
            r = math.hypot(x, z) / (26 + 6 * noise(x + 60, z + 60, 8, 41))
            if r > 1:
                continue
            T[cx + x, cz + z] = y
            for k in range(int(4 + 26 * (1 - r) ** 0.7 * (0.6 + 0.6 * noise(x + 90, z + 90, 5, 42)))):
                B[cx + x, y - k, cz + z] = (
                    ("moss_block" if hsh(x, z, 43) < 0.4 else "grass_block")
                    if k == 0
                    else "dirt"
                    if k < 3
                    else pick(hsh(x + k, z, 44), ("stone", 0.5), ("tuff", 0.3), ("calcite", 0.2))
                )
    for (x, h, z), b in pagoda().items():
        B[cx - 11 + x, h - 100 + y + 1, cz + z] = b
    for x, z, size in ((-22, -84, "moyen"), (12, -86, "grand"), (10, -44, "grand"), (-14, -44, "moyen")):
        tree(B, x, z, y, "cerisier", size, 6, 1)
    for (x, z), k in T.items():
        if hsh(x, z, 45) < 0.3 and (x, k + 1, z) not in B:
            B[x, k + 1, z] = petals("pink_petals", x, z, 6)


def vallee(g):
    way, at = curve([polar(a, r, y) for a, r, y, _ in WAY])
    T = heights(way)
    B, top = surface(T)
    wet = river(B, top, way, at)
    air = heart(B, way, at)
    clear = air | tube(way, lambda i: 8.5)
    wide = tube(way, lambda i: 10.5)  # what is built stays a little farther than what grows
    table = around(way, CAVE)
    # the wonders, before the trees: they take the best places
    merveilles.shrine(B, top, 112, 62, 190, wide)
    merveilles.springs(B, top, 62, 66, 186, wide)
    px, _, pz = merveilles.great_pagoda(B, 14, 152, top)
    merveilles.torii_path(B, top, way, at[10] - 24, at[13] + 6, wide)
    bridges = sum(
        merveilles.hanging_bridge(B, top, way, k, 13 + n % 3 * 2, n % 3 == 1)
        for n, k in enumerate(range(at[3] + 20, at[8], 24))
    )
    assert bridges > 4, bridges
    village(B, way, at)
    x, _, z = polar(145, 134, 0)
    front = angle((0, 0, 0), (x, 0, z))
    merveilles.niche(B, top, x, LAKE, z, front)
    stand(B, merveilles.buddha(), x, LAKE + 1, z, front, wide)
    gx, _, gz = polar(119, 186, 0)
    k = min(range(len(way)), key=lambda i: math.dist((way[i][0], way[i][2]), (gx, gz)))
    toward = angle(way[k - 6], way[k + 6])
    great_gate(B, round(way[k][0]), LAKE - 6, round(way[k][2]), 17, 50, toward)
    merveilles.itsukushima(B, way[k][0], way[k][2], toward)
    for a, inner, outer, colours in (
        (131, 163, 209, ("white_concrete", "red_concrete", "black_concrete")),
        (199, 154, 206, ("orange_concrete", "white_concrete", "gold_block")),
    ):
        far, y = table[(a + 360) * 2]
        merveilles.carp(B, a, inner, outer, LAKE - 1, y + 17, colours, wide)
    x, _, z = map(round, polar(126.5, 205, 0))
    merveilles.mill(B, x + 11, z, LAKE - 2, top)
    for a, far in ((128, 214), (163, 215), (182, 213)):
        x, _, z = map(round, polar(a, far, 0))
        if (x, LAKE + 1, z) not in B:
            ornements.streamers(B, x, z, max(LAKE, top.get((x, z), 0)), a, wide)
    for (x, z), y in sorted(top.items()):  # trees, by country
        h, deg, d = T[x, z]
        q = hsh(x, z, 51)
        if (
            (x, z) in wet
            or y <= LAKE
            or math.hypot(x - px, z - pz) < 19
            or B.get((x, y, z)) not in ("grass_block", "moss_block", "podzol", "snow_block")
            or (x, y + 1, z) in B
        ):
            continue
        if B[x, y, z] == "snow_block":
            if q < 0.0065:
                pine(B, x, z, y, 8 + int(5 * hsh(z, x, 52)), 1, clear)
        elif 318 < deg < 412 and d < 46 and q < 0.0095:
            if d > 12:
                size = ("moyen", "grand", "ancien", "grand")[int(q * 420) % 4]
                tree(B, x, z, y, "cerisier", size, 2, 1, clear)
        elif 412 <= deg < 458 and d < 24:
            if q < 0.2:
                bamboos(B, [(x, z)], y, 3, 9, 17)
        elif q < 0.0062 and (deg < 414 or deg > 470 or r_over(x, z)):
            kind = "cerisier" if hsh(z, x, 53) < 0.55 else "erable"
            tree(B, x, z, y, kind, "grand" if q < 0.0035 else "moyen", 4, 0, clear)
        elif 0.3 < q < 0.46:
            B[x, y + 1, z] = petals("pink_petals", x, z, 5) if deg < 415 else "short_grass"
        elif 0.46 < q < 0.475:
            B[x, y + 1, z] = ("azalea", "flowering_azalea", "fern", "pink_tulip")[int(q * 4000) % 4]
    merveilles.on_lake(B, wide)
    lanterns(B, clear)
    for c in air | clear:
        B.pop(c, None)
    B |= merveilles.crystals(B, air, tube(way, lambda i: 9.2))
    isle(B)
    merveilles.edge_mist(B, EDGE)
    merveilles.cranes(B, way, at, wide)
    for c in tube(way, lambda i: 8.0):
        B.pop(c, None)
    stage(B, ISLE - 30)
    hoops(B, way, at, WAY, "pink_concrete", "pearlescent_froglight")
    print("vallee:", len(B), "blocks,", bridges, "bridges")
    return opened(g, B, way, at, WAY, clear, LAKE + 1)


def r_over(x, z):
    return math.hypot(x, z) > 172


if __name__ == "__main__":
    vallee(dict(x=0, glass="light_blue_stained_glass"))
