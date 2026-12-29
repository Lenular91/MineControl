"""Block Party: a dance floor hung over a pond, in the middle of a summer festival, drawn around (0, 0).

The floor itself is laid by the rules (bal.py), from the drawings of motifs.py. ``check`` stops the build when
something hangs in the way of who falls.
"""

import math

from arenas import hsh, noise, pick
from decor import GARDEN, isle, on, petals, tree
from motifs import NAMES, SIDE, floors
from pagoda import RED
from structures import structure

Y = 100  # the dance floor
LOW = 92  # below it, one has fallen
POND = 86
HALL = Y + 3  # the gallery around
NEAR, FAR = 23, 31  # its two edges, from the middle
HALF = SIDE // 2  # the floor goes from -HALF to HALF - 1
SCREEN = (-4, HALL + 7, 3, HALL + 10)  # what a screen shows, along the side: from, bottom, to, top


def square(r):
    """The cells of a square ring around the middle of the floor, which lies between two blocks."""
    return [
        (a, b)
        for a in range(-r - 1, r + 1)
        for b in range(-r - 1, r + 1)
        if max(abs(a + 0.5), abs(b + 0.5)) == r + 0.5
    ]


def four(a, out, k):
    """The same place on the four sides: ``a`` along the side, ``out`` from the middle."""
    return ((a, -out - 1), (out, a), (-a - 1, out), (-out - 1, -a - 1))[k]


def floor(B):
    """What stands around the dance: a wall that nobody sees, a rim of light, and steps up to the gallery."""
    for r, y, b in (
        (HALF, None, None),
        (HALF + 1, Y, ("gold_block", "ochre_froglight")),
        (HALF + 2, Y, ("polished_blackstone", "polished_blackstone")),
        (HALF + 3, Y + 1, ("red_wool", "red_wool")),
        (HALF + 4, Y + 2, ("red_wool", "red_wool")),
    ):
        for x, z in square(r):
            if y is None:
                for k in range(Y, Y + 10):
                    B[x, k, z] = "barrier"
                continue
            B[x, y, z] = b[(x + z) % 4 == 0]
            B[x, y - 1, z] = "dark_oak_planks"
            if r == HALF + 1:
                B[x, y - 2, z] = "stripped_dark_oak_wood"


def gallery(B):
    for r in range(NEAR, FAR + 1):
        for x, z in square(r):
            edge = r in (NEAR, FAR)
            B[x, HALL, z] = (
                "stripped_dark_oak_wood"
                if edge
                else "cherry_planks"
                if (x // 2 + z // 2) % 3
                else "bamboo_mosaic"
            )
            B[x, HALL - 1, z] = "dark_oak_planks" if (x + z) % 3 else "stripped_dark_oak_wood"
            if edge:
                B[x, HALL + 1, z] = "mangrove_fence" if (x * 3 + z) % 6 else "lantern"
                for k in range(2, 9):
                    B[x, HALL + k, z] = "barrier"
    for r in (NEAR + 1, FAR - 1):  # posts down to the pond
        for x, z in square(r):
            if (x + 40) % 8 == 0 and abs(z + 0.5) > r or (z + 40) % 8 == 0 and abs(x + 0.5) > r:
                for y in range(POND - 3, HALL - 1):
                    B[x, y, z] = RED if y > POND + 1 else "polished_blackstone"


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


def daruma(B, cx, cz, y, r):
    """A great daruma at the edge of the isle: it looks at the dance."""
    a0 = math.atan2(-cz, -cx)
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            for k in range(-r, r + 1):
                d = math.sqrt(a * a + b * b + (k * 0.92) ** 2)
                if not r - 1.6 < d <= r + 0.2:
                    continue
                turn = (math.atan2(b, a) - a0 + math.pi) % math.tau - math.pi
                side, up = turn * r * 0.9, k - r * 0.22
                block = "red_concrete"
                if (side / (r * 0.72)) ** 2 + (up / (r * 0.5)) ** 2 < 1:
                    block = "white_concrete"
                    if min(math.hypot(side - r * 0.32, up), math.hypot(side + r * 0.32, up)) < r * 0.2:
                        block = "black_concrete"
                    elif up > r * 0.27:
                        block = "black_concrete" if abs(side) > r * 0.12 else "white_concrete"
                    elif up < -r * 0.25 and abs(side) < r * 0.2:
                        block = "red_concrete"
                elif k < -r * 0.45 and abs(side) < r * 0.3:
                    block = "gold_block"
                B[cx + a, y + r - 1 + k, cz + b] = block


def screens(B):
    """Four boards over the stalls: during the game they show the colour to reach."""
    x1, y1, x2, y2 = SCREEN
    for k in range(4):
        for a in range(x1 - 1, x2 + 2):
            for y in range(y1 - 1, y2 + 2):
                inside = x1 <= a <= x2 and y1 <= y <= y2
                x, z = four(a, FAR + 1, k)
                B[x, y, z] = "polished_blackstone" if not inside else "gray_concrete"
                x, z = four(a, FAR + 2, k)
                B[x, y, z] = "dark_oak_planks"
        for a in (x1 - 1, x2 + 1):
            for y in range(HALL, y1 - 1):
                x, z = four(a, FAR + 1, k)
                B[x, y, z] = RED


def estrade(g):
    """The blocks; fills ``g`` with what the rules need."""
    B = {}
    ground = isle(
        B, [(0, 0, 40), (-26, -26, 20), (26, 26, 20), (26, -26, 18), (-26, 26, 18)], POND, 20, 5, GARDEN
    )
    for (x, z), y in ground.items():  # the pond, its lotus and its lights
        r = math.hypot(x, z) + 3 * noise(x + 50, z + 50, 8, 3)
        if r < 27:
            B[x, y, z] = B[x, y - 1, z] = "water"
            B[x, y - 2, z] = (
                "sea_lantern" if hsh(x, z, 4) < 0.05 else "smooth_quartz" if r > 25 else "prismarine"
            )
            if hsh(x, z, 6) < 0.07:
                B[x, y + 1, z] = "lily_pad"
        elif on(B, x, y, z) and hsh(x, z, 7) < 0.3:
            B[x, y + 1, z] = (
                petals("pink_petals", x, z)
                if hsh(z, x, 7) < 0.6
                else pick(hsh(z, x, 8), ("short_grass", 0.6), ("fern", 0.4))
            )
    for i, a in enumerate(range(12, 372, 30)):
        x, z = round(41 * math.cos(math.radians(a))), round(41 * math.sin(math.radians(a)))
        if (x, z) in ground and abs(a % 90 - 45) > 14:
            tree(B, x, z, ground[x, z], "cerisier", "geant" if i % 2 else "grand", i, 2)
    floor(B)
    gallery(B)
    for k in range(4):
        for j, a in enumerate((-14, 0, 14)):
            stall(B, a, k, k * 3 + j)
    screens(B)
    high = HALL + 11
    ends = []
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        tower(B, sx, sz)
        ends.append((sx * (FAR - 4), high + 2, sz * (FAR - 4)))
    great_lantern(B, Y + 24)
    for i, p in enumerate(ends):
        garland(B, (p[0], p[1] + 2, p[2]), (0, Y + 29, 0), 3, i)
        garland(B, p, ends[(i + 1) % 4], 3, i + 2)
    daruma(B, 38, -38, POND + 1, 8)
    daruma(B, -38, 38, POND + 1, 6)
    for (x, z), k in floors()[-1][2].items():  # between two games
        B[x - HALF, Y, z - HALF] = f"{NAMES[k]}_concrete"
    for p, b in B.items():
        if "berries=true" in b:  # a hand could pick them
            B[p] = b.replace("berries=true", "berries=false")
    check(B)
    cx = g["x"]
    seats = []
    for k in range(4):
        for a in (-16, -8, 0, 8, 16):
            x, z = four(a, NEAR + 2, k)
            assert all((x, HALL + y, z) not in B for y in (1, 2)), (x, z)
            seats.append((cx + x + 0.5, HALL + 1, z + 0.5))
    g["seats"] = [seats[i // 4 + 5 * (i % 4)] for i in range(20)]  # one side after the other
    g["starts"] = [(math.floor(x), y, math.floor(z)) for x, y, z in g["seats"]]
    g["wait"] = (cx, HALL + 1, NEAR + 3)
    g["dance"] = [
        (
            round(cx + (7 + 5 * (i % 2)) * math.cos(i * math.tau / 20), 2),
            Y + 1,
            round((7 + 5 * (i % 2)) * math.sin(i * math.tau / 20), 2),
        )
        for i in range(20)
    ]
    g["floor_at"] = (cx - HALF, Y, -HALF)
    g["low"] = LOW
    x1, y1, x2, y2 = SCREEN
    g["screens"] = []
    for k in range(4):
        (a, b), (c, d) = four(x1, FAR + 1, k), four(x2, FAR + 1, k)
        g["screens"].append((cx + min(a, c), y1, min(b, d), cx + max(a, c), y2, max(b, d)))
    print("estrade:", len(B), "blocks")
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def check(B):
    for x in range(-HALF, HALF):
        for z in range(-HALF, HALF):
            assert not any((x, y, z) in B for y in range(LOW - 4, Y + 9) if y != Y), ("in the way", x, z)


def carpet(pattern, names):
    """A floor as a structure."""
    return structure({(x, 0, z): f"{names[k]}_concrete" for (x, z), k in pattern.items()})[1]
