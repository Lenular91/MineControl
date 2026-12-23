"""Murder: a Japanese inn at night, drawn around (0, 0).

Two floors around a courtyard: a gallery on each floor, rooms behind it, each with at least two ways out.
Bookcases that players walk through hide a tunnel, a shaft and two passages between rooms.
``check`` stops the build when a room or a passage cannot be reached, has a single way out, or is too dark.
"""

import math

from arenas import hsh, noise, pick
from hub import bed, rock
from jump import cherry, gate, lodge
from pagoda import RED, Draw
from village import (
    AZAL,
    BAMB,
    BOOK,
    BUSH,
    CAUL,
    COMP,
    CURVE,
    CUSH,
    HAY,
    JACK,
    KELP,
    LAMPION,
    LANT,
    MEL,
    OPEN,
    PUMP,
    STONE,
    WAIT,
    WOOL,
    brighten,
    cells,
    holds,
    lamp,
    light,
    paving,
)

Y = 84  # ground
F, U, TOP = Y + 1, Y + 6, Y + 11  # floor of each level, then the ceiling
HX, HZ = 22, 18  # outer walls
RX, RZ = 12, 10  # walls between the gallery and the rooms
CX, CZ = 7, 5  # the courtyard; pillars stand just around it
EDGE = 13  # invisible wall, counted from the inn
LOW = Y - 5  # floor of the tunnel
THROUGH = (*OPEN, "white_carpet", "red_carpet", "pink_carpet")
BEAM = "stripped_dark_oak_log"
PAPER = "white_stained_glass"
TATAMI = "bamboo_mosaic"
# Rooms: level, x1, z1, x2, z2, floor
ROOMS = {
    "cuisine": (F, -21, 11, -9, 17, "polished_andesite"),
    "entree": (F, -7, 11, 7, 17, "polished_andesite"),
    "the": (F, 9, 11, 21, 17, TATAMI),
    "livres": (F, -21, -17, -8, -11, "dark_oak_planks"),
    "banquet": (F, -6, -17, 8, -11, TATAMI),
    "musique": (F, 10, -17, 21, -11, TATAMI),
    "jeux": (F, -21, -9, -13, -1, TATAMI),
    "chambre": (F, -21, 1, -13, 9, TATAMI),
    "bains": (F, 13, -9, 21, 9, "polished_andesite"),
    "suite_ouest": (U, -21, 11, -9, 17, TATAMI),
    "palier": (U, -7, 11, 7, 17, "spruce_planks"),
    "suite_est": (U, 9, 11, 21, 17, TATAMI),
    "dojo": (U, -21, -17, -2, -11, "bamboo_planks"),
    "kimonos": (U, 0, -17, 21, -11, "spruce_planks"),
    "nuit_1": (U, -21, -9, -13, -1, TATAMI),
    "nuit_2": (U, -21, 1, -13, 9, TATAMI),
    "nuit_3": (U, 13, -9, 21, -1, TATAMI),
    "nuit_4": (U, 13, 1, 21, 9, TATAMI),
}
# Walls between two rooms: level, axis they cross, where, from, to
WALLS = [
    *((f, "x", x, 11, 17) for f in (F, U) for x in (-8, 8)),
    (F, "x", -7, -17, -11),
    (F, "x", 9, -17, -11),
    (F, "z", 0, -21, -13),
    (U, "x", -1, -17, -11),
    (U, "z", 0, -21, -13),
    (U, "z", 0, 13, 21),
]
DOORS = [
    (F, "z", 10, -11, -10),
    (F, "z", 10, -1, 1),
    (F, "z", 10, 10, 11),
    (F, "z", 10, -18, -17),
    (F, "z", 10, 17, 18),
    (F, "x", 8, 13, 14),
    (F, "z", 18, -1, 1),
    (F, "z", 18, -16, -15),
    (F, "z", -18, 0, 2),
    (F, "x", 22, -1, 1),
    (F, "z", -10, -11, -10),
    (F, "z", -10, 0, 2),
    (F, "z", -10, 10, 11),
    (F, "z", -10, -18, -17),
    (F, "z", -10, 17, 18),
    (F, "x", -7, -13, -12),
    (F, "x", 9, -14, -13),
    (F, "x", -12, -5, -4),
    (F, "x", -12, 4, 5),
    (F, "x", 12, -1, 1),
    (U, "z", 10, -11, -10),
    (U, "z", 10, -1, 1),
    (U, "z", 10, 10, 11),
    (U, "z", 10, -18, -17),
    (U, "z", 10, 17, 18),
    (U, "x", -8, 16, 17),
    (U, "x", 8, 13, 14),
    (U, "z", -10, -6, -4),
    (U, "z", -10, -18, -17),
    (U, "x", -1, -14, -13),
    (U, "z", -10, 5, 7),
    (U, "z", -10, 17, 18),
    (U, "x", -12, -5, -4),
    (U, "x", -12, 4, 5),
    (U, "x", 12, -5, -4),
    (U, "x", 12, 4, 5),
]
OUTSIDE = [d for d in DOORS if (d[1], abs(d[2])) in (("x", HX), ("z", HZ))]
# Cupboards against an outer wall: the side, z, their levels, and the bottom of the ladder inside
CUPBOARDS = [(-1, -14, (F,), LOW + 1), (1, 14, (F,), LOW + 1), (1, -6, (F, U), F + 1)]
PASSAGES = [(F, -15, 0), (U, -20, 0)]  # through the wall between two rooms


def out(x, z):
    """How far from the walls of the inn."""
    return math.hypot(max(abs(x) - HX, 0), max(abs(z) - HZ, 0))


def height(x, z):
    d = out(x, z)
    return Y if d < 9 else Y + int((d - 9) * 0.9 + 2.5 * noise(x + 70, z + 70, 6, 3))


def pool(x, z):
    """The hot spring outside, on the east side."""
    return math.hypot((x - 29) / 3.6, (z - 0.5) / 6)


def pond(x, z):
    return math.hypot((x + 3) / 3.3, z / 3.2)


def land(B):
    for x in range(-42, 43):
        for z in range(-38, 39):
            d = out(x, z)
            lim = 17 + 3 * noise(x + 60, z + 60, 7, 1)
            if d > lim:
                continue
            top = height(x, z)
            deep = 1 - math.hypot(x / 46, z / 42)
            low = min(Y - 3 - int(24 * max(0, deep) ** 0.8 * (0.6 + 0.6 * noise(x + 90, z + 90, 8, 2))), top)
            if d == 0:
                low = min(low, LOW - 3)
            for y in range(low, top + 1):
                B[x, y, z] = (
                    ("moss_block" if noise(x + 40, z + 40, 5, 4) > 0.55 else "grass_block")
                    if y == top
                    else "dirt"
                    if y > top - 3 and d
                    else pick(hsh(x + y * 3, z - y, 5), ("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2))
                )
            if EDGE <= d < EDGE + 1.8:
                for y in range(max(top, Y) + 1, Y + 30):
                    B[x, y, z] = "barrier"


def wall(d, x, y, z, a, k, style):
    """One block of a wall: ``a`` along it, ``k`` from 1 to 4 above its floor."""
    side = "z" if style[1] == "x" else "x"
    post = a % 4 == 0
    if k == 4:
        b = f"{BEAM}[axis={side}]"
    elif post:
        b = BEAM if style[0] != "gallery" else "stripped_spruce_log"
    elif k == 1:
        b = "dark_oak_planks" if style[0] != "gallery" else "spruce_planks"
    elif style[0] == "gallery" or style[0] == "outer" and a % 4 == 2:
        b = PAPER
    else:
        b = "calcite"
    d.p(x, y, z, b)


def shell(d):
    ring = lambda x, z: not (abs(x) <= CX and abs(z) <= CZ)
    for x in range(-HX - 1, HX + 2):
        for z in range(-HZ - 1, HZ + 2):
            if not ring(x, z):
                continue
            m = max(abs(x) - HX, abs(z) - HZ)
            if m == 1:  # step all around, under the small roof
                d.p(x, F, z, "dark_oak_slab[type=top]")
                continue
            for y in range(F + 1, TOP):
                d.p(x, y, z, None)
            plank = (
                "dark_oak_planks" if (x if abs(z) >= CZ + 1 and abs(x) <= RX else z) % 3 else "spruce_planks"
            )
            d.p(x, F, z, plank)
            d.p(x, U, z, plank)
            d.p(x, TOP, z, "dark_oak_planks" if (x + z) % 4 else BEAM + "[axis=x]")
    for level, x1, z1, x2, z2, floor in ROOMS.values():
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                b = floor
                if floor == TATAMI and (x - x1) % 4 == 3:
                    b = "stripped_bamboo_block[axis=z]"
                d.p(x, level, z, b)
    for f in (F, U):
        for k in range(1, 5):
            y = f + k
            for x in range(-HX, HX + 1):
                for s in (-1, 1):
                    wall(d, x, y, s * HZ, x, k, ("outer", "z"))
                    if abs(x) < HX:
                        wall(d, x, y, s * RZ, x, k, ("gallery" if abs(x) <= RX else "inner", "z"))
            for z in range(-HZ, HZ + 1):
                for s in (-1, 1):
                    wall(d, s * HX, y, z, z, k, ("outer", "x"))
                    if abs(z) < RZ:
                        wall(d, s * RX, y, z, z, k, ("gallery", "x"))
            for s, t in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                d.p(s * HX, y, t * HZ, RED)
                d.p(s * RX, y, t * RZ, BEAM)
        for level, axis, at, a1, a2 in WALLS:
            for a in range(a1, a2 + 1) if level == f else ():
                for k in range(1, 5):
                    x, z = (at, a) if axis == "x" else (a, at)
                    wall(d, x, f + k, z, a, k, ("inner", axis))
        for x in range(-CX - 1, CX + 2):  # pillars around the courtyard
            for z in range(-CZ - 1, CZ + 2):
                if ring(x, z):
                    post = (abs(x) in (4, 8) if abs(z) == CZ + 1 else False) or (
                        z in (-6, -2, 2, 6) if abs(x) == CX + 1 else False
                    )
                    for k in range(1, 4):
                        if post:
                            d.p(x, f + k, z, RED)
                        elif k == 1 and f == U:
                            d.p(x, f + k, z, "dark_oak_fence")
                    d.p(x, f + 4, z, RED if post else f"{RED}[axis={'x' if abs(z) == CZ + 1 else 'z'}]")
    for x in range(-HX - 2, HX + 3):  # small roof between the two floors
        for z in range(-HZ - 2, HZ + 3):
            m = max(abs(x) - HX, abs(z) - HZ)
            if m > 0:
                d.p(x, U, z, "deepslate_tiles" if m == 1 else "deepslate_tile_slab")
    for f, axis, at, a1, a2 in DOORS:
        for a in range(a1, a2 + 1):
            for k in (1, 2, 3):
                d.p(*((at, f + k, a) if axis == "x" else (a, f + k, at)), None)


def roof(d):
    for x in range(-HX - 2, HX + 3):
        for z in range(-HZ - 2, HZ + 3):
            k = min(HX + 2 - abs(x), HZ + 2 - abs(z), max(abs(x) - CX, abs(z) - CZ))
            if k < 0:
                continue
            S = TOP * 2 + 2 + CURVE[k]
            full = (S - 1) // 2 - 1 if S % 2 else S // 2 - 1
            if S % 2:
                d.p(x, full + 1, z, "deepslate_tile_slab")
            if full > TOP or abs(x) >= HX or abs(z) >= HZ or abs(x) <= CX and abs(z) <= CZ:
                d.p(x, full, z, "deepslate_tiles")
            if k == 1 or full - 1 > TOP:
                d.p(x, full - 1, z, "dark_oak_planks" if (x + z) % 3 else BEAM)
    for s in (-1, 1):
        for t in (-1, 1):  # raised corners
            x, z = s * (HX + 2), t * (HZ + 2)
            d.p(x, TOP + 1, z, "polished_blackstone")
            d.p(x, TOP + 2, z, "polished_blackstone_wall")
            d.p(x, TOP - 1, z, "lantern[hanging=true]")


def stairs(d):
    """In the hall, then in the music room; solid below."""
    for i in range(5):
        for a in (-7, -6):
            z = 16 - i
            for y in range(F + 1, F + 1 + i):
                d.p(a, y, z, "spruce_planks")
            d.p(a, F + 1 + i, z, "dark_oak_stairs[facing=north]")
            if i in (1, 2, 3):
                d.p(a, U, z, None)
                d.p(-5, U + 1, z, "dark_oak_fence")
        for z in (-17, -16):
            x = 13 + i
            for y in range(F + 1, F + 1 + i):
                d.p(x, y, z, "spruce_planks")
            d.p(x, F + 1 + i, z, "dark_oak_stairs[facing=east]")
            if i in (1, 2, 3):
                d.p(x, U, z, None)
                d.p(x, U + 1, -15, "dark_oak_fence")


def secrets(d):
    """Bookcases, two blocks of which are only a picture: [x, y, z]."""
    false = []
    for s, z0, levels, bottom in CUPBOARDS:
        for f in levels:
            for k in range(1, 5):
                for x, z in ((20, -1), (20, 0), (20, 1), (21, -1), (21, 1)):
                    d.p(s * x, f + k, z0 + z, BOOK)
                d.p(s * 21, f + k, z0, None)
                for z in (-1, 0, 1):
                    d.p(s * HX, f + k, z0 + z, "calcite" if k < 4 else BEAM + "[axis=z]")
            for k in (1, 2):
                d.p(s * 20, f + k, z0, None)
                false.append((s * 20, f + k, z0))
        for y in range(bottom, levels[-1] + 2):
            d.p(s * 21, y, z0, f"ladder[facing={'west' if s > 0 else 'east'}]")
    for f, x, z in PASSAGES:
        for a in (-1, 0, 1):
            for k in (1, 2, 3):
                d.p(x + a, f + k, z, BOOK)
        for k in (1, 2):
            d.p(x, f + k, z, None)
            false.append((x, f + k, z))
    return false


def tunnel(d):
    """From the library to the tea room, through a shrine below the courtyard."""
    dug = {(x, z) for x in range(-21, 2) for z in (-14, -13)} | {
        (x, z) for x in range(-1, 22) for z in (13, 14)
    }
    dug |= {(x, z) for x in (-1, 0, 1) for z in range(-14, 15)}
    room = {(x, z) for x in range(-5, 6) for z in range(-4, 5)}
    dug |= room
    dug -= {(-21, -13), (21, 13)}  # the ladders keep a wall on each side
    for x, z in dug:
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                if (x + a, z + b) not in dug:
                    for y in range(LOW, Y):
                        r = hsh(x + a + y * 7, z + b, 70)
                        d.p(
                            x + a,
                            y,
                            z + b,
                            "stone_bricks"
                            if r < 0.6
                            else "mossy_stone_bricks"
                            if r < 0.8
                            else "cracked_stone_bricks",
                        )
        d.p(x, LOW, z, "polished_deepslate" if hsh(x, z, 71) < 0.7 else "cobbled_deepslate")
        if "ladder" not in d.B.get((x, Y - 1, z), ""):
            d.p(x, Y - 1, z, "stone_bricks")
        for y in range(LOW + 1, Y - 1):
            if "ladder" not in d.B.get((x, y, z), ""):
                d.p(x, y, z, None)
    for x, z in ((-16, -14), (-10, -13), (-4, -14), (0, -9), (0, 9), (5, 13), (11, 14), (17, 13)):
        d.p(x, Y - 2, z, "lantern[hanging=true]")
    for x in (-5, 5):
        for z in (-4, 0, 4):
            for y in range(LOW + 1, Y - 1):
                d.p(x, y, z, RED)
    for x, b in ((-3, LAMPION), (3, LAMPION), (-4, STONE), (4, STONE)):
        for z in (-3, 3):
            d.p(x, LOW + 1, z, b)
    d.p(-3, LOW + 1, 0, "polished_blackstone")
    d.p(-3, LOW + 2, 0, JACK)
    d.p(3, LOW + 1, 0, "polished_blackstone")
    d.p(3, LOW + 2, 0, JACK)


def furnish(d):
    keep = set()  # in front of the doors, of the stairs and of the bookcases
    for f, axis, at, a1, a2 in DOORS:
        for a in range(a1, a2 + 1):
            for b in (-2, -1, 0, 1, 2):
                keep.add((f, at + b, a) if axis == "x" else (f, a, at + b))
    for s, z0, levels, _ in CUPBOARDS:
        keep |= {(f, s * x, z0 + z) for f in levels for x in (18, 19) for z in (-1, 0, 1)}
    for f, x, z in PASSAGES:
        keep |= {(f, x + a, z + b) for a in (-1, 0, 1) for b in (-2, -1, 1, 2)}
    keep |= {(F, x, 17) for x in range(-7, -3)} | {(F, x, z) for x in (-5, -4) for z in range(11, 18)}
    keep |= {(U, x, z) for x in range(-7, -3) for z in range(11, 18)}
    keep |= {(F, x, z) for x in range(10, 14) for z in (-17, -16)} | {(F, x, -15) for x in range(10, 19)}
    keep |= {(U, x, z) for x in range(17, 22) for z in (-17, -16)} | {
        (U, x, z) for x in range(12, 22) for z in (-15, -14)
    }

    def put(f, x, z, *blocks, k=1):
        if (f, x, z) in keep or not d.has(x, f, z):
            return
        for i, b in enumerate(blocks):
            if not d.has(x, f + k + i, z):
                d.p(x, f + k + i, z, b)

    def around(name, theme, seed, share=0.45):
        """Objects along the walls of a room."""
        f, x1, z1, x2, z2, _ = ROOMS[name]
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                r = hsh(x + seed * 13, z - seed * 7, 21)
                if (x in (x1, x2) or z in (z1, z2)) and r < share:
                    b = theme[int(r / share * len(theme))]
                    full = b not in (LANT, AZAL, CAUL, COMP) and "slab" not in b
                    put(f, x, z, b, *([b] if full and hsh(x, z, seed) < 0.4 else []))

    def futon(f, x, z, sheet="red"):
        put(f, x, z, "white_wool")
        put(f, x, z + 1, f"{sheet}_carpet")
        put(f, x, z + 2, f"{sheet}_carpet")

    def table(f, x1, x2, z1, z2, seats=True):
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                put(f, x, z, "spruce_slab[type=top]")
            if seats and (x - x1) % 2 == 0:
                put(f, x, z1 - 1, CUSH)
                put(f, x, z2 + 1, CUSH)

    screen = lambda f, cells_, col="pink": [
        put(f, x, z, f"{col}_stained_glass", f"{col}_stained_glass") for x, z in cells_
    ]
    # ground floor
    for x in range(-17, -12):  # kitchen: a long worktop, the hearth in its middle
        put(F, x, 14, "campfire" if x == -15 else "polished_blackstone")
    put(F, -12, 14, CAUL)
    put(F, -18, 14, CAUL)
    around("cuisine", (KELP, CAUL, MEL, PUMP, HAY, COMP, LANT), 1, 0.6)
    for x in (3, 4, 5):  # hall: the desk, and lanterns on both sides of the way in
        put(F, x, 13, "dark_oak_planks" if x != 4 else BOOK)
    put(F, 5, 14, "dark_oak_planks")
    for x in (-3, 3):
        put(F, x, 17, STONE, LANT)
    around("entree", (AZAL, LANT, WOOL, BAMB), 2, 0.25)
    table(F, 12, 13, 14, 14)
    table(F, 16, 17, 14, 14)
    screen(F, ((14, 11), (14, 12), (15, 17), (15, 16)))
    around("the", (AZAL, LANT, CUSH, BAMB, KELP), 3, 0.35)
    for x in (-18, -15, -12):  # library: rows as high as a player
        for z in range(-16, -12):
            put(F, x, z, BOOK, BOOK, BOOK if z % 2 else LANT)
    around("livres", (BOOK, BOOK, BOOK, LANT, CUSH), 4, 0.55)
    table(F, -4, -2, -15, -13)
    table(F, 4, 6, -15, -13)
    around("banquet", (LAMPION, LANT, AZAL, WOOL), 5, 0.3)
    screen(F, ((15, -13), (16, -13), (17, -13)), "magenta")
    for x in (13, 19):
        put(F, x, -12, LAMPION, LANT)
    around("musique", (CUSH, LANT, BAMB, WOOL), 6, 0.35)
    table(F, -18, -17, -6, -5)
    screen(F, ((-15, -8), (-15, -7), (-20, -3), (-19, -3)))
    around("jeux", (CUSH, WOOL, BOOK, LANT, JACK), 7, 0.35)
    futon(F, -19, 3)
    futon(F, -17, 3, "pink")
    screen(F, ((-15, 5), (-15, 6), (-15, 7)))
    around("chambre", (WOOL, BOOK, LANT, AZAL, BAMB), 8, 0.4)
    for x1, z1, x2, z2 in ((15, -5, 18, -3), (15, 3, 19, 6)):  # baths, level with the floor
        for x in range(x1 - 1, x2 + 2):
            for z in range(z1 - 1, z2 + 2):
                rim = x in (x1 - 1, x2 + 1) or z in (z1 - 1, z2 + 1)
                d.p(x, F, z, "calcite" if rim else "water")
                d.p(x, Y, z, "stone_bricks")
        for x, z in ((x1 - 1, z1 - 1), (x2 + 1, z2 + 1)):
            put(F, x, z, STONE, LANT)
    screen(F, ((14, -8), (15, -8), (16, 8), (17, 8)), "light_blue")
    around("bains", (BAMB, CAUL, WOOL, AZAL, LANT), 9, 0.3)
    # upper floor
    for i, (name, x, z) in enumerate(
        (
            ("suite_ouest", -19, 12),
            ("suite_est", 17, 12),
            ("nuit_1", -16, -8),
            ("nuit_2", -16, 5),
            ("nuit_3", 15, -8),
            ("nuit_4", 17, 5),
        )
    ):
        futon(U, x, z, ("red", "pink")[i % 2])
        futon(U, x + 2, z, ("pink", "red")[i % 2])
    table(U, -14, -13, 14, 14)
    screen(U, ((-16, 14), (-16, 15), (-16, 16)))
    table(U, 12, 13, 14, 14)
    screen(U, ((15, 14), (15, 15), (15, 16)), "magenta")
    screen(U, ((-19, -5), (-18, -5), (15, -4), (16, -4), (15, 7), (14, 7)))
    screen(U, ((-19, 3), (-18, 3)), "magenta")
    for i, name in enumerate(("suite_ouest", "suite_est", "nuit_1", "nuit_2", "nuit_3", "nuit_4")):
        around(name, ((WOOL, BOOK, LANT, CUSH, AZAL), (BAMB, LANT, WOOL, BOOK, KELP))[i % 2], 10 + i, 0.4)
    table(U, 2, 4, 14, 14)
    around("palier", (AZAL, LANT, LAMPION, CUSH), 16, 0.25)
    for x in (-17, -13, -9, -5):  # dojo: posts to train on, red mats
        put(U, x, -14, "stripped_spruce_log", HAY, JACK if x in (-13, -5) else "stripped_spruce_log")
    for x in range(-19, -3):
        for z in (-16, -12):
            put(U, x, z, "red_carpet")
    around("dojo", (BAMB, LANT, HAY), 17, 0.25)
    for x in (2, 5, 9):  # wardrobe: racks of fabrics
        for z in (-16, -15, -12) if x != 5 else (-16, -15):
            col = ("red", "pink", "white", "magenta")[(x + z) % 4]
            put(U, x, z, f"{col}_wool", f"{col}_wool")
    around("kimonos", (WOOL, CUSH, "pink_wool", LANT, "magenta_wool"), 18, 0.45)
    # lanterns on the ceilings
    for f, x1, z1, x2, z2, _ in ROOMS.values():
        for x in range(x1 + 2, x2, 5):
            for z in range(z1 + 2, z2, 5) if z2 - z1 > 6 else ((z1 + z2) // 2,):
                if d.has(x, f + 5, z) and not d.has(x, f + 4, z):
                    d.p(x, f + 4, z, "lantern[hanging=true]")
    for f in (F, U):  # and in the gallery
        for x, z in ((-10, -8), (0, -8), (10, -8), (-10, 0), (10, 0), (-10, 8), (0, 8), (10, 8)):
            d.p(x, f + 4, z, "lantern[hanging=true]")
    for x in range(-20, 21, 8):
        for s in (-1, 1):
            d.p(x, U - 1, s * (HZ + 1), "lantern[hanging=true]")
    for z in range(-12, 13, 8):
        for s in (-1, 1):
            d.p(s * (HX + 1), U - 1, z, "lantern[hanging=true]")
    for x in (-1, 0, 1):
        d.p(x, F + 4, HZ + 1, "red_wall_banner[facing=south]")
        d.p(x, F, HZ + 2, "stone_brick_stairs[facing=north]")


def courtyard(B):
    for x in range(-CX, CX + 1):
        for z in range(-CZ, CZ + 1):
            for y in range(Y + 1, Y + 30):
                B.pop((x, y, z), None)
            r = pond(x, z)
            B[x, Y - 1, z] = "stone_bricks"
            B[x, Y, z] = "water" if r < 1 else "mossy_cobblestone" if r < 1.35 else "moss_block"
    for x, z in ((-3, -3), (-3, -1), (-3, 1), (-3, 3)):
        B[x, Y, z] = "polished_andesite"
    for x, z in ((3, 5), (3, 4), (4, 3), (6, 1), (6, 2), (5, 2), (6, -1), (5, -3), (3, -4), (3, -5), (7, 0)):
        B[x, Y, z] = paving(x, z)
    cherry(B, 3, 0, Y, "petit", 3)
    lamp(B, 6, -5, Y)
    lamp(B, -7, 5, Y)
    lamp(B, 6, 5, Y)
    for x, z, b in ((-6, -5, AZAL), (-7, -4, BUSH), (0, -5, AZAL), (1, 5, BUSH), (-6, 4, STONE)):
        B[x, Y + 1, z] = b


def garden(B):
    ground = ("grass_block", "moss_block")
    for x in range(-HX - EDGE, HX + EDGE + 1):
        for z in range(-HZ - EDGE, HZ + EDGE + 1):
            d = out(x, z)
            if not 0 < d < EDGE or B.get((x, Y, z)) not in ground or (x, Y + 1, z) in B:
                continue
            wave = noise(x + 20, z + 20, 4, 10)
            if abs(d - 4) < 0.9 + wave * 0.7 or abs(x) <= 1.6 + wave and z > 0 and d < 12:
                B[x, Y, z] = paving(x, z)
            elif z < 0 and abs(x - 1) <= 9 and 5.4 < d < 11:  # raked sand
                for y in range(Y + 1, height(x, z) + 1):
                    B.pop((x, y, z), None)
                ring = min(math.hypot(x - a, z - b) for a, b in ((-4, -26), (5, -27)))
                B[x, Y, z] = "smooth_sandstone" if int(ring) % 2 else "sandstone"
                B[x, Y - 1, z] = "stone"
            elif x < 0 and d > 5 and abs(z) < 16:  # bamboo grove
                r = hsh(x, z, 31)
                if abs(z - 2 - 2 * math.sin(x)) < 1.4 or r > 0.5:
                    B[x, Y, z] = "podzol" if r < 0.7 else "coarse_dirt" if height(x, z) == Y else B[x, Y, z]
                elif r < 0.3 and height(x, z) == Y:
                    B[x, Y, z] = "podzol"
                    top = 7 + int(6 * hsh(x, z, 32))
                    for k in range(1, top + 1):
                        leaf = "large" if k > top - 2 else "small" if k > top - 4 else "none"
                        B[x, Y + k, z] = f"bamboo[leaves={leaf}]"
    for a, b, r in ((-4, -26, 1), (5, -27, 2)):
        rock(B, a, Y + 1, b, r, r)
    for x in range(24, 35):  # hot spring among the rocks
        for z in range(-8, 10):
            r = pool(x, z)
            if r > 1.35 or x < 25:
                continue
            for y in range(Y + 1, Y + 9):
                B.pop((x, y, z), None)
            B[x, Y - 1, z] = "stone"
            B[x, Y, z] = "water" if r < 1 else "andesite"
            if r >= 1 and x > 26 and hsh(x, z, 80) < 0.6:
                B[x, Y + 1, z] = "mossy_cobblestone" if hsh(z, x, 80) < 0.5 else "andesite"
    for x in (24, 25):
        for z in (-1, 0, 1):
            B[x, Y, z] = "spruce_planks"
            B.pop((x, Y + 1, z), None)
    gate(B, 0, Y, 27, 4, 9, 0)
    for i, (x, z, kind) in enumerate(
        (
            (-26, 24, "moyen"),
            (25, 24, "moyen"),
            (-26, -23, "moyen"),
            (26, -23, "moyen"),
            (11, 26, "petit"),
            (-11, 26, "petit"),
            (14, -25, "petit"),
            (-14, -25, "petit"),
        )
    ):
        cherry(B, x, z, height(x, z), kind, i)
    for x, z in (
        (-3, 23),
        (3, 23),
        (-3, 28),
        (3, 28),
        (-15, 23),
        (15, 23),
        (-15, -23),
        (12, -22),
        (-25, 8),
        (-25, -8),
        (25, 11),
        (25, -10),
        (32, 12),
        (32, -11),
        (-31, 2),
    ):
        if height(x, z) == Y:
            lamp(B, x, z, Y)
    for i, (x, z) in enumerate(((-8, 23), (8, 23), (-20, 25), (20, 25), (-20, -24), (20, -23))):
        bed(B, x, z, height(x, z), 2, i)
    for x in range(-HX - 17, HX + 18):  # slopes, on both sides of the invisible wall, and petals
        for z in range(-HZ - 17, HZ + 18):
            y, r = height(x, z), hsh(z, x, 61)
            if B.get((x, y, z)) not in ground or (x, y + 1, z) in B:
                continue
            if out(x, z) > 9 and r < 0.2:
                B[x, y + 1, z] = (AZAL, BUSH, "fern", "short_grass")[int(r * 20)]
            elif hsh(x, z, 62) < (
                0.3
                if any(B.get((x, y + k, z), "").startswith("cherry_leaves") for k in range(3, 14))
                else 0.03
            ):
                B[x, y + 1, z] = f"pink_petals[flower_amount={1 + int(4 * hsh(z, x, 63))}]"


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


def ryokan(g):
    B = {}
    land(B)
    d = Draw()
    shell(d)
    roof(d)
    stairs(d)
    furnish(d)
    false = secrets(d)
    inside = {
        (x, y, z)
        for x in range(-HX, HX + 1)
        for z in range(-HZ, HZ + 1)
        for y in range(F, TOP)
        if abs(x) > CX or abs(z) > CZ
    }
    for c in inside:
        B.pop(c, None)
    B.update(d.B)
    courtyard(B)
    garden(B)
    under = Draw()
    under.B = B
    tunnel(under)
    for c in inside - d.B.keys():  # no branch in the gallery
        B.pop(c, None)
    start = (0, Y + 1, 21)
    seen = cells(B, start, THROUGH)
    hidden = brighten(B, seen)
    lodge(B)
    check(B, seen, start, false)
    cx = g["x"]
    move = lambda c: (c[0] + cx, c[1], c[2])
    flat = lambda c: (
        B.get(c, "light[").startswith(("light[", "pink_petals", "red_carpet"))
        and not B[c[0], c[1] - 1, c[2]].startswith(
            ("ladder", "dark_oak_stairs", "stone_brick_stairs", "water")
        )
    )
    closets = {(s * 21, z) for s, z, *_ in CUPBOARDS}
    spots = [c for c in seen if flat(c) and (c[0], c[2]) not in closets and out(c[0], c[2]) < 9]
    # those who play start in the inn or just outside, never two in the same place
    g["starts"] = [move(c) for c in spread([c for c in spots if c[1] > Y], 20, (0, F + 1, 14))]
    g["gold"] = [(*move(c)[:3],) for c in spread(spots, 70, (0, F + 1, 8))]
    g["false"] = [move(c) for c in false]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["middle"] = (cx, F + 1, 8)
    print(f"ryokan: {len(seen)} places to stand, {hidden} hidden lights")
    return {move(c): b for c, b in B.items()}


def check(B, seen, start, false):
    assert cells(B, start, THROUGH) == seen, "the lights changed the ways"
    for x, y, z in seen:
        assert out(x, z) < EDGE + 0.1, ("outside", x, y, z)
        assert B.get((x, y - 1, z)) != "barrier", ("on the invisible wall", x, y, z)
        assert y < TOP, ("on the roof", x, y, z)
    L = light(B)
    dark = [c for c in seen if B.get(c) != "water" and max(L.get(c, 0), L.get((c[0], c[1] + 1, c[2]), 0)) < 7]
    assert len(dark) < 5, ("dark", len(dark), dark[:9])
    holds(B)

    def closed(found, share=0.45):
        for name, (f, x1, z1, x2, z2, _) in ROOMS.items():
            n = sum(
                (x, y, z) in found for x in range(x1, x2 + 1) for z in range(z1, z2 + 1) for y in (f, f + 1)
            )
            if n < share * (x2 - x1 + 1) * (z2 - z1 + 1):
                yield name, n

    assert not list(closed(seen)), list(closed(seen))
    way = lambda f, axis, at, a: (at, f + 1, a) if axis == "x" else (a, f + 1, at)
    for f, axis, at, a1, a2 in DOORS:
        doorway = [way(f, axis, at, a) for a in range(a1, a2 + 1)]
        assert set(doorway) <= seen, ("blocked door", f, axis, at, a1)
        shut = B | {(x, y + k, z): "stone" for x, y, z in doorway for k in (0, 1)}
        shut |= {c: "stone" for c in false}
        alone = list(closed(cells(shut, start, THROUGH)))
        assert not alone, ("a single way out", alone, f, axis, at, a1)
    assert {c for c in false if c[1] in (F + 1, U + 1)} <= seen, "a bookcase that leads nowhere"
    assert all((x, LOW + 1, 0) in seen for x in (-1, 0, 1)), "no tunnel"


if __name__ == "__main__":
    ryokan(dict(x=0))
