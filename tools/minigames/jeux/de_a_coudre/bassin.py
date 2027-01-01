"""Dé à coudre: a hot spring under a very high diving board, drawn around (0, 0).

The players stand around the pool, behind a fence. ``check`` stops the build when the board does not
lead over the water, or when the way down is not free.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.jardin import bed, rock
from outils.dessin.maisons import holds
from outils.dessin.pagoda import RED
from outils.dessin.pavillon import cherry, gate

Y = 84  # ground, and surface of the water
DEEP = 4  # layers of water
POOL = 6.4  # radius of the largest pool
SIZES = (6.4, 5.4, 4.4, 3.4, 2.5)  # each new pool is smaller
FENCE = (9.0, 10.0)
STAND = 14.2  # outer edge of the gallery
TOP = Y + 30  # the diving board
TIP = -3  # its end, over the water
DECK = (-14, -8)  # z of the platform behind it
ISLAND = 27


def cells(radius):
    r = math.ceil(radius)
    return [(x, z) for x in range(-r, r + 1) for z in range(-r, r + 1) if math.hypot(x, z) <= radius]


def land(B):
    for x in range(-ISLAND - 3, ISLAND + 4):
        for z in range(-ISLAND - 3, ISLAND + 4):
            r = math.hypot(x, z)
            edge = ISLAND * (0.86 + 0.2 * noise(x + 80, z + 80, 7, 91))
            if r > edge:
                continue
            low = Y - 7 - int(17 * (1 - r / edge) ** 0.6 * (0.6 + 0.6 * noise(x + 50, z + 50, 6, 92)))
            for y in range(low, Y + 1):
                B[x, y, z] = (
                    ("moss_block" if noise(x + 20, z + 20, 5, 93) > 0.45 else "grass_block")
                    if y == Y
                    else "dirt"
                    if y > Y - 3
                    else pick(hsh(x + y * 3, z - y, 94), ("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2))
                )


def spring(B):
    for x, z in cells(STAND):
        r = math.hypot(x, z)
        if r <= POOL:
            for y in range(Y - DEEP + 1, Y + 1):
                B[x, y, z] = "water"
            B[x, Y - DEEP, z] = "sea_lantern" if (x + 2 * z) % 5 == 0 else "smooth_quartz"
        elif r <= FENCE[0]:
            for y in range(Y - DEEP, Y):
                B[x, y, z] = "stone"
            B[x, Y, z] = (
                "polished_blackstone"
                if r <= POOL + 1
                else "smooth_stone"
                if (x + z) % 2
                else "polished_andesite"
            )
        elif r <= FENCE[1]:
            B[x, Y, z] = "polished_blackstone"
            B[x, Y + 1, z] = "mangrove_fence"
            for k in range(2, 9):
                B[x, Y + k, z] = "barrier"
        else:
            B[x, Y, z] = (
                "dark_oak_planks"
                if r > STAND - 1
                else "cherry_planks"
                if (x // 2 + z // 2) % 2
                else "bamboo_mosaic"
            )
            if r > STAND - 1:
                B[x, Y + 1, z] = "bamboo_fence"
                for k in range(2, 9):
                    B[x, Y + k, z] = "barrier"
    for i in range(16):  # posts and lanterns around the gallery
        a = i * math.tau / 16
        x, z = round((STAND - 0.7) * math.cos(a)), round((STAND - 0.7) * math.sin(a))
        for k in range(1, 4):
            B[x, Y + k, z] = RED
        B[x, Y + 4, z] = "lantern"


def tower(B):
    """Four posts, a platform with its gate, and the board."""
    z1, z2 = DECK
    for x in (-3, 3):
        for z in (z1, z2 - 1):
            for y in range(Y + 1, TOP):
                B[x, y, z] = RED
    for y in range(Y + 7, TOP - 2, 7):  # beams, above the heads of those who walk below
        for x in range(-3, 4):
            for z in (z1, z2 - 1):
                B[x, y, z] = "stripped_mangrove_log[axis=x]"
        for z in range(z1, z2):
            for x in (-3, 3):
                B[x, y, z] = "stripped_mangrove_log[axis=z]"
        for z in (z1, z2 - 1):
            B[0, y - 1, z] = "lantern[hanging=true]"
    for x in range(-3, 4):
        for z in range(z1, z2 + 1):
            rim = abs(x) == 3 or z in (z1, z2)
            B[x, TOP, z] = "dark_oak_planks" if rim else "cherry_planks"
            if rim and not (z == z2 and abs(x) <= 1):
                B[x, TOP + 1, z] = "mangrove_fence"
                for k in range(2, 6):
                    B[x, TOP + k, z] = "barrier"
    for z in range(z2 + 1, TIP + 1):
        for x in (-1, 0, 1):
            B[x, TOP, z] = "gold_block" if z == TIP else "birch_planks" if x else "stripped_birch_log[axis=z]"
    for x in (-2, 2):
        B[x, TOP + 1, z2] = RED
        B[x, TOP + 2, z2] = "lantern"
    T = {}
    gate(T, 0, TOP, z1 + 2, 2, 6, 0)
    B.update({c: b for c, b in T.items() if abs(c[0]) <= 5 and c not in B})


def garden(B):
    T = {c: b for c, b in B.items() if c[1] <= Y}
    for i, (x, z, k) in enumerate(
        ((20, 6, "moyen"), (-20, 5, "moyen"), (13, 18, "petit"), (-12, 19, "petit"))
    ):
        cherry(T, x, z, Y, k, i)
    B.update({c: b for c, b in T.items() if math.hypot(c[0], c[2]) > STAND + 0.5})
    for i, (x, z) in enumerate(((19, -9), (-19, -10), (6, 21), (-3, 22))):
        if B.get((x, Y, z)) in ("moss_block", "grass_block"):
            rock(B, x, Y, z, 1 + i % 2, i)
    bed(B, 0, 19, Y, 2, 1)
    for x, z in cells(ISLAND):
        if (x, Y + 1, z) in B or B.get((x, Y, z)) not in ("moss_block", "grass_block"):
            continue
        q = hsh(x, z, 96)
        r = math.hypot(x, z)
        if 15.2 < r < 17 and z < 12 and q < 0.75:  # a screen of bamboo around the bath
            n = 5 + int(5 * hsh(z, x, 97))
            for k in range(1, n + 1):
                B[x, Y + k, z] = "bamboo[age=1,leaves=%s]" % (
                    "large" if k > n - 2 else "small" if k > n - 4 else "none"
                )
        elif q < 0.2:
            B[x, Y + 1, z] = f"pink_petals[flower_amount={1 + int(4 * hsh(z, x, 98))}]"
        elif q > 0.88:
            B[x, Y + 1, z] = "short_grass" if q < 0.94 else "fern"


def bassin(g):
    """The blocks; fills ``g`` with what the rules need."""
    B = {}
    land(B)
    spring(B)
    tower(B)
    garden(B)
    check(B)
    cx = g["x"]
    seats = []
    for i in range(20):  # from the front, on both sides, never below the tower
        a = math.pi / 2 + (i // 2 + 0.5) * (1 if i % 2 else -1) * 2.35 / 10
        x, z = 11.7 * math.cos(a), 11.7 * math.sin(a)
        seats.append((round(cx + x + 0.5, 2), Y + 1, round(z + 0.5, 2)))
        assert (math.floor(x + 0.5), Y + 1, math.floor(z + 0.5)) not in B, ("a seat is taken", i)
    g["seats"] = seats
    g["wait"] = (cx, Y + 1, 12)
    g["starts"] = [(math.floor(x), y, math.floor(z)) for x, y, z in seats]
    g["board"] = (cx + 0.5, TOP + 1, DECK[1] - 1.5)
    g["pool"] = (cx, Y, DEEP)
    g["sizes"] = [[(cx + x, z) for x, z in cells(r)] for r in SIZES]
    print("bassin:", len(B), "blocks, pools of", [len(cells(r)) for r in SIZES])
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def check(B):
    assert math.hypot(0, TIP) < SIZES[0] and (0, TOP, TIP) in B and (0, TOP, TIP + 1) not in B
    for x, z in cells(FENCE[0] - 0.5):
        assert B[x, Y, z] == "water" or math.hypot(x, z) > POOL
        assert all((x, y, z) not in B for y in range(Y + 1, TOP)) or z <= DECK[1], ("in the way", x, z)
    holds({c: b for c, b in B.items() if c[1] <= Y + 12 and not b.startswith("bamboo[")})


if __name__ == "__main__":
    bassin(dict(x=0))
