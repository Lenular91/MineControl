"""Lines and balls of blocks, and places spread out as far as possible from each other."""

import math


def paint(block, *at):
    return block(*at) if callable(block) else block


def box(B, x1, y1, z1, x2, y2, z2, block):
    """block: a name, or a function of the place."""
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            for z in range(min(z1, z2), max(z1, z2) + 1):
                B[x, y, z] = block(x, y, z) if callable(block) else block


def ball(D, x, y, z, r, block, flat=1.0):
    """block: a name, or a function of the place from the middle; None leaves a hole."""
    n = math.ceil(r) + 1
    cx, cy, cz = round(x), round(y), round(z)
    for a in range(-n, n + 1):
        for b in range(-n, n + 1):
            for c in range(-n, n + 1):
                p, q, s = cx + a - x, cy + b - y, cz + c - z
                if math.hypot(p, q / flat, s) <= r:
                    name = paint(block, p, q, s)
                    if name:
                        D[cx + a, cy + b, cz + c] = name


def line(D, p, q, r, block):
    """A round bar between two points; block may depend on how far along (0 to 1)."""
    long = math.dist(p, q)
    n = max(1, round(long * 2))
    for i in range(n + 1):
        t = i / n
        x, y, z = (a + (b - a) * t for a, b in zip(p, q))
        name = paint(block, t)
        width = r(t) if callable(r) else r
        if width < 0.8:
            D[round(x), round(y), round(z)] = name
        else:
            ball(D, x, y, z, width, name)


def spread(spots, count, first):
    """``count`` places as far as possible from each other; another floor counts as far."""
    found = [first]
    gap = lambda a, b: math.dist((a[0], a[1] * 2.5, a[2]), (b[0], b[1] * 2.5, b[2]))
    near = {c: gap(c, first) for c in spots}
    while len(found) < count:
        c = max(sorted(near), key=near.get)
        found.append(c)
        near = {k: min(v, gap(k, c)) for k, v in near.items()}
    return found
