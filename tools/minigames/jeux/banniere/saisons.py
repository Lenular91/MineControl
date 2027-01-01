"""Vol de bannière: one valley, two seasons. A fort under red maples faces a fort under the snow, a river between them.

Three ways lead from one to the other: the great bridge in the middle, the ridge to the north with its fallen tree,
the forest to the south with its stones in the water, and the tunnel that starts there and comes out inside the fort.
Only the western half is drawn, in autumn; the eastern one is its reflection, the snow included: nobody is favoured.
"""

import math
import re
from collections import deque

from outils.dessin.batisses import falls
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import (
    AROUND,
    BEAM,
    GARDEN,
    bamboos,
    flag,
    gate,
    haze,
    hipped,
    isle,
    lamp,
    on,
    paste,
    pavilion,
    petals,
    pine,
    post,
    rocks,
    scatter,
    tree,
    waiting_room,
)
from outils.dessin.pagoda import RED, Draw

Y = 100  # the ground: players stand one block higher
WATER = Y - 1
RIDGE = 6  # how high the northern way goes
BACK, FRONT, SIDE = -52, -28, 12  # the walls of the fort
WALK = Y + 4  # the way around, on the walls
KEEP = -43  # where the banner stands, on its terrace
TOP = Y + 3  # the floor of the terrace
SPAWN = (-34, 5)
DEEP = Y - 5  # the floor of the tunnel
LOW = 78
AUTUMN = GARDEN | dict(
    turf=(("grass_block", 0.68), ("podzol", 0.14), ("coarse_dirt", 0.08), ("moss_block", 0.1))
)
STONE = (
    ("stone_bricks", 0.5),
    ("andesite", 0.22),
    ("cracked_stone_bricks", 0.16),
    ("mossy_stone_bricks", 0.12),
)
PATH = (("packed_mud", 0.4), ("gravel", 0.25), ("coarse_dirt", 0.2), ("cobblestone", 0.15))
LOBES = [(-38, 0, 27), (-20, 0, 32), (0, 0, 31), (-20, -16, 20), (-36, -14, 20), (-20, 16, 19), (-36, 14, 19)]


def hill(x, z, _):
    """The ridge to the north, flat on its top; a few bumps in the forest."""
    if z < -13:
        return min(RIDGE, -13 - z) if x > -41 else max(0, min(RIDGE, -13 - z) - (-41 - x))
    return 1 if z > 13 and noise(x + 60, z + 60, 6, 801) > 0.62 and x < -8 else 0


def width(z):
    """Half of the river, there."""
    return 3 + (noise(z + 80, 9, 7, 802) > 0.5)


def river(B, T):
    for (x, z), y in list(T.items()):
        w = width(z)
        if x < -w - 1:
            continue
        shore = x == -w - 1
        for k in range(Y - 3, y + 2):
            B.pop((x, k, z), None)
        B[x, Y - 4, z] = (
            "clay" if hsh(x, z, 803) < 0.5 else "packed_mud"
        )  # nothing under it at the edge: it holds
        B[x, Y - 3, z] = "sand" if hsh(x, z, 804) < 0.5 else "gravel"
        for k in (Y - 2, Y - 1):
            B[x, k, z] = "gravel" if shore else "water"
        T[x, z] = Y - 1


def road(B, T):
    """From the gate to the bridge; a path up to the ridge, one down to the forest."""
    for (x, z), y in T.items():
        if FRONT < x < -7 and abs(z + 0.8 * math.sin(x / 3)) < 2.4 and hsh(x, z, 805) < 0.93:
            B[x, y, z] = pick(hsh(x, z, 806), *PATH)
        way = -19 - 1.5 * math.sin((x + 8) / 9)
        if -38 < x < -5 and abs(z - way) < 1.4 and hsh(x, z, 807) < 0.8:
            B[x, y, z] = pick(hsh(x, z, 808), *PATH)
        bend = -17 + 2 * math.sin(z / 3)
        if 2 < abs(z) < 19 and abs(x - bend) < 1.3 and hsh(x, z, 809) < 0.75:
            B[x, y, z] = pick(hsh(x, z, 810), *PATH)


# ---------------------------------------------------------------------- the fort
def walls(B):
    """Three blocks thick: a parapet, and the way around behind it. Loopholes between the merlons."""
    for x in range(BACK, FRONT + 1):
        for z in range(-SIDE, SIDE + 1):
            k = min(x - BACK, FRONT - x, SIDE - abs(z))
            for y in range(Y + 1, Y + 30):  # nothing of the garden inside
                B.pop((x, y, z), None)
            B[x, Y, z] = pick(hsh(x, z, 811), ("stone_bricks", 0.3), ("polished_andesite", 0.3), ("andesite", 0.25), ("gravel", 0.15))  # fmt: skip
            if k > 2:
                continue
            if x >= FRONT - 2 and abs(z) <= 2:  # the gate
                B[x, Y, z] = "polished_andesite"
                B[x, WALK, z] = f"{BEAM}[axis=z]" if k in (0, 2) else "spruce_planks"
                continue
            for y in range(Y + 1, WALK):
                stone = y < Y + 3
                B[x, y, z] = (
                    pick(hsh(x + y * 5, z - y * 3, 812), *STONE) if stone or k == 1 else "white_concrete"
                )
            B[x, WALK, z] = "stripped_dark_oak_wood" if k == 0 else "spruce_planks"
    around = [(x, z) for x in range(BACK, FRONT + 1) for z in (-SIDE, SIDE)]
    around += [(x, z) for x in (BACK, FRONT) for z in range(-SIDE + 1, SIDE)]
    for x, z in around:
        a = x if abs(z) == SIDE else z
        if a % 4 == 0:  # to shoot over
            B[x, WALK + 1, z] = "deepslate_tile_slab"
        else:
            B[x, WALK + 1, z] = "white_concrete"
            B[x, WALK + 2, z] = "deepslate_tile_slab"


def gatehouse(B):
    """A roof over the gate, a lantern on each side, the colours of the fort."""
    d = Draw()
    for z in (-4, 4):
        for x in (-1, 1):
            for k in range(1, 6):
                d.p(x, WALK + k, z, RED)
    hipped(d, 3, 6, WALK + 5, (0, 0, 1, 2, 4))
    paste(B, d.B, FRONT - 1, 0)
    for s in (-1, 1):
        for y in (Y + 1, Y + 2, Y + 3):
            B[FRONT + 1, y, 3 * s] = RED
        B[FRONT + 1, WALK, 3 * s] = "gold_block"
        for y in (Y + 2, Y + 3, WALK):
            B[FRONT + 1, y, 5 * s] = "@_concrete"
        B[FRONT + 1, WALK + 1, 5 * s] = "dark_oak_slab"
    for z in (-1, 1):
        B[FRONT - 1, Y + 3, z] = "lantern[hanging=true]"


def corners(B):
    """A small watchtower at each corner of the front; its floor is the way around."""
    D = pavilion(WALK, 2, 5, over=1, rise=(0, 1, 2, 4, 6)).B
    for z in (-10, 10):
        for (a, y, c), b in D.items():
            if y > WALK:
                B[FRONT - 2 + a, y, z + c] = b
        for a, c in ((-1, 0), (1, 0), (0, -1), (0, 1)):  # nothing in the way of who walks there
            for k in (1, 2, 3):
                B.pop((FRONT - 2 + a, WALK + k, z + c), None)


def stairs(B):
    """From the yard to the walls, on both sides."""
    for s in (-1, 1):
        for k in range(1, 5):
            x = -40 + k
            for y in range(Y + 1, Y + k):
                B[x, y, 9 * s] = pick(hsh(x, y, 813), *STONE)
            B[x, Y + k, 9 * s] = "stone_brick_stairs[facing=east]"
    for (x, y, z), b in list(B.items()):  # only to the north: the tunnel comes out on the other side
        if z == 9 and -40 < x < -35 and Y < y <= WALK:
            del B[x, y, z]
    for k in range(1, 5):
        for y in range(Y + 1, Y + k):
            B[-36 + k, y, 9] = pick(hsh(k, y, 814), *STONE)
        B[-36 + k, Y + k, 9] = "stone_brick_stairs[facing=east]"


def terrace(B):
    """The banner of the fort, on a terrace of stone with three stairs, under a roof of two storeys."""
    for a in range(-4, 5):
        for c in range(-4, 5):
            for y in range(Y + 1, TOP):
                B[KEEP + a, y, c] = pick(hsh(a + y * 7, c, 815), *STONE)
    paste(B, pavilion(TOP, 4, 6, floor="smooth_stone").B, KEEP, 0)
    top = max(y for (x, y, z) in B if (x, z) == (KEEP, 0))
    paste(B, pavilion(top - 1, 2, 4, rise=(0, 1, 2, 4, 6, 8)).B, KEEP, 0)
    for k in range(3):  # down to the yard
        for a in (-1, 0, 1):
            for y in range(Y + 1, TOP - k):
                B[KEEP + 5 + k, y, a] = B[KEEP - 2 + a, y, 5 + k] = B[KEEP - 2 + a, y, -5 - k] = (
                    "stone_bricks"
                )
            B[KEEP + 5 + k, TOP - k, a] = "stone_brick_stairs[facing=west]"
            B[KEEP - 2 + a, TOP - k, 5 + k] = "stone_brick_stairs[facing=north]"
            B[KEEP - 2 + a, TOP - k, -5 - k] = "stone_brick_stairs[facing=south]"
    for a in range(-2, 3):
        for c in range(-2, 3):
            if math.hypot(a, c) < 2.5:
                B[KEEP + a, TOP, c] = "gold_block" if (a, c) == (0, 0) else "@_concrete"
    for c in (-3, 3):
        B[KEEP - 3, TOP + 1, c] = "ochre_froglight"
        B[KEEP - 3, TOP + 2, c] = "deepslate_tile_slab"


def yard(B):
    """What a garrison leaves around: straw, barrels, a rack, its standards."""
    for x, z, h in ((-32, -8, 2), (-33, -8, 1), (-32, -7, 1), (-48, -8, 2), (-49, -8, 1), (-48, -7, 1)):
        for k in range(1, h + 1):
            B[x, Y + k, z] = "hay_block" if x > -40 else "barrel[facing=up]"
    for x, z in ((-33, 0), (-33, -3)):  # low walls to hide behind, in front of the stairs
        for a in range(2):
            B[x, Y + 1, z + a] = "polished_andesite"
            B[x, Y + 2, z + a] = "deepslate_tile_slab"
    for z in (-6, 6):
        flag(B, -36, Y, z, 1)
    for x, z in ((-37, -4), (-37, 4)):
        lamp(B, x, z, Y)


# ---------------------------------------------------------------------- the three ways, and the one below
def bridge(B):
    """The great bridge: an arch, and a roof in the middle where a golden apple waits."""
    for x in range(-9, 1):
        top = Y + (x > -9) + (x > -7)
        for z in range(-2, 3):
            for y in range(Y + 1, Y + 8):
                B.pop((x, y, z), None)
            B[x, top, z] = "stripped_dark_oak_wood[axis=x]" if abs(z) == 2 else "mangrove_planks" if x % 3 else "spruce_planks"  # fmt: skip
            if x > -7:
                B[x, top - 1, z] = f"{BEAM}[axis=x]" if abs(z) == 2 or x % 4 == 0 else "dark_oak_planks"
        for s in (-3, 3):
            for y in range(Y + 1, Y + 8):
                B.pop((x, y, s), None)
            B[x, top, s] = f"{BEAM}[axis=x]"
            B[x, top + 1, s] = RED if x % 4 == 0 else "dark_oak_fence"
            if x % 4 == 0:
                B[x, top + 2, s] = "lantern"
    for s in (-3, 3):  # its feet in the water
        for x in (-4, 0):
            for y in range(Y - 3, Y + 2):
                B[x, y, s] = "polished_blackstone"
    d = Draw()
    for x in (-4, 4):
        for z in (-3, 3):
            for k in range(1, 6):
                d.p(x, Y + 2 + k, z, RED)
    hipped(d, 6, 5, Y + 7, (0, 0, 1, 2, 4, 6))
    for (x, y, z), b in d.B.items():
        if x <= 0:
            B[x, y, z] = b


def ridge(B, T):
    """The fallen tree over the river, and the footbridge to the walls."""
    for x in range(-9, 1):
        for z in (-21, -20):
            for y in range(Y + RIDGE + 1, Y + RIDGE + 5):
                B.pop((x, y, z), None)
            B[x, Y + RIDGE, z] = "spruce_wood[axis=x]"
        if hsh(x, 1, 816) < 0.4:
            B[x, Y + RIDGE - 1, -20] = "moss_block"
    for z in range(-19, -SIDE + 1):
        y = max(WALK, min(Y + RIDGE, WALK + (-SIDE - z + 1) // 3))
        for x in (-41 + 5, -35):
            for k in range(1, 6):
                B.pop((x, y + k, z), None)
            B[x, y, z] = "spruce_planks" if z % 3 else f"{BEAM}[axis=x]"
        for x in (-37, -34):
            if z > -18 and T.get((x, z), 0) < y:
                B[x, y, z] = "dark_oak_fence" if z % 3 else BEAM
                B[x, y + 1, z] = "dark_oak_fence" if z % 3 else "lantern"
    for x in (-36, -35):  # through the parapet
        for k in range(1, 4):
            B.pop((x, WALK + k, -SIDE), None)


def stones(B):
    """Across the water, to the south."""
    for x, z in ((0, 20), (0, 21), (-2, 20), (-2, 19), (-4, 20)):
        for y in range(Y - 3, Y):
            B[x, y, z] = "mossy_cobblestone" if y < Y - 1 or hsh(x, z, 817) < 0.4 else "andesite"


def tunnel(B):
    """From the forest to the yard: dug under the southern wall."""
    cells = {}  # floor by column
    for z in (20, 21, 22):
        for x in range(-30, -12):
            cells[x, z] = max(DEEP, Y - 1 - (-13 - x)) if x > -18 else DEEP
    for x in (-30, -29, -28):
        for z in range(14, 23):
            cells[x, z] = DEEP
    for z in (14, 15, 16):
        for x in range(-38, -27):
            cells[x, z] = DEEP
    for x in (-38, -37, -36):
        for z in range(8, 17):
            cells[x, z] = DEEP
    for z in (8, 9):
        for x in range(-43, -38):
            cells[x, z] = Y - (x + 43)
    hollow = {(x, y, z) for (x, z), f in cells.items() for y in range(f + 1, f + 4)}
    hollow |= {(x, y, z) for (x, z), f in cells.items() if f > DEEP for y in range(f + 1, Y + 4)}
    for x, z in list(cells):
        for a in (-1, 0, 1):
            for c in (-1, 0, 1):
                for y in range(DEEP - 1, Y):
                    p = (x + a, y, z + c)
                    if p not in hollow:
                        B[p] = pick(hsh(p[0] + y * 3, p[2] - y, 818), *STONE)
    for p in hollow:
        if p[1] <= Y or B.get(p, "").split("[")[0] not in ("stone_brick_stairs",):
            B.pop(p, None)
    for (x, z), f in cells.items():
        if f > DEEP:
            way = "west" if z < 12 else "east"
            B[x, f, z] = f"stone_brick_stairs[facing={way}]"
        elif hsh(x, z, 819) < 0.12:
            B[x, f, z] = "gravel"
    for x, z in ((-22, 21), (-29, 18), (-33, 15), (-37, 11)):  # who carved these lanterns?
        B[x, DEEP + 3, z] = "lantern[hanging=true]"
    frames = [(x, z, "z") for x in (-26, -21) for z in (20, 21, 22)] + [
        (x, z, "z") for x in (-34, -31) for z in (14, 15, 16)
    ]
    for x, z, way in frames:  # props of old wood
        B[x, DEEP + 3, z] = f"{BEAM}[axis={way}]"
    for z in (19, 23):  # an old gate over the way in
        for k in range(1, 5):
            B[-13, Y + k, z] = RED
    for z in range(18, 25):
        B[-13, Y + 5, z] = "polished_blackstone" if z in (18, 24) else f"{RED}[axis=z]"
    B[-13, Y + 4, 21] = "iron_chain"


# ---------------------------------------------------------------------- the garden
def garden(B, T):
    away = {(x, y, z) for x in range(-9, 1) for z in range(-4, 5) for y in range(Y, Y + 14)}
    away |= {(x, y, z) for x in range(BACK - 1, FRONT + 5) for z in range(-14, 15) for y in range(Y, Y + 30)}
    away |= {(x, y, z) for x in range(-40, 1) for z in range(-23, -15) for y in range(Y, Y + RIDGE + 5)}
    height = lambda x, z: T[x, z]
    for x, z, kind, size in (
        (-12, -27, "erable", "moyen"), (-27, -28, "erable", "ancien"), (-43, -21, "erable", "moyen"),
        (-21, 9, "erable", "grand"), (-11, 11, "ginkgo", "moyen"), (-34, 25, "erable", "ancien"),
        (-22, 28, "ginkgo", "moyen"), (-9, 28, "erable", "moyen"), (-45, 20, "ginkgo", "moyen"),
        (-20, -10, "ginkgo", "moyen"),
    ):  # fmt: skip
        if (x, z) in T:
            tree(B, x, z, height(x, z), kind, size, 820, 1, away)
    for x, z in ((-10, -13), (-57, 9), (-57, -8), (-36, -27)):
        if (x, z) in T:
            pine(B, x, z, height(x, z), 8, 821, away)
    for x, z, r in (
        (-13, 6, 1),
        (-23, -6, 1),
        (-12, -7, 1),
        (-24, 6, 1),
        (-9, 16, 1),
        (-26, -24, 1),
        (-15, -22, 0),
    ):
        rocks(B, x, height(x, z) + 1, z, r, 822)
    bamboos(B, [(x, z) for x in range(-27, -5) for z in range(24, 32) if hsh(x, z, 823) < 0.25], Y, 824)
    for x, z in ((-25, -4), (-25, 4), (-10, -4), (-10, 4)):
        lamp(B, x, z, height(x, z))
    for x, z in ((-19, 17), (-30, -17)):
        post(B, x, z, height(x, z))
    gate(B, -19, height(-19, 0) + 1, 0, 4, 6, 1)
    ground = T
    for (x, z), y in ground.items():
        if on(B, x, y, z) and hsh(x, z, 825) < 0.3 and x < -5:
            B[x, y + 1, z] = petals("leaf_litter", x, z)
    scatter(B, ground, 826, ("short_grass", 0.6), ("fern", 0.4), share=0.25)


# ---------------------------------------------------------------------- the other season
SNOW = {
    "grass_block": "snow_block", "moss_block": "snow_block", "podzol": "snow_block", "coarse_dirt": "snow_block",
    "leaf_litter": "snow[layers=1]", "short_grass": "snow[layers=1]", "fern": "snow[layers=1]",
    "ochre_froglight": "pearlescent_froglight", "mossy_stone_bricks": "stone_bricks",
    "mossy_cobblestone": "cobblestone", "dark_oak_wood": "birch_wood", "acacia_leaves": "oak_leaves",
    "mangrove_leaves": "oak_leaves", "hay_block": "barrel", "packed_mud": "calcite",
}  # fmt: skip
ROOF = {"deepslate_tiles": "snow_block", "deepslate_tile_slab": "smooth_quartz_slab"}


def winter(p, b):
    """The same block a season later: snow on the ground and on most of the roofs."""
    name, _, states = b.partition("[")
    if name in ROOF and hsh(p[0] * 3 + p[1], p[2], 827) < 0.78:
        name = ROOF[name]
    if name in SNOW:
        new = SNOW[name]
        if "[" in new or name in ("hay_block", "packed_mud", "mossy_cobblestone"):
            return new
        name = new
        if name == "snow_block":
            states = ""
    return f"{name}[{states}" if states else name


def reflect(p, b):
    b = re.sub(r"facing=(east|west)", lambda m: "facing=" + {"east": "west", "west": "east"}[m[1]], b)
    return (-p[0], p[1], p[2]), b


def bank(B, y):
    """Stone wherever the river, at that height, would run out by itself."""
    for (x, h, z), b in list(B.items()):
        if h == y and b == "water":
            for a, c in AROUND:
                B.setdefault((x + a, y, z + c), "andesite" if hsh(x + a, z + c, 829) < 0.5 else "stone")


def ends(B):
    """The river leaves the valley on both sides, over the edge; mist, and far isles."""
    bank(B, Y - 2)  # only its surface goes over the edge
    for z0 in (-34, 34):
        x, z = falls(B, z0, WATER, LOW + 4)
        for k, (a, y, c, long, wide) in enumerate(
            ((0, LOW + 3, 1, 14, 6), (-9, LOW + 5, 4, 9, 4), (8, LOW + 6, 5, 8, 3))
        ):
            haze(B, x + a, y, z + (c if z > 0 else -c), long, wide, 830 + k)
    bank(B, WATER)
    for k, mist in enumerate(
        ((-50, 82, -34, 12, 4), (50, 84, -33, 12, 4), (-46, 80, 35, 13, 4), (48, 82, 34, 12, 4))
    ):
        haze(B, *mist, 835 + k)


# ---------------------------------------------------------------------- can one walk there?
def standing(B):
    hollow = ("petals", "candle", "light[", "short_grass", "fern", "carpet", "leaf_litter", "snow[")
    empty = lambda p: p not in B or any(x in B[p] for x in hollow)
    floor = lambda p: (
        not empty(p)
        and not any(x in B[p] for x in ("fence", "lantern", "chain", "wall", "leaves", "water", "bamboo["))
    )
    ok = {
        (x, y + 1, z)
        for (x, y, z) in B
        if DEEP <= y < Y + 14 and floor((x, y, z)) and empty((x, y + 1, z)) and empty((x, y + 2, z))
    }
    return ok, empty


def reach(ok, empty, start):
    """How many steps to each place, a block up or five down at a time."""
    seen, todo = {start: 0}, deque([start])
    while todo:
        x, y, z = p = todo.popleft()
        for a, b in AROUND:
            for h in (1, 0, -1, -2, -3, -4, -5):
                q = (x + a, y + h, z + b)
                if q in ok:
                    way = (
                        empty((x, y + 2, z))
                        if h == 1
                        else all(empty((x + a, k, z + b)) for k in range(y + h, y + 2))
                    )
                    if way and q not in seen:
                        seen[q] = seen[p] + 1
                        todo.append(q)
                    break
    return seen


def check(B):
    ok, empty = standing(B)
    home, other = (KEEP, TOP + 1, 0), (-KEEP, TOP + 1, 0)
    walk = reach(ok, empty, home)
    assert other in walk, "no way from one banner to the other"
    for what, p in (
        ("the spawn", (SPAWN[0], Y + 1, SPAWN[1])),
        ("the walls", (-34, WALK + 1, -11)),
        ("the ridge", (-20, Y + RIDGE + 1, -20)),
        ("the fallen tree", (0, Y + RIDGE + 1, -20)),
        ("the tunnel", (-22, DEEP + 1, 21)),
        ("the bridge", (0, Y + 3, 0)),
    ):
        assert p in walk, what
        assert home in reach(ok, empty, p), f"no way back from {what}"
    return walk[other]


def saisons(g):
    D = {}
    whole = {}
    T = isle(whole, LOBES, Y, 18, 800, AUTUMN, hill)
    T = {k: v for k, v in T.items() if k[0] <= 0}
    D.update({p: b for p, b in whole.items() if p[0] <= 0})
    river(D, T)
    road(D, T)
    walls(D)
    garden(D, T)
    walls_ = {p for p in D if BACK <= p[0] <= FRONT and abs(p[2]) <= SIDE and p[1] > Y}
    for p in walls_:
        del D[p]
    walls(D)
    gatehouse(D)
    corners(D)
    terrace(D)
    stairs(D)
    yard(D)
    bridge(D)
    ridge(D, T)
    stones(D)
    tunnel(D)
    B = {}
    for p, b in D.items():
        cane = D.get((p[0], p[1] + 1, p[2]), "").startswith("bamboo[")  # it only grows on soil
        q, c = reflect(p, b if cane else winter((-p[0], p[1], p[2]), b))
        B[q] = c.replace("@", "blue")
    for p, b in D.items():
        B[p] = b.replace("@", "red")
    ends(B)
    seats = waiting_room(B, 0, Y + 22, 52, g["glass"])
    far = check(B)
    cx = g["x"]
    at = lambda x: cx + x
    print("saisons:", len(B), "blocks,", far, "steps from one banner to the other")
    g["wait"] = (cx, Y + 23, 53)
    g["starts"] = [(at(x), y, z, yaw) for x, y, z, yaw in seats]
    g["view"] = (cx + 0.5, Y + 34, 34.5, 180, 45)
    g["low"] = LOW + 6
    g["area"] = (at(-64), LOW, -36, at(64), Y + 26, 36)
    sx, sz = SPAWN
    g["bases"] = [
        dict(spawn=(at(sx) + 0.5, Y + 1, sz + 0.5, -90), flag=(at(KEEP) + 0.5, TOP + 1, 0.5)),
        dict(spawn=(at(-sx) + 0.5, Y + 1, sz + 0.5, 90), flag=(at(-KEEP) + 0.5, TOP + 1, 0.5)),
    ]
    g["apple"] = (cx + 0.5, Y + 3, 0.5)
    g["biomes"] = [(cx - 70, -46, cx - 1, 46, "momiji"), (cx, -46, cx + 70, 46, "yuki")]
    g["duel"] = dict(goal="vole leur bannière et rapporte-la chez toi !", clear=[])
    return {(at(x), y, z): b for (x, y, z), b in B.items() if b != "air"}
