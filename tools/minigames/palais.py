"""The impostor: a palace above the clouds. Ten rooms and two long corridors around the hall of the throne.

Everything happens on one floor. A golden screen stands in each room: a passage for the impostor, only a screen for
the others. ``check`` stops the build when a room is closed, too dark, or when something to use is out of reach.
"""

import math

from arenas import hsh, noise
from decor import GARDEN, haze, hipped, isle, on, petals, pine, post, scatter, tree
from pagoda import RED, Draw
from village import OPEN, brighten, cells, holds, light
from village import lamp as lantern

Y = 100  # every floor
TOP = Y + 6  # the ceiling
X, Z = 35, 28  # the outer walls
BEAM, PLANK, TATAMI = "stripped_dark_oak_log", "dark_oak_planks", "bamboo_mosaic"
THROUGH = (*OPEN, *(f"{c}_carpet" for c in ("red", "white", "pink", "black")))
# id: name, x1, z1, x2, z2, floor
ROOMS = {
    "sanctuaire": ("Sanctuaire", -34, -27, -20, -10, "polished_blackstone_bricks"),
    "bains": ("Bains", -34, -8, -20, 8, "polished_andesite"),
    "jardin": ("Jardin", -34, 10, -20, 27, "moss_block"),
    "cuisine": ("Cuisine", -14, -27, -1, -17, "smooth_stone"),
    "salon": ("Salon de thé", 1, -27, 14, -17, TATAMI),
    "bibliotheque": ("Bibliothèque", 20, -27, 34, -10, "spruce_planks"),
    "dojo": ("Dojo", 20, -8, 34, 8, "bamboo_planks"),
    "observatoire": ("Observatoire", 20, 10, 34, 27, "deepslate_tiles"),
    "musique": ("Salle de musique", -14, 17, -1, 27, "cherry_planks"),
    "atelier": ("Atelier", 1, 17, 14, 27, "birch_planks"),
    "trone": ("Salle du trône", -14, -11, 14, 11, TATAMI),
}
HALLS = [(-18, -27, -16, 27), (16, -27, 18, 27), (-15, -15, 15, -13), (-15, 13, 15, 15)]
# Openings of three blocks or five: the axis they are crossed along, where, from, to
DOORS = [
    ("x", -19, -19, -17),
    ("z", -9, -28, -26),
    ("x", -19, -1, 1),
    ("z", 9, -28, -26),
    ("x", -19, 17, 19),
    ("z", -16, -9, -7),
    ("x", 0, -23, -21),
    ("z", -16, 7, 9),
    ("x", 19, -19, -17),
    ("x", 19, -1, 1),
    ("z", 9, 26, 28),
    ("x", 19, 17, 19),
    ("z", 16, -9, -7),
    ("z", 16, 7, 9),
    ("z", -12, -9, -7),
    ("z", -12, 7, 9),
    ("z", 12, -2, 2),
    ("x", -15, -1, 1),
    ("x", 15, -1, 1),
]
# The golden screens: their middle, and the way they look. Rooms joined by the same passage
SCREENS = {
    "sanctuaire": (-34, -13, 1, 0),
    "bains": (-34, 6, 1, 0),
    "jardin": (-34, 24, 1, 0),
    "cuisine": (-14, -20, 1, 0),
    "salon": (14, -20, -1, 0),
    "bibliotheque": (34, -13, -1, 0),
    "dojo": (34, -5, -1, 0),
    "observatoire": (34, 13, -1, 0),
    "musique": (-14, 24, 1, 0),
    "atelier": (14, 24, -1, 0),
}
PASSAGES = [
    ("sanctuaire", "cuisine", "bains"),
    ("bibliotheque", "salon", "dojo"),
    ("jardin", "musique"),
    ("observatoire", "atelier"),
]
COLOURS = [  # of the kimonos and of the cushions
    ("rouge", "red", 0xC8323C),
    ("bleu", "blue", 0x3A55C8),
    ("vert", "green", 0x3F8F3A),
    ("jaune", "yellow", 0xF2CE3E),
    ("rose", "pink", 0xF28FB8),
    ("orange", "orange", 0xF07F28),
    ("violet", "purple", 0x8A3FC0),
    ("blanc", "white", 0xF2F2F2),
    ("noir", "black", 0x26262C),
    ("cyan", "cyan", 0x2AA5A5),
    ("citron", "lime", 0x8FD838),
    ("marron", "brown", 0x7A4E2C),
]
SEATS = [(round(6 * math.cos(k * math.pi / 6)), round(6 * math.sin(k * math.pi / 6)) + 1) for k in range(12)]
CENTRE = (0, 1)  # the table
# What one uses: x, z, height above the floor
CANDLES = [(-32, -24), (-22, -24), (-32, -17), (-22, -13), (-27, -14)]
PEARLS = [(-31, -4), (-25, 4), (-30, 3)]
DUMMIES = [(23, -5), (31, -2), (24, 5), (31, 5)]
DRUMS = [(-12, 27), (-9, 27), (-6, 27), (-3, 27)]
STOVE, DESK, SCOPE, TABLE = (-8, -27), (27, -21), (27, 20), (8, 23)
TEA, MAT = (8, -24), (-31, 13)
FIRE, GONGS = (-27, -20), [(-21, 26), (33, -26)]


# The painted bottom of the walls, by room
PAINT = {
    "sanctuaire": "red_terracotta",
    "bains": "dark_prismarine",
    "jardin": "moss_block",
    "cuisine": "bricks",
    "salon": "pink_terracotta",
    "bibliotheque": "brown_terracotta",
    "dojo": "white_terracotta",
    "observatoire": "blue_terracotta",
    "musique": "magenta_terracotta",
    "atelier": "orange_terracotta",
    "trone": "red_terracotta",
}


def inside(x, z):
    return next((k for k, (_, a, b, c, d, _) in ROOMS.items() if a <= x <= c and b <= z <= d), None)


def hall(x, z):
    return any(a <= x <= c and b <= z <= d for a, b, c, d in HALLS)


def free(x, z):
    return hall(x, z) or inside(x, z) is not None


def shell(d):
    for x in range(-X, X + 1):
        for z in range(-Z, Z + 1):
            room = inside(x, z)
            outer = abs(x) == X or abs(z) == Z
            d.p(
                x,
                Y,
                z,
                ROOMS[room][5] if room else "mangrove_planks" if x in (-17, 17) or abs(z) == 14 else PLANK,
            )
            d.p(x, TOP, z, f"{BEAM}[axis=x]" if z % 4 == 0 else PLANK)
            if free(x, z):
                continue
            along = any(not free(x + s, z) for s in (-1, 1))
            across = any(not free(x, z + s) for s in (-1, 1))
            post = along and across and not outer or (x + z) % 4 == 0
            for k in range(1, 6):
                if k == 5:
                    b = f"{BEAM}[axis={'x' if along else 'z'}]"
                elif post:
                    b = RED if outer else BEAM
                elif k == 1:
                    b = PLANK
                else:
                    b = "white_stained_glass" if outer else painted(x, z, k)
                d.p(x, Y + k, z, b)
    for axis, at, a1, a2 in DOORS:
        for a in range(a1 - 1, a2 + 2):
            for k in (1, 2, 3, 4):
                x, z = (at, a) if axis == "x" else (a, at)
                inner = a1 <= a <= a2
                d.p(
                    x,
                    Y + k,
                    z,
                    None
                    if inner and k < 4
                    else RED
                    if not inner
                    else f"{RED}[axis={'z' if axis == 'x' else 'x'}]",
                )
            if a1 <= a <= a2:
                d.p(x, Y, z, "polished_andesite")


def painted(x, z, k):
    """The panels between two rooms: a band in the colour of one of them."""
    if k == 2:
        near = (inside(x + a, z + b) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)))
        return PAINT[next((r for r in near if r and r != "trone"), "trone")]
    return "calcite"


def screens(d):
    for x, z, dx, dz in SCREENS.values():
        for a in (-1, 0, 1):
            for k in (1, 2, 3):
                b = "raw_gold_block" if a == 0 else "red_terracotta" if k < 3 else "black_terracotta"
                d.p(x + a * abs(dz), Y + k, z + a * abs(dx), b if k < 3 or a else "black_terracotta")


def furnish(d):
    def put(x, z, *blocks):
        for k, b in enumerate(blocks, 1):
            if b:
                d.p(x, Y + k, z, b)

    def hang(*spots, soul=False):
        for x, z in spots:
            d.p(x, TOP - 1, z, "%slantern[hanging=true]" % ("soul_" if soul else ""))

    carpet = lambda x1, z1, x2, z2, c: d.box(x1, Y + 1, z1, x2, Y + 1, z2, f"{c}_carpet")
    # ---- the hall of the throne
    for k, (x, z) in enumerate(SEATS):
        d.p(x, Y, z, f"{COLOURS[k][1]}_wool")
    for x in range(-1, 2):
        for z in range(-1, 2):
            put(CENTRE[0] + x, CENTRE[1] + z, "dark_oak_slab" if x or z else "polished_blackstone")
    for x in range(-4, 5):
        for z in (-11, -10, -9):
            put(
                x,
                z,
                "red_terracotta"
                if abs(x) < 4 and z < -9
                else "polished_blackstone_slab"
                if z == -9
                else BEAM,
            )
    for x in (-1, 0, 1):
        put(x, -11, None, "gold_block" if x else "red_wool", "gold_block")
    d.p(0, Y + 4, -11, "gold_block")
    for x in (-3, 3):
        put(x, -11, None, "polished_blackstone", "ochre_froglight")
    for x in (-11, 11):
        for z in (-7, -3, 5, 9):
            put(x, z, *[RED] * 5)
    hang((-6, -5), (6, -5), (-6, 6), (6, 6), (-13, 9), (13, 9), (-13, -9), (13, -9))
    for z in range(-8, 12):
        for x in (-1, 0, 1):
            if abs(z - CENTRE[1]) > 1:
                d.p(x, Y, z, "red_wool" if x == 0 or (x, z) in SEATS else "crimson_planks")
    for k, (x, z) in enumerate(SEATS):
        d.p(x, Y, z, f"{COLOURS[k][1]}_wool")
    for x in (-13, 13):
        for z in (-11, 11):
            put(x, z, "moss_block", "flowering_azalea")
    for x in (-12, 12):
        put(
            x,
            -11,
            "polished_blackstone",
            "gold_block" if x < 0 else "raw_gold_block",
            "polished_blackstone_slab",
        )
    # ---- the sanctuary
    for x in range(-30, -23):
        for z in (-27, -26):
            put(x, z, "polished_blackstone")
    for x, y, z in (
        (-28, 2, -27),
        (-27, 2, -27),
        (-26, 2, -27),
        (-27, 3, -27),
        (-28, 3, -27),
        (-26, 3, -27),
        (-27, 4, -27),
    ):
        d.p(x, Y + y, z, "gold_block")
    for x in (-30, -24):
        put(x, -26, None, "ochre_froglight")
    for x, z in CANDLES:
        put(x, z, "chiseled_polished_blackstone", "red_candle[candles=4]")
    put(*FIRE, "chiseled_stone_bricks", "shroomlight")
    for x, z in ((-34, -20), (-20, -23), (-20, -13), (-34, -27), (-20, -27)):
        put(x, z, *[RED] * 5)
    carpet(-28, -18, -26, -16, "red")
    for x, z in ((-33, -27), (-21, -27)):
        put(x, z, "polished_blackstone", "red_wool", "red_wool", "gold_block")
    for z in (-24, -16):
        put(-34, z, "stripped_mangrove_wood", "polished_blackstone_slab")
    hang((-31, -20), (-23, -20), (-27, -12), (-30, -25), (-24, -25), soul=True)
    # ---- the baths
    for x in range(-33, -22):
        for z in range(-6, 7):
            pool = -32 <= x <= -24 and -5 <= z <= 5 and not (abs(x + 28) == 4 and abs(z) == 5)
            for y in range(Y - 3, Y + 1):
                d.p(
                    x,
                    y,
                    z,
                    "water"
                    if pool and y > Y - 3
                    else "prismarine_bricks"
                    if y < Y
                    else "dark_prismarine"
                    if pool
                    else "polished_andesite",
                )
    for x, z in PEARLS:
        d.p(x, Y - 3, z, "sea_lantern")
    for x, z in ((-20, -7), (-20, -6), (-20, 7), (-21, 8), (-34, -8)):
        put(x, z, "stripped_bamboo_block", "dark_oak_slab" if z % 2 else None)
    for x, z in ((-34, 0), (-20, 4), (-20, -4)):
        put(x, z, *[RED] * 5)
    for x, z, b in (
        (-33, -7, "mossy_cobblestone"),
        (-34, -6, "andesite"),
        (-23, 7, "andesite"),
        (-33, 8, "mossy_cobblestone"),
    ):
        put(x, z, b, "mossy_cobblestone_wall" if b[0] == "m" else None)
    for x, z in ((-34, 3), (-34, -3)):
        put(x, z, "moss_block", "azalea")
    hang((-28, -7), (-28, 7), (-33, 0), (-22, 0))
    # ---- the winter garden
    for x in range(-34, -19):
        for z in range(10, 28):
            r = math.hypot((x + 25) / 3.4, (z - 14) / 2.4)
            sand = abs(x - MAT[0]) <= 2 and abs(z - MAT[1]) <= 2
            path = (
                abs(z - 18 - 1.2 * math.sin(x / 2)) < 1.2
                and x > -26
                or abs(x + 27 - math.sin(z / 2)) < 1.2
                and z < 18
            )
            b = (
                "sandstone"
                if sand and (x + z) % 2
                else "smooth_sandstone"
                if sand
                else "gravel"
                if path
                else None
            )
            if r < 1 and not path:
                b = "water"
                d.p(x, Y - 1, z, "stone")
            d.p(x, Y, z, b or ("moss_block" if noise(x + 40, z + 40, 4, 3) > 0.5 else "grass_block"))
            leaf = math.hypot(x + 28, z - 21)
            if leaf < 6.5 and hsh(x, z, 4) < 0.9:
                d.p(x, Y + 5, z, "shroomlight" if hsh(x, z, 5) < 0.05 else "cherry_leaves[persistent=true]")
            if 1.5 < leaf < 5 and hsh(z, x, 6) < 0.4:
                d.p(x, Y + 4, z, "cherry_leaves[persistent=true]")
            if b is None and hsh(x, z, 7) < 0.35:
                put(x, z, petals("pink_petals", x, z) if leaf < 7 else "fern")
    for k in range(1, 6):
        d.p(-28 + (k > 2), Y + k, 21, "cherry_wood")
    d.p(-27, Y + 2, 21, "cherry_wood")
    carpet(MAT[0], MAT[1], MAT[0], MAT[1], "white")
    for x, z in ((-21, 11), (-33, 17)):
        lantern(d.B, x, z, Y)
    # ---- the kitchen
    for x in range(-14, 0):
        put(
            x,
            -27,
            "bricks" if abs(x - STOVE[0]) < 2 else "polished_andesite",
            None if x % 3 else "melon" if x % 2 else "pumpkin",
        )
    put(*STOVE, "bricks", "cauldron")
    for x in (-9, -7):
        put(x, -27, "bricks", "bricks", "bricks")
    for x in range(-11, -4):
        put(x, -22, "stripped_spruce_wood", "dark_oak_slab" if x in (-10, -6) else None)
    for x, z in ((-1, -27), (-1, -26), (-14, -25), (-14, -24), (-1, -18), (-2, -17)):
        put(x, z, "hay_block", "dried_kelp_block" if z % 2 else None)
    for z in (-19, -18):
        put(-14, z, "stripped_spruce_wood", "bricks" if z % 2 else "melon")
    for x in (-12, -5):
        d.p(x, TOP - 1, -26, "iron_chain")
        d.p(x, TOP - 2, -26, "dried_kelp_block")
    hang((-11, -24), (-4, -24), (-11, -19), (-4, -19))
    # ---- the tea room
    for x in range(5, 12):
        for z in (-24, -23):
            put(x, z, "dark_oak_slab" if (x, z) != TEA else "stripped_dark_oak_wood")
    for x in (5, 7, 9, 11):
        for z in (-26, -21):
            carpet(x, z, x, z, "pink")
    for x, z in ((1, -27), (14, -27), (1, -17), (14, -17)):
        put(x, z, "moss_block", "flowering_azalea")
    put(3, -27, "polished_blackstone", "red_wool", "white_wool")
    put(12, -27, "polished_blackstone", "pink_wool", "white_wool")
    for x in (6, 8, 10):
        d.p(x, Y + 1, -27, "bamboo_block")
        d.p(x, Y + 2, -27, "cherry_leaves[persistent=true]")
    hang((4, -24), (12, -24), (4, -19), (12, -19))
    # ---- the library
    for x in (22, 24, 30, 32):
        for z in (*range(-25, -21), *range(-18, -14)):
            put(x, z, "bookshelf", "bookshelf", "bookshelf")
    for z in range(-27, -13):
        if z != GONGS[1][1]:
            put(34, z, "bookshelf", "bookshelf", "bookshelf" if z % 3 else None)
    for x in range(20, 32):
        put(x, -27, "bookshelf", "bookshelf", "bookshelf")
    for x in (26, 27, 28):
        put(x, DESK[1], "stripped_dark_oak_wood", "lantern" if x == 26 else None)
    hang((27, -24), (27, -17), (21, -20), (33, -20))
    # ---- the dojo
    for x in range(22, 33):
        for z in range(-6, 7):
            d.p(
                x,
                Y,
                z,
                "red_wool"
                if max(abs(x - 27) / 5, abs(z) / 6) == 1
                else "white_wool"
                if (x + z) % 7
                else "light_gray_wool",
            )
    for x, z in DUMMIES:
        put(x, z, "hay_block", "target")
    for x, z in ((20, -8), (34, 8), (20, 8), (34, -8), (34, 0)):
        put(x, z, *[RED] * 5)
    for z in (3, 4, 5):
        put(34, z, "polished_blackstone", "iron_block" if z == 4 else None)
    for x in range(23, 32, 2):  # the racks, and the great scroll
        put(
            x,
            -8,
            "stripped_dark_oak_wood",
            "iron_block" if x % 4 == 3 else "dark_oak_fence",
            "dark_oak_fence",
        )
    for z in (-2, -1):
        put(
            34,
            z,
            "polished_blackstone",
            "white_wool",
            "red_wool" if z % 2 else "white_wool",
            "black_terracotta",
        )
    hang((24, -3), (30, -3), (24, 3), (30, 3))
    # ---- the observatory
    for x in range(20, 35):
        for z in range(10, 28):
            r = math.hypot(x - 27, z - 19)
            up = max(0, int(4 * (1 - (r / 8) ** 2)))
            for k in range(up):
                d.p(x, TOP + k, z, None)
            d.p(
                x,
                TOP + up,
                z,
                "sea_lantern"
                if hsh(x, z, 8) < 0.09
                else "blue_concrete"
                if noise(x + 9, z + 9, 5, 2) > 0.5
                else "black_concrete",
            )
            if up:
                d.p(x, TOP + up - 1, z, None if up > 1 or r < 7 else "black_concrete")
            if 5.6 < r < 6.6:
                d.p(x, Y, z, "gold_block" if hsh(x, z, 9) < 0.2 else "lapis_block")
    for x, z in ((26, 21), (27, 21), (28, 21)):
        put(x, z, "polished_deepslate", None)
    put(SCOPE[0], SCOPE[1] + 1, "polished_deepslate", "copper_block", "cut_copper")
    put(*SCOPE, "polished_deepslate", "lightning_rod[facing=north]")
    for x, z in ((20, 10), (34, 10), (20, 27), (34, 27)):
        put(x, z, "polished_blackstone", "amethyst_block", "sea_lantern")
    # ---- the music room
    for k, (x, z) in enumerate(DRUMS):
        put(x, z, "stripped_dark_oak_wood", ("red", "yellow", "lime", "light_blue")[k] + "_concrete")
    for k in range(1, 5):  # the great drum
        for z in range(18, 22):
            if k in (1, 4) and z in (18, 21):
                continue
            d.p(-14, Y + k, z, "white_concrete" if k in (2, 3) and z in (19, 20) else "red_concrete")
    for x in range(-11, -2, 3):
        for z in (19, 22):
            carpet(x, z, x, z, "red")
    for x, z in ((-14, 17), (-1, 17), (-14, 27), (-1, 27)):
        put(x, z, *[RED] * 5)
    put(-1, 21, "stripped_cherry_wood", "dark_oak_slab")
    put(-1, 22, "stripped_cherry_wood", "dark_oak_slab")
    hang((-11, 20), (-4, 20), (-11, 25), (-4, 25))
    # ---- the workshop
    for x in range(5, 12):
        put(x, TABLE[1], "stripped_birch_wood", "white_carpet" if x in (7, 9) else None)
    for x, c in zip(range(2, 13, 2), ("red", "white", "cyan", "black", "yellow", "white"), strict=True):
        put(x, 27, "stripped_spruce_wood", f"{c}_terracotta")
    for x, z, b in (
        (14, 18, "white"),
        (14, 19, "light_blue"),
        (14, 20, "pink"),
        (1, 25, "yellow"),
        (1, 26, "red"),
    ):
        put(x, z, "stripped_birch_wood", f"{b}_wool", f"{b}_concrete" if z % 2 else None)
    put(1, 21, "clay", "clay")
    put(1, 22, "clay")
    hang((4, 20), (11, 20), (4, 25), (11, 25))
    # ---- the gongs, and the lanterns of the corridors
    for x, z in GONGS:
        put(x, z, "polished_blackstone", "gold_block", "polished_blackstone")
    hang(
        *[(x, z) for x in (-17, 17) for z in range(-24, 27, 8)],
        *[(x, z) for x in (-8, 0, 8) for z in (-14, 14)],
    )


def roofs(d):
    wide = tuple(int(k * 0.95) for k in range(40))
    hipped(d, X + 4, Z + 4, TOP + 1, wide)
    for k in range(6):  # the keep
        y = TOP + 13 + k
        for x in range(-12, 13):
            for z in range(-8, 9):
                if abs(x) == 12 or abs(z) == 8:
                    a = x if abs(z) == 8 else z
                    d.p(
                        x,
                        y,
                        z,
                        RED
                        if a % 4 == 0
                        else BEAM
                        if k == 5
                        else "ochre_froglight"
                        if k in (2, 3)
                        else "white_terracotta",
                    )
    hipped(d, 15, 11, TOP + 19, tuple(int(k * 1.3) for k in range(20)))
    top = max(y for x, y, z in d.B if x == z == 0)
    for x in range(-4, 5):
        d.p(x, top + 1, 0, "polished_blackstone")
    for x in (-5, 5):
        d.p(x, top + 1, 0, "gold_block")
        d.p(x, top + 2, 0, "gold_block")


def around(B, ground):
    """The garden outside, that one sees through the paper windows and from the sky."""
    out = lambda x, z: max(abs(x) - X, abs(z) - Z)
    for (x, z), y in ground.items():
        if abs(x) <= 2 and z > Z:
            B[x, y, z] = "gravel" if hsh(x, z, 20) < 0.4 else "stone_bricks"
        elif 1 <= out(x, z) <= 2:
            B[x, y, z] = "polished_andesite" if out(x, z) == 1 else "gravel"
    for k, (x, z, kind, size) in enumerate(
        (
            (-48, -20, "cerisier", "grand"),
            (48, -18, "cerisier", "grand"),
            (-49, 14, "erable", "grand"),
            (49, 16, "cerisier", "ancien"),
            (-20, 45, "cerisier", "grand"),
            (22, 46, "erable", "grand"),
            (-18, -44, "cerisier", "ancien"),
            (20, -45, "cerisier", "grand"),
        )
    ):
        if (x, z) in ground:
            tree(B, x, z, ground[x, z], kind, size, k)
    for x, z in ((-42, 34), (42, 35), (-42, -36), (43, -35), (0, -48)):
        if (x, z) in ground:
            pine(B, x, z, ground[x, z], 9, 2)
    for x, z in ((-5, 36), (5, 36), (-5, 46), (5, 46)):
        if (x, z) in ground:
            post(B, x, z, ground[x, z])
    scatter(
        B, ground, 31, ("short_grass", 0.5), ("fern", 0.25), ("pink_tulip", 0.15), ("allium", 0.1), share=0.3
    )
    for (x, z), y in ground.items():
        if on(B, x, y, z) and hsh(x, z, 32) < 0.12:
            B[x, y + 1, z] = petals("pink_petals", x, z)


def spread(spots, count, first):
    found = [first]
    near = {c: math.dist(c, first) for c in spots}
    while len(found) < count:
        c = max(sorted(near), key=near.get)
        found.append(c)
        near = {k: min(v, math.dist(k, c)) for k, v in near.items()}
    return found


def palais(g):
    """The blocks; fills ``g`` with what the rules need."""
    B = {}
    ground = isle(B, [(0, 0, 60), (-22, 0, 44), (22, 0, 44)], Y - 1, 30, 41, GARDEN, rough=0.1)
    for x in range(-X - 1, X + 2):
        for z in range(-Z - 1, Z + 2):
            assert (x, z) in ground, ("the palace is over the edge", x, z)
    d = Draw()
    shell(d)
    roofs(d)
    furnish(d)
    screens(d)
    around(B, ground)
    for c in [c for c in B if abs(c[0]) <= X and abs(c[2]) <= Z and c[1] > Y - 4]:
        if c[1] >= Y or inside(c[0], c[2]) in ("bains", "jardin") and c not in d.B:
            B.pop(c)
    for x in range(-X, X + 1):  # below the floors
        for z in range(-Z, Z + 1):
            for y in range(Y - 5, Y):
                d.B.setdefault((x, y, z), "stone")
    B.update(d.B)
    for k, (x, y, z) in enumerate(
        ((-56, 84, 30), (58, 86, -24), (0, 80, 62), (-30, 82, -58), (36, 124, 40), (-44, 128, -30))
    ):
        haze(B, x, y, z, 14, 5, 470 + k)
    for p, b in B.items():
        if "berries=true" in b:  # a hand could pick them
            B[p] = b.replace("berries=true", "berries=false")
    start = (0, Y + 1, 9)
    seen = cells(B, start, THROUGH)
    lights = brighten(B, seen)
    check(B, seen, start)
    cx = g["x"]
    mid = lambda x, z, up=0: (cx + x + 0.5, Y + 1 + up, z + 0.5)
    look = lambda dx, dz: round(math.degrees(math.atan2(-dx, dz)))
    seats = [(*mid(x, z), look(CENTRE[0] - x, CENTRE[1] - z)) for x, z in SEATS]
    halls = [c for c in seen if (hall(c[0], c[2]) or inside(c[0], c[2])) and c[1] == Y + 1]
    g["seats"] = seats
    g["starts"] = [(c[0] + cx, *c[1:]) for c in spread(halls, 20, start)]
    g["wait"] = (cx, Y + 1, 9)
    g["low"] = Y - 12
    g["rooms"] = {k: (name, x1 + cx, z1, x2 + cx, z2) for k, (name, x1, z1, x2, z2, _) in ROOMS.items()}
    g["doors"] = [
        (at + cx, a1, at + cx, a2) if axis == "x" else (a1 + cx, at, a2 + cx, at)
        for axis, at, a1, a2 in DOORS
    ]
    g["screens"] = {
        k: (*mid(x + dx, z + dz), look(dx, dz), *mid(x, z)) for k, (x, z, dx, dz) in SCREENS.items()
    }
    g["bell"] = mid(*CENTRE, 1)
    g["signs"] = signs(cx)
    print(f"palais: {len(B)} blocks, {len(seen)} places to stand, {lights} hidden lights")
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def signs(cx):
    """The name of each room over its doors, on both sides: x, y, z, the way it looks, name."""
    out = []
    for axis, at, a1, a2 in DOORS:
        a = (a1 + a2) / 2 + 0.5
        for s in (-1, 1):
            x, z = (at + s, (a1 + a2) // 2) if axis == "x" else ((a1 + a2) // 2, at + s)
            other = inside(at - s, (a1 + a2) // 2) if axis == "x" else inside((a1 + a2) // 2, at - s)
            if other and (hall(x, z) or inside(x, z)):
                face = {("x", 1): -90, ("x", -1): 90, ("z", 1): 0, ("z", -1): 180}[axis, s]
                place = (cx + at + 0.5 + 0.52 * s, a) if axis == "x" else (cx + a, at + 0.5 + 0.52 * s)
                out.append((place[0], Y + 4.35, place[1], face, ROOMS[other][0]))
    return out


def check(B, seen, start):
    assert cells(B, start, THROUGH) == seen, "the lights changed the ways"
    for x, y, z in seen:
        assert abs(x) < X and abs(z) < Z and y < TOP, ("outside", x, y, z)
    L = light(B)
    dark = [c for c in seen if B.get(c) != "water" and max(L.get(c, 0), L.get((c[0], c[1] + 1, c[2]), 0)) < 7]
    assert len(dark) < 5, ("dark", len(dark), dark[:9])
    # (a candle that is not lit does nothing, and what one uses covers it)
    holds(
        {
            c: b
            for c, b in B.items()
            if "candle" not in b and abs(c[0]) <= X and abs(c[2]) <= Z and c[1] <= TOP
        }
    )
    for name, (_, x1, z1, x2, z2, _) in ROOMS.items():
        n = sum((x, Y + 1, z) in seen for x in range(x1, x2 + 1) for z in range(z1, z2 + 1))
        assert n > 0.4 * (x2 - x1 + 1) * (z2 - z1 + 1), ("closed", name, n)
    for axis, at, a1, a2 in DOORS:
        for a in range(a1, a2 + 1):
            assert ((at, Y + 1, a) if axis == "x" else (a, Y + 1, at)) in seen, ("blocked door", axis, at, a)
    for name, (x, z, dx, dz) in SCREENS.items():
        assert (x + dx, Y + 1, z + dz) in seen, ("no way to the screen", name)
        assert inside(x, z) == name, ("a screen in another room", name)
    use = [*CANDLES, *DUMMIES, *DRUMS, *GONGS, STOVE, DESK, SCOPE, TABLE, TEA, FIRE, CENTRE]
    for x, z in use:
        near = [c for c in seen if c[1] == Y + 1 and math.hypot(c[0] - x, c[2] - z) < 2.3]
        assert near and (x, Y + 1, z) not in seen, ("out of reach", x, z)
    for x, z in (*SEATS, MAT):
        assert (x, Y + 1, z) in seen, ("no place to sit", x, z)
    assert len(set(SEATS)) == len(SEATS) == len(COLOURS)


if __name__ == "__main__":
    palais(dict(x=0))
