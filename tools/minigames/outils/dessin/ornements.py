"""Carp streamers, paper cranes and ships."""

import math

from outils.dessin.bruit import hsh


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


SEA = 84  # surface of the water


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
