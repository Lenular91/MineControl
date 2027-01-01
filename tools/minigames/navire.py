"""The impostor: a palace that flies, on the back of a wooden dragon. Fifteen places on one floor, joined by loops.

The bow looks to +x, the moon hangs to the south. Blocks make the ship, its rooms and what is built in; what is
fine (screens, desks, lanterns, food) is a model of mobilier.py, laid by the rules at the places listed here.
``check`` stops the build when a room is closed, too dark, when something to use is out of reach or when a model
is in a wall.
"""

import itertools
import json
import math
from pathlib import Path

from outils.dessin.bruit import hsh, noise
from decor import GARDEN, haze, hipped, isle, on, petals, pine, scatter, tree
from mobilier import MODELS
from mobilier import ROOMS as BOARDS
from pagoda import RED, Draw
from outils.dessin.maisons import OPEN, brighten, cells, holds, light

FULL = set(json.loads(Path(__file__).with_name("solid.json").read_text()))  # what one cannot see through
Y = 100  # every floor
BEAM, PLANK, TILE = "stripped_dark_oak_wood", "dark_oak_planks", "deepslate_tiles"
THROUGH = (*OPEN, "white_carpet", "red_carpet", "pink_carpet", "cyan_carpet", "yellow_carpet")
# id: x1, z1, x2, z2 (what one walks on), cut corners, height of the ceiling
ROOMS = {
    "vent": (-56, -32, -42, -16, 3, 8),
    "source": (-34, -34, -20, -18, 0, 6),
    "banquet": (-12, -36, 14, -12, 6, 9),
    "poudre": (24, -32, 38, -16, 3, 8),
    "coeur": (-68, -9, -52, 9, 5, 12),
    "miroirs": (-42, -8, -32, 6, 0, 6),
    "pont": (-22, -6, 2, 8, 0, 0),
    "plan": (10, -4, 22, 8, 2, 6),
    "serre": (33, -9, 45, 5, 3, 9),
    "proue": (54, -8, 70, 8, 0, 7),
    "tonnerre": (-56, 16, -42, 32, 3, 8),
    "lanternes": (-34, 14, -22, 28, 0, 6),
    "reserve": (-14, 16, 6, 36, 0, 8),
    "voliere": (10, 22, 22, 34, 3, 8),
    "talismans": (34, 14, 48, 30, 3, 8),
}
NAMES = {room: BOARDS[room][0] for room in ROOMS}
HALLS = [
    (-41, -25, -37, -23), (-39, -25, -37, -12), (-39, -14, -15, -12), (-17, -25, -15, -7), (-14, -25, -13, -23),
    (-28, -17, -26, -15), (-48, -15, -46, 15), (-51, -1, -49, 1), (-45, -2, -43, 0), (-41, 23, -37, 25),
    (-39, 23, -37, 33), (-39, 31, -15, 33), (-29, 29, -27, 30), (-1, -11, 1, -7), (-8, 9, -6, 15), (3, 1, 9, 3),
    (15, -25, 23, -23), (27, -15, 29, 19), (23, 1, 26, 3), (30, -3, 32, -1), (7, 17, 33, 19), (15, 20, 17, 21),
    (27, 9, 51, 11), (43, 12, 45, 13), (49, -25, 51, 11), (39, -25, 51, -23), (52, -1, 53, 1),
]  # fmt: skip
# floor, lowest course of the walls, what is above, frame of the windows
LOOK = {
    "vent": ("prismarine_bricks", "dark_prismarine", "light_blue_terracotta", "warped_planks"),
    "source": ("smooth_quartz", "blue_terracotta", "white_terracotta", "spruce_planks"),
    "banquet": ("bamboo_mosaic", "red_terracotta", "white_terracotta", "stripped_mangrove_wood"),
    "poudre": ("polished_blackstone", "red_nether_bricks", "orange_terracotta", "polished_blackstone"),
    "coeur": ("polished_blackstone_bricks", "red_nether_bricks", "black_terracotta", "gold_block"),
    "miroirs": ("deepslate_tiles", "purple_terracotta", "black_terracotta", "polished_deepslate"),
    "plan": ("spruce_planks", "blue_terracotta", "white_terracotta", "stripped_dark_oak_wood"),
    "serre": ("moss_block", "green_terracotta", "white_terracotta", "stripped_oak_wood"),
    "proue": ("dark_oak_planks", "blue_concrete", "blue_terracotta", "gold_block"),
    "tonnerre": ("cut_copper", "brown_terracotta", "yellow_terracotta", "polished_blackstone"),
    "lanternes": ("bamboo_planks", "orange_terracotta", "white_terracotta", "stripped_mangrove_wood"),
    "reserve": ("oak_planks", "brown_terracotta", "white_terracotta", "stripped_oak_wood"),
    "voliere": ("cherry_planks", "pink_terracotta", "white_terracotta", "stripped_cherry_wood"),
    "talismans": ("polished_andesite", "red_terracotta", "calcite", "stripped_mangrove_wood"),
    "hall": ("dark_oak_planks", "brown_terracotta", "white_terracotta", "stripped_dark_oak_wood"),
}
COLOURS = [  # of the players: name, dye, colour
    ("rouge", "red", 0xC8323C), ("bleu", "blue", 0x3A55C8), ("vert", "green", 0x3F8F3A),
    ("jaune", "yellow", 0xF2CE3E), ("rose", "pink", 0xF28FB8), ("orange", "orange", 0xF07F28),
    ("violet", "purple", 0x8A3FC0), ("blanc", "white", 0xF2F2F2), ("noir", "black", 0x2E2E36),
    ("cyan", "cyan", 0x2AA5A5), ("citron", "lime", 0x8FD838), ("marron", "brown", 0x7A4E2C),
]  # fmt: skip
TABLE = (1, -24)  # its middle, in the banquet hall
SEATS = [
    (TABLE[0] + round(6 * math.cos(k * math.pi / 6)), TABLE[1] + round(6 * math.sin(k * math.pi / 6)))
    for k in range(12)
]
STANDS = [(x, z) for z in (41, 43) for x in (-11, -7, -4, 4, 7, 11)]  # to see who leaves
PLANK_END, MOON = (0, 55), (0, 116, 86)
WAIT = (-10, 5)

# The golden screens of a passage lead to its cabin, under the deck. Where they stand, and the way they look
PASSAGES = [
    ("vent", "coeur", "tonnerre"),
    ("source", "miroirs", "lanternes"),
    ("banquet", "plan", "voliere"),
    ("poudre", "proue", "talismans"),
]
SCREENS = {
    "vent": (-56, -21, 1, 0),
    "coeur": (-60, 9, 0, -1),
    "tonnerre": (-56, 27, 1, 0),
    "source": (-34, -31, 1, 0),
    "miroirs": (-37, 6, 0, -1),
    "lanternes": (-34, 17, 1, 0),
    "banquet": (14, -19, -1, 0),
    "plan": (19, 8, 0, -1),
    "voliere": (22, 28, -1, 0),
    "poudre": (38, -20, -1, 0),
    "proue": (57, 8, 0, -1),
    "talismans": (48, 22, -1, 0),
}
CABINS = [(-46, 0), (-28, 0), (8, 0), (40, 0)]  # their middle
UNDER = Y - 9  # their floor
CELL = {0: (-3, 0, 1, 0), 1: (0, -2, 0, 1), 2: (3, 0, -1, 0)}  # the three screens in a cabin

# What one uses: x, z of the block, and the side one comes from (dx, dz)
USE = {
    "fils": (-28, 14, 0, 1),
    "sceaux": (22, 0, -1, 0),
    "huile": (-14, 24, 1, 0),
    "huile_vent": (-49, -32, 0, 1),
    "huile_tonnerre": (-49, 32, 0, -1),
    "archives": (-42, -5, 1, 0),
    "archives_2": (10, 27, 1, 0),
    "fioles": (-20, -30, -1, 0),
    "tir": (31, -32, 0, 1),
    "feuilles": (45, 1, -1, 0),
    "etoiles": (64, -6, 0, 1),
    "barre": (69, 0, -1, 0),
    "talismans": (41, 30, 0, -1),
    "message": (16, 34, 0, -1),
    "recette": (7, -35, 0, 1),
    "reglage_vent": (-42, -28, -1, 0),
    "reglage_tonnerre": (-42, 28, -1, 0),
    "ordures": (-12, -30, 1, 0),
    "ordures_2": (6, 32, -1, 0),
    "code_1": (45, -5, -1, 0),
    "code_2": (10, 5, 1, 0),
    "lumieres": (-22, 22, -1, 0),
    "main_1": (-60, -9, 0, 1),
    "main_2": (-52, 4, -1, 0),
    "appel": (19, 23, 0, 1),
    "camera": (-32, -1, -1, 0),
    "kimonos": (-20, 1, 1, 0),
}
MAT = (-27, -21)  # where one is examined
CRYSTALS = [(-64, -4), (-64, 4), (-56, -5), (-56, 4)]
HEART = (-60, 0)
MAP = (16, 2)  # the great map, on its table
ALIVE = (-31, -34)  # the shelf that tells who lives: from there, twelve to the east, up to the corner
# The mirrors see: place, where they look
EYES = [
    ("couloir ouest", (-47, 4, 13), (-47, 1, -6)),
    ("pont du cerisier", (1, 5, 7), (-13, 0, -3)),
    ("couloir est", (28, 4, 17), (28, 1, 0)),
    ("couloir des moteurs", (-38, 4, 32), (-24, 1, 32)),
]


def width(x):
    """Half the width of the deck."""
    if x < -76 or x > 84:
        return -1
    if x > 14:
        return 41 * (1 - ((x - 14) / 70.5) ** 2.4)
    return 41 - 14 * (max(0, -30 - x) / 46) ** 2


def inside(x, z):
    """The room a place belongs to."""
    for name, (x1, z1, x2, z2, cut, _) in ROOMS.items():
        if x1 <= x <= x2 and z1 <= z <= z2:
            if name == "proue" and abs(z) > 8 - max(0, x - 60) * 0.35:
                return None
            if min(x - x1, x2 - x) + min(z - z1, z2 - z) >= cut:
                return name
    return None


def hall(x, z):
    return any(a <= x <= c and b <= z <= d for a, b, c, d in HALLS)


FREE = {
    (x, z): inside(x, z) or "hall"
    for x in range(-78, 86)
    for z in range(-42, 48)
    if inside(x, z) or hall(x, z)
}
AROUND = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
SIDES = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def doors():
    """Every opening of a room: axis one goes through, where, from, to, room."""
    found = {}
    for (x, z), name in FREE.items():
        if name != "hall":
            continue
        for a, b in SIDES:
            room = FREE.get((x + a, z + b))
            if room and room != "hall":
                found.setdefault((room, "x" if a else "z", x if a else z), []).append(z if a else x)
    out = []
    for (room, axis, at), v in sorted(found.items()):
        starts = [k for k in sorted(v) if k - 1 not in v]
        out += [(axis, at, k, next(q for q in range(k, k + 99) if q + 1 not in v), room) for k in starts]
    return out


DOORS = doors()


def outside(x, z):
    return (x, z) not in FREE and not any((x + a, z + b) in FREE for a, b in AROUND)


def shell(d):
    """Floors, walls with their windows, ceilings."""
    walls = {}
    for (x, z), name in FREE.items():
        for a, b in AROUND:
            if (x + a, z + b) not in FREE:
                walls.setdefault((x + a, z + b), set()).add(name)
        floor(d, x, z, name)
    for (x, z), near in walls.items():
        rooms = sorted(near - {"hall", "pont"})
        look = LOOK[rooms[0] if rooms else "hall"]
        tall = max(ROOMS[r][5] for r in rooms) if rooms else 4
        if near == {"pont"}:  # one sees the sky from there: a railing, and nobody climbs over it
            d.p(x, Y, z, BEAM)
            post = (x % 6 == 0) if z in (-7, 9) else (z % 5 == 1)
            d.p(x, Y + 1, z, RED if post else "mangrove_fence")
            if post:
                d.p(x, Y + 2, z, "gold_block")
            for k in range(3 if post else 2, 7):
                d.p(x, Y + k, z, "barrier")
            continue
        out = [(a, b) for a, b in SIDES if outside(x + a, z + b) and (x - a, z - b) in FREE]
        corner = not any((x + a, z + b) in FREE for a, b in SIDES)
        along = z if out and out[0][0] else x
        post = corner or along % 4 == (0 if rooms else 1)
        for k in range(tall + 1):
            window = out and not post and 2 <= k <= (3 if tall < 6 else tall - 2)
            d.p(
                x, Y + k, z,
                RED if post
                else BEAM if k in (0, tall)
                else look[1] if k == 1
                else ("glass" if hsh(x, z, k) < 2 else None) if window
                else look[3] if k == 4 or k == tall - 1
                else look[2],
            )  # fmt: skip
        if post and tall > 4:
            d.p(x, Y + tall, z, BEAM)
    for (x, z), name in FREE.items():
        if name == "pont":
            continue
        up = ROOMS[name][5] if name != "hall" else 4
        d.p(x, Y + up + 1, z, BEAM if (x + z if name == "hall" else x) % 4 == 0 else PLANK)
    for axis, at, a1, a2, room in DOORS:  # a lintel, as at the entrance of a temple
        if room == "pont":
            continue
        for a in range(a1, a2 + 1):
            c = (at, a) if axis == "x" else (a, at)
            for k in range(4, ROOMS[room][5] + 1):
                d.p(c[0], Y + k, c[1], RED if k == 4 else LOOK[room][2])


def floor(d, x, z, name):
    r = hsh(x, z, 3)
    b = LOOK[name][0] if name in LOOK else PLANK
    x1, z1, x2, z2, _, _ = ROOMS.get(name, (0, 0, 0, 0, 0, 0))
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    edge = name != "hall" and any(FREE.get((x + a, z + c)) != name for a, c in SIDES)
    far = math.hypot(x - cx, z - cz)
    if name == "hall":
        b = "red_wool" if all((x + a, z + c) in FREE for a, c in AROUND) else "dark_oak_planks"
    elif name == "banquet":
        b = (
            "red_wool" if 7 < far < 9.4
            else "gold_block" if 9.4 <= far < 10 and (x + z) % 3 == 0
            else "pink_wool" if far < 5 and petal(x - cx, z - cz)
            else "red_terracotta" if far < 5
            else "stripped_mangrove_wood" if edge
            else b
        )  # fmt: skip
    elif name == "coeur":
        b = (
            "gold_block"
            if 5.6 < far < 6.5
            else "polished_blackstone_bricks"
            if far > 3
            else "crying_obsidian"
        )
        b = "gilded_blackstone" if far >= 6.5 and r < 0.12 else b
    elif name in ("vent", "tonnerre"):
        ring = "warped_planks" if name == "vent" else "exposed_cut_copper"
        b = ring if edge or 3.2 < far < 4.2 else b
    elif name == "source":
        b = "spruce_planks" if edge else "polished_diorite" if (x + z) % 2 else b
    elif name == "pont":
        t = math.hypot(x + 4, z - 1)
        b = (
            "moss_block" if t < 3.6
            else "polished_andesite" if t < 4.6
            else "stripped_dark_oak_log[axis=x]" if edge
            else "spruce_planks" if z % 3 else "dark_oak_planks"
        )  # fmt: skip
    elif name == "plan":
        b = "blue_wool" if 3.4 < far < 4.6 else "stripped_dark_oak_wood" if edge else b
    elif name == "miroirs":
        b = "purple_wool" if not edge and abs(x - cx) < 4 and abs(z - cz) < 6 and (x + z) % 2 else b
    elif name == "serre":
        b = "moss_block" if r < 0.5 else "grass_block"
        if x == cx or z == -2:
            b = "polished_andesite" if r < 0.6 else "stone_bricks"
    elif name == "proue":
        b = "lapis_block" if 4.8 < far < 5.8 else "gold_block" if abs(far - 3) < 0.3 else b
    elif name == "lanternes":
        b = "stripped_bamboo_block[axis=x]" if edge else b if (x // 3 + z // 3) % 2 else "bamboo_mosaic"
    elif name == "reserve":
        b = "spruce_planks" if x % 5 == 0 else b
    elif name == "voliere":
        b = "pink_wool" if 3.3 < far < 4.4 else "stripped_cherry_log[axis=x]" if edge else b
    elif name == "talismans":
        b = "red_concrete" if 4 < far < 5 else "polished_blackstone" if edge else b
    elif name == "poudre":
        b = "red_nether_bricks" if edge else "polished_blackstone_bricks" if (x + z) % 2 else b
    d.p(x, Y, z, b)


def petal(x, z):
    """A cherry blossom, five petals."""
    r, a = math.hypot(x, z), math.atan2(z, x)
    return r < 4.6 * (0.62 + 0.38 * abs(math.cos(2.5 * a)))


def hull(d):
    """The ship below, the deck around the rooms."""
    deep = lambda x: 15 if x < 40 else 15 - (x - 40) * 0.24
    for x in range(-77, 86):
        for z in range(-43, 44):
            w = width(x)
            if abs(z) > w:
                continue
            edge = abs(z) > w - 1.2 or x == -76 or abs(z) > width(x + 1) or x == 84
            if (x, z) not in FREE and not d.has(x, Y, z):
                d.p(
                    x,
                    Y,
                    z,
                    "stripped_dark_oak_wood" if edge else "spruce_planks" if x % 7 else "dark_oak_planks",
                )
            if edge and outside(x, z):
                d.p(x, Y + 1, z, RED if (x + abs(z)) % 5 == 0 else "mangrove_fence")
                if (x + abs(z)) % 5 == 0:
                    d.p(x, Y + 2, z, "gold_block" if (x + abs(z)) % 10 else "lantern")
            for k in range(1, 18):
                f = lambda x, z: (
                    abs(z) <= width(x) * (1 - (k / deep(x)) ** 2.6)
                    and k < deep(x)
                    and x - k * 0.5 > -77
                    and x + k * 0.9 < 85
                )
                if not f(x, z):
                    break
                if (
                    all(f(x + a, z + c) for a, c in SIDES)
                    and k + 2 < deep(x)
                    and abs(z) <= width(x) * (1 - ((k + 2) / deep(x)) ** 2.6)
                ):
                    continue  # empty inside
                scale = (x // 2 + k) % 3
                d.p(
                    x, Y - k, z,
                    "yellow_terracotta" if k == 1
                    else "red_terracotta" if k in (2, 5)
                    else "gold_block" if k in (3, 4) and x % 9 == 4
                    else "pearlescent_froglight" if k == 3 and x % 9 == 0
                    else "stripped_mangrove_wood" if k in (3, 4)
                    else "dark_oak_planks" if scale else "stripped_dark_oak_wood",
                )  # fmt: skip


def garden(d):
    """What one sees of the deck through the windows."""
    B = d.B
    spots = [
        (x, z) for x in range(-74, 80) for z in range(-39, 40) if abs(z) < width(x) - 2 and outside(x, z)
    ]
    away = lambda x, z, r: all(outside(x + a, z + b) for a in range(-r, r + 1) for b in range(-r, r + 1))
    taken = []
    for x, z in sorted(spots, key=lambda c: hsh(*c, 77)):
        if any(math.dist((x, z), t) < 6 for t in taken) or math.dist((x, z), (-27, 1)) < 3:
            continue
        if away(x, z, 2) and abs(z) < width(x) - 3:
            taken.append((x, z))
            for a in range(-1, 2):
                for b in range(-1, 2):
                    d.p(x + a, Y, z + b, "moss_block")
                    if (a, b) != (0, 0):
                        d.p(
                            x + a,
                            Y + 1,
                            z + b,
                            petals("pink_petals", x + a, z + b) if hsh(x + a, z + b) < 0.6 else "short_grass",
                        )
            wood, leaf = (("cherry_log", "cherry_leaves"), ("dark_oak_log", "red_leaves"))[0]
            for k in range(1, 5):
                d.p(x, Y + k, z, wood)
            for a in range(-2, 3):
                for b in range(-2, 3):
                    for k in range(4, 7):
                        if math.hypot(a, b, (k - 4.7) * 1.4) < 2.4 and not B.get((x + a, Y + k, z + b)):
                            d.p(x + a, Y + k, z + b, f"{leaf}[persistent=true]")
        elif len(taken) % 2 and outside(x, z):
            taken.append((x, z))
            d.p(x, Y + 1, z, "polished_blackstone")
            d.p(x, Y + 2, z, "polished_blackstone_wall")
            d.p(x, Y + 3, z, "pearlescent_froglight")
            d.p(x, Y + 4, z, "deepslate_tile_slab")


def roofs(d):
    curve = (0, 0, 1, 2, 4, 6, 8, 11, 14, 17, 20, 23, 26, 29, 32)
    for (x, z), name in FREE.items():  # of the corridors, low
        if name == "hall":
            for a, b in [(0, 0), *AROUND]:
                c = (x + a, z + b)
                if FREE.get(c, "hall") == "hall" and not d.has(c[0], Y + 6, c[1]):
                    near = sum(FREE.get((c[0] + p, c[1] + q)) == "hall" for p, q in AROUND)
                    d.p(c[0], Y + 6, c[1], TILE if near >= 8 else "deepslate_tile_slab")
                    if near >= 8:
                        d.p(c[0], Y + 7, c[1], "deepslate_tile_slab")
    for name, (x1, z1, x2, z2, _, tall) in ROOMS.items():
        if name in ("pont", "serre"):
            continue
        r = Draw((x1 + x2) // 2, (z1 + z2) // 2)
        hipped(r, (x2 - x1) // 2 + 2, (z2 - z1) // 2 + 2, Y + tall + 1, curve)
        for c, b in r.B.items():
            if not (
                Y + 1 <= c[1] <= Y + ROOMS[FREE[c[0], c[2]]][5]
                if FREE.get((c[0], c[2]), "hall") != "hall"
                else c[1] < Y + 5
            ):
                d.B.setdefault(c, b)
        top = max(y for x, y, z in r.B if (x, z) == r.c)
        for k, b in enumerate(("gold_block", "gold_block", "lightning_rod")):
            d.p(*(r.c[0], top + 1 + k, r.c[1]), b)
    # the greenhouse: a vault of glass
    x1, z1, x2, z2, _, tall = ROOMS["serre"]
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if FREE.get((x, z)) != "serre":
                continue
            up = round(4.5 * math.sqrt(max(0, 1 - ((x - cx) / 7.2) ** 2)))
            d.p(x, Y + tall + 1, z, None)
            for k in range(
                up if x in (x1, x2) else round(4.5 * math.sqrt(max(0, 1 - ((abs(x - cx) + 1) / 7.2) ** 2))),
                up + 1,
            ):
                d.p(x, Y + tall + 1 + k, z, "stripped_oak_wood" if (z - cz) % 4 == 0 or x == cx else "glass")
            if z in (z1, z2) or abs(z - cz) == 7:
                for k in range(up):
                    d.p(x, Y + tall + 1 + k, z, "glass")


def rigging(d):
    """The masts and their battened sails, the figurehead, the tail, the engines."""
    emblem = lambda a, b: petal(a * 0.62, b * 0.62)
    for mx, mz, base, high, half in (
        (-27, 1, Y + 1, 46, 21),
        (17, -8, Y + 1, 40, 17),
        (76, 0, Y + 1, 27, 10),
    ):
        for k in range(high + 6):
            for a, b in ((0, 0), (1, 0), (0, 1), (1, 1)) if high > 30 else ((0, 0),):
                d.p(mx + a, base + k, mz + b, "dark_oak_wood" if k % 9 else "gold_block")
        low = 23 if high > 30 else 10
        for k in range(low, high + 1):
            t = (k - low) / (high - low)
            wide = half * (1 - 0.28 * t)
            batten = (k - low) % 5 == 0
            for z in range(-round(wide), round(wide) + 1):
                bulge = round(3.4 * math.cos(z / wide * 1.45) * (1 - ((k - low) % 5 - 2.5) ** 2 / 30))
                edge = abs(z) > wide - 1.3
                mid = (low + high) / 2
                b = (
                    "stripped_dark_oak_wood" if batten
                    else "red_wool" if edge
                    else "pink_wool" if emblem(z, k - mid) and math.hypot(z, k - mid) > 2
                    else "yellow_wool" if math.hypot(z, k - mid) <= 1.6
                    else "white_wool"
                )  # fmt: skip
                d.p(mx + 2 + bulge, base + k, mz + z, b)
        for k in range(4):  # a pennant
            for a in range(1, 9 - k):
                d.p(mx - a, base + high + 5 - k // 2, mz, "red_wool")
    dragon(d)
    for s, glow in ((-1, "sea_lantern"), (1, "ochre_froglight")):  # the engines
        for x in range(-70, -56):
            for y in range(-5, 6):
                for z in range(-5, 6):
                    r = math.hypot(y, z)
                    if 3.6 < r < 5.3:
                        d.B.setdefault(
                            (x, Y - 5 + y, s * 40 + z),
                            "gold_block"
                            if x in (-70, -57)
                            else "cut_copper"
                            if (x // 2) % 3
                            else "red_terracotta",
                        )
                    elif r <= 3.6 and x == -60:
                        d.B.setdefault((x, Y - 5 + y, s * 40 + z), glow if r < 2 else "polished_blackstone")


def ball(d, x, y, z, r, b, flat=1.0):
    for a in range(-int(r) - 1, int(r) + 2):
        for k in range(-int(r) - 1, int(r) + 2):
            for c in range(-int(r) - 1, int(r) + 2):
                if math.hypot(a, k, c / flat) <= r:
                    p = (round(x) + a, round(y) + k, round(z) + c)
                    d.p(*p, b(*p, a, k, c) if callable(b) else b)


def dragon(d):
    """A head at the bow, a tail at the stern: red scales, a golden belly, a mane."""
    skin = lambda x, y, z, a, k, c: (
        "yellow_terracotta" if a > 0 and abs(c) < 2 and k < 1
        else "red_concrete" if (x + y + z) % 3 else "red_terracotta"
    )  # fmt: skip
    for t in range(21):
        u = t / 20
        x, y = 79 + 6 * math.sin(u * 2.4), Y - 6 + 22 * u
        ball(d, x, y, 0, 3.7 - 1.0 * u, skin)
        d.p(round(x - 4 + u), round(y), 0, "orange_concrete" if t % 2 else "yellow_concrete")
        d.p(round(x - 5 + u), round(y) + 1, 0, "orange_concrete" if t % 2 else "yellow_concrete")
    hx, hy = 85, Y + 17
    for a in range(-4, 9):  # the head: a skull, then the snout
        for k in range(-4, 5):
            for c in range(-4, 5):
                skull = math.hypot(a / 4.4, (k - 0.5) / 3.7, c / 3.8) <= 1
                snout = 2 <= a <= 8 and abs(c) <= 2.6 - (a > 7) and -1 <= k <= 1 + (a == 8)
                jaw = 1 <= a <= 7 and abs(c) <= 2 and k in (-4, -3)
                if skull or snout or jaw:
                    b = "red_concrete" if (a + k + c) % 3 else "red_terracotta"
                    if jaw or k == -1 and snout and not skull:
                        b = "yellow_terracotta"
                    d.p(hx + a, hy + k, c, b)
    for c in (-1, 1):
        for a in (3, 5, 7):  # teeth, eyes, nostrils, whiskers, horns
            d.p(hx + a, hy - 2, 2 * c, "white_concrete")
        d.p(hx + 3, hy + 2, 3 * c, "ochre_froglight")
        d.p(hx + 4, hy + 2, 3 * c, "black_concrete")
        d.p(hx + 3, hy + 3, 3 * c, "orange_concrete")
        d.p(hx + 8, hy + 2, c, "black_concrete")
        for k in range(1, 9):
            d.p(hx + 8 - k // 3, hy + round(2 * math.sin(k / 2)) - k // 4, (2 + k) * c, "gold_block")
        for k in range(9):
            d.p(
                hx - 2 - k,
                hy + 4 + k // 2 + (k > 5),
                (2 + k // 3) * c,
                "yellow_terracotta" if k < 6 else "white_concrete",
            )
        for k in range(14):
            ang = k / 13 * math.pi
            for j in range(3):
                d.p(
                    hx - 4 - j,
                    hy + round(4.6 * math.cos(ang)),
                    round(4.6 * math.sin(ang)) * c,
                    "orange_concrete" if (k + j) % 2 else "yellow_concrete",
                )
    d.p(hx + 1, hy - 3, 0, "shroomlight")  # fire in the throat
    for a in range(1, 5):
        d.p(hx + a, hy - 2, 0, "pearlescent_froglight" if a == 4 else "pink_concrete")
    for t in range(26):  # the tail
        u = t / 25
        ball(d, -74 - 12 * math.sin(u * 2.2), Y - 5 + 30 * u, 3 * math.sin(u * 5), 3.6 - 2.6 * u, skin)
    for a in range(-4, 5):
        for k in range(0, 8 - abs(a)):
            d.p(
                -84 - (k > 4),
                Y + 25 + k + abs(a) // 2,
                a,
                "orange_concrete" if (a + k) % 2 else "yellow_concrete",
            )


def furnish(d):
    """What is built in blocks inside; the rest is in PROPS."""

    def put(x, z, *up, at=1):
        for k, b in enumerate(up, at):
            if b:
                d.p(x, Y + k, z, b)

    def hang(*spots):
        for x, z in spots:
            up = ROOMS[FREE[x, z]][5] if FREE[x, z] != "hall" else 4
            drop = 1 if up < 7 else 2
            for k in range(drop):
                d.p(x, Y + up - k, z, "iron_chain")
            d.p(x, Y + up - drop, z, "lantern[hanging=true]")

    # ---- the great table, lacquered, a golden rim
    for a in range(-4, 5):
        for c in range(-4, 5):
            r = math.hypot(a, c)
            if r < 4.4:
                put(TABLE[0] + a, TABLE[1] + c, "red_nether_bricks" if r < 3 else None, None)
                d.p(
                    TABLE[0] + a,
                    Y + 1,
                    TABLE[1] + c,
                    "gold_block" if 3.6 < r else "red_concrete" if r > 2.4 else "black_concrete",
                )
    # ---- the heart: the dragon's pearl over its well, four pipes
    for a in range(-3, 4):
        for c in range(-3, 4):
            r = math.hypot(a, c)
            if r < 3.4:
                put(HEART[0] + a, HEART[1] + c, "gold_block" if r > 2.6 else "crying_obsidian")
                if r <= 2.6:
                    put(HEART[0] + a, HEART[1] + c, "polished_blackstone", at=1)
    for a, c in ((-6, -6), (-6, 6), (6, -6), (6, 6)):
        x, z = HEART[0] + a, HEART[1] + c
        if (x, z) in FREE:
            put(x, z, *(["gold_block"] + [RED] * 10 + ["gold_block"]))
    # ---- the engines: a copper drum lying along the hull side of the room
    for room, s, metal, glow in (
        ("vent", -1, ("weathered_cut_copper", "oxidized_cut_copper"), "sea_lantern"),
        ("tonnerre", 1, ("waxed_cut_copper", "waxed_exposed_cut_copper"), "ochre_froglight"),
    ):
        x1, z1, x2, z2, _, _ = ROOMS[room]
        cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
        for x in range(cx - 2, cx + 3):
            for y in range(0, 5):
                for z in range(-2, 3):
                    r = math.hypot(y - 2, z)
                    if r < 2.6:
                        d.p(
                            x,
                            Y + 1 + y,
                            cz + z,
                            "gold_block" if abs(x - cx) == 2 and r > 1.5 else glow if r < 1 else metal[x % 2],
                        )
        for y in range(6, 9):
            for a in (-1, 1):
                d.p(cx + a, Y + y, cz, metal[0])
        for z in (z1 + 1, z2 - 1):
            for x in (x1 + 3, x2 - 3):
                put(x, z, *([metal[1]] * 7))
    # ---- the hot spring
    for x in range(-33, -28):
        for z in range(-28, -21):
            rim = x in (-33, -29) or z in (-28, -22)
            d.p(x, Y, z, "smooth_stone" if rim else "water")
            if not rim:
                d.p(x, Y - 1, z, "sea_lantern" if (x + z) % 3 == 0 else "prismarine")
            elif (x, z) not in ((-29, -25), (-29, -24)):
                put(x, z, ("stone", "andesite", "mossy_cobblestone", "tuff")[int(4 * hsh(x, z, 8))])
    for x, z in ((-33, -28), (-33, -22)):
        put(x, z, "mossy_cobblestone", "moss_block", "azalea")
    for k in range(12):  # the shelf of those who live
        put(ALIVE[0] + k, ALIVE[1], "stripped_mangrove_wood" if k % 4 == 0 else "dark_oak_planks")
    # ---- the greenhouse
    for x in range(33, 46):
        for z in range(-9, 6):
            if FREE.get((x, z)) != "serre" or x == 39 or z == -2 or (x, z) == USE["feuilles"][:2]:
                continue
            r = hsh(x, z, 15)
            if any(abs(x - a) + abs(z - b) < 3 for a, b, *_ in (USE["feuilles"], USE["code_1"])):
                continue
            wall = any((x + a, z + c) not in FREE for a, c in SIDES)
            if wall and r < 0.55:
                put(x, z, "moss_block", ("azalea", "flowering_azalea")[r < 0.25])
            elif r < 0.75:
                put(x, z, ("fern", "short_grass", "pink_tulip", "allium", "white_tulip")[int(r / 0.151)])
    for x, z in ((36, -6), (42, 2), (36, 2)):
        for k in range(1, 8):
            put(x, z, "bamboo[age=1,leaves=%s]" % ("large" if k > 5 else "small" if k > 3 else "none"), at=k)
        d.p(x, Y, z, "moss_block")
    # ---- the store: shelves, casks, sacks of rice
    for z in (18, 21, 27, 30):
        for x in range(-12, -8):
            put(
                x,
                z,
                "stripped_oak_wood",
                "hay_block" if (x + z) % 3 else "stripped_spruce_wood",
                "oak_slab" if x % 2 else None,
            )
    for x, z in ((3, 19), (4, 19), (4, 20), (3, 29), (4, 29), (-3, 35), (-2, 35), (-2, 34)):
        put(x, z, "hay_block", "hay_block" if (x + z) % 2 else None)
    # ---- the talismans: a dais, two pillars
    for x, z in ((37, 18), (45, 18), (37, 26), (45, 26)):
        put(x, z, "polished_blackstone", *[RED] * 6, "gold_block")
    # ---- the fireworks: tubes against the wall
    for x, z, n, c in (
        (25, -28, 3, "green"),
        (25, -27, 4, "red"),
        (25, -26, 2, "yellow"),
        (37, -28, 4, "blue"),
        (37, -27, 2, "red"),
        (37, -26, 3, "green"),
    ):
        put(x, z, *([f"{c}_concrete"] * n), "black_concrete")
    # ---- the aviary: a tree for the birds
    for k in range(1, 7):
        put(16, 28, "cherry_log", at=k)
    for a in range(-3, 4):
        for c in range(-3, 4):
            for k in range(5, 9):
                if math.hypot(a, c, (k - 6.4) * 1.5) < 3.2 and not d.has(16 + a, Y + k, 28 + c):
                    d.p(16 + a, Y + k, 28 + c, "cherry_leaves[persistent=true]")
    put(16, 28, "cherry_log")
    # ---- the map room: the table under the ship
    for a in range(-1, 2):
        for c in (-1, 0, 1):
            put(MAP[0] + a, MAP[1] + c, "dark_oak_planks" if a or c else "gold_block")
    # ---- low tables, an altar, a launching pad
    put(-37, -2, "dark_oak_planks")
    for x in (40, 41, 42):
        put(x, 22, "gold_block" if x == 41 else "red_concrete")
    for x in (-29, -28, -27):
        put(x, 20, "stripped_mangrove_wood")
    for x in (30, 31, 32):
        put(
            x,
            -24,
            "polished_blackstone",
            "red_concrete" if x == 31 else None,
            "red_concrete" if x == 31 else None,
            "yellow_concrete" if x == 31 else None,
        )
    put(62, 0, "gold_block")
    # ---- the galley, at the back of the banquet
    for x in range(-4, 8):
        if x != USE["recette"][0]:
            put(x, -36, "stripped_mangrove_wood" if x % 2 else "bricks")
    # ---- the balcony, and the plank
    for x in range(-15, 16):
        for z in range(37, 47):
            if (x, z) in FREE or not outside(x, z) and z < 39:
                continue
            d.p(
                x,
                Y,
                z,
                "stripped_mangrove_wood"
                if abs(x) == 15 or z == 46
                else "dark_oak_planks"
                if (x + z) % 2
                else "spruce_planks",
            )
            for k in range(1, 4):
                if d.has(x, Y + k, z) and z > 38:
                    d.p(x, Y + k, z, None)
            if (abs(x) == 15 or z == 46) and abs(x) > 1:
                d.p(x, Y + 1, z, RED if x % 5 == 0 or z % 5 == 0 else "mangrove_fence")
                if x % 5 == 0 or z % 5 == 0:
                    d.p(x, Y + 2, z, "lantern")
    for k in range(1, 6):
        for x in range(-14 + k, 15 - k):
            if abs(x) in (13 - k, 6):
                d.p(x, Y - k, 46 - k, "dark_oak_planks")
    for z in range(47, PLANK_END[1] + 1):
        d.p(0, Y, z, "stripped_spruce_wood")
    hang(
        *[(x, z) for x in (-6, 8) for z in (-30, -18)], (-53, -19), (-45, -19), (-53, -29), (-45, -29), (-53, 19), (-45, 19),
        (-53, 29), (-45, 29), (-24, -31), (-24, -21), (27, -29), (35, -29), (27, -19), (35, -19), (-65, 0), (-55, 0), (-60, 6),
        (-60, -6), (-40, 3), (-34, 3), (-40, -6), (-34, -6), (12, -2), (20, 6), (57, -4), (57, 4), (65, 0), (-10, 19), (2, 22),
        (-10, 33), (2, 33), (-4, 26), (12, 25), (20, 31), (41, 17), (41, 27), (39, -6), (39, 1),
        (-47, -10), (-47, 8), (-38, -19), (-30, -13), (-21, -13), (-16, -19), (0, -9), (-7, 12), (6, 2), (19, -24), (28, -11),
        (28, 6), (28, 14), (20, 18), (11, 18), (36, 10), (46, 10), (50, 3), (50, -8), (50, -18), (45, -24), (-38, 28), (-30, 32), (-20, 32),
    )  # fmt: skip


def cabins(d):
    """The passages, under the deck: a small room for each, golden, with three ways out."""
    for (cx, cz), _ in zip(CABINS, PASSAGES):
        for x in range(cx - 4, cx + 5):
            for z in range(cz - 3, cz + 4):
                for y in range(UNDER, UNDER + 6):
                    wall = abs(x - cx) == 4 or abs(z - cz) == 3
                    b = (
                        "red_wool" if y == UNDER
                        else BEAM if y == UNDER + 5
                        else (RED if (x - cx) % 4 == 0 and (z - cz) % 3 == 0 else "black_terracotta" if y < UNDER + 3 else "red_nether_bricks") if wall
                        else None
                    )  # fmt: skip
                    d.p(x, y, z, b)
        for a, c in ((-2, 2), (2, 2)):
            d.p(cx + a, UNDER + 4, cz + c, "lantern[hanging=true]")


# ---------------------------------------------------------------------- the furniture
PROPS = []  # name, x, z, up, yaw, size, tags, how many blocks stop the players there


def prop(name, x, z, yaw=0, up=1.0, size=1.0, tags=(), solid=0, tilt=None):
    PROPS.append((name, x, z, up, yaw, size, tuple(tags), solid, tilt))


FACE = {(0, 1): 0, (-1, 0): 90, (0, -1): 180, (1, 0): -90}  # yaw of who looks that way


def wall(name, x, z, side, up=2.0, size=1.0, off=0.46, tags=()):
    """Against the wall behind (x, z), looking to ``side``."""
    prop(name, x - side[0] * off, z - side[1] * off, FACE[side], up, size, tags)


def layout():
    """Where every model stands. Their middle is that of the block."""
    if PROPS:
        return PROPS
    n, s, e, w = (0, -1), (0, 1), (1, 0), (-1, 0)
    for name, (x, z, a, b) in USE.items():  # what one uses
        model = {
            "fils": "coffret", "sceaux": "pupitre_sceaux", "huile": "bidon", "huile_vent": "entonnoir_vent",
            "huile_tonnerre": "entonnoir_tonnerre", "archives": "pupitre_archives", "archives_2": "pupitre_archives",
            "fioles": "fioles", "tir": "canon", "feuilles": "panier", "etoiles": "pupitre_etoiles", "barre": "barre",
            "talismans": "bouclier", "message": "pupitre_message", "recette": "marmite", "reglage_vent": "helice",
            "reglage_tonnerre": "tambours", "ordures": "levier", "ordures_2": "levier", "code_1": "pupitre_code",
            "code_2": "pupitre_code", "lumieres": "coffret", "main_1": "main", "main_2": "main", "appel": "pupitre_message",
            "camera": "miroir", "kimonos": "portant",
        }[name]  # fmt: skip
        side = (a, 0) if a else (0, b)
        yaw = FACE[side]
        tags = (f"mj_im_o_{name}",)
        if model == "coffret":
            wall(model, x, z, side, 1.2, 1.15, 0.2, tags)
            continue
        if model in ("helice", "tambours"):
            prop(model, x, z, yaw, 2.5, 1.0, tags, 2)
            continue
        if model == "barre":
            prop("pied_barre", x + 0.35, z, yaw, 1, 1, (), 2)
            prop(model, x - 0.25, z, yaw, 2.35, 1.0, tags)
            continue
        if model in ("levier", "bouclier"):
            wall(
                model,
                x,
                z,
                side,
                1.3 if model == "levier" else 1.1,
                1.0 if model == "levier" else 1.35,
                0.3,
                tags,
            )
            continue
        if model == "fioles":
            prop("caisse", x, z, yaw, 1, 1, (), 2)
            prop(model, x, z, yaw, 2, 1, tags)
            continue
        if model == "canon":  # it aims at the sky
            prop(model, x, z, 180, 1, 1.35, tags, 2)
            continue
        size = {"miroir": 1.35, "bidon": 1.0, "marmite": 1.0, "portant": 1.0}.get(model, 1.1)
        prop(model, x, z, yaw, 1, size, tags, 1 if model == "bidon" else 2)
    x, z = HEART
    prop("griffe", x, z, 90, 2, 1.9, ("mj_im_griffe",))
    prop("perle", x, z, 0, 5.4, 1.25, ("mj_im_perle",))
    for k, c in enumerate(CRYSTALS, 1):
        prop(f"cristal_{k}", *c, 0, 1, 1.15, (f"mj_im_cristal_{k}",), 2)
    prop("cloche", *TABLE, 0, 2, 1.5, ("mj_im_cloche",), 0)
    prop("modele", *MAP, 0, 2, 1.7, ("mj_im_modele",))
    for name, (x, z, a, b) in SCREENS.items():  # two leaves each, that slide
        yaw = FACE[a, b]
        for leaf, k in (("g", -1), ("d", 1)):  # their own left is to the right of who looks
            prop(
                f"paravent_{leaf}",
                x - 0.3 * a + 0.72 * k * b,
                z - 0.3 * b - 0.72 * k * a,
                yaw,
                1,
                1.0,
                (f"mj_im_pan_{name}", f"mj_im_pan_{leaf}"),
            )
    for k, (_, (x, y, z), to) in enumerate(EYES, 1):
        yaw = round(-math.degrees(math.atan2(to[0] - x, to[2] - z)))
        prop("oeil", x, z, yaw, y - 0.75, 0.6, (f"mj_im_oeil_{k}", "mj_im_oeil"))
    for k, (x, z) in enumerate(SEATS):
        prop("coussin", x, z, 0, 1, 0.95, ("mj_im_coussin", f"mj_im_coussin_{k + 1}"))
    # -------- the banquet
    for k in range(8):
        a = (k + 0.5) * math.pi / 4
        prop(
            f"repas_{k % 4}",
            TABLE[0] + 3.1 * math.cos(a),
            TABLE[1] + 3.1 * math.sin(a),
            round(-math.degrees(a)) - 90,
            2,
            0.85,
        )
    for x, side, up in ((-3, s, 2.2), (1, s, 2.2), (5, s, 2.2)):
        wall({-3: "masque_oni", 1: "masque_renard", 5: "masque_rire"}[x], x, -36, side, 3.2, 1.3)
    for x, m in ((-4, "repas_2"), (-2, "repas_1"), (0, "repas_3"), (2, "repas_0"), (4, "repas_1")):
        prop(m, x, -36, 0, 2, 0.8)
    for x, z in ((-11.6, -27), (13.6, -27)):
        prop("taiko", x, z, FACE[e if x < 0 else w], 1, 1.35, (), 2)
    for x, z in ((-12, -20), (14, -22), (-5, -12), (7, -12)):
        prop("andon", x, z, 0, 1, 1, (), 2)
    prop("maneki", 9, -15, 160, 1, 1.4, (), 2)
    prop("daruma", -7, -15, 200, 1, 1.4, (), 2)
    for x, z in ((-3, -24), (5, -24), (1, -20), (1, -28)):
        prop("chochin", x, z, 45, 6.2, 1.4)
    for x in (-8, 10):
        for z in (-31, -17):
            prop("chochin_blanc", x, z, 30, 6.4, 1.2)
    # -------- the two engines
    for room, s_, model in (("vent", -1, "helice"), ("tonnerre", 1, "tambours")):
        x1, z1, x2, z2, _, _ = ROOMS[room]
        cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
        for side in (-1, 1):
            prop(
                model,
                cx + side * 2.85,
                cz,
                -90 * side,
                3.5,
                1.6 if room == "tonnerre" else 1.55,
                ("mj_im_tourne", f"mj_im_t_{room}"),
            )
        prop("tonneau", x1, cz + 2 * s_, -90, 1, 1, (), 1)
        prop("tonneau", x1 + 1, z1 + 5 if s_ > 0 else z2 - 2, -60, 1, 1, (), 1)
        prop("bidon", x2, cz + 1, 90, 1, 1, (), 1)
        prop("bidon", x2, cz + 2, 70, 1, 0.8, (), 1)
        prop("daruma", x1 + 2, z2 - 1 if s_ < 0 else z1 + 1, -45, 1, 1, (), 1)
        wall(
            "masque_oni" if s_ > 0 else "masque_renard",
            x1 + 5,
            z1 if s_ > 0 else z2,
            s if s_ > 0 else n,
            3.2,
            1.3,
        )
    # -------- the hot spring
    for x, z in ((-34, -20), (-20, -20), (-20, -26)):
        prop("andon", x, z, 0, 1, 1, (), 2)
    prop("vase", -32, -34, 0, 1, 1.1, (), 2)
    prop("portant", -34, -29.6, -90, 1, 0.8)
    prop("taiko", -20.2, -22, 90, 1, 1, (), 2)
    prop("daruma", -22, -18, 160, 1, 0.8, (), 1)
    prop("ombrelle_bleue", -30.5, -22.2, 0, 1.6, 1.3, (), 0, (12, 0, 8))
    prop("anneau", MAT[0], MAT[1], 0, 1.05, 1.0, ("mj_im_tapis",))
    # -------- the fireworks
    for x, z, m in (
        (27, -31, "pile"),
        (36, -31, "caisse"),
        (37, -30, "tonneau"),
        (24, -20, "caisse"),
        (24, -19, "tonneau"),
        (25, -19, "caisse"),
    ):
        prop(m, x, z, 0, 1, 1, (), 2 if m == "pile" else 1)
    prop("daruma", 24, -20, -90, 2, 0.8)
    prop("sacs", 36, -17, 0, 1, 1, (), 1)
    wall("masque_rire", 24, -23 + 3, e, 4.2, 1.2)
    for x, z in ((28, -24), (34, -24)):
        prop("chochin", x, z, 0, 6.3, 1.2)
    # -------- the heart
    for x, z in ((-68, -3), (-68, 3)):
        prop("andon", x, z, 0, 1, 1.1, (), 2)
    wall("masque_oni", -68, 0, e, 4, 2.4)
    # -------- the mirrors
    prop("miroir", -32, -5, 90, 1, 1.2, (), 2)
    prop("miroir", -32, 3, 90, 1, 1.2, (), 2)
    prop("vase", -42, 6, 0, 1, 1, (), 2)
    prop("andon", -42, -8, 0, 1, 1, (), 2)
    prop("rouleaux", -39, -8, 0, 1, 1, (), 3)
    prop("rouleaux", -36, -8, 0, 1, 1, (), 3)
    # -------- the bridge
    prop("ombrelle", 0, -4, 0, 1, 1.5, (), 2)
    prop("coussin", -1, -4, 0, 1, 1)
    prop("coussin", 1, -4, 0, 1, 1)
    for x, z in ((-21, -5), (1, 7), (-21, 7)):
        prop("andon", x, z, 0, 1, 1, (), 2)
    prop("maneki", -21, 4, -90, 1, 1.1, (), 2)
    prop("bonsai", -14, -5, 0, 1, 0.9, (), 2)
    for k, (x, z) in enumerate(((-12, -3), (-16, 4), (-5, 6), (-19, -3))):
        prop(("chochin", "chochin_blanc")[k % 2], x, z, 0, 5.2, 1.0)
    # -------- the map room
    prop("rouleaux", 13, -4, 0, 1, 1, (), 3)
    prop("rouleaux", 15, -4, 0, 1, 1, (), 3)
    wall("kakemono_mont", 17, -4, s, 1.8, 1.2)
    prop("globe", 20, -3, 0, 1, 1.1, (), 2)
    prop("vase", 12, 8, 180, 1, 1, (), 2)
    prop("andon", 22, 5, 0, 1, 1, (), 2)
    # -------- the greenhouse
    for x, z in ((34, -5), (44, -2), (35, 3), (41, 4)):
        prop("bonsai", x, z, 0, 1, 1, (), 2)
    prop("ombrelle_rose", 41, -7, 0, 1.4, 1.2, (), 0, (10, 0, -8))
    prop("maneki", 37, 4, 180, 1, 1, (), 2)
    # -------- the bow
    prop("globe", 58, -7, 0, 1, 1.5, (), 2)
    prop("rouleaux", 55, -8, 0, 1, 1, (), 3)
    prop("andon", 54, 7, 0, 1, 1, (), 2)
    prop("andon", 66, 5, 0, 1, 1, (), 2)
    prop("coussin", 67, 0, 0, 1, 1.1)
    wall("kakemono_vague", 62, -7, s, 1.8, 1.0)
    # -------- the lanterns
    for x, z, m in (
        (-33, 26, "chochin"),
        (-30, 27, "chochin_vert"),
        (-25, 27, "chochin_blanc"),
        (-32, 21, "yokai"),
        (-24, 16, "chochin"),
        (-31, 16, "chochin_blanc"),
        (-28, 21, "chochin_vert"),
        (-25, 24, "yokai"),
    ):
        prop(m, x, z, hsh(x, z) * 360 // 1, 3.4 + 1.3 * hsh(z, x), 1.1)
    prop("caisse", -34, 27, 0, 1, 1, (), 1)
    prop("andon", -34, 27, 0, 2, 0.9)
    prop("pile", -23, 28, 180, 1, 0.9, (), 2)
    prop("andon", -34, 22, 0, 1, 1, (), 2)
    prop("andon", -22, 15, 0, 1, 1, (), 2)
    prop("caisse", -22, 18, 90, 1, 1, (), 1)
    prop("chochin_vert", -22, 18, 60, 2.2, 0.8)
    # -------- the store
    for x, z, m, yaw in (
        (-14, 21, "tonneau", -90), (-14, 28, "pile", -90), (-13.6, 34.6, "pile", -45), (4, 17, "caisse", 90), (6, 22, "pile", 90), (6, 26, "sacs", 90),
        (6, 28, "sacs", 90), (0, 17, "sacs", 0), (-12, 36, "caisse", 180), (-9, 36, "sacs", 180), (3, 36, "tonneau", 180), (4, 36, "tonneau", 170), (-3, 24, "caisse", 20), (-2, 24, "caisse", 0),
        (-3, 25, "tonneau", 30),
    ):  # fmt: skip
        prop(m, x, z, yaw, 1, 1, (), 2 if m == "pile" else 1)
    prop("daruma", -2, 24, 200, 2, 0.8)
    prop("maneki", -12, 16, 0, 1, 1.2, (), 2)
    # -------- the aviary
    for k, (x, z, up) in enumerate(
        (
            (13, 26, 4),
            (19, 25, 5),
            (13, 31, 5.2),
            (19, 32, 4.2),
            (16, 24.6, 4.6),
            (12, 29, 3.6),
            (20.6, 28.6, 3.4),
            (16, 31.6, 3.8),
        )
    ):
        prop(f"grue_{k % 4 + 1}", x, z, k * 47, up, 0.75, ("mj_im_grue",))
    prop("vase", 20, 32, 200, 1, 1, (), 0)
    prop("andon", 12, 23, 0, 1, 1, (), 2)
    prop("rouleaux", 10, 30, -90, 1, 1, (), 3)
    # -------- the talismans
    for x, z in ((36, 30), (46, 30)):
        prop("andon", x, z - 1, 0, 1, 1, (), 2)
    prop("taiko", 47.8, 18, 90, 1, 1.2, (), 2)
    for x, m in ((37, "masque_oni"), (39, "masque_renard")):
        wall(m, x, 14, s, 3.2, 1.2)
    wall("eventail", 34, 24, e, 3, 2.6)
    wall("masque_rire", 34, 27 - 1, e, 3.2, 1.2)
    prop("bonsai", 36, 16, 0, 1, 0.9, (), 2)
    # -------- in the middle of the rooms
    prop("bonsai", -37, -2, 0, 2, 0.9)
    for x, z in ((-39, -2), (-35, -2), (-37, 0)):
        prop("coussin", x, z, 0, 1, 1)
    prop("daruma", 41, 22, 90, 2, 1.7)
    prop("maneki", 40, 22, 90, 2, 0.8)
    prop("vase", 42, 22, 0, 2, 0.8)
    for x, z in ((40, 24), (42, 24), (41, 25)):
        prop("coussin", x, z, 0, 1, 1)
    for x, z, m, up in (
        (-29, 20, "chochin", 2.25),
        (-28, 20, "eventail", 2),
        (-27, 20, "chochin_blanc", 2.25),
    ):
        prop(m, x, z, 20, up, 0.8)
    prop("coussin", -28, 22, 0, 1, 1)
    prop("tonneau", 30, -24, 0, 2, 1)
    prop("daruma", 32, -24, 180, 2, 1)
    prop("modele", 62, 0, 0, 2.1, 1.1)
    # -------- the cabins of the passages
    for (cx, cz), rooms in zip(CABINS, PASSAGES):
        for k, room in enumerate(rooms):
            x, z, a, b = CELL[k]
            for leaf, side in (("g", -1), ("d", 1)):
                prop(
                    f"paravent_{leaf}",
                    cx + x + 0.72 * side * b,
                    cz + z - 0.72 * side * a,
                    FACE[a, b],
                    UNDER + 1 - Y,
                    1.0,
                    (f"mj_im_pan_c_{room}", f"mj_im_pan_{leaf}"),
                )
        prop("andon", cx, cz + 2, 180, UNDER + 1 - Y, 1.0)
    # -------- the corridors
    for x, z, side, m in (
        (-48, -8, e, "kakemono_mont"), (-46, 6, w, "kakemono_grue"), (-39, -18, e, "kakemono_vague"), (-24, -14, s, "kakemono_grue"), (-17, -16, e, "masque_renard"),
        (-15, -18, w, "kakemono_mont"), (29, -11, w, "kakemono_vague"), (27, 7, e, "kakemono_grue"), (22, 19, n, "kakemono_mont"), (49, -4, e, "kakemono_vague"),
        (51, -16, w, "kakemono_grue"), (45, -25, s, "kakemono_mont"), (39, 11, n, "masque_oni"), (-39, 28, e, "kakemono_vague"), (-33, 33, n, "kakemono_mont"), (-21, 33, n, "kakemono_grue"),
        (19, -25, s, "kakemono_vague"),
    ):  # fmt: skip
        wall(m, x, z, side, 1.4 if "kake" in m else 2.4, 1.0)
    for x, z in ((-37, -12), (-39, 33), (51, 11), (27, 19), (-48, 9)):
        prop("andon", x, z, 0, 1, 0.85, (), 2)
    for axis, at, a1, a2, room in DOORS:  # the name of a room, seen from the corridor
        mid = (a1 + a2) / 2
        rx1, rz1, rx2, rz2, _, _ = ROOMS[room]
        out = (1 if at > (rx1 + rx2) / 2 else -1) if axis == "x" else (1 if at > (rz1 + rz2) / 2 else -1)
        if axis == "x":
            prop(f"panneau_{room}", at + 0.72 * out, mid, FACE[out, 0], 4.15, 0.95)
        else:
            prop(f"panneau_{room}", mid, at + 0.72 * out, FACE[0, out], 4.15, 0.95)
    return PROPS


def solids(d):
    """Nobody walks through the furniture."""
    for name, x, z, up, _, _, tags, solid, _ in layout():
        for k in range(solid):
            c = (round(x), Y + 1 + k, round(z))
            if not d.has(*c):
                d.p(*c, "barrier")
    for x, z, *_ in SCREENS.values():
        for k in range(1, 4):
            d.p(x, Y + k, z, None)


def _dots(box, many=4):
    """Points spread in a box of a model."""
    low = [min(p, q) for p, q in zip(box.a, box.b)]
    high = [max(p, q) for p, q in zip(box.a, box.b)]
    for at in itertools.product(range(many), repeat=3):
        p = [a + (b - a) * (k + 0.5) / many for a, b, k in zip(low, high, at)]
        if box.turn:
            axis, angle, pivot = box.turn
            c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            x, y, z = (a - b for a, b in zip(p, pivot))
            p = {
                "x": (x, y * c - z * s, y * s + z * c),
                "y": (x * c + z * s, y, z * c - x * s),
                "z": (x * c - y * s, x * s + y * c, z),
            }[axis]
            p = [a + b for a, b in zip(p, pivot)]
        yield p


def buried(B):
    """The share of each model that is inside a block: nobody sees it, and the rest is black."""
    full = {c for c, b in B.items() if b.split("[")[0] in FULL}
    for name, x, z, up, yaw, size, _, _, _ in layout():
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        inside_, all_ = 0, 0
        for box in MODELS[name]():
            volume = math.prod(max(abs(a - b), 0.3) for a, b in zip(box.a, box.b))
            for px, py, pz in _dots(box):
                px, py, pz = (v * size / 16 for v in (px, py, pz))
                at = (x + 0.5 + px * c - pz * s, Y + up + py, z + 0.5 + px * s + pz * c)
                inside_ += volume * (tuple(math.floor(v) for v in at) in full)
                all_ += volume
        yield name, x, z, inside_ / all_


def sky(B):
    """The moon, the clouds, two islands."""
    mx, my, mz = MOON
    for a in range(-13, 14):
        for k in range(-13, 14):
            for c in range(-3, 4):
                r = math.hypot(a, k, c * 3.2)
                if r < 12.6 and c < 1:
                    crater = noise(a + 40, k + 40, 5, 3)
                    B[mx + a, my + k, mz + c] = (
                        "pearlescent_froglight"
                        if crater > 0.66
                        else "end_stone"
                        if crater < 0.27
                        else "ochre_froglight"
                    )
    for k, (x, y, z, long, wide) in enumerate(
        (
            (-60, 78, 62, 20, 8), (55, 76, 66, 22, 9), (0, 72, 72, 24, 9), (-55, 80, -66, 22, 9), (40, 77, -68, 24, 9), (0, 70, -60, 20, 8),
            (74, 82, -40, 16, 7), (-82, 74, -20, 11, 9), (-14, 108, 82, 12, 3), (16, 122, 82, 11, 3), (0, 74, 30, 26, 10), (70, 74, 30, 18, 8),
        )
    ):  # fmt: skip
        haze(B, x, y, z, long, wide, 470 + k)
    for x, z, r, y in ((-66, 72, 13, 92), (66, -72, 14, 96), (70, 74, 10, 104), (-70, -74, 12, 100)):
        T = isle(B, [(x, z, r)], y, 14, x, GARDEN)
        tree(B, x, z, T[x, z], "cerisier", "grand" if r > 12 else "moyen", r)
        for a, b in ((-6, 3), (5, -4)):
            if (x + a, z + b) in T:
                pine(B, x + a, z + b, T[x + a, z + b], 7, r)
        scatter(B, T, 31, ("short_grass", 0.6), ("fern", 0.2), ("pink_tulip", 0.2), share=0.3)
        for (a, b), up in T.items():
            if on(B, a, up, b) and hsh(a, b, 32) < 0.2:
                B[a, up + 1, b] = petals("pink_petals", a, b)


def navire(g):
    """The blocks; fills ``g`` with what the rules need."""
    d = Draw()
    shell(d)
    hull(d)
    furnish(d)
    garden(d)
    roofs(d)
    rigging(d)
    solids(d)
    cabins(d)
    B = d.B
    keep = {c for c in B}
    tree(B, -4, 1, Y, "cerisier", "ancien", 5)
    for c in [c for c in B if c not in keep]:  # nothing in the way of the head
        if FREE.get((c[0], c[2])) and (
            c[1] < Y + 4
            and math.hypot(c[0] + 4, c[2] - 1) > 2.3
            or FREE[c[0], c[2]] != "pont"
            and c[1] < Y + 9
        ):
            del B[c]
    sky(B)
    for p, b in B.items():
        if "berries=true" in b:  # a hand could pick them
            B[p] = b.replace("berries=true", "berries=false")
    for x, z in FREE:  # petals under the tree
        if (
            FREE[x, z] == "pont"
            and (x, Y + 1, z) not in B
            and hsh(x, z, 9) < 0.3
            and B[x, Y, z] == "moss_block"
        ):
            B[x, Y + 1, z] = petals("pink_petals", x, z)
    start = (WAIT[0], Y + 1, WAIT[1])
    seen = cells(B, start, THROUGH)
    under = set()
    for x, z in CABINS:
        under |= cells(B, (x, UNDER + 1, z), THROUGH)
    lights = brighten(B, seen | under)
    check(B, seen, under, start)
    cx = g["x"]
    mid = lambda x, z, up=0: (cx + x + 0.5, Y + 1 + up, z + 0.5)
    look = lambda dx, dz: round(math.degrees(math.atan2(-dx, dz)))
    g["seats"] = [(*mid(x, z), look(TABLE[0] - x, TABLE[1] - z)) for x, z in SEATS]
    g["stands"] = [(*mid(x, z), look(-x, 60 - z)) for x, z in STANDS]
    deck = sorted(
        (
            c
            for c in seen
            if inside(c[0], c[2]) == "pont" and c[1] == Y + 1 and math.hypot(c[0] + 4, c[2] - 1) > 4
        ),
        key=lambda c: math.dist(c, start),
    )
    g["starts"] = [(c[0] + cx, *c[1:]) for c in deck[::4][:20]]
    g["wait"] = (cx + start[0], Y + 1, start[2])
    g["low"] = UNDER - 14
    g["rooms"] = {k: (NAMES[k], v[0] + cx, v[1], v[2] + cx, v[3]) for k, v in ROOMS.items()}
    g["doors"] = [
        ((at + cx, a1, at + cx, a2) if axis == "x" else (a1 + cx, at, a2 + cx, at)) + (room,)
        for axis, at, a1, a2, room in DOORS
        if room != "pont"
    ]
    g["screens"] = {
        k: (*mid(x + dx, z + dz), look(dx, dz), *mid(x, z)) for k, (x, z, dx, dz) in SCREENS.items()
    }
    g["cabins"] = [(cx + x + 0.5, UNDER + 1, z + 0.5) for x, z in CABINS]
    print(
        f"navire: {len(B)} blocks, {len(seen)} places to stand, {lights} hidden lights, {len(PROPS)} models"
    )
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def check(B, seen, under, start):
    assert cells(B, start, THROUGH) == seen, "the lights changed the ways"
    for x, y, z in seen:
        assert (x, z) in FREE and y < Y + 4, ("outside", x, y, z)
    assert len(under) == 4 * 35, ("cabins", len(under))
    L = light(B)
    dark = [c for c in seen if B.get(c) != "water" and max(L.get(c, 0), L.get((c[0], c[1] + 1, c[2]), 0)) < 7]
    assert len(dark) < 5, ("dark", len(dark), dark[:9])
    holds({c: b for c, b in B.items() if (c[0], c[2]) in FREE and Y - 2 <= c[1] <= Y + 13})
    for name, (x1, z1, x2, z2, _, _) in ROOMS.items():
        n = sum((x, Y + 1, z) in seen for x in range(x1, x2 + 1) for z in range(z1, z2 + 1))
        assert n > 0.4 * (x2 - x1 + 1) * (z2 - z1 + 1), ("closed", name, n)
    for axis, at, a1, a2, room in DOORS:
        assert a2 - a1 == 2, ("a door of three", room, at, a1, a2)
        for a in range(a1, a2 + 1):
            assert ((at, Y + 1, a) if axis == "x" else (a, Y + 1, at)) in seen, ("blocked door", room, at, a)
    for name, (x, z, dx, dz) in SCREENS.items():
        assert (x + dx, Y + 1, z + dz) in seen, ("no way to the screen", name)
        assert inside(x, z) == name, ("a screen in another room", name)
    for name, (x, z, dx, dz) in USE.items():
        assert (x + dx, Y + 1, z + dz) in seen, ("out of reach", name)
        assert inside(x, z), ("nowhere", name)
    for x, z in CRYSTALS:
        assert any((x + a, Y + 1, z + b) in seen for a, b in SIDES), ("out of reach", x, z)
    for x, z in (*SEATS, MAT):
        assert (x, Y + 1, z) in seen, ("no place to sit", x, z)
    for x, z in STANDS:
        assert (x, Y, z) in B and (x, Y + 1, z) not in B, ("no place to watch", x, z)
    for name, x, z, share in buried(B):  # the boards over the doors lean on the lintel
        limit = 0.14 if name.startswith("panneau_") else 0.08
        assert share < limit, ("in a wall", name, x, z, round(share, 2))
    assert len(set(SEATS)) == len(SEATS) == len(COLOURS) == len(STANDS)


if __name__ == "__main__":
    navire(dict(x=0))
