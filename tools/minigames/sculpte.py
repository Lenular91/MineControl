"""Round shapes for the great sculptures of the elytra race: balls, bodies that bend, and turning to any side.

A sculpture is drawn around (0, 0, 0) as {(u, k, v): block}: u to its side, k upwards, v forwards.
"""

import math


def ball(D, x, y, z, rx, ry, rz, b, cut=lambda x, y, z: True):
    for p in range(-math.ceil(rx), math.ceil(rx) + 1):
        for k in range(-math.ceil(ry), math.ceil(ry) + 1):
            for q in range(-math.ceil(rz), math.ceil(rz) + 1):
                if (p / rx) ** 2 + (k / ry) ** 2 + (q / rz) ** 2 <= 1.05:
                    c = round(x + p), round(y + k), round(z + q)
                    if cut(*c):
                        D[c] = b(*c) if callable(b) else b


def disc(D, x, y, r, z, b, thick=1):
    """A round plate that stands: b may ask (u, k) from its middle."""
    n = math.ceil(r)
    for p in range(-n, n + 1):
        for k in range(-n, n + 1):
            if math.hypot(p, k) <= r + 0.3:
                for q in range(thick):
                    here = b(p, k) if callable(b) else b
                    if here:
                        D[round(x) + p, round(y) + k, round(z) + q] = here


def bend(points, step=0.6):
    """Closely set places along a broken line of (x, y, z, radius)."""
    out = []
    for a, b in zip(points, points[1:]):
        n = max(1, int(math.dist(a[:3], b[:3]) / step))
        out += [tuple(p + (q - p) * k / n for p, q in zip(a, b)) for k in range(n)]
    return [*out, points[-1]]


def body(D, line, skin, clear=frozenset()):
    """A body along (x, y, z, radius) places. skin(cell, share of the way, how much this side looks up)."""
    n = len(line)
    for i, (x, y, z, r) in enumerate(line):
        w = math.ceil(r)
        for a in range(-w, w + 1):
            for k in range(-w, w + 1):
                for b in range(-w, w + 1):
                    far = math.sqrt(a * a + k * k + b * b)
                    c = math.floor(x) + a, math.floor(y) + k, math.floor(z) + b
                    if far <= r + 0.2 and c not in D and c not in clear:
                        D[c] = skin(c, i / n, k / max(far, 0.7))


def stand(B, D, x, y, z, yaw, clear=frozenset(), over=lambda old: True):
    """Puts a sculpture down, its front turned to « yaw »: each place asks the drawing what stands there."""
    a = math.radians(yaw)
    far = math.ceil(max(math.hypot(u, v) for u, _, v in D)) + 1
    levels = {}
    for (u, k, v), b in D.items():
        levels.setdefault((u, v), []).append((k, b))
    x, y, z = round(x), round(y), round(z)
    for p in range(-far, far + 1):
        for q in range(-far, far + 1):
            u, v = round(p * math.cos(a) + q * math.sin(a)), round(-p * math.sin(a) + q * math.cos(a))
            for k, b in levels.get((u, v), ()):
                c = x + p, y + k, z + q
                if c not in clear and (c not in B or over(B[c])):
                    B[c] = b
