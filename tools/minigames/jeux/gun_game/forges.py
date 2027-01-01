"""Gun Game: the quarter of the smiths, at night. Four blocks around a great furnace, drawn around (0, 0).

Two levels everywhere: the streets, and the upper floors that four footbridges join in a ring. Nobody can leave the
quarter, and nobody can fall out of it. ``check`` walks it all: every place where players appear leads to every other.
"""

import math
from collections import deque

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import (
    BEAM,
    GARDEN,
    bamboos,
    hipped,
    isle,
    lamp,
    on,
    petals,
    rocks,
    scatter,
    tree,
    waiting_room,
)
from outils.dessin.fete import garland
from outils.dessin.pagoda import RED, Draw, turn

Y = 100  # the streets: players stand one block higher
UP = Y + 5  # the upper floors
WALL = 33  # the fence around the quarter
MID = 20  # from the middle to the heart of a block of houses
HALF = 7  # half a side of it
LOW = 80
STONE = (
    ("stone_bricks", 0.5),
    ("cracked_stone_bricks", 0.2),
    ("andesite", 0.18),
    ("mossy_stone_bricks", 0.12),
)
SOOT = (
    ("polished_blackstone_bricks", 0.55),
    ("cracked_polished_blackstone_bricks", 0.25),
    ("blackstone", 0.2),
)
PAVED = (
    ("cobblestone", 0.34),
    ("andesite", 0.26),
    ("stone_bricks", 0.2),
    ("gravel", 0.1),
    ("mossy_cobblestone", 0.1),
)
TILES = {
    "forge": "deepslate_tile",
    "kura": "mud_brick",
    "auberge": "weathered_cut_copper",
}  # no roof: an open yard
ROOF = (0, 0, 1, 2, 4, 5, 7, 8, 10, 12)


def ground(B):
    T = isle(B, [(0, 0, 52), (-28, -28, 26), (28, 28, 26), (28, -28, 26), (-28, 28, 26)], Y, 26, 610, GARDEN)
    for (x, z), _ in T.items():
        r = max(abs(x), abs(z))
        if r > WALL:
            continue
        q = noise(x + 90, z + 90, 5, 611) * 0.6 + hsh(x, z, 612) * 0.4
        street = min(abs(x), abs(z)) <= 2 and r > 6
        B[x, Y, z] = (
            pick(hsh(x, z, 613), ("polished_andesite", 0.55), ("stone_bricks", 0.45))
            if street
            else pick(q, *PAVED)
        )
    return T


def furnace(B):
    """The heart of the quarter: a tatara, the old furnace for steel, open on all sides, a gallery around it."""
    for x in range(-6, 7):
        for z in range(-6, 7):
            r = max(abs(x), abs(z))
            B[x, Y, z] = "polished_blackstone_bricks" if (x + z) % 5 else "chiseled_polished_blackstone"
            if r <= 2:  # the clay box, its fire behind bars
                for y in range(1, 4):
                    core = r <= 1
                    B[x, Y + y, z] = (
                        "magma_block"
                        if core and y == 1
                        else "shroomlight"
                        if core
                        else "mud_bricks"
                        if abs(x) == abs(z) or y == 3
                        else "orange_stained_glass"
                        if y == 2 and (x == 0 or z == 0)
                        else "packed_mud"
                    )
                B[x, Y + 4, z] = "mud_bricks" if r == 2 else "polished_blackstone_bricks"
    # the gallery, on eight posts
    for x in range(-6, 7):
        for z in range(-6, 7):
            r = max(abs(x), abs(z))
            if r < 3:
                continue
            B[x, UP, z] = (
                "stripped_dark_oak_wood"
                if r in (3, 6)
                else "spruce_planks"
                if (x + z) % 3
                else "dark_oak_planks"
            )
            if r == 6 and min(abs(x), abs(z)) in (2, 6):
                for y in range(Y + 1, UP):
                    B[x, y, z] = RED
    for x in range(-2, 3):
        for z in range(-2, 3):
            B[x, UP, z] = "polished_blackstone_bricks"
    for y in range(UP + 1, UP + 13):  # the chimney
        for x in (-1, 0, 1):
            for z in (-1, 0, 1):
                if x or z:
                    B[x, y, z] = pick(hsh(x * 3 + y, z * 5 + y, 614), *SOOT)
    B[0, UP + 11, 0] = "hay_block"
    B[0, UP + 12, 0] = "campfire[lit=true,signal_fire=true]"
    # rails, but where the stairs arrive and where the footbridges could be reached by a jump
    for a in range(-6, 7):
        for x, z in ((a, -6), (a, 6), (-6, a), (6, a)):
            if abs(a) >= 2:
                B[x, UP + 1, z] = "dark_oak_fence" if abs(a) != 6 else RED
        if abs(a) == 6:
            for z in (-6, 6):
                for y in range(UP + 2, UP + 5):
                    B[a, y, z] = RED
    d = Draw()
    hipped(d, 7, 7, UP + 5, ROOF, inner=(3, 3))
    B.update(d.B)
    for a, k in ((0, 0), (0, 1), (0, 2), (0, 3)):  # four stairs, one a side, along the gallery
        for s in range(5):
            for w in (0, 1):
                x, z = 7 + w, 3 - s
                for _ in range(k):
                    x, z = -z, x
                facing = ("north", "east", "south", "west")[k]
                B[x, Y + 1 + s, z] = f"dark_oak_stairs[facing={facing}]"
                for y in range(Y + 1, Y + 1 + s):
                    B[x, y, z] = "spruce_planks" if y == Y + s else BEAM
        for w in (0, 1):  # the landing, level with the gallery
            for s in (5, 6):
                x, z = 7 + w, 3 - s
                for _ in range(k):
                    x, z = -z, x
                B[x, UP, z] = "stripped_dark_oak_wood"
                if s == 6:
                    B[x, UP + 1, z] = "dark_oak_fence"
        x, z = 6, -2  # the way in: no rail there
        for _ in range(k):
            x, z = -z, x
        B.pop((x, UP + 1, z), None)
        for a2 in (-1, 0, 1):
            x, z = 6, a2
            for _ in range(k):
                x, z = -z, x
            B[x, UP + 1, z] = "dark_oak_fence"


def block(B, sx, sz, kind):
    """A house of two floors, open below, a gallery with low walls above; its stairs are inside."""
    cx, cz = sx * MID, sz * MID
    P = {}
    h = HALF
    for x in range(-h, h + 1):
        for z in range(-h, h + 1):
            edge = max(abs(x), abs(z)) == h
            P[x, Y, z] = (
                "smooth_stone"
                if kind == "forge"
                else "bamboo_mosaic"
                if kind == "auberge"
                else "spruce_planks"
            )
            corner = abs(x) == abs(z) == h
            a = z if abs(x) == h else x
            if edge:
                door = abs(a) <= 1 or abs(a) in (5,) and kind == "forge"
                post = corner or abs(a) == 3
                for k in range(1, 5):
                    b = None
                    if post:
                        b = RED if corner else BEAM
                    elif k == 4:
                        b = BEAM + ("[axis=z]" if abs(x) == h else "[axis=x]")
                    elif door:
                        b = None
                    elif k == 1:
                        b = {"forge": "polished_blackstone_bricks", "kura": "stone_bricks"}.get(
                            kind, "dark_oak_planks"
                        )
                    elif kind == "kura":
                        b = "white_terracotta" if k == 3 or a % 2 else None
                    if b:
                        P[x, Y + k, z] = b
            P[x, UP, z] = (
                "stripped_dark_oak_wood"
                if edge
                else "spruce_planks"
                if (x // 2 + z) % 3
                else "stripped_spruce_wood"
            )
            if edge:
                for k in range(1, 5):
                    if corner or abs(a) == 4:
                        P[x, UP + k, z] = RED if corner else BEAM
                    elif k == 1 and abs(a) > 1:
                        P[x, UP + k, z] = {
                            "kura": "white_terracotta",
                            "forge": "polished_blackstone_bricks",
                        }.get(kind, "dark_oak_planks")
    # stairs along the wall farthest from the middle of the quarter
    for s in range(5):
        for w in (0, 1):
            P[-h + 2 + s, Y + 1 + s, h - 2 + w] = "spruce_stairs[facing=east]"
            for y in range(Y + 1, Y + 1 + s):
                P[-h + 2 + s, y, h - 2 + w] = "spruce_planks"
    for x in range(-h + 1, -h + 6):  # the way up through the floor
        for w in (0, 1):
            if x < -h + 6 and (x, UP, h - 2 + w) in P and x > -h:
                if P.get((x, UP, h - 2 + w), "").startswith("spruce_stairs"):
                    continue
                P.pop((x, UP, h - 2 + w))
    for x in range(-h + 1, -h + 7):
        P[x, UP + 1, h - 3] = "dark_oak_fence"
    if kind in TILES:
        d = Draw()
        hipped(d, h + 2, h + 2, UP + 5, ROOF)
        for p, b in d.B.items():
            P[p] = (
                b.replace("deepslate_tile", TILES[kind])
                .replace("cut_coppers", "cut_copper")
                .replace("brickss", "bricks")
            )
    else:
        terrace(P)
    for x, z in ((-4, -4), (4, -4), (4, 3), (-4, 1)):  # light
        P[x, Y + 4, z] = "lantern[hanging=true]"
        if kind in TILES:
            P[x, UP + 5, z] = P.get((x, UP + 5, z), BEAM)
            P[x, UP + 4, z] = "lantern[hanging=true]"
    P[0, UP, 0] = "ochre_froglight"
    furnish(P, kind)
    for (x, y, z), b in P.items():
        # each block is turned so that its stairs are in the outer corner
        n = {(-1, 1): 0, (-1, -1): 1, (1, -1): 2, (1, 1): 3}[sx, sz]
        a, c = x, z
        for _ in range(n):
            a, c = -c, a
        B[cx + a, y, cz + c] = turn(b, n)


def terrace(P):
    """The armourer has no roof: a yard under the sky, its standards, a tree in a tub."""
    for x in range(-HALF, HALF + 1):
        for z in (-HALF, HALF):
            for a, c in ((x, z), (z, x)):
                for k in (2, 3, 4):
                    P.pop((a, UP + k, c), None)
    for a in (-HALF, HALF):
        for c in (-HALF, HALF):
            for k in range(2, 8):
                P[a, UP + k, c] = "dark_oak_fence"
            P[a, UP + 8, c] = "gold_block"
            for k in range(3, 8):
                P[a - (1 if a > 0 else -1), UP + k, c] = "white_wool" if k == 6 else "red_concrete"
    for x in range(-HALF, HALF + 1, 7):
        P[x, UP + 2, -HALF] = P.get((x, UP + 2, -HALF), "lantern") if x else "lantern"
    for x in (-1, 0, 1):
        for z in (-1, 0, 1):
            P[x, UP + 1, z] = "moss_block" if x == z == 0 else "polished_andesite"
    tree(P, 0, 0, UP + 1, "cerisier", "moyen", 5, 1)


def furnish(P, kind):
    """What each trade leaves in its house: things to hide behind, never in front of a door."""
    put = lambda x, y, z, b: P.__setitem__((x, y, z), b)
    G = Y + 1
    if kind == "forge":
        for x in (-1, 0, 1):
            for z in (-1, 0):
                put(x, G, z, "polished_blackstone_bricks" if x else "magma_block")
                put(x, G + 1, z, "iron_bars" if z == 0 else "polished_blackstone_bricks")
        for x, z in ((4, -5), (5, 4), (-5, -4)):
            put(x, G, z, "anvil[facing=east]")
        for x, z, b in (
            (6, -6, "coal_block"),
            (6, -5, "coal_block"),
            (5, -6, "coal_block"),
            (-6, -6, "iron_block"),
            (-6, -5, "raw_iron_block"),
        ):
            put(x, G, z, b)
        put(6, G + 1, -6, "coal_block")
        put(4, G, 1, "water_cauldron[level=3]")
        put(-5, G, 1, "grindstone[face=floor,facing=north]")
        for x, z in ((3, 3), (-3, -3), (5, -2)):
            put(x, UP + 1, z, "barrel[facing=up]")
        put(3, UP + 2, 3, "barrel[facing=up]")
        put(-3, UP + 1, -4, "smithing_table")
    elif kind == "kura":
        for x, z, k in (
            (-5, -5, 3),
            (-4, -5, 2),
            (-5, -4, 1),
            (5, -5, 2),
            (5, -4, 3),
            (5, 4, 2),
            (4, 5, 1),
            (0, 0, 2),
            (1, 0, 1),
            (0, -1, 1),
        ):
            for y in range(k):
                put(
                    x,
                    G + y,
                    z,
                    pick(
                        hsh(x + y, z, 620),
                        ("barrel[facing=up]", 0.5),
                        ("hay_block", 0.3),
                        ("spruce_wood", 0.2),
                    ),
                )
        for x, z, k in ((4, 4, 2), (3, 4, 1), (-4, -4, 2), (-3, -4, 1), (4, -3, 1)):
            for y in range(k):
                put(x, UP + 1 + y, z, "hay_block" if (x + y) % 2 else "barrel[facing=up]")
    elif kind == "auberge":
        for x, z in ((-4, -4), (3, -4), (3, 1)):
            for a in (0, 1):
                for c in (0, 1):
                    put(x + a, G, z + c, "spruce_slab[type=top]")
            put(x, G + 1, z, "candle[candles=3,lit=true]")
        for z in range(-6, -2):
            put(6, G, z, "bookshelf")
            put(6, G + 1, z, "decorated_pot" if z % 2 else "barrel[facing=south]")
        for x in range(-4, 5):
            if abs(x) > 1:
                put(x, UP + 1, -1, "birch_planks" if x % 2 else "stripped_birch_wood")
                put(x, UP + 2, -1, "white_stained_glass")
        put(4, UP + 1, 4, "red_concrete")
        put(-3, UP + 1, -5, "red_concrete")
    else:  # the armourer
        for x in (-4, 0, 4):
            put(x, G, -4, "smithing_table")
            put(x, G + 1, -4, "polished_blackstone_wall")
        for x, z in ((4, 0), (4, 1), (-1, 1), (0, 1)):
            put(x, G, z, "iron_block" if z else "chiseled_polished_blackstone")
        put(0, G + 1, 1, "lantern")
        for z in (-4, -3, 3, 4):
            put(3, UP + 1, z, "target")
            put(3, UP + 2, z, "target" if abs(z) == 4 else "dark_oak_slab")
        for x in (-4, -3):
            put(x, UP + 1, -3, "polished_blackstone_bricks")


def bridges(B):
    """Four footbridges between the upper floors, over the streets."""
    for k in range(4):
        for a in range(-MID + HALF, MID - HALF + 1):
            for w in range(-1, 2):
                x, z = a, -MID + w
                rail = abs(w) == 1
                for _ in range(k):
                    x, z = -z, x
                here = (x, UP, z)
                if abs(a) < MID - HALF:
                    B[here] = "stripped_dark_oak_wood" if rail else "spruce_planks"
                    if rail:
                        B[x, UP + 1, z] = "mangrove_fence" if a % 3 else RED
                        if a % 6 == 0:
                            B[x, UP + 2, z] = "lantern"
                    if rail and a % 6 == 3:
                        B[x, UP - 1, z] = "dark_oak_planks"
                else:  # the way out of the house
                    for y in (1, 2, 3):
                        B.pop((x, UP + y, z), None)


def fence(B, T):
    """The edge of the quarter: a wall with a little roof, then something that nobody sees."""
    for a in range(-WALL, WALL + 1):
        for x, z in ((a, -WALL), (a, WALL), (-WALL, a), (WALL, a)):
            gate = abs(a) <= 3
            post = a % 6 == 0
            for k in range(1, 5):
                B[x, Y + k, z] = (
                    "dark_oak_planks"
                    if gate
                    else RED
                    if post
                    else pick(hsh(x + k, z, 615), *STONE)
                    if k == 1
                    else "white_terracotta"
                    if k < 4
                    else BEAM + ("[axis=z]" if abs(x) == WALL else "[axis=x]")
                )
            B[x, Y + 5, z] = "deepslate_tiles"
            for k in range(6, 34):
                B[x, Y + k, z] = "barrier"
            for s in (-1, 1):
                p = (x + s, Y + 5, z) if abs(x) == WALL else (x, Y + 5, z + s)
                if abs(p[0]) <= WALL + 1 and abs(p[2]) <= WALL + 1:
                    B.setdefault(p, "deepslate_tile_slab")


def outside(B, T):
    """Around the wall: a garden that only the eyes reach."""
    ring = lambda x, z: max(abs(x), abs(z))
    for i, a in enumerate(range(8, 368, 24)):
        r = 43 + 4 * (i % 2)
        x, z = round(r * math.cos(math.radians(a))), round(r * math.sin(math.radians(a)))
        if ring(x, z) > WALL + 3 and (x, z) in T and on(B, x, T[x, z], z):
            tree(
                B,
                x,
                z,
                T[x, z],
                ("cerisier", "erable")[i % 3 == 1],
                ("grand", "ancien", "geant")[i % 3],
                i,
                1,
            )
    spots = [
        (x, z)
        for x, z in T
        if ring(x, z) > WALL + 1 and noise(x + 60, z + 60, 7, 616) > 0.62 and hsh(x, z, 617) < 0.3
    ]
    bamboos(B, spots, Y, 3)
    for x, z, r in ((-38, 6, 2), (39, -10, 3), (6, 40, 2), (-10, -40, 3)):
        rocks(B, x, Y + 1, z, r, 618)
    for x, z in ((-37, -14), (37, 14), (14, -37), (-14, 37)):
        if on(B, x, Y, z):
            lamp(B, x, z, Y)
    scatter(
        B, T, 619, ("short_grass", 0.5), ("fern", 0.25), ("allium", 0.12), ("firefly_bush", 0.13), share=0.25
    )
    for (x, z), y in T.items():
        if ring(x, z) > WALL and on(B, x, y, z) and hsh(x, z, 621) < 0.35:
            B[x, y + 1, z] = petals("pink_petals", x, z)


def streets(B):
    """Carts, stalls and stacks of wood: no street can be watched from one end to the other."""

    def heap(cells, *kinds):
        for x, z, k in cells:
            for y in range(1, k + 1):
                B[x, Y + y, z] = pick(hsh(x + y * 3, z, 622), *kinds)

    for k in range(4):

        def at(x, z):
            for _ in range(k):
                x, z = -z, x
            return x, z

        # a cart in the street, and a stall at its end
        cart = [(at(x, z), y, b) for x, z, y, b in (
            (-1, -13, 1, "spruce_planks"), (0, -13, 1, "spruce_planks"), (-1, -12, 1, "spruce_planks"),
            (0, -12, 1, "spruce_planks"), (-1, -13, 2, "hay_block"), (0, -13, 2, "barrel[facing=up]"),
        )]  # fmt: skip
        for (x, z), y, b in cart:
            B[x, Y + y, z] = b
        for a in range(-2, 3):
            x, z = at(a, -28)
            B[x, Y + 1, z] = "stripped_spruce_wood" if abs(a) < 2 else "dark_oak_log"
            for y in (2, 3):
                if abs(a) == 2:
                    B[x, Y + y, z] = "dark_oak_fence"
            for b in (-29, -28, -27):
                x, z = at(a, b)
                B[x, Y + 4, z] = (
                    ("red_concrete", "white_wool")[a % 2] if k % 2 else ("orange_wool", "white_wool")[a % 2]
                )
        x, z = at(0, -28)
        B[x, Y + 2, z] = ("melon", "decorated_pot", "bell[attachment=floor]", "pumpkin")[k]
        # stacks in the lane along the wall
        heap(
            [(*at(a, b), n) for a, b, n in ((-11, -31, 2), (-10, -31, 1), (14, -30, 1), (15, -31, 2), (15, -30, 1), (-22, -30, 2), (5, -24, 1), (-5, -10, 2), (-5, -11, 1))],
            ("spruce_wood", 0.5), ("stripped_spruce_wood", 0.3), ("coal_block", 0.2),
        )  # fmt: skip
        x, z = at(31, -31)  # the corners: a lantern on a stone
        B[x, Y + 1, z] = "polished_blackstone"
        B[x, Y + 2, z] = "polished_blackstone_wall"
        B[x, Y + 3, z] = "ochre_froglight"
        B[x, Y + 4, z] = "deepslate_tile_slab"
        p, q = at(-MID + HALF, -24), at(MID - HALF, -24)
        garland(B, (p[0], Y + 9, p[1]), (q[0], Y + 9, q[1]), 0.6, k)


def yards(B):
    """In the four corners of the square around the furnace: what the smiths work with, and a light."""
    put = lambda x, y, z, b: B.__setitem__((x, Y + y, z), b)
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        lamp(B, sx * 12, sz * 12, Y)
    for x, z, k in ((-10, -9, 2), (-9, -10, 1), (-11, -9, 1), (-9, -9, 1)):  # iron sand, ready to melt
        for y in range(1, k + 1):
            put(x, y, z, "raw_iron_block" if (x + y) % 2 else "gray_concrete_powder")
    for x in range(8, 12):  # the trough where blades are cooled
        put(x, 1, -10, "water_cauldron[level=3]" if x in (9, 10) else "polished_blackstone")
    for x in (8, 11):
        put(x, 2, -10, "lantern")
    for z in range(8, 12):  # a rack of blades
        put(10, 1, z, "stripped_dark_oak_wood")
        put(10, 2, z, "iron_bars" if z % 3 else "dark_oak_fence")
    for x, z in ((-10, 9), (-9, 9), (-8, 9), (-10, 11), (-9, 11)):  # where they rest
        put(x, 1, z, "spruce_slab[type=bottom]")
    put(-9, 1, 10, "red_carpet")
    put(-11, 1, 10, "decorated_pot")


def standing(B):
    """The cells where a player can stand, and what they can reach from each: a step up, or down by five."""
    hollow = ("lantern[", "petals", "candle", "light[", "short_grass", "carpet", "banner")
    empty = lambda p: p not in B or any(x in B[p] for x in hollow)
    floor = lambda p: not empty(p) and not any(x in B[p] for x in ("fence", "wall", "barrier", "bars"))
    ok = set()
    for x in range(-WALL + 1, WALL):
        for z in range(-WALL + 1, WALL):
            for y in range(Y + 1, UP + 8):
                if floor((x, y - 1, z)) and empty((x, y, z)) and empty((x, y + 1, z)):
                    ok.add((x, y, z))
    return ok, empty


def reach(ok, empty, start):
    seen, todo = {start}, deque([start])
    while todo:
        x, y, z = todo.popleft()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for h in (1, 0, -1, -2, -3, -4, -5):
                p = (x + a, y + h, z + b)
                if p in ok and p not in seen:
                    way = (
                        empty((x, y + 2, z))
                        if h == 1
                        else all(empty((x + a, k, z + b)) for k in range(y + h, y + 2))
                    )
                    if way:
                        seen.add(p)
                        todo.append(p)
                    break
    return seen


SPOTS = [  # x, z, upstairs?
    (-30, -22, 0), (-22, 30, 0), (30, 22, 0), (22, -30, 0), (-4, -22, 0), (22, -4, 0), (4, 22, 0), (-22, 4, 0),
    (-17, -17, 1), (17, -17, 1), (17, 17, 1), (-17, 17, 1), (-22, -18, 0), (22, 18, 0), (4, -4, 1), (-4, 4, 1),
    (10, -31, 0), (-10, 31, 0), (18, -22, 0), (-18, 22, 0),
]  # fmt: skip
STRAW = [
    (-4, -10, 0), (10, 4, 0), (4, 11, 0), (-11, -4, 0), (-24, -17, 1), (24, -17, 1), (17, 24, 1), (-17, 24, 1),
    (0, -20, 1), (20, 0, 1), (0, 20, 1), (-20, 0, 1), (-30, 0, 0), (30, 3, 0), (3, 30, 0), (-3, -31, 0),
    (-5, -5, 1), (5, 5, 1),
]  # fmt: skip


def forges(g):
    B = {}
    T = ground(B)
    furnace(B)
    for sx, sz, kind in ((-1, -1, "forge"), (1, -1, "kura"), (1, 1, "armurier"), (-1, 1, "auberge")):
        block(B, sx, sz, kind)
    bridges(B)
    streets(B)
    yards(B)
    fence(B, T)
    outside(B, T)
    for p, b in list(B.items()):
        if "berries=true" in b:  # a hand could pick them
            B[p] = b.replace("berries=true", "berries=false")
        if b in ("red_stained_glass", "yellow_stained_glass"):  # players place these in other games
            B[p] = {"r": "orange", "y": "magenta"}[b[0]] + "_stained_glass"
    seats = waiting_room(B, 0, Y + 16, 50, g["glass"])
    ok, empty = standing(B)

    # each place, moved to the nearest cell where somebody can stand
    def settle(x, z, up):
        y = UP + 1 if up else Y + 1
        near = [p for p in ok if p[1] == y and abs(p[0] - x) + abs(p[2] - z) <= 4]
        assert near, ("no room", x, z, up)
        return min(near, key=lambda p: (abs(p[0] - x) + abs(p[2] - z), p))

    spots = [settle(*s) for s in SPOTS]
    straw = [settle(*s) for s in STRAW]
    seen = reach(ok, empty, spots[0])
    for p in spots + straw:
        assert p in seen and spots[0] in reach(ok, empty, p), ("out of reach", p)
    print("forges:", len(B), "blocks,", len(seen), "of", len(ok), "cells within reach")
    cx = g["x"]
    look = lambda x, z: round(math.degrees(math.atan2(x, -z)))
    g["spots"] = [(cx + x + 0.5, y, z + 0.5, look(x, z)) for x, y, z in spots]
    g["straw"] = [(cx + x + 0.5, y, z + 0.5, look(x, z)) for x, y, z in straw]
    g["starts"] = [(cx + x, y, z, yaw) for x, y, z, yaw in seats]
    g["wait"] = (cx, Y + 17, 51)
    g["view"] = (cx + 0.5, Y + 22, 30.5, 180, 40)
    g["low"] = LOW
    g["area"] = (cx - WALL - 2, LOW, -WALL - 2, cx + WALL + 2, Y + 40, WALL + 2)
    return {(cx + x, y, z): b for (x, y, z), b in B.items()}
