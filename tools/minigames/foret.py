"""Kamikakushi: a night train and the forest where it stops, drawn around (0, 0).

Nobody sees the seams, and the game is made of them:

- the train is drawn twice, one exactly over the other. Players ride in the upper one, where only the posts
  outside move; in the dark they go down by ``RIDE`` blocks, and the train has stopped among the trees;
- the path that repeats itself (``corridor``) really does: three times the same ``PERIOD`` blocks. Players
  who reach the end of the third go back by one, at the same place of the same path;
- a side way leaves each of the three. The one in the middle leads on, the others only as far as one can see.

``check`` stops the build when a place of the game cannot be reached, or when a player could leave the way.
"""

import math
from collections import defaultdict

from outils.dessin.bruit import hsh, noise, pick
from decor import crown, limb
from outils.dessin.pavillon import gate, lodge
from maudit import repaint
from outils.dessin.hante import OLD
from pagoda import Draw
from outils.dessin.hante import BLACK
from outils.dessin.formes import spread
from terrier import terrier
from outils.dessin.maisons import OPEN, WAIT, Y, cells, house, spin

RIDE = 48  # from the train that stopped up to the one that rides
TZ, FL = 98, Y + 2  # middle of the train, its floor
CARS = (10, 31, 52)  # west end of each car, nineteen blocks long; the train goes west
LONG = 18
CAB = 14  # the wall between the driver and the first car
OUT = 15  # the door by which one leaves the train
FIRST = [
    (15, 91),
    (-2, 90),
    (-14, 84),
    (-26, 72),
    (-40, 66),
    (-52, 56),
    (-62, 46),
]  # the path, from the train
CX, SOUTH, PERIOD, TURNS, NORTH = -62, 46, 44, 3, -108  # the path that repeats itself
SIDE = [(-64, 30), (-44, 29), (-28, 26)]  # its side way: x, and how far north of the start of a period
STATUES = 22  # the six statues, as far north
BRANCH = [(-28, -24), (-10, -22)]  # the side way of the middle goes on
MID, R = (26, -20), 36  # the glade
FLIGHT = [(58, -32), (74, -40), (84, -56), (80, -74), (64, -86), (42, -92), (16, -96), (-4, -98)]
ALTAR = (26, -20)
HOLLOW = (46, -42)  # the tree where the lost are kept
ROPE = (60, -37, -27)  # the gate of the glade: x, z1, z2
ROOTS = (-40, 4)  # the way back to the train, at the end of the story: curtains of roots across it
TRUNKS = (-78, -54, -12, 34)  # and trunks to jump over
AGAIN = ((-86, -104), (-34, -54), (10, -12))  # where one starts again, where it comes from
LINE = 12  # west of it, in the flight, one is safe
THROUGH = (*OPEN, "leaf_litter", "iron_chain", "dark_oak_door", "azalea_leaves", "firefly_bush")
BUSH = "azalea_leaves[persistent=true]"  # what closes a way: nothing else is made of it
HULL, BAND, CREAM, ROOF = "mangrove_planks", "stripped_dark_oak_wood", "white_terracotta", "gray_concrete"
GLASS, LAMP = "gray_stained_glass", "waxed_copper_bulb"
WOODS = (("spruce_wood", 0.5), ("dark_oak_wood", 0.36), ("pale_oak_wood", 0.14))
LEAVES = {"spruce_wood": "spruce_leaves", "dark_oak_wood": "dark_oak_leaves"}
PLAIN = ("podzol", "coarse_dirt", "rooted_dirt", "moss_block", "pale_moss_block", "gravel", "mud")
CLEARINGS = [  # what stands in the glade: x, z, radius kept free of trees
    (*ALTAR, 8),
    (*HOLLOW, 7),
    (4, -40, 5),
    (10, 2, 5),
    (44, 0, 5),
    (24, -46, 4),
]


# ---------------------------------------------------------------------- where one walks
def off(p, line):
    """Distance from a point to a broken line."""
    best = 1e9
    for (ax, az), (bx, bz) in zip(line, line[1:]):
        dx, dz = bx - ax, bz - az
        t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - az) * dz) / (dx * dx + dz * dz)))
        best = min(best, math.hypot(p[0] - ax - t * dx, p[1] - az - t * dz))
    return best


def bend(u):
    """Where the path that repeats itself goes, « u » blocks north of the start of a period."""
    return CX + 3 * math.sin(2 * math.pi * u / PERIOD)


def corridor(x, z):
    return x <= -28 and z <= SOUTH and (x <= CX + 17 or z > NORTH + 14)


def margin_loop(x, u):
    """Blocks from the way, below zero on it; the same for each period."""
    away = min(math.hypot(x - bend(u + k), k) for k in range(-6, 7)) - 4.5
    for turn in (-PERIOD, 0, PERIOD):
        away = min(away, off((x, u + turn), SIDE) - 3)
    return away


def margin(x, z):
    if corridor(x, z):
        return margin_loop(x, (SOUTH - z) % PERIOD)
    return min(
        off((x, z), FIRST) - 4.5,
        off((x, z), [(-30, TZ), (88, TZ)]) - 9,
        off((x, z), BRANCH) - 3,
        off((x, z), FLIGHT) - 4.5,
        math.dist((x, z), MID) - R,
    )


def key(x, z):
    """What makes two places of the path that repeats itself the same one."""
    return (x, (SOUTH - z) % PERIOD + 1000) if corridor(x, z) else (x, z)


def hamlet(x, z):
    return -24 <= x <= 9 and -112 <= z <= -84


def height(x, z, m):
    if m <= 1 or hamlet(x, z) or abs(z - TZ) < 9 and x > -44:
        return Y
    return Y + min(5, int((m - 1) * 0.55 + 1.8 * noise(*(v + 200 for v in key(x, z)), 5, 301)))


def land(B):
    ground = {}
    for x in range(-90, 104):
        for z in range(-112, 113):
            m = margin(x, z)
            if m > 11 and not hamlet(x, z) or x < -46 and z > 84:
                continue
            a, b = key(x, z)
            top = ground[x, z] = height(x, z, m)
            on_path = m < -1.2 and math.dist((x, z), MID) > R - 2
            q = noise(a + 300, b + 300, 5, 302) * 0.7 + hsh(a, b, 303) * 0.3
            for y in range(Y - 3, top + 1):
                B[x, y, z] = (
                    "dirt"
                    if y < top
                    else pick(
                        hsh(a, b, 304),
                        ("coarse_dirt", 0.5),
                        ("rooted_dirt", 0.24),
                        ("podzol", 0.16),
                        ("mud", 0.1),
                    )
                    if on_path
                    else pick(
                        q,
                        ("podzol", 0.5),
                        ("moss_block", 0.22),
                        ("coarse_dirt", 0.1),
                        ("pale_moss_block", 0.18),
                    )
                )
            if 2.2 <= m < 3.8 and not hamlet(x, z):
                for y in range(top + 1, Y + 14):
                    B[x, y, z] = "barrier"
            elif m < 9 and abs(z - TZ) > 4:
                r = hsh(a, b, 305)
                thick = 1 if m > -1.2 else 0.3
                plant = (
                    "fern"
                    if r < 0.12 * thick
                    else "short_grass"
                    if r < 0.2 * thick
                    else "dead_bush"
                    if r < 0.24 * thick
                    else f"leaf_litter[facing=north,segment_amount={1 + int(4 * hsh(b, a, 306))}]"
                    if r < 0.5
                    else None
                )
                if plant and B[x, top, z] in PLAIN:
                    B[x, top + 1, z] = plant
    return ground


# ---------------------------------------------------------------------- trees
def trunk(B, x, y, z, wood, r, h, s):
    """A great trunk with its roots, one branch or two, and some needles at the edge of the dark."""
    cells_ = [
        (a, b)
        for a in range(-r, r + 1)
        for b in range(-r, r + 1)
        if math.hypot(a, b) <= r + 0.3 + (0.2 if r > 1 else 0)
    ]
    for a, b in cells_:
        for k in range(-1, h + 1):
            B[x + a, y + k, z + b] = wood
    if r:
        for i in range(4 + r):
            an = 6.28 * i / (4 + r) + s
            for d in (r + 1, r + 2):
                a, b = round(math.cos(an) * d), round(math.sin(an) * d)
                if (x + a, y, z + b) in B and d == r + 1:
                    B[x + a, y + 1, z + b] = wood
    W, L = {}, {}
    for i in range(1 + r):
        an, up = s * 3 + 2.6 * i, y + 7 + 3 * i + int(3 * hsh(int(s * 100), i, 307))
        n = 3 + 2 * hsh(i, int(s * 100), 308) + r
        tip = (x + math.cos(an) * n, up + 1.5, z + math.sin(an) * n)
        limb(W, (x, up, z), tip, 0.6, an + 1.6)
        if wood in LEAVES:
            crown(L, round(tip[0]), round(tip[1]) + 1, round(tip[2]), 2, int(s * 100))
    if wood in LEAVES and r < 2:
        crown(L, x, y + h, z, 3, int(s * 90))
    for c in W:
        B.setdefault(c, wood)
    for c in L:
        B.setdefault(c, LEAVES.get(wood, "pale_oak_leaves") + "[persistent=true]")
        under = (c[0], c[1] - 1, c[2])
        if under not in L and under not in B and hsh(c[0] + c[1], c[2], 309) < 0.12:
            B[under] = "pale_hanging_moss[tip=true]"


def grow(spots, wide, near, B, wrap=None):
    """Trees as close as « near » allows, on spots drawn by lot."""
    grown = defaultdict(list)
    for x, z, y in sorted(spots, key=lambda c: hsh(c[0], c[1], 310)):
        s = hsh(z, x, 311)
        r = 2 if s > 0.9 else 1 if s > 0.42 else 0
        gap = near(x, z) + r
        places = [(x, z)] if not wrap else [(x, z + k * wrap) for k in (-1, 0, 1)]
        if any(
            math.dist(p, t) < gap + size
            for p in places
            for a in range(-2, 3)
            for b in range(-2, 3)
            for (*t, size) in grown[p[0] // 6 + a, p[1] // 6 + b]
        ) or not wide(x, z, r):
            continue
        grown[x // 6, z // 6].append((x, z, r))
        trunk(B, x, y, z, pick(hsh(x, z, 312), *WOODS), r, 13 + int(8 * s), 6.28 * s)
    return sum(map(len, grown.values()))


def perch(B, x, z, side, s, h=6):
    """A branch over (x, z) for a doll, held by a trunk « side » away; the place of the doll's feet."""
    a, b = side
    y = Y
    wood = "dark_oak_wood"
    for k in range(-1, 12):
        for c, d in ((0, 0), (1, 0), (0, 1), (1, 1)):
            B[x + a + c, y + k, z + b + d] = wood
    W = {}
    limb(W, (x + a, y + h, z + b), (x, y + h, z), 0, 0)
    B.update(dict.fromkeys(W, wood))
    chain = 2 + (s % 2)
    for k in range(1, chain + 1):
        B[x, y + h - k, z] = "iron_chain[axis=y]"
    return x + 0.5, y + h - chain - 0.92, z + 0.5


def loop(B):
    """One period, then as many times as needed."""
    D = {}
    m = {(x, u): margin_loop(x, u) for x in range(-84, -27) for u in range(PERIOD)}
    T = {(x, z): Y for x in range(-90, -27) for z in range(-60, 110)}  # ground under what is drawn
    spots = [(x, u, height(x, SOUTH - u, v)) for (x, u), v in m.items() if v > 0.6 and x < -30 and -82 < x]
    calm = lambda x, u, r: (
        not (abs(u - STATUES) < 6 and -71 < x < CX) and not (-57 <= x <= -51 and abs(u - 30) < 7 + r)
    )
    raw = {(x, y, z): "podzol" for (x, z), y in T.items()}
    grow(spots, calm, lambda x, u: 2.6 if m[x, u] < 5 else 3.4, raw, wrap=PERIOD)
    dolls = [perch(raw, round(bend(u)) + a, u, side, k) for k, (u, a, side) in enumerate(HANGS)]
    for (x, y, u), b in raw.items():
        if y > Y or b != "podzol":
            D[x, y, u % PERIOD] = b
    for (x, y, u), b in D.items():
        for z in range(SOUTH - u, NORTH - 1, -PERIOD):
            if corridor(x, z) and (y > Y or (x, y, z) in B):
                if y <= Y and "wood" not in b:
                    continue
                B[x, y, z] = b
    for k in (0, 2):  # only the side way of the middle goes on; nobody gets that far in the others
        for z in range(-12, 13):
            for y in range(Y, Y + 14):
                B.setdefault((-29, y, SOUTH - SIDE[-1][1] - PERIOD * k + z), "barrier")
    for x in range(CX - 16, CX + 17):
        for y in range(Y, Y + 14):
            B.setdefault((x, y, NORTH + 1), "barrier")
    return [(x, y, SOUTH - u + 1 - PERIOD * k) for x, y, u in dolls for k in range(TURNS)]


HANGS = ((8, 1, (-5, 0)), (39, -1, (5, 1)))  # dolls of a period: how far north, aside, where their trunk is


# ---------------------------------------------------------------------- the train
def car(d, x0, cab, y):
    """A car of a country line: red below, cream above, seats face to face."""
    x1, F = x0 + LONG, FL + y
    for x in range(x0, x1 + 1):
        for b in range(-4, 5):
            end, side = x in (x0, x1), abs(b) == 4
            d.p(x, F, b, "polished_blackstone" if end or side else BAND if abs(b) < 2 else "spruce_planks")
            d.p(x, F + 5, b, ROOF if side or end else "spruce_planks")
            if abs(b) < 3:
                d.p(x, F + 6, b, ROOF if abs(b) < 2 else "stone_slab")
            if not (end or side):
                continue
            for k in range(1, 5):
                window = side and not end and k in (2, 3) and (x - x0) % 4 != 1
                pane = end and cab and x == x0 and k in (2, 3) and abs(b) < 4 and b
                d.p(x, F + k, b, GLASS if window or pane else CREAM if k == 4 else BAND if k == 3 else HULL)
    for x in range(x0 + 3, x1, 5):
        d.p(x, F + 5, 0, f"{LAMP}[lit={'true' if y else 'false'}]")
    for x in range(x0 + (6 if cab else 2), x1 - 1, 4):
        for b in (-3, -2, 2, 3):
            d.p(x, F + 1, b, "crimson_stairs[facing=west]")
            d.p(x + 3, F + 1, b, "crimson_stairs[facing=east]")
    for x in range(x0, x1 + 1):  # what carries it
        for b in (-1, 0, 1):
            d.p(x, F - 1, b, "black_concrete")
    for x in (x0 + 2, x0 + 4, x1 - 4, x1 - 2):
        for b in (-2, 2):
            d.p(x, F - 1, b, "coal_block")


def way(d, x, y, b=0, shut=False):
    """An opening in a wall across the train."""
    for k in (1, 2):
        half = "lower" if k == 1 else "upper"
        d.p(x, FL + y + k, b, f"iron_door[facing=east,half={half},hinge=left,open=false]" if shut else None)


def train(B, y):
    d = Draw(0, TZ)
    for k, x0 in enumerate(CARS):
        car(d, x0, not k, y)
    for x0 in CARS[1:]:  # between two cars
        for x in (x0 - 1, x0 - 2):
            for b in range(-2, 3):
                d.p(x, FL + y, b, "polished_blackstone")
                d.p(x, FL + y + 4, b, "black_concrete")
                if abs(b) == 2:
                    for k in (1, 2, 3):
                        d.p(x, FL + y + k, b, "black_wool")
        for x in (x0, x0 - 3):
            way(d, x, y, shut=bool(y))
    for b in range(-3, 4):  # the driver's cab: a wall, a door, a desk
        for k in range(1, 5):
            d.p(CAB, FL + y + k, b, GLASS if k == 3 and abs(b) == 2 else HULL if k < 3 else CREAM)
        if b:
            d.p(CARS[0] + 1, FL + y + 1, b, "polished_blackstone" if abs(b) > 1 else "smooth_stone")
    way(d, CAB, y, shut=True)
    for x0 in CARS:  # the doors to the outside, all on the side of the path
        x = OUT if x0 == CARS[0] else x0 + 1
        for k in (1, 2):
            half = "lower" if k == 1 else "upper"
            d.p(x, FL + y + k, -4, f"iron_door[facing=south,half={half},hinge=left,open=false]")
    for b in (-3, 3):  # headlights
        d.p(CARS[0] - 1, FL + y + 1, b, f"{LAMP}[lit=false]")
    B.update(d.B)


def track(B):
    for x in range(-44, 98):
        for b in range(-4, 5):
            B[x, Y, TZ + b] = "dark_oak_planks" if x % 3 == 0 and abs(b) < 4 else "gravel"
            B.pop((x, Y + 1, TZ + b), None)
        for b in (-2, 2):
            B[x, Y + 1, TZ + b] = "iron_chain[axis=x]"
    for x0 in CARS:  # a step before each door: at the end one has to climb in again
        x = OUT if x0 == CARS[0] else x0 + 1
        for a in (-1, 0, 1):
            B[x + a, Y + 1, TZ - 5] = "polished_blackstone_stairs[facing=south]"


# ---------------------------------------------------------------------- the glade
def shrine(B):
    """The altar of the lost: a small roof over an empty shelf, two blue lights."""
    x, z = ALTAR
    for a in range(-4, 5):
        for b in range(-3, 4):
            B[x + a, Y, z + b] = pick(
                hsh(a, b, 320),
                ("mossy_stone_bricks", 0.5),
                ("cracked_stone_bricks", 0.3),
                ("stone_bricks", 0.2),
            )
            B.pop((x + a, Y + 1, z + b), None)
    for a in (-2, 2):
        for k in range(1, 5):
            B[x + a, Y + k, z - 1] = "stripped_dark_oak_log"
        B[x + a, Y + 1, z + 2] = "polished_blackstone_wall"
        B[x + a, Y + 2, z + 2] = "soul_lantern"
    for a in (-1, 0, 1):
        B[x + a, Y + 1, z - 1] = "polished_blackstone"
        B[x + a, Y + 2, z - 1] = "polished_blackstone_slab"
        B[x + a, Y + 3, z - 2] = B[x + a, Y + 2, z - 2] = B[x + a, Y + 1, z - 2] = "dark_oak_planks"
    for a in range(-3, 4):
        for b in (-3, -2, -1, 0, 1):
            low = abs(b + 1)
            B[x + a, Y + 6 - low, z + b] = "deepslate_tiles" if low < 2 else "deepslate_tile_slab"


def hollow(B):
    """A dead tree so wide that one stands inside; roots close it."""
    x, z = HOLLOW
    for a in range(-4, 5):
        for b in range(-4, 5):
            r = math.hypot(a, b)
            if r > 4.4:
                continue
            B[x + a, Y, z + b] = "rooted_dirt" if r < 2.6 else "pale_oak_wood"
            for k in range(1, 19):
                B.pop((x + a, Y + k, z + b), None)
                if r >= 2.6 or k > 5 and r > 1.6 or k == 7:
                    B[x + a, Y + k, z + b] = "pale_oak_wood"
    for b in range(2, 5):  # the opening, to the south
        for a in (-1, 0, 1):
            for k in (1, 2, 3):
                B[x + a, Y + k, z + b] = "mangrove_roots" if b == 3 else None
                if b != 3:
                    del B[x + a, Y + k, z + b]
    for i in range(7):
        an = 0.5 + i * 0.9
        W = {}
        limb(W, (x, Y + 9 + i, z), (x + math.cos(an) * 8, Y + 13 + i % 3, z + math.sin(an) * 8), 1, an + 1.6)
        for c in W:
            B.setdefault(c, "pale_oak_wood")


def places(B):
    """What travellers left behind."""
    x, z = 4, -40  # a camp: two tents, a fire long dead
    for s in (-1, 1):
        for b in range(-1, 2):
            for a, k in ((-1, 1), (0, 2), (1, 1)):
                B[x + 3 * s + a, Y + k, z + b] = "green_wool" if s > 0 else "brown_wool"
        B[x + 3 * s, Y + 1, z] = "gray_carpet"
    B[x, Y + 1, z + 3] = "campfire[lit=false]"
    x, z = 10, 2  # a well
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if a or b:
                B[x + a, Y + 1, z + b] = "mossy_stone_bricks" if a and b else "mossy_cobblestone"
            if a and b:
                B[x + a, Y + 2, z + b] = B[x + a, Y + 3, z + b] = "dark_oak_fence"
            B[x + a, Y + 4, z + b] = "deepslate_tile_slab"
    B[x, Y, z] = B[x, Y - 1, z] = "black_concrete"
    x, z = 44, 0  # a swing under a long branch
    for k in range(1, 12):
        B[x + 4, Y + k, z] = B[x + 5, Y + k, z] = "dark_oak_wood"
    for a in range(-3, 5):
        B[x + a, Y + 7, z] = "dark_oak_wood[axis=x]"
    for a in (-1, 1):
        for k in range(3, 7):
            B[x + a, Y + k, z] = "iron_chain[axis=y]"
    for a in (-1, 0, 1):
        B[x + a, Y + 2, z] = "spruce_slab[type=bottom]"
    x, z = 24, -46  # small graves
    for a in (-3, -1, 1, 3):
        for b in (0, 3):
            B[x + a, Y + 1, z + b] = "mossy_stone_brick_wall" if (a + b) % 4 == 1 else "chiseled_stone_bricks"


def rope(B):
    x, z1, z2 = ROPE
    T = {}
    gate(T, x, Y, (z1 + z2) // 2, 4, 7, 1)
    B.update({c: b for c, b in T.items() if "lantern" not in b})


def fallen(B):
    """Two trunks across the way of the flight: one has to jump."""
    for z in range(-98, -82):
        B[53, Y + 1, z] = "spruce_log[axis=z]"
    for x in range(74, 92):
        B[x, Y + 1, -65] = "spruce_log[axis=x]"


def village_edge(B):
    """The first houses of the village, and the only warm light of the night."""
    for i, (x, z, n) in enumerate(((-3, -106, 0), (-1, -89, 2), (-17, -98, 3))):
        H = house(
            5,
            4,
            0,
            ("hay_block", "composter", "bookshelf"),
            i + 80,
            ("deepslate_tiles", "deepslate_tile_slab"),
        )
        repaint(H, OLD)
        for (a, y, b), k in spin(H, n).items():
            if abs(z + b) <= 112:
                B[x + a, y, z + b] = k
    for x in range(-23, 11):
        for z in range(-111, -84):
            if x in (-23, 10) and not (x == 10 and abs(z + 97) < 6) or z in (-111, -85):
                for y in range(Y, Y + 16):
                    B.setdefault((x, y, z), "barrier")
    T = {}
    gate(T, LINE, Y, -97, 5, 8, 1)
    B.update({c: b for c, b in T.items() if "lantern" not in b})
    for b in (-5, 5):
        B[LINE - 2, Y + 1, -97 + b] = "polished_blackstone_wall"
        B[LINE - 2, Y + 2, -97 + b] = "lantern"


def torii(B):
    """Where the path leaves the railway."""
    T = {}
    gate(T, -10, Y, 87, 3, 7, 1)
    B.update({c: b for c, b in T.items() if "lantern" not in b})


# ---------------------------------------------------------------------- all of it
FIRST_DOLLS = ((-20, 77, (4, 4)), (-33, 69, (2, 6)), (-46, 61, (3, 6)), (-56, 52, (6, 2)))
GLADE_DOLLS = ((8, -14, (4, 0)), (20, -4, (4, 0)), (40, -14, (0, -4)), (36, -32, (-4, 0)), (12, -32, (0, 4)))
FLIGHT_DOLLS = (
    (70, -38, (0, -7)),
    (80, -48, (6, 0)),
    (83, -62, (6, 0)),
    (81, -72, (-6, 0)),
    (71, -81, (4, 5)),
    (60, -88, (0, -6)),
    (47, -91, (0, 6)),
    (34, -93, (0, -6)),
    (25, -95, (0, 6)),
)


def foret(g):
    B = {}
    ground = land(B)
    keep = [(x, z, 3.2) for x, z, _ in (*FIRST_DOLLS, *GLADE_DOLLS, *FLIGHT_DOLLS)] + [
        (x + s[0], z + s[1], 3) for x, z, s in (*FIRST_DOLLS, *GLADE_DOLLS, *FLIGHT_DOLLS)
    ]
    glade = lambda x, z: math.dist((x, z), MID) < R - 1
    spots = [
        (x, z, y)
        for (x, z), y in ground.items()
        if not corridor(x, z)
        and not (corridor(x - 2, z) or corridor(x, z - 2))
        and not hamlet(x, z)
        and not (abs(z - TZ) < 9 or z > 84 and -4 < x < 26)
        and (margin(x, z) > 0.5 or glade(x, z))
    ]
    free = lambda x, z, r: (
        all(math.dist((x, z), c[:2]) > c[2] + r for c in keep)
        and all(math.dist((x, z), c[:2]) > c[2] + r for c in CLEARINGS)
        and not (abs(x - ROPE[0]) < 4 + r and ROPE[1] - 2 < z < ROPE[2] + 2)
        and math.dist((x, z), (-10, 87)) > 6 + r
    )
    n = grow(spots, free, lambda x, z: 5.2 if glade(x, z) else 2.8, B)
    dolls = [perch(B, x, z, side, k) for k, (x, z, side) in enumerate(FIRST_DOLLS)]
    around = loop(B)
    here = [perch(B, x, z, side, k) for k, (x, z, side) in enumerate(GLADE_DOLLS)]
    last = [perch(B, x, z, side, k) for k, (x, z, side) in enumerate(FLIGHT_DOLLS)]
    for k in range(TURNS + 1):  # the ledge of the statues; the last one is only seen from afar
        z = SOUTH - PERIOD * k - STATUES
        for b in range(-4 if k < TURNS else 0, 4):
            B[CX - 5, Y + 1, z + b] = "mossy_stone_brick_slab"
            B[CX - 6, Y + 1, z + b] = "mossy_cobblestone"
    track(B)
    train(B, 0)
    train(B, RIDE)
    shrine(B)
    hollow(B)
    places(B)
    rope(B)
    fallen(B)
    village_edge(B)
    torii(B)
    T = {}
    lodge(T)
    repaint(T, BLACK)
    B.update(T)
    prove(g, B, dict(first=dolls, loop=around, glade=here, flight=last), n)
    x1, z1, x2, z2 = terrier(g, B)
    g["burrow"] = (x1, z1, x2, z2)
    g["biomes"] += [(x1, z1, x2, z2, "kami_terrier", 48, 71)]
    return {(x + g["x"], y, z): b for (x, y, z), b in B.items()}


def prove(g, B, dolls, trees):
    cx = g["x"]
    move = lambda c: (c[0] + cx, *c[1:])
    level = lambda c: B.get((c[0], c[1] - 1, c[2]), "").split("[")[0] in (*PLAIN, "mossy_stone_bricks")
    opened = {c: b for c, b in B.items() if "iron_door" not in b and b != "mangrove_roots"}
    aboard = cells({**opened, **{c: "barrier" for c in shut_doors()}}, (OUT + 8, FL + 1, TZ), THROUGH)
    ride = cells(
        {(x, y - RIDE, z): b for (x, y, z), b in B.items() if y > FL + 30 and z > 80},
        (40, FL + 1, TZ),
        THROUGH,
    )
    seen = cells(opened, (OUT, Y + 1, TZ - 6), THROUGH)
    glade = [
        c
        for c in seen
        if math.dist((c[0], c[2]), MID) < R - 3 and c[1] == Y + 1 and level(c) and c[0] > -4 and c[0] < 56
    ]
    clear = [
        c
        for c in glade
        if math.dist((c[0], c[2]), ALTAR) > 12
        and math.dist((c[0], c[2]), HOLLOW) > 8
        and all((c[0] + a, c[1], c[2] + b) in seen for a in (-1, 0, 1) for b in (-1, 0, 1))
    ]
    wood = lambda c: sum(
        "wood" in B.get((c[0] + a, c[1], c[2] + b), "") for a in range(-2, 3) for b in range(-2, 3)
    )
    hidden = [c for c in clear if wood(c)]  # beside a trunk
    first = max(hidden, key=lambda c: (math.dist((c[0], c[2]), MID), c))
    lost = spread(sorted(hidden), 14, first)
    comes = spread(sorted(clear), 18, max(clear, key=lambda c: (c[0], c)))
    seats = [(x, b) for x0 in CARS for x in range(x0, x0 + LONG) for b in (-3, -2, 2, 3)]
    sofa = lambda x, b, y=0: B[x, FL + 1 + y, TZ + b].startswith("crimson_stairs")
    assert all(sofa(x, b) for x, b, *_ in (*BAGS, *PEOPLE, *sum(FUSES, ()))), (
        "a bag or a traveller without a seat"
    )
    # ---------------------------------------------------------------- proofs
    assert len(seats) and len(lost) == len(set(lost)) == 14 and len(comes) == len(set(comes)) == 18
    for x, b in BAGS:
        assert any((x + a, FL + 1, TZ + c) in aboard for a in (-1, 0, 1) for c in range(-3, 4)), ("bag", x, b)
    assert not any(c[2] < TZ - 3 or c[0] <= CAB for c in aboard), "the train is open"
    assert all(CARS[1] < x < CARS[1] + LONG and abs(z - TZ) < 4 for x, _, z in ride), "the ride is open"
    line = SOUTH - PERIOD * TURNS
    for what in (
        (-10, Y + 1, 87),
        (CX, Y + 1, SOUTH),
        (CX, Y + 1, line + 6),
        (-30, Y + 1, -24),
        (ALTAR[0], Y + 1, ALTAR[1] + 2),
        (HOLLOW[0], Y + 1, HOLLOW[1] + 5),
        (ROPE[0], Y + 1, -32),
        (LINE - 6, Y + 1, -98),
    ):
        assert what in seen, ("out of reach", what)
    assert not [c for c in seen if margin(c[0], c[2]) > 3 and not hamlet(c[0], c[2])], "one can leave the way"
    for x, y, z in B:  # the three turns are one
        if x < -50 and SOUTH - PERIOD >= z > NORTH + 2 and y > Y:
            assert B.get((x, y, z + PERIOD)) == B[x, y, z], ("a seam", x, y, z)

    # what closes a way: a hedge, put by the rules and taken away by them
    def hedge(x1, x2, z, near, far):
        """Bushes across the way at x1..x2, near z; « near » and « far » are then apart."""
        across = [c[2] for c in seen if x1 <= c[0] <= x2 and abs(c[2] - z) < 13]
        box = (x1, Y + 1, min(across) - 1, x2, Y + 7, max(across) + 1)
        shut = {
            (x, y, z): "barrier"
            for x in range(box[0], box[3] + 1)
            for y in range(box[1], box[4] + 1)
            for z in range(box[2], box[5] + 1)
        }
        left = cells({**opened, **shut}, near, THROUGH)
        assert far not in left and len(left) > 150, ("a hedge that does not close", x1, z, box)
        return (cx + box[0], *box[1:3], cx + box[3], *box[4:])

    side = lambda k: SOUTH - PERIOD * k - SIDE[1][1]
    heart, beyond, out = (CX, Y + 1, SOUTH - PERIOD - 10), (ALTAR[0], Y + 1, ALTAR[1] + 2), (-10, Y + 1, 87)
    g["hedges"] = dict(
        back=hedge(-23, -21, 76, heart, out),
        way=hedge(-55, -53, side(1), heart, beyond),
        behind=hedge(-21, -20, -23, beyond, heart),
        rope=hedge(ROPE[0] + 6, ROPE[0] + 7, -36, beyond, (LINE - 6, Y + 1, -98)),
    )
    x1, y1, z1, x2, y2, z2 = g["hedges"]["way"]
    g["blind"] = [(x1, y1, z1 + PERIOD * k, x2, y2, z2 + PERIOD * k) for k in (1, -1)]
    flee(g, seen, opened)
    ground_ = [c for c in seen if c[1] == Y + 1 and level(c)]
    near = lambda x, z: min(ground_, key=lambda c: (math.dist((c[0], c[2]), (x, z)), c))
    lit = [
        (CX + 5, side(1) + 3),
        (-52, side(1) - 3),
        (-45, side(1) + 3),
        (-37, side(1) - 1),
        (-28, -21),
        (-18, -25),
    ]
    g["fires"] = [move(near(*c)) for c in lit]
    g["letters"] = [move(near(*c)) for c in ((-47, 58), (5, -37), (24, -44))]
    g["ledge"] = [(cx + CX - 5.5, Y + 2, SOUTH - PERIOD * k - STATUES + 0.5) for k in range(TURNS)]
    # the air of the train, and of the last way
    g["biomes"] = [(cx - 40, 91, cx + 104, 112, "kami_train"), (cx + 64, -112, cx + 104, -20, "kami_fuite")]
    g["biomes"] += [(cx - 26, -112, cx + 63, -62, "kami_fuite")]
    g["biomes"] += [(cx - 40, 91, cx + 104, 112, "kami_route", FL + RIDE - 10, 255)]
    # ---------------------------------------------------------------- for the rules
    g["starts"] = [
        (*move(c[:1] + (c[1] + RIDE,) + c[2:]), 90) for c in spread(sorted(ride), 20, (40, FL + 1, TZ))
    ]
    g["wait"], g["look"] = move(WAIT), (180, 20)
    g["bags"] = [(cx + x + 0.5, FL + 1.5, TZ + b + 0.5) for x, b in BAGS]
    g["people"] = [(cx + x + 0.5, FL + 1.5, TZ + b + 0.5, -90 if x % 4 == 1 else 90) for x, b in PEOPLE]
    g["fuses"] = [[(cx + x + 0.5, FL + 1.5, TZ + b + 0.5) for x, b in car_] for car_ in FUSES]
    g["cars"] = [(cx + x, cx + x + LONG) for x in CARS]
    lamps = lambda y: sorted(move(c) for c, b in B.items() if b.startswith(LAMP) and c[1] == FL + 5 + y)
    g["bulbs"], g["ride_bulbs"], g["bulb"] = lamps(0), lamps(RIDE), LAMP
    g["heads"] = [(cx + CARS[0] - 1, FL + 1, TZ + b) for b in (-3, 3)]
    g["cab"] = (cx + CAB, FL + 1, TZ)
    g["desk"] = (cx + CARS[0] + 1.5, FL + 1, TZ + 0.5)
    g["exits"] = [(cx + (OUT if x == CARS[0] else x + 1), FL + 1, TZ - 4) for x in CARS]
    g["dolls"] = {k: [move(c) for c in found] for k, found in dolls.items()}
    g["lost"], g["comes"] = [move(c) for c in lost], [move(c) for c in comes]
    g["altar"], g["hollow"] = move((ALTAR[0], Y + 1, ALTAR[1])), move((HOLLOW[0], Y + 1, HOLLOW[1]))
    print(f"foret: {len(seen)} places to stand, {trees} trees, {len(B)} blocks")


def flee(g, seen, opened):
    """The way back to the train (chapitres.py): what bars it, and where one starts again."""
    cx, on_way = g["x"], lambda z: (round(bend((SOUTH - z) % PERIOD)), Y + 1, z)

    def across(z, high):
        xs = [c[0] for c in seen if c[2] == z and abs(c[0] - CX) < 10]
        return (min(xs) - 1, Y + 1, z, max(xs) + 1, Y + high, z)

    within = lambda b: [
        (x, y, z) for x in range(b[0], b[3] + 1) for y in range(b[1], b[4] + 1) for z in range(b[2], b[5] + 1)
    ]
    curtains, trunks = [across(z, 7) for z in ROOTS], [across(z, 1) for z in TRUNKS]
    hedges = [g["hedges"]["way"], *g["blind"]]
    closed = {(x - cx, y, z): "barrier" for b in hedges for x, y, z in within(b)}
    assert not [c for b in curtains for c in within(b) if opened.get(c) == "mangrove_roots"], (
        "roots of its own"
    )
    assert not [c for b in trunks for c in within(b) if "spruce_log" in opened.get(c, "")], "a log of its own"
    logs = {c: "spruce_log[axis=x]" for b in trunks for c in within(b) if c not in opened}
    start, train_ = on_way(AGAIN[0][0]), (OUT, FL + 1, TZ)
    assert train_ in cells({**opened, **closed, **logs}, start, THROUGH), "the train is out of reach"
    for b, (z, _) in zip(curtains, AGAIN[1:]):
        shut = {c: "barrier" for c in within(b)}
        assert on_way(z) not in cells({**opened, **closed, **shut}, start, THROUGH), "a curtain with a hole"
    place = lambda z: (cx + on_way(z)[0] + 0.5, Y + 1, z + 0.5)
    for z in sum(AGAIN, ()):
        assert on_way(z) in seen, ("the way back", z)
    span = lambda b: (cx + b[0], *b[1:3], cx + b[3], *b[4:])
    g["retour"] = [(place(front), place(back)) for front, back in AGAIN]
    g["rideaux_foret"], g["troncs"] = [span(b) for b in curtains], [span(b) for b in trunks]


def shut_doors():
    """The doors that stay closed while the train is searched: the outside, the driver's."""
    return [((OUT if x == CARS[0] else x + 1), FL + k, TZ - 4) for x in CARS for k in (1, 2)] + [
        (CAB, FL + k, TZ) for k in (1, 2)
    ]


BAGS = ((19, 3), (24, -3), (36, 3), (41, -3), (48, 2), (57, -3), (62, 3), (69, -2))
FUSES = (  # by car, the seats where its fuse may be
    ((23, 3), (27, -3), (16, -3)),
    ((33, -3), (44, 3), (40, -3)),
    ((54, 3), (65, -3), (69, 3)),
)
PEOPLE = ((33, -2), (36, -3), (37, 3), (40, 2), (41, -2), (44, 3), (48, -3))


if __name__ == "__main__":
    foret(dict(x=0))
