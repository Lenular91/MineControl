"""What a festival needs: stalls, garlands, a drum tower and great lanterns."""

import math

from outils.dessin.pagoda import RED

Y = 100  # the dance floor
HALL = Y + 3  # the gallery around
NEAR, FAR = 23, 31  # its two edges, from the middle


def four(a, out, k):
    """The same place on the four sides: ``a`` along the side, ``out`` from the middle."""
    return ((a, -out - 1), (out, a), (-a - 1, out), (-out - 1, -a - 1))[k]


AWNINGS = (
    ("red", "white"),
    ("blue", "white"),
    ("orange", "yellow"),
    ("pink", "white"),
    ("lime", "white"),
    ("purple", "pink"),
)
GOODS = (
    ("melon", "pumpkin", "hay_block"),
    ("cake", "honeycomb_block", "barrel[facing=up]"),
    ("bookshelf", "white_wool", "red_wool"),
    ("tube_coral_block", "water_cauldron[level=3]", "barrel[facing=up]"),
    ("smoker", "campfire", "barrel[facing=up]"),
    ("target", "note_block", "jukebox"),
)


def stall(B, a0, k, n):
    """A stand of the festival against the outer edge: its counter looks at the dance."""
    one, two = AWNINGS[n % 6]
    for a in range(a0 - 3, a0 + 4):
        side = abs(a - a0) == 3
        put = lambda out, y, b: B.__setitem__((four(a, out, k)[0], y, four(a, out, k)[1]), b)
        if side:
            for y in range(1, 5):
                put(FAR - 3, HALL + y, "dark_oak_log")
                put(FAR - 1, HALL + y, "dark_oak_log")
        else:
            put(FAR - 3, HALL + 1, "stripped_spruce_wood")
            put(FAR - 1, HALL + 1, "barrel[facing=up]" if a % 2 else "spruce_planks")
            put(FAR - 1, HALL + 2, GOODS[n % 6][(a + 9) % 3])
        for d, y in ((4, 4), (3, 5), (2, 5), (1, 6), (0, 6)):
            put(FAR - d, HALL + y, f"{one if a % 2 else two}_wool")
        if side:
            put(FAR - 4, HALL + 3, "lantern[hanging=true]")


def tower(B, sx, sz):
    """A drum tower in a corner, dressed in red and white."""
    cx, cz = (sx * (FAR - 4) - (sx < 0), sz * (FAR - 4) - (sz < 0))
    for a in range(-3, 4):
        for b in range(-3, 4):
            edge = max(abs(a), abs(b)) == 3
            for y in range(1, 12):
                if abs(a) == abs(b) == 3:
                    B[cx + a, HALL + y, cz + b] = RED
                elif edge and y in (5, 6):
                    B[cx + a, HALL + y, cz + b] = "red_wool" if (a + b) % 2 else "white_wool"
            B[cx + a, HALL + 7, cz + b] = "dark_oak_planks"
            if edge and (a + b) % 2 == 0 and abs(a) != abs(b):
                B[cx + a, HALL + 8, cz + b] = "mangrove_fence"
    for r in range(5, -1, -1):  # its roof
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if max(abs(a), abs(b)) == r or r == 5:
                    y = HALL + 12 + (5 - r)
                    B[cx + a, y + (r == 5 and abs(a) == abs(b) == 5), cz + b] = "deepslate_tiles"
    B[cx, HALL + 18, cz] = "gold_block"
    for a in range(-1, 2):  # the drum, on its side
        for y in (0, 1, 2):
            for b in (-1, 0, 1):
                B[cx + a, HALL + 8 + y, cz + b] = (
                    "mangrove_planks"
                    if abs(b) < 1
                    else "white_concrete"
                    if (a, y) != (0, 1)
                    else "black_concrete"
                )
    for a, b in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
        B[cx + a, HALL + 12, cz + b] = "red_concrete"
        B[cx + a, HALL + 11, cz + b] = "ochre_froglight"


def garland(B, p, q, sag, s):
    """Paper lanterns on a rope."""
    n = int(math.dist(p, q))
    for i in range(1, n):
        t = i / n
        x, z = round(p[0] + (q[0] - p[0]) * t), round(p[2] + (q[2] - p[2]) * t)
        y = round(p[1] + (q[1] - p[1]) * t - sag * 4 * t * (1 - t))
        B.setdefault((x, y, z), "dark_oak_fence" if i % 4 else "stripped_dark_oak_wood")
        if i % 4 == 0:
            for k, b in (
                (1, ("red", "orange", "pink", "yellow", "magenta")[(i // 4 + s) % 5] + "_stained_glass"),
                (2, "ochre_froglight"),
            ):
                B.setdefault((x, y - k, z), b)


def great_lantern(B, y):
    """Over the middle of the dance, high enough for nobody to touch."""
    for a in range(-5, 6):
        for b in range(-5, 6):
            for k in range(-6, 7):
                r = 4.6 * math.sqrt(max(0, 1 - (k / 6.6) ** 2))
                if math.hypot(a, b) <= r + 0.2:
                    rim = math.hypot(a, b) > r - 1
                    B[a, y + k, b] = (
                        "black_concrete"
                        if abs(k) == 6
                        else "red_concrete"
                        if k % 3 == 0
                        else "orange_stained_glass"
                        if rim
                        else "ochre_froglight"
                    )
    B[0, y + 7, 0] = "gold_block"
