"""What one flies past, through and under in the sea of the dragon (dragon.py): a wave that curls over the riders,
the mask of a demon and its open mouth, the bones of a whale, a kraken, the drums of the thunder, jellyfish in the
sky. Nothing of it stands in the way: « clear » stays empty."""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import tiled
from outils.dessin.pagoda import Draw
from outils.dessin.plane import angle, polar
from outils.dessin.sculpte import ball, bend, body, disc, stand


def great_wave(B, table, sea, first, last, clear, edge):
    """The wave of the old prints: its back comes from the open sea, its crest falls over the way."""
    inner = 11.5  # radius of the hollow
    for x in range(-edge, edge + 1):
        for z in range(-edge, edge + 1):
            deg = math.degrees(math.atan2(x, -z)) % 360
            if not first <= deg <= last:
                continue
            far, y0 = table[round(deg * 2)]
            o = math.hypot(x, z) - far
            if not -17 <= o <= 44:
                continue
            swell = math.sin(math.pi * (deg - first) / (last - first))
            high = min(1.0, 1.25 * swell**0.8)
            crest = sea + (y0 + inner + 6 - sea) * high
            reach = 62 + 100 * max(0.0, swell - 0.55) / 0.45  # degrees, from the open sea over the head
            for y in range(sea, round(crest) + 5):
                d = math.hypot(o, y - y0)
                t = math.degrees(math.atan2(y - y0, o))
                if o >= 1:
                    top = (
                        sea
                        + (crest - sea) * max(0.0, 1 - (o - 1) / 42) ** 1.5
                        + 2.4 * noise(x + 90, z + 90, 6, 411)
                    )
                    here = y <= top and (d >= inner or y < y0 - inner)
                else:
                    thick = 6 * (1 - max(0, t - 90) / max(1, reach - 60))
                    here = (
                        high >= 1 and 88 <= t <= 60 + reach * 0.62 and inner <= d <= inner + max(1.6, thick)
                    )
                if not here or (x, y, z) in clear:
                    continue
                stripe = math.floor(t / 9 + deg * 0.5 + 1.5 * noise(x + 40, y * 2 + 40, 9, 412))
                if (
                    o < 1
                    and t > 60 + reach * 0.62 - 13
                    or o >= 1
                    and y > top - 1.3
                    and noise(x, z + 300, 5, 413) > 0.42
                ):
                    b = "snow_block" if hsh(x + y, z, 414) < 0.7 else "white_concrete"
                elif d < inner + 1.6:
                    b = (
                        "blue_concrete",
                        "blue_concrete",
                        "light_blue_concrete",
                        "blue_concrete",
                        "cyan_concrete",
                    )[stripe % 5]
                else:
                    b = "blue_concrete" if noise(x + 70, z + y + 70, 8, 415) < 0.62 else "cyan_concrete"
                B[x, y, z] = b
            if high >= 1 and hsh(x, z, 416) < 0.2 and -15 < o < -4:  # the claws of its foam
                t = math.radians(60 + reach * 0.62 + 5 * hsh(z, x, 417))
                for k in range(2 + int(4 * hsh(z, x, 418))):
                    c = x, round(y0 + (inner + 1.5) * math.sin(t)) - k, z
                    if c not in clear and abs(o - (inner + 1.5) * math.cos(t)) < 2.2:
                        B.setdefault(c, "snow_block" if k < 3 else "white_stained_glass")


def demon():
    """The mask of an oni, 46 blocks wide; its mouth, around (0, 0), is open wide enough for the riders."""
    D = {}
    skin = lambda x, y, z: pick(
        noise(x + 90, y + 90, 6, 421) * 0.7 + 0.3 * hsh(x, y + z, 422),
        ("red_concrete", 0.6),
        ("red_terracotta", 0.22),
        ("crimson_hyphae", 0.18),
    )
    for u in range(-24, 25):
        for k in range(-18, 38):
            wide = 23 if k > 4 else 23 - ((4 - k) / 22) ** 2 * 9
            tall = 36 - (u / 24) ** 2 * 9
            if abs(u) > wide or k > tall:
                continue
            v = 7 - round((u / 9.5) ** 2 + ((k - 8) / 14) ** 2)
            gap = math.hypot(u / 1.12, k)
            if gap < 11.2:
                continue
            for q in range(4):
                D[u, k, v - q] = "black_concrete" if gap < 12.6 else skin(u, k, q)
            if gap < 13.4 and q:
                D[u, k, v + 1] = "crimson_hyphae"  # lips
    for s in (-1, 1):
        ball(D, s * 10, 21, 5, 5.2, 4.2, 3, "gold_block")
        ball(D, s * 9.6, 21, 7, 2.6, 2.6, 2, "ochre_froglight")
        for a in (0, 1):
            for k in (20, 21, 22):
                D[s * (9 + a), k, 9] = "black_concrete"
        for i in range(15):  # a brow of flames
            for w in range(4):
                D[s * (3 + i), 25 + i // 2 + w - (i > 11), 8 - i // 5] = (
                    "black_concrete" if w < 2 else "orange_concrete" if w < 3 else "ochre_froglight"
                )
        ball(D, s * 15, 10, 4, 5, 4.4, 3.4, skin)  # cheeks
        for i in range(24):  # horns
            t = i / 23
            r = 3.2 * (1 - t) + 0.7
            ball(
                D,
                s * (13 + 10 * math.sin(t * 1.9)),
                33 + 19 * t,
                1 + 5 * t * t,
                r,
                r,
                r,
                "bone_block" if i % 5 else "gold_block",
            )
        for i in range(13):  # tusks, on each side of the way
            r = 2.2 * (1 - i / 14)
            ball(D, s * (12.4 + 1.5 * math.sin(i / 4)), -10 + i * 1.25, 8 - i / 6, r, r, r, "quartz_block")
        for i in range(40):  # his mane
            x, y = 22 + 3 * hsh(i, 1, 423), 34 - i * 1.25
            for w in range(3 + int(6 * hsh(i, 2, 423))):
                D.setdefault(
                    (s * round(x + w * 0.8), round(y + w * 0.5), 1 - w // 2),
                    "black_wool" if i % 4 else "gray_wool",
                )
    ball(D, 0, 15, 8, 4.4, 3.4, 4, skin)
    for s in (-1, 1):
        D[s * 2, 13, 11] = D[s * 2, 13, 12] = "black_concrete"
        D[s, 13, 12] = "black_concrete"
    for u in range(-9, 10, 3):  # small teeth all around
        for up in (-1, 1):
            k = up * round(math.sqrt(max(0, 1 - (u / 13) ** 2)) * 11.6)
            D[u, k, 6] = D[u + 1, k, 6] = "quartz_block"
    for k in range(4):  # the mark on his forehead
        D[0, 29 + k, 8 - k // 2] = "gold_block"
    return D


def whale(B, way, first, last, clear):
    """A whale of bones that swims in the storm; one flies inside it, from its tail to its mouth."""
    D = {}
    inside = 12.5
    n = last - first
    spine = []
    for k in range(first - 34, last + 4):
        x, y, z = way[k]
        t = (k - first) / n
        lift = inside + (9 * ((first - k) / 34) ** 2 if k < first else 0)
        spine.append((x, y + lift, z, 1.1 + 1.0 * max(0, min(1, t + 0.5))))
    body(D, spine, lambda c, t, up: "bone_block", clear)
    for j, k in enumerate(range(first - 28, last + 3, 4)):
        x, y, z = way[k]
        a = math.radians(angle(way[k - 5], way[k + 5]))
        sx, sz = math.cos(a), math.sin(a)
        top = spine[k - first + 34][1]
        for h in range(3 + (k > first) * 2):
            D.setdefault(
                (math.floor(x), math.floor(top + 2 + h), math.floor(z)),
                "bone_block" if h < 4 else "quartz_block",
            )
        if k < first:
            continue
        long = 118 + 26 * math.sin(math.pi * (k - first) / n)  # how far around its ribs go
        for s in (-1, 1):
            for i in range(0, round(long), 2):
                t = math.radians(90 - s * i)
                r = inside + 1.2 * math.sin(math.radians(i))
                p = x + sx * r * math.cos(t), y + r * math.sin(t), z + sz * r * math.cos(t)
                for w in (0, 1) if i < long - 22 else (0,):
                    c = math.floor(p[0] - sz * w), math.floor(p[1]), math.floor(p[2] + sx * w)
                    if c not in clear:
                        D.setdefault(c, "bone_block" if i % 34 else "sea_lantern")
    k = last + 9
    x, y, z = way[k]
    yaw = angle(way[k - 6], way[k + 6])
    S = {}
    white = lambda a, b, c: "bone_block" if hsh(a + b, c, 431) < 0.7 else "quartz_block"
    ball(S, 0, 18, -2, 9, 5.5, 9, white)  # its skull, over the way out
    ball(S, 0, 17, 9, 6, 3.4, 11, white)
    ball(S, 0, 15.5, 19, 3.6, 2, 8, white)
    for s in (-1, 1):
        ball(S, s * 8, 17, 1, 2.6, 2.6, 2.6, "black_concrete")
        ball(S, s * 9, 17, 1, 1.6, 1.4, 1.4, "sea_lantern")
        jaw = bend(
            [
                (s * 12, 8, -8, 2),
                (s * 14, -2, -2, 1.9),
                (s * 13, -9, 10, 1.7),
                (s * 7, -13, 22, 1.4),
                (0, -14, 28, 1.2),
            ]
        )
        body(S, jaw, lambda c, t, up: "bone_block")
    stand(B, S, x, y, z, yaw, clear)
    for c, b in D.items():
        if c not in clear:
            B.setdefault(c, b)
    x, y, z, _ = spine[0]  # its tail
    a = math.radians(angle(way[first - 34], way[first - 26]))
    for s in (-1, 1):
        for i in range(13):
            for w in range(5 - i // 3):
                c = (
                    round(x + s * i * math.cos(a) + (w + i * 0.5) * math.sin(a)),
                    round(y + i * 0.25),
                    round(z + s * i * math.sin(a) - (w + i * 0.5) * math.cos(a)),
                )
                if c not in clear:
                    B[c] = "bone_block"


FLESH = ("crimson_hyphae", "red_nether_bricks", "nether_wart_block")


def kraken(B, cx, cz, sea, clear):
    """Its arms rise around a ship, its head comes out of the water behind it."""
    skin = lambda c, t, up: (
        "pink_terracotta"
        if up < -0.35 and (c[0] + c[1] + c[2]) % 3
        else FLESH[int(3 * noise(c[0] + c[2] + 300, c[1] * 2 + 90, 5, 441)) % 3]
    )
    for i in range(8):
        a = i * math.tau / 8 + 0.25
        high = 30 + 14 * hsh(i, 1, 442)
        line = []
        for k in range(16):
            t = k / 15
            r = 16 + 9 * math.sin(t * 2.6) - 13 * max(0, t - 0.55) * 1.6
            w = a + 0.7 * t * (1 if i % 2 else -1)
            y = (
                sea
                - 3
                + high * math.sin(min(1, t * 1.25) * math.pi / 2)
                - 11 * max(0, t - 0.75) * (1 if i % 3 else -1)
            )
            line.append((cx + r * math.cos(w), y, cz + r * math.sin(w), 2.3 * (1 - t) ** 0.8 + 0.6))
        D = {}
        body(D, bend(line), skin, clear)
        for c, b in D.items():
            B[c] = b
    a = math.atan2(-cz, -cx)  # its head, towards the middle of the sea
    hx, hz = cx + 27 * math.cos(a), cz + 27 * math.sin(a)
    D = {}
    ball(D, 0, 3, 0, 9, 11, 9, lambda x, y, z: skin((x, y, z), 0, 1))
    for s in (-1, 1):
        ball(D, s * 6, 5, 6, 2.6, 2.6, 2.6, "gold_block")
        ball(D, s * 6.4, 5, 7.6, 1.5, 1.6, 1.6, "ochre_froglight")
        for k in (4, 5, 6):
            D[round(s * 6.6), k, 9] = "black_concrete"
    stand(B, D, hx, sea, hz, angle((hx, 0, hz), (cx, 0, cz)), clear)


def drums(B, way, k, clear):
    """The eight drums of the god of thunder, in a ring that one flies through."""
    D = {}
    far = 19
    for i in range(0, 360, 2):
        a = math.radians(i)
        for r in (far, far + 0.8):
            D[round(r * math.cos(a)), round(r * math.sin(a)), 0] = "gold_block"
    for i in range(8):
        a = math.radians(22.5 + i * 45)
        x, y = far * math.cos(a), far * math.sin(a)
        for v in range(-3, 4):
            side = lambda p, q: "red_concrete" if abs(v) < 2 else "gold_block"
            disc(D, x, y, 4.4 + (abs(v) < 2) * 0.7, v, side)
        for v in (-4, 4):  # three commas that turn, on a white skin

            def skin(p, q):
                r, t = math.hypot(p, q), math.atan2(q, p)
                turn = (math.degrees(t) + r * 26) % 120
                return (
                    "black_concrete"
                    if 0.8 < r < 3.4 and turn < 52
                    else "white_concrete"
                    if r <= 3.8
                    else "gold_block"
                )

            disc(D, x, y, 4.3, v, skin)
    stand(B, D, *way[k], angle(way[k - 4], way[k + 4]), clear)


def jellyfish(B, x, y, z, r, s, clear):
    """A bell of glass that glows, and its long threads."""
    glass, soft = (
        ("magenta_stained_glass", "pink_stained_glass"),
        ("purple_stained_glass", "magenta_stained_glass"),
        ("light_blue_stained_glass", "cyan_stained_glass"),
    )[s % 3]
    for a in range(-r, r + 1):
        for c in range(-r, r + 1):
            for k in range(-1, r + 1):
                d = math.sqrt(a * a + c * c + (k * 1.25) ** 2)
                if r - 1 < d <= r + 0.2:
                    B.setdefault((x + a, y + k, z + c), glass if k > 0 or (a + c) % 2 else soft)
    ball_ = {}
    ball(ball_, 0, r * 0.3, 0, r * 0.36, r * 0.36, r * 0.36, "pearlescent_froglight")
    for (a, k, c), b in ball_.items():
        B[x + a, y + k, z + c] = b
    for i in range(10):
        t = i * math.tau / 10
        q = r * (0.85 if i % 2 else 0.4)
        for k in range(1, round(r * (1.6 + 1.7 * hsh(i, s, 451)))):
            c = (
                round(x + (q + 0.9 * math.sin(k / 2.2 + i)) * math.cos(t)),
                y - 1 - k,
                round(z + (q + 0.9 * math.sin(k / 2.2 + i)) * math.sin(t)),
            )
            if c not in clear:
                B.setdefault(c, "pearlescent_froglight" if k % 9 == 8 else soft if i % 2 else glass)


def swarm(B, way, clear):
    """Jellyfish on both sides of the way, before the dragon."""
    n = 0
    for i in range(140):
        if n > 17:
            break
        k = int(len(way) * (0.06 + 0.84 * hsh(i, 1, 452)))
        a, far = math.tau * hsh(i, 2, 452), 18 + 20 * hsh(i, 3, 452)
        x, y, z = (
            round(way[k][0] + far * math.cos(a)),
            round(way[k][1] - 6 + 20 * hsh(i, 4, 452)),
            round(way[k][2] + far * math.sin(a)),
        )
        r = 4 + i % 4
        box = [
            (x + p, y + q, z + c)
            for p in range(-r - 2, r + 3, 2)
            for q in range(-14, r + 3, 2)
            for c in range(-r - 2, r + 3, 2)
        ]
        if not 62 < math.hypot(x, z) < 212 or y < 112 or any(c in B or c in clear for c in box):
            continue
        jellyfish(B, x, y, z, r, i, clear)
        n += 1
    assert n > 9, n


def moon(B, a, far, y, r):
    """Low and huge, behind the clouds."""
    D = {}
    marks = lambda p, k: (
        "pearlescent_froglight"
        if noise(p + 90, k + 90, 9, 461) < 0.6
        else "calcite"
        if noise(p + 90, k + 90, 9, 461) < 0.74
        else "smooth_quartz"
    )
    disc(D, 0, 0, r, 0, marks, 2)
    x, _, z = polar(a, far, 0)
    stand(B, D, x, y, z, a, over=lambda old: False)


def lighthouse(B, x, z, y):
    """A tower whose light still burns."""
    high = 34
    for k in range(high):
        r = 5.2 - 1.9 * k / high
        for a in range(-6, 7):
            for c in range(-6, 7):
                if math.hypot(a, c) <= r + 0.2:
                    stair = (
                        "yellow_stained_glass"
                        if k % 9 == 5 and (a == 0 or c == 0) and math.hypot(a, c) > r - 1
                        else None
                    )
                    B[x + a, y + k, z + c] = stair or ("white_concrete" if (k // 6) % 2 else "red_concrete")
    for a in range(-5, 6):
        for c in range(-5, 6):
            r = math.hypot(a, c)
            if r <= 5.2:
                B[x + a, y + high, z + c] = "dark_oak_planks"
            if 4.2 < r <= 5.2:
                B[x + a, y + high + 1, z + c] = "dark_oak_fence"
            for k in range(1, 6):
                if r <= 1.5:
                    B[x + a, y + high + k, z + c] = "sea_lantern"
                elif 2.6 < r <= 3.4:
                    B[x + a, y + high + k, z + c] = "white_stained_glass"
    d = Draw()
    for a in range(-6, 7):
        for c in range(-6, 7):
            k = max(abs(a), abs(c))
            tiled(d, a, c, 2 * (high + 6) + (0, 0, 1, 2, 4, 6, 8)[6 - k], 6 - k)
    for (a, k, c), b in d.B.items():
        B[x + a, y + k, z + c] = b
    B[x, y + high + 11, z] = "gold_block"


def chains(B, rocks, clear):
    """Bridges of planks and chains between the rocks of the sky."""
    n = 0
    for i, (x1, y1, z1, r1) in enumerate(rocks):
        for x2, y2, z2, r2 in rocks[i + 1 :]:
            flat = math.hypot(x2 - x1, z2 - z1)
            if not r1 + r2 + 4 < flat < 60 or abs(y2 - y1) > flat * 0.45:
                continue
            ux, uz = (x2 - x1) / flat, (z2 - z1) / flat
            cells, ok = {}, True
            for k in range(int((flat - r1 - r2 + 4) * 2)):
                d = r1 - 2 + k / 2
                t = d / flat
                y = round(y1 + (y2 - y1) * t - 7 * 4 * t * (1 - t) * flat / 60)
                for w in (-1, -0.5, 0, 0.5, 1):
                    c = round(x1 + ux * d - uz * w), y, round(z1 + uz * d + ux * w)
                    ok = ok and c not in clear and (c[0], y + 2, c[2]) not in clear
                    cells[c] = "dark_oak_planks" if k % 7 else "spruce_planks"
                for w in (-1.6, 1.6):
                    c = round(x1 + ux * d - uz * w), y + 1, round(z1 + uz * d + ux * w)
                    cells.setdefault(c, "soul_lantern" if k % 24 == 12 else "dark_oak_fence")
                    if k % 24 == 12:
                        cells[c[0], y, c[2]] = "dark_oak_planks"
            if ok:
                for c, b in cells.items():
                    B.setdefault(c, b)
                n += 1
    return n


def buoys(B, way, sea, clear):
    """Blue lights on the water, under the way."""
    for k in range(0, len(way), 9):
        x, y, z = way[k]
        for s in (-1, 1):
            c = round(x + s * 13 * hsh(k, s, 471) + s * 4), sea, round(z + s * 9 * hsh(k, s, 472))
            if y < sea + 60 and B.get(c) == "water" and (c[0], sea + 1, c[2]) not in B:
                B[c] = "sea_lantern"
                B[c[0], sea + 1, c[2]] = "light_blue_stained_glass"
