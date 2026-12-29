"""What one flies past in the valley (vallee.py): a giant Buddha, carps that leap over the way, a path of torii,
rice terraces, bridges, paper cranes, lotus flowers. Nothing of it stands in the way: « clear » stays empty."""

import math

from arenas import hsh, noise, pick
from decor import gate, haze, lamp, paste, pavilion, pine, ring
from pagoda import pagoda
from plane import angle, polar
from sculpte import ball, body, disc, stand

BRONZE = (
    ("waxed_oxidized_copper", 0.72),
    ("waxed_weathered_copper", 0.16),
    ("waxed_oxidized_cut_copper", 0.12),
)


def buddha():
    """Seated, his hands together, on a lotus: 48 blocks high."""
    D = {}
    skin = lambda x, y, z: pick(hsh(x * 3 + y, z * 5 - y, 301), *BRONZE)
    fold = lambda x, y, z: (  # his robe falls in folds from his left shoulder
        "waxed_weathered_cut_copper"
        if (y * 2 + abs(x + 3) + round(2 * math.sin(x / 3))) % 7 == 0
        else skin(x, y, z)
    )
    for k in range(5):  # the lotus
        for x in range(-24, 25):
            for z in range(-18, 25):
                a, r = math.atan2(z - 2, x), math.hypot(x / 1.15, z - 2)
                if r <= 15 + 3 * abs(math.cos(a * 8)) * (k / 3) + (k > 2):
                    D[x, k, z] = "pink_concrete" if r > 14 + k and k > 1 else "cherry_planks"
    ball(D, 0, 9, 3, 18, 5, 11, fold)  # crossed legs
    for s in (-1, 1):
        ball(D, s * 13, 9, 5, 7.5, 5, 7.5, fold)
        ball(D, s * 10, 28, -1, 5.5, 5, 5.5, fold)
        ball(D, s * 13, 20, 1, 4.5, 9, 5, fold)
        ball(D, s * 8, 14, 7, 6, 3.4, 4, fold)
    ball(D, 0, 21, -1, 11, 14, 7, fold)
    ball(D, 0, 27, 3, 4.5, 6, 3.6, skin)  # his bare chest
    ball(D, 0, 14, 10, 6, 2.6, 3.4, skin)  # his hands
    ball(D, 0, 33, 0, 4, 4, 4, skin)
    ball(D, 0, 40, 0, 6.6, 7.6, 6.4, skin)
    curls = lambda x, y, z: "waxed_weathered_copper" if (x + y + z) % 2 else "waxed_oxidized_cut_copper"
    ball(D, 0, 42.5, -1.2, 7, 6.6, 6.4, curls, cut=lambda x, y, z: y > 43 or z < 0)
    ball(D, 0, 49, -1, 3.2, 2.6, 3.2, curls)
    for s in (-1, 1):
        ball(D, s * 7, 38, 0, 1, 4.4, 1.6, skin)  # long ears
        for x in (2, 3, 4):  # his eyes are closed
            D[s * x, 40, 6 if x < 4 else 5] = "dark_prismarine"
            D[s * x, 42, 6 if x < 4 else 5] = "waxed_weathered_cut_copper"
    for y in (37, 38, 39):
        D[0, y, 7] = skin(0, y, 7)
    for x in (-2, -1, 0, 1, 2):
        D[x, 35, 5] = "dark_prismarine"
    D[0, 43, 6] = "gold_block"
    halo = lambda p, k: (
        "ochre_froglight"
        if 12 < math.hypot(p, k)
        else "gold_block"
        if round(math.degrees(math.atan2(k, p))) % 30 < 6
        else None
    )
    disc(D, 0, 40, 14, -8, halo)
    for s in (-1, 1):  # great stone lamps at his feet
        for x, z in ((22, 12), (20, 21)):
            for k in range(6):
                D[s * x, k, z] = "polished_blackstone" if k < 4 else "ochre_froglight"
            for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                D[s * x + a, 6, z + b] = "deepslate_tiles"
    return D


def niche(B, top, x, y, z, yaw):
    """The hollow of the cliff where the Buddha sits: an arch cut in the rock, its walls lined."""
    a = math.radians(yaw)
    x, z = round(x), round(z)
    free, floor = set(), {}
    for p in range(-60, 61):
        for q in range(-60, 61):
            u, v = p * math.cos(a) + q * math.sin(a), -p * math.sin(a) + q * math.cos(a)
            if -11 <= v <= 40 and abs(u) <= 27 + max(0, v) * 0.3 and (x + p, z + q) in top:
                wide = 27 + max(0, v) * 0.3
                high = 34 + 24 * math.sqrt(1 - (u / wide) ** 2)
                floor[x + p, z + q] = v
                free.update((x + p, k, z + q) for k in range(y + 1, y + round(high) + (99 if v > 9 else 0)))
    for c in free:
        B.pop(c, None)
    for c in free:
        for n in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)):
            q = c[0] + n[0], c[1] + n[1], c[2] + n[2]
            if q not in free and q not in B and q[1] <= top.get((q[0], q[2]), 0):
                B[q] = pick(
                    noise(q[0] + q[2] + 300, q[1] * 3, 6, 302),
                    ("stone", 0.45),
                    ("andesite", 0.2),
                    ("calcite", 0.35),
                )
    for (p, q), v in floor.items():
        if B.get((p, y, q)) != "water" or v < 24:
            old = top[p, q]
            for k in range(min(old, y) - 1, y + 1):
                B[p, k, q] = "stone_bricks" if hsh(p, q, 303) < 0.6 else "polished_andesite"
        top[p, q] = min(top[p, q], y)


def carp(B, a, inner, outer, base, top, colours, clear):
    """A koi that leaps out of the lake, over the way, and falls back beyond it."""
    x1, _, z1 = polar(a, inner, 0)
    x2, _, z2 = polar(a, outer, 0)
    n = 90
    line = []
    for i in range(n):
        t = i / (n - 1)
        turn = math.radians(-6 + 158 * t)  # from its tail, in the water, to its head
        way = (1 - math.cos(turn)) / 2
        r = 1.2 + 4.4 * math.sin(math.pi * min(1, 0.06 + 0.86 * t)) ** 0.8
        line.append((x1 + (x2 - x1) * way, base + (top - base) * math.sin(turn), z1 + (z2 - z1) * way, r))
    white, spot, dark = colours

    def skin(c, t, up):
        if up < -0.55:
            return "white_concrete"
        if t > 0.93:
            return spot
        if noise(t * 60 + 90, up * 6 + 90, 7, 311 + int(a)) > 0.56:
            return spot
        return dark if up > 0.8 and noise(t * 60 + 40, 60, 3, 312) > 0.62 else white

    D = {}
    body(D, line, skin, clear)
    side = math.radians(a)
    sx, sz = math.cos(side), math.sin(side)
    for i, (x, y, z, r) in enumerate(line):  # the fins: along its back, at its sides, and its tail
        t = i / n
        up = 1 if 0.32 < t < 0.68 else 0
        p, q = line[max(0, i - 1)], line[min(n - 1, i + 1)]
        fx, fy = math.hypot(q[0] - p[0], q[2] - p[2]), q[1] - p[1]
        m = math.hypot(fx, fy) or 1
        ox, oy, oz = (
            -fy / m * (x2 - x1) / math.hypot(x2 - x1, z2 - z1),
            fx / m,
            -fy / m * (z2 - z1) / math.hypot(x2 - x1, z2 - z1),
        )
        for k in range(up * 4):
            D.setdefault(tuple(math.floor(c + o * (r + k)) for c, o in zip((x, y, z), (ox, oy, oz))), spot)
        for s in (-1, 1):
            for k in range(6 if 0.7 < t < 0.76 else 9 if t < 0.05 else 0):
                D.setdefault(
                    (
                        math.floor(x + s * sx * (r + k * 0.7)),
                        math.floor(y - k * 0.4),
                        math.floor(z + s * sz * (r + k * 0.7)),
                    ),
                    "white_concrete" if k > 3 else spot,
                )
    x, y, z, r = line[-4]
    for s in (-1, 1):  # its eyes
        for p, b in ((r + 0.4, "gold_block"), (r + 1.0, "black_concrete")):
            D[math.floor(x + s * sx * p), math.floor(y + 1), math.floor(z + s * sz * p)] = b
    for i in range(70):  # the splash
        t, far = math.tau * hsh(i, 1, 313), 4 + 6 * hsh(i, 2, 313)
        high = int(1 + 9 * hsh(i, 3, 313) * (1 - abs(far - 7) / 5))
        for k in range(high):
            c = math.floor(x1 + far * math.cos(t)), base + 1 + k, math.floor(z1 + far * math.sin(t))
            D.setdefault(c, "white_stained_glass" if (i + k) % 3 else "light_blue_stained_glass")
    for c, b in D.items():
        if c not in clear:
            B[c] = b


def crane(size, edge):
    """A paper crane, its wings up."""
    D = {}
    for i in range(size + 1):
        t = i / size
        for s in (-1, 1):  # wings: they narrow and rise
            a, b = round(-size * 0.34 * (1 - t) - 1 + 2 * t), round(size * 0.3 * (1 - t) + 2 * t)
            for v in range(a, b + 1):
                D[s * i, round(t**1.3 * size * 0.62), v] = (
                    edge if v in (a, b) or i == size else "white_concrete"
                )
    for i in range(round(size * 0.5) + 1):
        w = 1 if i < size * 0.2 else 0
        for u in range(-w, w + 1):
            D[u, round(i * 0.95), round(size * 0.28 + i * 0.75)] = "white_concrete"  # neck
            D[u, round(i * 0.8), round(-size * 0.3 - i)] = edge if not w else "white_concrete"  # tail
        for k in (-1, 0):
            D[0, k, i - round(size * 0.25)] = "white_concrete"
    k, v = round(size * 0.475), round(size * 0.28 + size * 0.375)
    for i in range(1, 4):  # the head, folded down
        D[0, k - i // 2, v + i] = edge
    return D


def cranes(B, way, at, clear):
    """Flights of paper cranes beside the way: they fly with the riders."""
    edges = ("pink_concrete", "red_concrete", "gold_block", "light_blue_concrete")
    put = 0
    for i, k in enumerate(range(26, at[24] - 20, 34)):
        if i % 6 == 5:
            continue
        side = 1 if i % 2 else -1
        x, y, z = way[k]
        yaw = angle(way[k - 5], way[k + 5])
        r = math.radians(yaw)
        far, size = 17 + 9 * hsh(i, 1, 321), 7 + round(5 * hsh(i, 2, 321))
        for flock in range(1 + (i % 3 == 0) * 2):
            off = far + flock * 12
            p = (
                x + side * off * math.cos(r) - 9 * flock * -math.sin(r),
                y + 3 + 7 * hsh(i, 3, 321) + 3 * flock,
                z + side * off * math.sin(r) - 9 * flock * math.cos(r),
            )
            if math.hypot(p[0], p[2]) > 214 or p[1] > 300:
                continue
            box = [
                (round(p[0]) + a, round(p[1]) + b, round(p[2]) + c)
                for a in range(-9, 10, 3)
                for b in range(-3, 10, 3)
                for c in range(-9, 10, 3)
            ]
            if any(c in B for c in box):
                continue
            stand(B, crane(size - flock * 2, edges[(i + flock) % 4]), *p, yaw + side * 8, clear)
            put += 1
    assert put >= 12, put


def lotus(B, x, z, y, r, s, clear):
    """A flower as large as a house, lying on the water, a light in its heart."""
    pinks = ("pink_concrete", "pink_wool", "cherry_planks", "white_concrete")
    for turn, (size, lift, n) in enumerate(((r, 0.45, 9), (r * 0.72, 0.8, 7), (r * 0.44, 1.25, 5))):
        w = math.ceil(size) + 1
        for a in range(-w, w + 1):
            for c in range(-w, w + 1):
                far, t = math.hypot(a, c), math.atan2(c, a) + turn * 0.4 + s
                edge = size * (0.5 + 0.5 * abs(math.cos(t * n / 2)) ** 0.7)
                if far > edge:
                    continue
                high = round((far / size) ** 2 * size * lift)
                for k in range(max(0, high - 1), high + 1):
                    here = x + a, y + 1 + k, z + c
                    if here not in clear:
                        B[here] = pinks[0] if far > edge - 1.3 else pinks[1 + turn]
    for a, c, k in ((0, 0, 1), (0, 0, 2), (1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1)):
        B[x + a, y + 1 + k, z + c] = "ochre_froglight" if (a, c) == (0, 0) else "yellow_concrete"


def pads(B, x, z, y, r, s):
    """A lily pad one could stand on, its notch turned to any side."""
    for a in range(-r, r + 1):
        for c in range(-r, r + 1):
            t = (math.atan2(c, a) + s) % math.tau
            if math.hypot(a, c) <= r + 0.3 and t > 0.45 and B.get((x + a, y, z + c)) == "water":
                rib = min(t % 0.9, 0.9 - t % 0.9) * math.hypot(a, c) < 0.5
                B[x + a, y, z + c] = "moss_block" if rib or math.hypot(a, c) > r - 0.8 else "green_terracotta"


def on_lake(B, clear):
    """Flowers, pads and small floating lights, wherever the lake is free."""
    free = lambda x, z, r: all(
        B.get((x + a, 92, z + c)) == "water" and not any((x + a, k, z + c) in B for k in (93, 95, 98, 103))
        for a in range(-r, r + 1, 2)
        for c in range(-r, r + 1, 2)
    )
    flowers = 0
    for i in range(900):
        x, _, z = map(round, polar(103 + 102 * hsh(i, 1, 331), 140 + 74 * hsh(i, 2, 331), 0))
        if flowers < 14 and free(x, z, 7):
            lotus(B, x, z, 92, 5 + round(3 * hsh(i, 3, 331)), i, clear)
            for k in range(3):
                t = i + k * 2.1
                pads(B, round(x + 11 * math.cos(t)), round(z + 11 * math.sin(t)), 92, 3 + k, t)
            flowers += 1
        elif i > 500 and free(x, z, 4):
            pads(B, x, z, 92, 3 + i % 3, i)
    assert flowers >= 8, flowers
    for i in range(900):  # paper lanterns that drift
        x, _, z = map(round, polar(103 + 102 * hsh(i, 4, 331), 146 + 66 * hsh(i, 5, 331), 0))
        if free(x, z, 1):
            B[x, 92, z] = "ochre_froglight"
            B[x, 93, z] = ("orange_stained_glass", "white_stained_glass", "pink_stained_glass")[i % 3]


def streamers(B, x, z, y, s, clear):
    """Carp streamers on a tall mast."""
    for k in range(1, 27):
        B[x, y + k, z] = "stripped_birch_log"
    B[x, y + 27, z] = "gold_block"
    a = math.radians(40 + 25 * hsh(x, z, 341))
    for n, (skin, belly) in enumerate(
        (
            ("black_wool", "white_wool"),
            ("red_wool", "white_wool"),
            ("blue_wool", "light_blue_wool"),
            ("pink_wool", "white_wool"),
        )
    ):
        long, y0 = 13 - 2 * n, y + 23 - 5 * n
        for i in range(long + 3):
            wave = round(1.2 * math.sin(i / 2.6 + n + s))
            for u in (-1, 0, 1):
                for k in (-1, 0, 1):
                    if abs(u) + abs(k) == 2 and i > long - 4 or i > long and (k == 0 or u):
                        continue
                    c = (
                        round(x + (i + 1) * math.cos(a) - u * math.sin(a)),
                        y0 + k + wave * (i > 2),
                        round(z + (i + 1) * math.sin(a) + u * math.cos(a)),
                    )
                    if c in clear or c in B and "log" in B[c]:
                        continue
                    B[c] = (
                        "white_wool"
                        if i == 0
                        else "gold_block"
                        if i == 2 and u and not k
                        else belly
                        if k < 0 or i % 3 == 0
                        else skin
                    )


def torii_path(B, top, way, first, last, clear):
    """Hundreds of steps under a tunnel of red gates, all along the forest, beside its river."""
    n = 0

    def beside(k):
        yaw = math.radians(angle(way[k - 4], way[k + 4]))
        return math.floor(way[k][0] + 8 * math.cos(yaw)), 0, math.floor(way[k][2] + 8 * math.sin(yaw))

    for k in range(first, last, 6):
        x, _, z = beside(k)
        yaw = angle(way[k - 4], way[k + 4])
        turn = 1 if abs(math.sin(math.radians(yaw))) > 0.7 else 0  # across the way
        y = max(top.get((x + (0 if turn else a), z + (a if turn else 0)), 0) for a in (-3, 0, 3))
        if not y:
            continue
        gate(B, x, y + 1, z, 3, 7, turn)
        for a in (-3, 3):
            c = (x, z + a) if turn else (x + a, z)
            for h in range(top.get(c, y), y + 1):
                B[c[0], h, c[1]] = "polished_blackstone"
        n += 1
        if n % 3 == 0:
            for a in (-6, 6):
                c = (x, z + a) if turn else (x + a, z)
                if c in top:
                    lamp(B, *c, top[c])
    for k in range(first, last):
        x, _, z = beside(k)
        for a in (-1, 0, 1):
            for c in (-1, 0, 1):
                y = top.get((x + a, z + c))
                if y and "log" not in B.get((x + a, y, z + c), "") and B.get((x + a, y, z + c)) != "water":
                    B[x + a, y, z + c] = pick(
                        hsh(x + a, z + c, 351),
                        ("stone_bricks", 0.5),
                        ("polished_andesite", 0.3),
                        ("mossy_stone_bricks", 0.2),
                    )
    assert n > 20, n


def hanging_bridge(B, top, way, k, down, red=False):
    """From one side of the gorge to the other, well under the way. Returns whether both sides hold it."""
    x, y, z = way[k]
    r = math.hypot(x, z)
    ux, uz = x / r, z / r
    y = math.floor(y) - down
    ends = []
    for s in (-1, 1):
        far = next(
            (d for d in range(5, 40) if top.get((round(x + s * d * ux), round(z + s * d * uz)), 0) >= y), None
        )
        if far is None:
            return False
        ends.append(s * (far + 1))
    a, b = ends
    for i in range(int((b - a) * 2) + 1):
        d = a + i / 2
        t = (d - a) / (b - a)
        sag = round((5 if red else -4) * 4 * t * (1 - t))
        for w in range(-6, 7):
            p = w / 2
            c = round(x + d * ux - p * uz), y + sag, round(z + d * uz + p * ux)
            if abs(p) <= 1.6:
                B[c] = (
                    "stripped_mangrove_wood" if red else "spruce_planks" if i // 2 % 3 else "dark_oak_planks"
                )
            elif abs(p) <= 2.5:
                B[c] = "stripped_mangrove_wood" if red else "stripped_dark_oak_wood"
                B[c[0], c[1] + 1, c[2]] = "mangrove_fence" if red else "dark_oak_fence"
                if i % 16 == 8:
                    B[c[0], c[1] + 2, c[2]] = "lantern"
    return True


def ledge(B, top, a, far, r, y):
    """A flat place cut in the slope, its edge held by a wall. Returns its middle."""
    cx, _, cz = map(round, polar(a, far, 0))
    for x in range(-r - 1, r + 2):
        for z in range(-r - 1, r + 2):
            here = math.hypot(x, z)
            if here > r + 0.4:
                continue
            c = cx + x, cz + z
            for k in range(y + 1, max(y + 14, top.get(c, 0)) + 1):
                B.pop((c[0], k, c[1]), None)
            for k in range(min(y, top.get(c, y)) - 1, y):
                B[c[0], k, c[1]] = "stone_bricks" if hsh(c[0] + k, c[1], 361) < 0.7 else "mossy_stone_bricks"
            B[c[0], y, c[1]] = "polished_andesite" if here < 4 else "snow_block"
            top[c] = y
    # behind it the slope stands as a wall of rock
    for x in range(-r - 2, r + 3):
        for z in range(-r - 2, r + 3):
            c = cx + x, cz + z
            if r + 0.4 < math.hypot(x, z) <= r + 1.7 and top.get(c, 0) > y:
                for k in range(y, top[c]):
                    B.setdefault((c[0], k, c[1]), "stone" if hsh(c[0] + k, c[1], 362) < 0.6 else "andesite")
    return cx, cz


def shrine(B, top, a, far, y, clear):
    """A shrine on the shoulder of the mountain, its stairs and its gates down the slope."""
    x, z = ledge(B, top, a, far, 12, y)
    ux, _, uz = polar(a, 1, 0)
    turn = 1 if abs(ux) > abs(uz) else 0
    paste(B, pavilion(0, 5, 6, over=3).B, round(x - 4 * ux), round(z - 4 * uz), y=y + 1)
    for p in (-4, 4):
        lamp(B, round(x + 7 * ux - p * uz), round(z + 7 * uz + p * ux), y)
    for k in range(9):
        d = 11 + 6 * k
        c = round(x + d * ux), round(z + d * uz)
        if c in top and all((c[0], top[c] + h, c[1]) not in clear for h in range(1, 10)):
            gate(B, c[0], top[c] + 1, c[1], 4, 8, turn)
            for p in (-4, 4):
                q = (c[0], c[1] + p) if turn else (c[0] + p, c[1])
                for h in range(top.get(q, top[c]) - 1, top[c] + 1):
                    B[q[0], h, q[1]] = "polished_blackstone"
    for d in range(10, 62):
        for p in (-1, 0, 1):
            c = round(x + d * ux - p * uz), round(z + d * uz + p * ux)
            if c in top:
                B[c[0], top[c], c[1]] = "stone_bricks" if hsh(*c, 363) < 0.6 else "polished_andesite"


def springs(B, top, a, far, y, clear):
    """Hot water in the snow, and its steam."""
    x, z = ledge(B, top, a, far, 11, y)
    for p in range(-11, 12):
        for q in range(-11, 12):
            r = math.hypot(p, q) * (0.85 + 0.35 * noise(p + 60, q + 60, 5, 371))
            c = x + p, z + q
            if r < 6.4:
                B[c[0], y, c[1]] = "water"
                B[c[0], y - 1, c[1]] = "magma_block" if hsh(p, q, 372) < 0.12 else "smooth_basalt"
            elif r < 8:
                for k in range(1 + (hsh(p, q, 373) > 0.6)):
                    B[c[0], y + k, c[1]] = "stone" if hsh(q, p, 374) < 0.6 else "andesite"
    for p, q in ((-7, 0), (3, 7), (5, -6)):
        c = x + p, z + q
        B[c[0], y - 1, c[1]] = "hay_block"
        B[c[0], y, c[1]] = "campfire[lit=true,signal_fire=true]"
        for k in (1, 2, 3):
            B.pop((c[0], y + k, c[1]), None)
    pine(B, x - 7, z + 6, y, 9, 5, clear)
    for p, q in ((0, -9), (8, 3), (-5, 8)):
        lamp(B, x + p, z + q, y)


def mill(B, x, z, y, top):
    """A wheel that turns in the river, beside its house."""
    for a, b in ring(6, 0.8):
        for w in (0, 1, 2):
            B[x + w, y + 5 + b, z + a] = "spruce_planks" if w != 1 else "stripped_spruce_log[axis=x]"
    for k in range(8):
        t = k * math.tau / 8
        for r in range(1, 8):
            c = x + 1, y + 5 + round(r * math.sin(t)), z + round(r * math.cos(t))
            B[c] = "stripped_dark_oak_wood"
            if r == 7:
                for w in (0, 2):
                    B[x + w, c[1], c[2]] = "dark_oak_planks"
    for w in range(-3, 4):
        B[x + w, y + 5, z] = "stripped_dark_oak_log[axis=x]"


def edge_mist(B, edge):
    """Banks of mist all around the land, so that it stands on a sea of clouds."""
    for i in range(84):
        a, far = i * 360 / 84 + 5 * hsh(i, 1, 381), edge - 8 + 6 * hsh(i, 2, 381)
        x, _, z = map(round, polar(a, far, 0))
        long, wide = 11 + round(6 * hsh(i, 3, 381)), 6 + round(4 * hsh(i, 4, 381))
        long, wide = min(long, 235 - abs(x)), min(wide, 235 - abs(z))
        if long > 3 and wide > 3:
            haze(B, x, 72 + round(16 * hsh(i, 5, 381)), z, long, wide, i)


def great_pagoda(B, a, far, top):
    """The pagoda of the forest, on its own hill."""
    x, _, z = map(round, polar(a, far, 0))
    y = max(top.get((x + p, z + q), 0) for p in (-9, 0, 9) for q in (-9, 0, 9))
    for p in range(-12, 13):
        for q in range(-12, 13):
            if math.hypot(p, q) < 14:
                for k in range(min(y, top.get((x + p, z + q), y)) - 1, y + 1):
                    B[x + p, k, z + q] = (
                        "stone_bricks" if hsh(x + p + k, z + q, 391) < 0.7 else "mossy_stone_bricks"
                    )
                for k in range(y + 1, y + 12):
                    B.pop((x + p, k, z + q), None)
                top[x + p, z + q] = y
    for (p, h, q), b in pagoda().items():
        B[x + p, h - 100 + y + 1, z + q] = b
    return x, y, z


def crystals(B, inside, clear):
    """Points of amethyst as high as trees, from the walls of the cave towards who flies there."""
    walls = sorted(
        c
        for c in inside
        if any(
            (c[0] + a, c[1] + k, c[2] + b) not in inside
            for a, k, b in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
        )
    )
    out = {}
    for i in range(150):
        x, y, z = walls[int(hsh(i, 1, 401) * (len(walls) - 1))]
        d = [2 * hsh(i, k, 402) - 1 for k in (1, 2, 3)]
        d[1] += 0.6 if (x, y - 1, z) not in inside else -0.6 if (x, y + 1, z) not in inside else 0
        n = math.dist(d, (0, 0, 0)) or 1
        long = 4 + 7 * hsh(i, 4, 402)
        skin = ("amethyst_block", "purple_stained_glass", "pink_stained_glass", "magenta_stained_glass")[
            i % 4
        ]
        for k in range(int(long * 2)):
            t = k / (long * 2)
            r = 1.5 * (1 - t)
            p = [c + e / n * k / 2 for c, e in zip((x, y, z), d)]
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    for c in (-1, 0, 1):
                        if math.sqrt(a * a + b * b + c * c) <= r:
                            q = math.floor(p[0]) + a, math.floor(p[1]) + b, math.floor(p[2]) + c
                            if q in inside and q not in clear:
                                out[q] = "pearlescent_froglight" if k == 0 else skin
    return out


def itsukushima(B, x, z, yaw):
    """Small lamps in the water, on both sides of the great gate."""
    r = math.radians(yaw)
    for k in range(-5, 6):
        for s in (-1, 1):
            c = (
                round(x + s * 9 * math.cos(r) - k * 7 * math.sin(r)),
                round(z + s * 9 * math.sin(r) + k * 7 * math.cos(r)),
            )
            if B.get((c[0], 92, c[1])) == "water":
                B[c[0], 92, c[1]] = "polished_blackstone"
                B[c[0], 93, c[1]] = "polished_blackstone_wall"
                B[c[0], 94, c[1]] = "ochre_froglight"
                B[c[0], 95, c[1]] = "polished_blackstone_slab"
