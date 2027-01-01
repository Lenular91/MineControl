"""Chance that is always the same, and the height of the ground: what every drawing starts from."""

import math

G = 100


def hsh(x, z, s=0):
    n = (x * 374761393 + z * 668265263 + s * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535


def noise(x, z, scale, s=0):
    x /= scale
    z /= scale
    i, j = math.floor(x), math.floor(z)
    f, g = x - i, z - j
    f = f * f * (3 - 2 * f)
    g = g * g * (3 - 2 * g)
    a, b, c, d = hsh(i, j, s), hsh(i + 1, j, s), hsh(i, j + 1, s), hsh(i + 1, j + 1, s)
    return (a + (b - a) * f) * (1 - g) + (c + (d - c) * f) * g


def pick(r, *w):
    t = 0
    for b, p in w:
        t += p
        if r < t:
            return b
    return w[-1][0]


def crystal(B, cx, cz, y0, h, r):
    for k in range(h):
        t = k / (h - 1)
        rr = r * math.sin(math.pi * min(1, max(0.03, t)) ** 0.8)
        tx, _tz = cx + math.sin(t * 3) * 1.2, cz
        for x in range(-r - 2, r + 3):
            for z in range(-r - 2, r + 3):
                d = abs(x) + abs(z) * 0.95
                if d <= rr * 1.25:
                    B[round(tx) + x, y0 + k, cz + z] = pick(
                        hsh(x + k * 5, z + k * 3, 9),
                        ("amethyst_block", 0.5),
                        ("purple_stained_glass", 0.28),
                        ("magenta_stained_glass", 0.12),
                        ("pearlescent_froglight", 0.10),
                    )
