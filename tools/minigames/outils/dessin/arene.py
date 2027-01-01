"""The walled arena: themed rock around a floor of several layers, for the games that need nothing else."""

import math

from outils.dessin.bruit import hsh, noise, pick


def arena(g):
    """Play area walled by themed rock, open sky, with a balcony on the north side."""
    B = {}
    cx, h = g["x"], g["half"]
    o = h + 1
    top = max(g["layers"]) + 9
    P = g["rock"]
    for x in range(-o - 16, o + 17):
        for z in range(-o - 16, o + 17):
            m = max(abs(x), abs(z))
            d = math.hypot(x, z)
            if m <= h:
                B[cx + x, 65, z] = g["rock"][0][0]
                B[cx + x, 66, z] = g["glow"]
                B[cx + x, 67, z] = g["bottom"]
                continue
            lim = o + 7 + 7 * noise(x + 200, z + 200, 7, g["x"]) - max(0, d - o * 1.2) * 0.35
            if m > lim:
                continue
            t = (m - o) / max(1, lim - o)
            hi = (
                top
                + int((g["peak"] * noise(x + 90, z + 90, 6, 3)) * (1 - t) * (0 if m == o else 1))
                - int(26 * t**2)
            )
            for y in range(60 + int(16 * t), hi + 1):
                b = pick(hsh(x * 3 + y * 17, z * 5 - y * 11, 4), *P)
                if m == o and (y - 68) % 8 == 0 and 66 < y < top:
                    b = g["trim"]
                B[cx + x, y, z] = b
    # balcony cut in the north wall
    y = top - 1
    z0, z1 = -o - 6, -o
    for x in range(-8, 9):
        for z in range(z0, z1 + 1):
            for k in range(1, 26):
                B.pop((cx + x, y + k, z), None)
            B[cx + x, y, z] = g["deck"] if (x + z) % 4 else g["trim"]
        B[cx + x, y + 1, z1] = g["glass"]
        B[cx + x, y + 2, z1] = g["glass"]
        for k in range(3, 6):
            B[cx + x, y + k, z1] = "barrier"
        for k in range(1, 5):
            B[cx + x, y + k, z0 - 1] = pick(hsh(x, k, 8), *P)
    for z in range(z0, z1 + 1):
        for s in (-9, 9):
            for k in range(0, 6):
                B[cx + s, y + k, z] = pick(hsh(z, k + s, 8), *P) if k < 4 else "barrier"
    for x in (-8, 8):
        for z in (z0, z1 - 1):
            B[cx + x, y + 1, z] = "polished_blackstone_wall"
            B[cx + x, y + 2, z] = g["lamp"]
    g["wait"] = (cx, y + 1, z0 + 3)
    g["span"] = (z0 - 1, y + 8)
    for ly in g["layers"]:
        for x in range(-h + 3, h, 6):
            for z in range(-h + 3, h, 6):
                B[cx + x, ly + 4, z] = "light[level=13]"
        for x in range(-h, h + 1):
            for z in range(-h, h + 1):
                B[cx + x, ly, z] = g["block"]
    return B
