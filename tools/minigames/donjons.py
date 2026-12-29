"""The Towers: two castles face to face in an autumn valley that hangs in the sky.

On one side the black crow, its boards as dark as lacquer under the red maples; on the other the white heron, all
plaster under the golden ginkgos. Between them a river that falls off both ends of the valley, an arched bridge
where gold appears and two rocks with diamonds. In the heart of each keep a well goes down from the top floor to
a pool: whoever dives into the one across the river scores. Drawn around (0, 0); a side is drawn once, looking
east, from the back of its castle to the middle of the river.
"""

import math

from arenas import hsh, noise, pick
from decor import (
    AROUND,
    BEAM,
    GARDEN,
    Draw,
    far,
    flag,
    gate,
    haze,
    isle,
    lamp,
    on,
    paste,
    pavilion,
    petals,
    pine,
    post,
    rocks,
    roof,
    scatter,
    spin,
    tiled,
    tree,
    turn,
    waiting_room,
)
from iles import PILES, tower
from pagoda import RED

Y = 100  # ground of the valley: players stand one block higher
WATER = 98  # the river and the moats
HOME = 66  # from the middle to the heart of a castle
YARD = 107  # ground of a castle
KEEP = (-4, 0)  # the middle of the keep, from the heart
F1, F2, F3 = 111, 119, 127  # its floors
POOL = 111  # surface of the water one dives into
LOW = 84  # who falls below is lost
TOP = 131  # nothing is built above
SPAWN = (14, 0)
FORGE = (15, -12)
SHOP = (15, 13)
CHEST, SAFE = (9, -5), (9, 5)  # of the team, of the player
ROCK = (2, 24)  # the middle of an islet of the river; the other one is opposite
BOARD, PLASTER = "black_terracotta", "white_concrete"
WAY = (("polished_andesite", 0.4), ("stone_bricks", 0.36), ("mossy_stone_bricks", 0.24))

AUTUMN = dict(
    GARDEN,
    turf=(("grass_block", 0.8), ("podzol", 0.1), ("coarse_dirt", 0.1)),
    rock=(("stone", 0.36), ("andesite", 0.26), ("granite", 0.14), ("mossy_cobblestone", 0.24)),
    vine=None,
)
STYLES = dict(
    corbeau=dict(tree="erable", more={}),
    heron=dict(
        tree="ginkgo",
        more={
            BOARD: "white_concrete",
            "deepslate_tiles": "stone_bricks",
            "deepslate_tile_slab": "stone_brick_slab",
            "polished_blackstone": "smooth_quartz",
            "polished_blackstone_slab": "smooth_quartz_slab",
            "polished_blackstone_wall": "diorite_wall",
            "chiseled_polished_blackstone": "chiseled_quartz_block",
            "stripped_mangrove_log": "stripped_dark_oak_log",
            "mangrove_planks": "dark_oak_planks",
            "mangrove_fence": "dark_oak_fence",
        },
    ),
)


# ---------------------------------------------------------------------- the valley
def river(x, z):
    """Blocks from the edge of the river, less than 0 in the water."""
    wide = 5.4 + 3.6 * math.exp(-(((abs(z) - ROCK[1]) / 6.5) ** 2))
    return abs(x - 2.2 * math.sin(z / 12)) - wide


def yard(x, z):
    """Blocks from the terrace of the castle on this side."""
    a = x + HOME
    return math.hypot(max(-20 - a, a - 24, 0), max(abs(z) - 23, 0))


def moat(x, z):
    """The same for the moat: in front of the castle and on its sides."""
    r = yard(x, z)
    return max(4.6 - r, r - 12, -14 - (x + HOME))


def hill(x, z, t):
    """Flat where one plays, higher along the edges of the valley."""
    if yard(x, z) < 15:
        return 0
    calm = min(1, max(0, (river(x, z) - 3) / 6)) * min(1, max(0, (abs(z) - 5) / 8))
    up = max(0, abs(z) - 25) * 0.55 + 2.4 * noise(x + 200, z + 200, 12, 707)
    return round(min(5, up) * calm * min(1, t * 5))


def carve(B, T):
    """The water, its beaches, the bed below. The columns under water leave T."""
    wet = set()
    for (x, z), y in list(T.items()):
        e = min(river(x, z), moat(x, z) if yard(x, z) > 4 else 9)
        if e >= 2.8:
            continue
        for k in range(WATER, y + 1):
            B.pop((x, k, z), None)
        q = hsh(x, z, 713)
        if e >= 0:
            top = WATER + (e >= 1.4)
            T[x, z] = top
            B[x, top, z] = pick(
                q, ("grass_block" if e >= 1.4 else "sand", 0.5), ("gravel", 0.3), ("coarse_dirt", 0.2)
            )
            B[x, top - 1, z] = "gravel" if e < 1.4 else "dirt"
            continue
        wet.add((x, z))
        del T[x, z]
        deep = 1 + (e < -1.4) + (e < -3)
        for k in range(deep):
            B[x, WATER - k, z] = "water"
        B[x, WATER - deep, z] = pick(q, ("gravel", 0.4), ("sand", 0.32), ("clay", 0.12), ("stone", 0.16))
        B[x, WATER - deep - 1, z] = "stone"
    return wet


def land(kind):
    """Half of the valley, up to the middle of the river: blocks, height of the ground, columns of water."""
    B = {}
    lobes = ((-70, -12, 31), (-70, 12, 31), (-48, -9, 32), (-48, 9, 32), (-24, 0, 37), (0, 0, 37))
    T = isle(B, lobes, Y, 24, 701 + len(kind), AUTUMN, hill, rough=0.12)
    out = lambda x, z: x > 0 or x > -8 and abs(z) > 36  # the other half; a straight edge for the falls
    for c in [c for c in B if out(c[0], c[2])]:
        del B[c]
    T = {c: y for c, y in T.items() if not out(*c)}
    return B, T, carve(B, T)


# ---------------------------------------------------------------------- the castle: its base
SLOPE = {107: 0, 106: 0, 105: 0, 104: 1, 103: 1, 102: 2, 101: 3, 100: 4}  # how far the wall goes out; 5 below


def ashlar(x, y, z):
    """The great stones of a base, each a few blocks wide."""
    q = hsh((x + z + y // 2 * 3) // 2, y // 2, 711) * 0.7 + hsh(x + y * 3, z - y, 712) * 0.3
    return pick(
        q,
        ("andesite", 0.27),
        ("stone", 0.26),
        ("cobblestone", 0.2),
        ("tuff", 0.13),
        ("mossy_cobblestone", 0.14),
    )


def base(B):
    for y in range(WATER - 3, YARD + 1):
        o = SLOPE.get(y, 5)
        for x in range(-20 - o, 25 + o):
            for z in range(-23 - o, 24 + o):
                side = min(x + 20 + o, 24 + o - x), 23 + o - abs(z)
                corner = max(side) < 2 + (y % 2) and min(side) == 0
                B[x, y, z] = "polished_andesite" if corner else ashlar(x, y, z)
    for x in range(-20, 25):  # the ground of the castle
        for z in range(-23, 24):
            edge = x in (-20, 24) or abs(z) == 23
            way = x > 7 and abs(z) <= 2 or 11 < x < 19 and abs(z) <= 14 and abs(x - 15) <= 1
            B[x, YARD, z] = (
                "polished_andesite"
                if edge
                else pick(hsh(x, z, 714), *WAY)
                if way
                else pick(hsh(x, z, 715), ("gravel", 0.62), ("andesite", 0.2), ("coarse_dirt", 0.18))
            )


def low_wall(d, cells):
    """A plastered wall under its own little roof, with loopholes: cells are (x, z), « along » the way it runs."""
    for i, (x, z, along) in enumerate(cells):
        d.p(x, YARD + 1, z, BOARD)
        d.p(x, YARD + 2, z, PLASTER if i % 4 != 2 else None)
        d.p(x, YARD + 3, z, PLASTER)
        d.p(x, YARD + 4, z, "deepslate_tiles")
        for s in (-1, 1):
            a, b = (x, z + s) if along == "x" else (x + s, z)
            d.p(a, YARD + 4, b, "deepslate_tile_slab")
        d.p(x, YARD + 5, z, "polished_blackstone_slab")


def walls():
    d = Draw()
    for s in (-1, 1):
        low_wall(d, [(24, s * k, "z") for k in range(8, 17)])
        low_wall(d, [(x, s * 23, "x") for x in range(17, -21, -1)])
        low_wall(d, [(-20, s * k, "z") for k in range(22, 0, -1)])
    low_wall(d, [(-20, 0, "z")])
    return d.B


def storey(d, r, y, h, posts, window, low):
    """The walls of a square floor: boards below, plaster above, lattices in every other bay."""
    bays = sorted(posts)
    for a in range(-r, r + 1):
        bay = sum(a > p for p in bays)
        for k in range(h):
            if a in posts:
                b = BEAM
            elif k == h - 1:
                b = f"{BEAM}[axis=x]"
            elif k in window and bay % 2 == 0:
                b = "dark_oak_fence"
            else:
                b = BOARD if k < low else PLASTER
            d.four(a, y + k, r, b)


def dormer(d, y, inner, out, w, n, curve):
    """A gable on a skirt roof, towards the south then n quarter turns: its ridge leaves the wall at « inner ».
    curve: height of the roof from its ridge outwards, in half blocks above y."""
    e = Draw()
    for a in range(-w, w + 1):
        for m in range(inner, out + 1):
            low = tiled(e, a, m, y * 2 + curve[abs(a)], 1)
            e.p(a, low - 1, m, "dark_oak_planks" if m == out else "stripped_dark_oak_wood")
            if m == out - 1 and abs(a) < w:
                for k in range(y, low):
                    e.p(a, k, m, PLASTER if k < low - 1 else "dark_oak_planks")
    top = (y * 2 + curve[0] + 1) // 2
    for m in range(inner, out + 1):
        e.p(0, top, m, "polished_blackstone_slab" if m < out else "polished_blackstone")
    e.p(0, top - 2, out, "gold_block")  # the ornament under the point
    for (x, k, z), b in e.B.items():
        for _ in range(n):
            x, z = -z, x
        d.p(x, k, z, turn(b, n))


def great_roof(d, rx, rz, base, H, g, fish=False):
    """A curved roof with its ridge along z: a skirt « g » blocks deep, then a gable at each end."""
    for x in range(-rx, rx + 1):
        for z in range(-rz, rz + 1):
            p, q = rx - abs(x), rz - abs(z)
            k = min(p, q) if q < g else p
            m, corner = min(p, q), abs(p - q)
            lift = max(0, (4 - corner) * (1 - m / 5)) if m < 5 and q < g else 0
            half = base * 2 + 2 + H[min(k, len(H) - 1)] + round(lift)
            y = tiled(d, x, z, half, k)
            if k:
                d.p(x, y - 1, z, "dark_oak_planks" if (x if q == k else z) % 2 else "stripped_dark_oak_wood")
            if corner == 0 and q < g:
                b = "polished_blackstone_slab" if half % 2 == 0 else "polished_blackstone"
                d.p(x, (half + 1) // 2 - half % 2, z, b)
            if q == g and p >= g:  # the edge of the gable, its wall one block behind
                d.p(x, y - 1, z, PLASTER if x else "gold_block")
                b = "polished_blackstone_slab" if half % 2 == 0 else "polished_blackstone"
                d.p(x, (half + 1) // 2 - half % 2, z, b)
                for b in range(base + 1 + H[g - 1] // 2, y):
                    if p > g:
                        d.p(x, b, z - (1 if z > 0 else -1), PLASTER if x else "stripped_dark_oak_log")
    ridge = base + 1 + (H[min(rx, len(H) - 1)] + 1) // 2
    for z in range(g - rz, rz - g + 1):
        d.p(0, ridge, z, "polished_blackstone")
    for s in (-1, 1):
        for x in (-rx, rx):
            z = s * rz
            ys = [y for y in range(base - 1, base + 9) if d.has(x, y, z)]
            d.p(x, max(ys), z, "polished_blackstone")
            d.p(x, max(ys) + 1, z, "polished_blackstone_wall")
            d.p(x, min(ys) - 1, z, "iron_chain")
            d.p(x, min(ys) - 2, z, "lantern[hanging=true]")
        end = s * (rz - g)
        d.p(0, ridge, end, "chiseled_polished_blackstone")
        if fish:  # a golden one stands on its head at each end
            for a, b, k in ((0, 1, "gold_block"), (0, 2, "gold_block"), (1, 3, "raw_gold_block")):
                d.p(0, ridge + b, end + s * a, k)
            d.p(0, ridge + 4, end + s, "bamboo_slab")
    return ridge


def turret(d, x, z):
    """A corner tower, closed: two floors and their roofs."""
    e = Draw()
    storey(e, 3, YARD + 1, 5, (-3, 3), (2, 3), 3)
    roof(e, 5, 3, YARD + 5, (0, 0, 1))
    storey(e, 2, YARD + 7, 4, (-2, 2), (1, 2), 1)
    roof(e, 4, 0, YARD + 10, (0, 0, 1, 3, 5))
    t = max(y for (a, y, c) in e.B if (a, c) == (0, 0))
    plain = {"polished_blackstone": "deepslate_tiles", "polished_blackstone_slab": "deepslate_tile_slab"}
    e.B = {c: plain.get(b, b) for c, b in e.B.items()}  # a small roof: its ridges do not stand out
    e.p(0, t, 0, "polished_blackstone")
    e.p(0, t + 1, 0, "polished_blackstone_wall")
    for a in range(-2, 3):  # nobody looks inside
        for c in range(-2, 3):
            e.p(a, YARD + 1, c, BOARD)
            e.p(a, YARD + 6, c, "dark_oak_planks")
    e.p(0, YARD + 3, 0, "ochre_froglight")
    e.p(0, YARD + 8, 0, "ochre_froglight")
    for (a, y, c), b in e.B.items():
        d.p(x + a, y, z + c, b)


def gatehouse():
    """A room over the way in, between two thick walls."""
    d = Draw(22, 0)
    g = YARD
    for z in range(-7, 8):
        for x in range(-2, 3):
            if abs(z) > 2:
                for y in range(g + 1, g + 6):
                    out = abs(x) == 2 or abs(z) in (3, 7)
                    post_ = abs(z) in (3, 7) and abs(x) == 2
                    k = y - g
                    d.p(x, y, z, BEAM if post_ else BOARD if out and k < 4 else PLASTER)
    for x in (-2, 2):
        for z in (-3, 3):
            d.p(x, g + 1, z, "polished_blackstone")
        for z in range(-2, 3):
            d.p(x, g + 6, z, f"{BEAM}[axis=z]")
            if abs(z) == 2:
                d.p(x, g + 5, z, "dark_oak_stairs[facing=%s,half=top]" % ("south" if z > 0 else "north"))
    for x in range(-2, 3):  # the leaves of the gate, open
        for s in (-1, 1):
            for y in range(g + 1, g + 5):
                if x in (0, 1):
                    side = "north" if s > 0 else "south"
                    d.p(x, y, s * 2, f"dark_oak_trapdoor[open=true,facing={side}]")
    for x in range(-3, 4):  # the floor above goes over it on both sides
        for z in range(-8, 9):
            d.p(
                x,
                g + 6,
                z,
                f"{BEAM}[axis=z]"
                if abs(x) == 3
                else "dark_oak_planks"
                if abs(z) > 2 or abs(x) < 2
                else f"{BEAM}[axis=z]",
            )
    y = g + 7
    for x in range(-3, 4):
        for z in range(-8, 9):
            if abs(x) < 3 and abs(z) < 8:
                continue
            on_z = abs(x) == 3
            a = z if on_z else x
            pillar = abs(x) == 3 and abs(z) in (8, 4, 0)
            for k in range(4):
                b = (
                    BEAM
                    if pillar
                    else BEAM + ("[axis=z]" if on_z else "[axis=x]")
                    if k == 3
                    else "dark_oak_fence"
                    if k in (1, 2) and (on_z or abs(a) < 2)
                    else BOARD
                    if k == 0
                    else PLASTER
                )
                d.p(x, y + k, z, b)
    for z in (-6, 0, 6):
        d.p(0, y, z, "ochre_froglight")
    great_roof(d, 5, 10, y + 3, (0, 0, 1, 2, 4, 6), 3)
    for s in (-1, 1):  # the colours of the team on the way in
        for z in (-2, -1, 0, 1, 2):
            d.p(
                3 * s + s, y - 1, z, f"@_wall_banner[facing={'east' if s > 0 else 'west'}]"
            ) if z % 2 == 0 else None
    return d.B


def keep():
    """The tower: a stone foot, two closed floors around a glass well, an open one under the great roof."""
    d = Draw(*KEEP)
    for y in range(YARD + 1, F1 + 1):
        r = 11 + (y < F1 - 1)
        for x in range(-r, r + 1):
            for z in range(-r, r + 1):
                m = max(abs(x), abs(z))
                corner = min(abs(x), abs(z)) > r - 2
                d.p(
                    x,
                    y,
                    z,
                    "polished_andesite"
                    if corner or y == F1
                    else ashlar(x + 60, y, z + 60)
                    if m > r - 2
                    else "stone",
                )
    planks = lambda x, z: "spruce_planks" if (x + z) % 7 else "stripped_spruce_wood"
    for f, r in ((F1, 10), (F2, 8), (F3, 7)):
        for x in range(-r, r + 1):
            for z in range(-r, r + 1):
                if max(abs(x), abs(z)) > 2:
                    d.p(x, f, z, "stripped_dark_oak_wood" if max(abs(x), abs(z)) == r else planks(x, z))
    storey(d, 10, F1 + 1, 7, (-10, -6, -2, 2, 6, 10), (1, 2, 3), 4)
    roof(d, 13, 9, F2, (0, 0, 1, 2, 3))
    storey(d, 8, F2 + 1, 6, (-8, -5, -2, 2, 5, 8), (2, 3), 4)
    roof(d, 11, 8, F3 - 1, (0, 0, 1, 2))
    # the doors: a wide one in front, one on each side
    for z in (-1, 0, 1):
        for k in (1, 2, 3):
            d.p(10, F1 + k, z, None)
            for s in (-1, 1):
                d.p(z, F1 + k, 10 * s, None)
    for z in (-2, 2):
        d.p(11, F1 + 5, z, "@_wall_banner[facing=east]")
    # steps up to the door
    for k in range(4):
        for z in range(-3, 4):
            x = 12 + k
            for y in range(YARD + 1, F1 - k):
                d.p(x, y, z, "stone_bricks")
            if abs(z) == 3:
                d.p(x, F1 - k, z, "polished_andesite")
            else:
                d.p(x, F1 - k, z, "polished_andesite_stairs[facing=west]")
    for s in (-1, 1):  # and at the side doors
        for k in range(4):
            for x in range(-1, 2):
                z = s * (12 + k)
                for y in range(YARD + 1, F1 - k):
                    d.p(x, y, z, "stone_bricks")
                d.p(x, F1 - k, z, "polished_andesite_stairs[facing=%s]" % ("north" if s > 0 else "south"))
    well(d)
    stairs(d)
    top = top_floor(d)
    dormer(d, F2 + 1, 9, 13, 5, 3, (9, 7, 5, 3, 2, 1))
    dormer(d, F2 + 1, 9, 13, 5, 1, (9, 7, 5, 3, 2, 1))
    for n in (0, 2):
        dormer(d, F2 + 1, 9, 13, 4, n, (5, 5, 4, 2, 1))
    for y in range(F3 + 1, top + 6):  # the light of the pool goes through the roof
        if d.has(0, y, 0):
            d.p(0, y, 0, "glass")
    for x, z in ((6, 6), (-6, 6), (6, -6), (-6, -6), (7, 0), (-7, 0)):
        d.p(x, F2 - 1, z, "lantern[hanging=true]")
    for x, z in ((5, 0), (-5, -5), (5, 5), (-5, 5)):
        d.p(x, F3 - 1, z, "lantern[hanging=true]")
    return d.B


def well(d):
    """From the top floor down to the pool, glass all around; under the water a beacon in the team's colour."""
    for x in range(-3, 4):
        for z in range(-3, 4):
            m = max(abs(x), abs(z))
            for y in range(YARD, F1 + 1):
                if m == 3:
                    d.p(x, y, z, "polished_andesite" if y == F1 else "stone_bricks")
                else:
                    d.p(
                        x,
                        y,
                        z,
                        "iron_block"
                        if y == YARD and m < 2
                        else "water"
                        if y >= POOL - 1
                        else "sea_lantern"
                        if y == POOL - 2 and (abs(x), abs(z)) in ((2, 2), (1, 1))
                        else "prismarine_bricks"
                        if y == POOL - 2
                        else "stone_bricks",
                    )
    d.p(0, YARD + 1, 0, "beacon")
    d.p(0, POOL - 2, 0, "@_stained_glass_pane[waterlogged=true]")
    for y in range(F1 + 1, F3 + 1):
        for a in range(-3, 4):
            if y == F3:
                b = "gold_block" if abs(a) == 3 else "@_concrete"
            elif abs(a) == 3:
                b = BEAM
            elif y in (F2, F2 - 1, F3 - 1):
                b = f"{BEAM}[axis=x]"
            elif y in (F1 + 1, F2 + 1):
                b = "smooth_quartz"
            else:
                b = "light_blue_stained_glass" if a else "white_stained_glass"
            d.four(a, y, 3, b)


def stairs(d):
    """Up to the second floor along the north wall, then to the top along the other side."""
    for i in range(F2 - F1):
        for z in (-7, -6, -5):
            x, y = 4 - i, F1 + 1 + i
            d.p(x, y, z, "spruce_stairs[facing=west]")
            if i:
                d.p(x, y - 1, z, "stripped_dark_oak_wood")
            if y < F2:
                for k in (1, 2):
                    d.p(x, y + k, z, None)
    for x in range(-2, 1):
        for z in (-7, -6, -5):
            d.p(x, F2, z, None)
    for x in range(-3, 2):
        d.p(x, F2 + 1, -4, "dark_oak_fence")
    for z in range(-7, -4):
        d.p(1, F2 + 1, z, "dark_oak_fence")
    for i in range(F3 - F2):
        for z in (4, 5):
            x, y = i - 4, F2 + 1 + i
            d.p(x, y, z, "spruce_stairs[facing=east]")
            if i:
                d.p(x, y - 1, z, "stripped_dark_oak_wood")
    for x in range(0, 3):
        for z in (4, 5):
            d.p(x, F3, z, None)
    for z in (4, 5):
        d.p(-1, F3 + 1, z, "dark_oak_fence")


def top_floor(d):
    """Open on every side: a red railing, posts, the great roof and its two golden fish."""
    y = F3
    for a in range(-7, 8):
        d.four(a, y + 1, 7, RED if abs(a) == 7 or abs(a) == 3 else "mangrove_fence")
    for a in (-6, -2, 2):
        for k in range(1, 6):
            d.four(a, y + k, 6, BEAM)
    for a in range(-6, 7):
        d.four(a, y + 5, 6, f"{BEAM}[axis=x]")
        if abs(a) not in (6, 2):
            d.four(a, y + 4, 6, PLASTER)
    for a in (-4, 4):
        d.four(a, y + 3, 6, "lantern[hanging=true]")
    return great_roof(d, 9, 10, y + 6, (0, 0, 1, 2, 3, 5, 7, 9, 11, 12), 4, fish=True)


def courtyard():
    """What the game needs at the foot of the keep: a forge, a shop, two chests; pines and standards."""
    B = {}
    for x, z in (FORGE[0], FORGE[1]), (SHOP[0], SHOP[1] - 1):
        p = pavilion(YARD, 3, 5, post=RED, over=2)
        paste(B, p.B, x, z)
        B[x, YARD + 4, z] = "lantern[hanging=true]"
    x, z = FORGE
    for a in range(-2, 3):
        for c in range(-2, 3):
            m = max(abs(a), abs(c))
            B[x + a, YARD, z + c] = (
                "chiseled_polished_blackstone"
                if not m
                else "waxed_copper_block"
                if m == 1
                else "@_concrete"
                if abs(a) == abs(c)
                else "polished_blackstone_bricks"
            )
    x, z = SHOP
    for a in range(-2, 3):
        B[x + a, YARD + 1, z - 1] = (
            "chiseled_copper" if abs(a) == 2 else "spruce_trapdoor[facing=north,half=top,open=false]"
        )
        B[x + a, YARD + 1, z + 1] = "bamboo_block[axis=y]" if a % 2 else "hay_block"
        B[x + a, YARD + 4, z - 4] = "@_concrete" if a % 2 == 0 else "white_concrete"
    for (x, z), k in ((CHEST, "barrel[facing=up]"), (SAFE, "ender_chest[facing=east]")):
        B[x, YARD + 1, z] = k
    for x, z, s in ((19, -8, -1), (19, 8, -1), (11, -8, 1), (11, 8, 1)):
        flag(B, x, YARD, z, s)
    return B


def castle():
    B = {}
    base(B)
    B.update(walls())
    d = Draw()
    for z in (-20, 20):
        turret(d, 21, z)
    B.update(d.B)
    B.update(gatehouse())
    B.update(courtyard())
    for c in [c for c in B if c[1] > YARD and max(abs(c[0] - KEEP[0]), abs(c[2])) <= 10]:
        del B[c]
    B.update(keep())
    return B


def causeway(B):
    """A red bridge that climbs over the moat, from the road to the gate."""
    for x in range(25, 39):
        half = 2 * (YARD + 1) - (x - 24)
        y = half // 2 - 1 if half % 2 == 0 else (half - 1) // 2
        for z in range(-3, 4):
            for k in range(1, 6):
                B.pop((x, y + k, z), None)
            if abs(z) == 3:
                B[x, y, z] = "stripped_mangrove_log[axis=x]"
                B[x, y + 1, z] = RED if (x - 25) % 4 == 0 else "mangrove_fence"
                if (x - 25) % 4 == 0:
                    B[x, y + 2, z] = "polished_blackstone_slab"
            else:
                B[x, y, z] = "spruce_slab" if half % 2 else "spruce_planks"
                if half % 2:
                    B[x, y - 1, z] = "dark_oak_planks"
            if x in (28, 32, 36) and abs(z) in (2, 3):
                for k in range(WATER - 2, y - (half % 2)):
                    if B.get((x, k, z), "water") == "water" or k >= WATER:
                        B[x, k, z] = "dark_oak_log"


# ---------------------------------------------------------------------- the valley: what stands in it
def farm(B, x, z, y):
    """A farmhouse whose steep thatch comes down like joined hands; its ridge along x."""
    straw = lambda a, b, c: pick(
        hsh(x + a + b * 7, z + c, 731),
        ("packed_mud", 0.6),
        ("dripstone_block", 0.3),
        ("brown_mushroom_block", 0.1),
    )
    for a in range(-5, 6):
        for c in range(-3, 4):
            edge = abs(a) == 5 or abs(c) == 3
            B[x + a, y, z + c] = "stone_bricks" if edge else "spruce_planks"
            for k in range(1, 4):
                if edge:
                    pillar = abs(a) in (5, 1) and abs(c) == 3 or abs(a) == 5 and abs(c) in (3, 1)
                    B[x + a, y + k, z + c] = (
                        BEAM
                        if pillar
                        else "white_stained_glass"
                        if k == 2 and (abs(a) == 3 or c == 0)
                        else PLASTER
                    )
    for k in (1, 2):
        B[x, y + k, z + 3] = "dark_oak_trapdoor[open=true,facing=south]"
    for a in range(-6, 7):
        for c in range(-5, 6):
            top = y + 3 + round((5 - abs(c)) * 1.5)
            for k in range(max(y + 3, top - 2), top + 1):
                if abs(c) > 3 or k > y + 3:
                    B[x + a, k, z + c] = straw(a, k, c)
            if abs(a) == 5 and abs(c) < 4:  # the wall under the gable
                for k in range(y + 4, top - 2):
                    B[x + a, k, z + c] = (
                        "white_stained_glass"
                        if c == 0 and k in (y + 5, y + 6)
                        else BEAM
                        if c == 0 or k == y + 4
                        else PLASTER
                    )
        B[x + a, y + 11, z] = "dark_oak_log[axis=x]"
        if a % 3 == 0:
            for s in (-1, 1):
                B[x + a, y + 11, z + s] = "dark_oak_slab"
    B[x, y + 3, z] = "ochre_froglight"


def racks(B, T, x, z, n):
    """Rice that dries on its racks after the harvest."""
    for k in range(n):
        c = (x + k, z)
        if c not in T:
            continue
        y = T[c]
        if k % 3 == 0:
            for j in (1, 2, 3):
                B[c[0], y + j, z] = "spruce_fence"
        else:
            B[c[0], y + 2, z] = B[c[0], y + 3, z] = "hay_block[axis=x]"


def parasol(B, x, z, y):
    """A red umbrella over two benches: tea by the river."""
    for k in (1, 2, 3):
        B[x, y + k, z] = "dark_oak_fence"
    for a in range(-2, 3):
        for c in range(-2, 3):
            if abs(a) + abs(c) < 4:
                B[x + a, y + 4, z + c] = "mangrove_slab" if abs(a) + abs(c) else "mangrove_planks"
    for s in (-1, 1):
        B[x + 2 * s, y + 1, z] = "spruce_slab"
        B[x + 2 * s, y + 1, z + 1] = "spruce_slab"


def side(kind):
    """Half of the valley and its castle."""
    style, s = STYLES[kind], 741 + len(kind)
    B, T, wet = land(kind)
    C = castle()
    causeway_ = {c: b for c, b in C.items()}
    for x in range(20, 40):  # the bridge needs to know what is below
        for z in range(-4, 5):
            for y in range(WATER - 3, YARD + 9):
                b = B.get((x - HOME, y, z))
                if b and (x, y, z) not in causeway_:
                    causeway_[x, y, z] = b
    causeway(causeway_)
    for (x, y, z), b in causeway_.items():
        B[x - HOME, y, z] = b
    for x in range(-91, -36):
        for z in range(-28, 29):
            if yard(x, z) < 4.6:
                T.pop((x, z), None)
    # the road, from the foot of the bridge to the river
    for (x, z), y in T.items():
        near = abs(z) - 2.4 - 0.7 * noise(x + 60, z + 60, 4, 742)
        path = min(near if x > -30 else 9, abs(math.hypot(x + 9, abs(z) - 2) - 0) - 2)
        way = abs(abs(z) - 2 - (x + 20) * 2.2) / 2.4 - 0.8 if -20 <= x <= -9 and abs(z) < 25 else 9
        if path < 0 and river(x, z) > -1:
            B[x, y, z] = pick(hsh(x, z, 743), *WAY)
        elif way < 0 and river(x, z) > 0:
            B[x, y, z] = pick(hsh(x, z, 744), ("gravel", 0.5), ("coarse_dirt", 0.3), ("andesite", 0.2))
    grow(B, T, wet, style, s)
    return {c: rename(b, style["more"]) for c, b in B.items()}


def rename(b, more):
    name, bracket, rest = b.partition("[")
    return more.get(name, name) + bracket + rest


def grow(B, T, wet, style, s):
    """Trees, lanterns, fields and leaves on the ground."""
    keep = {(x, y, z) for x in range(-44, 3) for y in range(Y + 1, TOP + 20) for z in range(-7, 8)}
    keep |= {
        (x, y, z) for x in range(-20 - HOME, 25 - HOME) for y in range(YARD + 1, TOP) for z in range(-23, 24)
    }
    kind = style["tree"]
    farm(B, -22, -21, Y) if all(T.get((-22 + a, -21 + c)) for a in (-6, 6) for c in (-5, 5)) else None
    racks(B, T, -26, 19, 7)
    racks(B, T, -26, 22, 7)
    parasol(B, -15, 9, Y) if T.get((-15, 9)) else None
    for x, z, size, k in (
        (-28, 14, "moyen", 1),
        (-28, -13, "moyen", 2),
        (-11, -17, "petit", 3),
        (-19, 29, "ancien", 4),
        (-9, 32, "moyen", 5),
        (-11, -32, "grand", 6),
        (-32, -32, "ancien", 7),
        (-31, 29, "grand", 8),
        (-46, 37, "moyen", 9),
        (-46, -37, "moyen", 10),
        (-94, 6, "grand", 11),
        (-93, -10, "moyen", 12),
        (-88, 31, "grand", 13),
        (-88, -31, "ancien", 14),
        (-70, 37, "moyen", 15),
        (-66, -38, "moyen", 16),
    ):
        if (x, z) in T:
            tree(B, x, z, T[x, z], kind, size, k + s, 1, keep)
    for x, z, h, k in (
        (-38, 34, 9, 1),
        (-38, -34, 10, 2),
        (-97, -2, 9, 3),
        (-78, 38, 8, 4),
        (-80, -38, 9, 5),
    ):
        if (x, z) in T:
            pine(B, x, z, T[x, z], h, k + s, keep)
    for x, z, h, k in ((-83, 18, 8, 6), (-83, -18, 8, 7), (-62, 18, 7, 8), (-62, -18, 7, 9)):
        pine(B, x, z, YARD, h, k + s)  # in the castle
    for x in (-26, -18):
        for z in (-4, 4):
            if (x, z) in T and (x, T[x, z] + 1, z) not in B:
                (lamp if x == -26 else post)(B, x, z, T[x, z])
    for x, z, r in (
        (-10, 15, 1),
        (-9, -17, 1),
        (-34, 22, 2),
        (-33, -20, 1),
        (-20, 33, 2),
        (-92, 18, 2),
        (-91, -22, 2),
    ):
        if (x, z) in T:
            rocks(B, x, T[x, z], z, r, 745 + s)
    for (x, z), y in T.items():  # reeds and tall grass along the water
        if on(B, x, y, z) and 1.4 < river(x, z) < 5 and noise(x + 80, z + 80, 5, 746) > 0.5 and abs(z) > 4:
            B[x, y + 1, z] = "tall_dry_grass" if hsh(x, z, 747) < 0.75 else "short_dry_grass"
    litter = "leaf_litter"
    for (x, z), y in T.items():
        if on(B, x, y, z) and hsh(x, z, 748 + s) < 0.34 * noise(x + 40, z + 40, 6, 749) * 2:
            B[x, y + 1, z] = petals(litter, x, z)
    scatter(
        B,
        T,
        751 + s,
        ("short_grass", 0.3),
        ("short_dry_grass", 0.24),
        ("tall_dry_grass", 0.2),
        ("fern", 0.14),
        ("bush", 0.12),
        share=0.34,
    )
    for x, z in wet:
        if moat(x, z) < -1 and hsh(x, z, 752) < 0.05 and (x, WATER + 1, z) not in B:
            B[x, WATER + 1, z] = "lily_pad"


def middle():
    """The arched bridge, where gold appears, and the two rocks of the river."""
    B = {}
    rise = (104, 104, 104, 104, 104, 103.5, 103.5, 103, 102.5, 102, 101.5, 101)
    for x in range(-11, 12):
        half = round(rise[abs(x)] * 2)
        y = half // 2 - 1 if half % 2 == 0 else (half - 1) // 2
        for z in range(-3, 4):
            if abs(z) == 3:
                B[x, y, z] = "stripped_mangrove_log[axis=x]"
                tall = x % 5 == 0
                B[x, y + 1, z] = RED if tall else "mangrove_fence"
                if tall:
                    B[x, y + 2, z] = "gold_block" if x == 0 else "polished_blackstone_slab"
                B[x, y - 1, z] = "stripped_mangrove_log[axis=x]"
            else:
                B[x, y, z] = "spruce_slab" if half % 2 else "spruce_planks" if x % 3 else "dark_oak_planks"
                B[x, y - 1, z] = "dark_oak_planks"
        if abs(x) in (4, 8):  # what carries it
            for z in (-3, 3, 0):
                for k in range(WATER - 3, y - 1):
                    B[x, k, z] = "dark_oak_log"
            for z in range(-3, 4):
                B[x, y - 2, z] = "dark_oak_log[axis=z]"
    for a in range(-1, 2):
        for c in range(-1, 2):
            B[a, 103, c] = "gold_block" if (a, c) == (0, 0) else "polished_blackstone_bricks"
    islet = {}
    cx, cz = ROCK
    for a in range(-6, 7):
        for c in range(-6, 7):
            d = far(a, c) + 1.3 * (noise(a + 50, c + 50, 3, 761) - 0.5)
            if d < 4.6:
                top = WATER + (d < 3.8) + (d < 3)
                for y in range(WATER - 4, top + 1):
                    islet[a, y, c] = pick(
                        hsh(a + y, c, 762), ("mossy_cobblestone", 0.4), ("stone", 0.3), ("andesite", 0.3)
                    )
                if top == Y:
                    islet[a, Y, c] = "moss_block" if d > 1.5 else "polished_deepslate"
    islet[0, Y, 0] = "diamond_block"
    gate(islet, 0, Y + 1, 0, 2, 5, 1)
    for a in (-8, -6, 6, 8):  # stones to jump on
        for c in (0, 1):
            for y in (WATER - 3, WATER - 2, WATER - 1, WATER):
                islet[a + (a > 0), y, c - (a % 4 == 0)] = (
                    "mossy_cobblestone" if y < WATER else "polished_andesite"
                )
    for n, s in ((0, 1), (2, -1)):
        paste(B, spin(islet, n), s * cx, s * cz)
    return B


def falls(B, z0, WATER=WATER, low=74):
    """Where the river leaves the valley: a curtain of water, down to a bank of mist that holds it."""
    s = 1 if z0 > 0 else -1
    curtain = set()
    for x in range(-12, 13):
        zs = [z for z in range(0, 60) if (x, WATER, s * z) in B and B[x, WATER, s * z] == "water"]
        if not zs:
            continue
        z = max(zs) + 1
        if (x, WATER, s * z) in B:
            continue  # closed by a bank
        curtain.add((x, s * z))
        if hsh(x, z, 771) < 0.6:
            curtain.add((x, s * (z + 1)))
    ends = {x: max(s * z for a, z in curtain if a == x) for x, _ in curtain}
    for x, z in list(ends.items()):  # no slit between two columns that do not end on the same line
        far_ = max(ends.get(x + 1, z), ends.get(x - 1, z))
        curtain |= {(x, s * k) for k in range(z, far_ + 1)}
    for x, z in curtain:
        first = WATER if (x, z - s) not in curtain else WATER - 1 - int(2 * hsh(x, z, 772))
        for y in range(low, first + 1):
            if B.get((x, y, z), "water").split("[")[0] != "water":
                break
            B[x, y, z] = "water[level=8]"
        for a, c in ((0, 0), *AROUND):
            for y in (low - 1, low):
                if (x + a, z + c) not in curtain or y < low:
                    B[x + a, y, z + c] = "snow_block"
    if curtain:
        cx = round(sum(x for x, _ in curtain) / len(curtain))
        cz = round(sum(z for _, z in curtain) / len(curtain))
        return cx, cz
    return 0, z0


MIST = (  # x, y, z, length and width on each side
    (-30, 78, -48, 18, 5),
    (34, 74, -50, 20, 5),
    (26, 80, 50, 17, 5),
    (-36, 73, 52, 20, 5),
    (-70, 80, 58, 14, 4),
    (72, 78, -58, 14, 4),
    (0, 92, -72, 20, 5),
    (-22, 88, -80, 15, 4),
    (22, 96, -90, 14, 4),
    (-88, 82, -52, 12, 4),
    (90, 84, 52, 11, 4),
)


def beyond(B, x, z, y, r, s, kind):
    """Out of reach, to give depth to the sky."""
    T = isle(B, ((x, z, r), (x + r // 2, z - r // 3, max(2, r - 2))), y, 14, s, AUTUMN)
    if kind == "pin":
        pine(B, x, z, T[x, z], 8, s)
    else:
        tree(B, x, z, T[x, z], kind, "moyen", s, 1)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, s) < 0.4:
            B[a, h + 1, c] = petals("leaf_litter", a, c)


def pagoda(B, x, z, y):
    """Far to the north, five roofs among the maples."""
    T = isle(B, ((x, z, 13), (x - 8, z + 3, 8), (x + 9, z + 2, 8)), y, 22, 781, AUTUMN, rough=0.2)
    B.update(
        tower(x, z, y, ((5, 6), (4, 5), (4, 5), (3, 5), (3, 5)), "white_concrete", RED, "ochre_froglight")
    )
    for a, c, size, k in (
        (-9, 5, "moyen", 1),
        (10, 4, "moyen", 2),
        (-10, -4, "grand", 3),
        (10, -5, "grand", 4),
    ):
        if (x + a, z + c) in T:
            tree(B, x + a, z + c, y, "erable", size, k, 1)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, 782) < 0.5:
            B[a, h + 1, c] = petals("leaf_litter", a, c)


PLACES = (("corbeau", "red", -1, 0), ("heron", "blue", 1, 2))


def zone(x, z):
    """The biome of a place: red leaves on one side, golden ones on the other."""
    return "momiji" if x < -6 and abs(z) < 60 else "icho" if x > 6 and abs(z) < 60 else None


def donjons(g):
    B = {}
    cx = g["x"]
    pagoda(B, 0, -86, 104)
    for spec in (
        (-60, -78, Y + 4, 5, 791, "erable"),
        (64, -76, Y - 6, 5, 792, "pin"),
        (-62, 74, Y - 8, 5, 793, "pin"),
        (58, 80, Y + 6, 4, 794, "erable"),
    ):
        beyond(B, *spec)
    bases, clear = [], []
    for kind, dye, way, n in PLACES:
        for (x, y, z), b in spin(side(kind), n).items():
            if way < 0 or x > 0 or (x, y, z) not in B:
                B[x, y, z] = b.replace("@", dye)

        def spot(k, y, way=way):
            return cx - way * -HOME + way * -k[0], y, way * -k[1]

        def box(a, c, r, y, h, rz=None):
            p, q = spot((a - r, c - (rz or r)), y), spot((a + r, c + (rz or r)), y)
            return min(p[0], q[0]), y, min(p[2], q[2]), max(p[0], q[0]), y + h, max(p[2], q[2])

        yaw = -90 if way < 0 else 90
        sx, _, sz = spot(SPAWN, 0)
        px, _, pz = spot(KEEP, 0)
        piles = [[spot((FORGE[0] + a, FORGE[1] + c), YARD + 1) for a, c in spots] for spots in PILES]
        bases.append(
            dict(
                kind=kind,
                spawn=(sx + 0.5, YARD + 1, sz + 0.5, yaw),
                piles=piles,
                under={(a, b, c): B[a - cx, b - 1, c] for spots in piles for a, b, c in spots},
                heart=spot(KEEP, YARD + 1),
                shop=(*spot(SHOP, YARD + 1), 180 if way < 0 else 0),
                chest=spot(CHEST, YARD + 1),
                safe=spot(SAFE, YARD + 1),
                pool=(px - 2, POOL - 1, pz - 2),
            )
        )
        clear += [
            box(*SPAWN, 1, YARD + 1, 3),
            box(*FORGE, 2, YARD + 1, 3),
            box(SHOP[0], SHOP[1] - 1, 2, YARD + 1, 3),
            box(*CHEST, 1, YARD + 1, 3),
            box(*SAFE, 1, YARD + 1, 3),
            box(*KEEP, 3, F1 + 1, TOP - F1 + 8),
        ]
    paste(B, middle(), 0, 0)
    for k, bank in enumerate(MIST):
        haze(B, *bank, 780 + k)
    for z0 in (-34, 34):
        x, z = falls(B, z0)
        for k, (a, y, c, long, wide) in enumerate(((0, 73, 1, 14, 6), (-9, 75, 4, 9, 4), (8, 76, 5, 8, 3))):
            haze(B, x + a, y, z + (c if z > 0 else -c), long, wide, 795 + k)
    g["gold"] = [(cx, 104, 0)]
    g["diamonds"] = [(cx + s * ROCK[0], Y + 1, s * ROCK[1]) for s in (1, -1)]
    clear += [(x - 1, y, z - 1, x + 1, y + 3, z + 1) for x, y, z in (*g["gold"], *g["diamonds"])]
    seats = waiting_room(B, 0, 144, 62, g["glass"])
    g["wait"] = (cx, 145, 63)
    g["starts"] = [(cx + x, y, z, yaw) for x, y, z, yaw in seats]
    g["span"] = (-150, 60)
    g["view"] = (cx + 0.5, 138, 46.5, 180, 38)
    g["low"] = LOW
    g["rim"] = F3  # of the two wells
    g["area"] = (cx - 106, LOW, -48, cx + 106, TOP, 48)
    g["bases"] = bases
    g["biomes"] = [(cx - 108, -59, cx - 7, 59, "momiji"), (cx + 7, -59, cx + 108, 59, "icho")]
    g["duel"] = dict(goal="monte dans la tour d'en face et plonge dans son bassin !", clear=clear)
    return {(cx + x, y, z): b for (x, y, z), b in B.items()}
