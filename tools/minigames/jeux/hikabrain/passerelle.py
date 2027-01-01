"""Hikabrain: two shrines face to face in the moonlight, and a wall of sandstone to cross on, between two others.

Drawn around (0, 0), the red side to the west; the blue one is the same after half a turn. The bridge is one
straight line, a block wide, through a great ring of cherry wood, and it goes down as a full wall: nobody passes
under it. It is all that players may break, with what they place. Only its middle stays, a stone that glows.
"""

import math

from outils.dessin.bruit import hsh, pick
from outils.dessin.decor import (
    BEAM,
    GARDEN,
    gate,
    hanging,
    isle,
    lamp,
    on,
    paste,
    pavilion,
    petals,
    post,
    ring,
    rocks,
    scatter,
    spin,
    tree,
    waiting_room,
)
from outils.dessin.pagoda import RED

Y = 99  # ground: players stand one block higher
SIDE = 29  # from the middle to the heart of a shrine
EDGE = 16  # where the path begins
BED = 26  # from the middle, foot of the bed
TERRACE = 103  # floor of the room where players appear
WALL, LONG = 7, 21  # the walls: from the bridge, and from the middle to their ends
LOW = 88
HIGH = Y + 6  # nothing is built above
MIDDLE = "crying_obsidian"
MOON = dict(
    GARDEN,
    turf=(("grass_block", 0.55), ("moss_block", 0.45)),
    rock=(("deepslate", 0.35), ("tuff", 0.3), ("andesite", 0.2), ("polished_tuff", 0.15)),
)


def path():
    """What can be broken: one straight line, but for the mark in its middle."""
    return {(x, Y, 0): "sandstone" for x in range(-EDGE, EDGE + 1) if x}


def shrine():
    """One side, around its heart: the front looks to the east."""
    B = {}

    def hill(x, z, t):
        back = max(0, -x - 5) * 0.25 + max(0, abs(z) - 8) * 0.35
        return round(min(3, back) * min(1, t * 3))

    T = isle(B, ((0, 0, 13), (-6, 7, 9), (-7, -7, 9)), Y, 24, 311, MOON, hill)
    # the terrace: dressed stone, a room under a curved roof
    for x in range(-14, -4):
        for z in range(-6, 7):
            for y in range(Y + 1, TERRACE + 1):
                edge = x in (-14, -5) or abs(z) == 6
                B[x, y, z] = (
                    "polished_andesite"
                    if y == TERRACE and edge
                    else pick(
                        hsh(x * 3 + y, z + y * 5, 312),
                        ("stone_bricks", 0.62),
                        ("mossy_stone_bricks", 0.2),
                        ("andesite", 0.18),
                    )
                )
            for y in range(TERRACE + 1, TERRACE + 14):
                B.pop((x, y, z), None)
    room = pavilion(TERRACE, 4, 5, over=3, floor="bamboo_mosaic")
    paste(B, room.B, -10, 0)
    for x in range(-13, -6):  # tatami
        for z in range(-3, 4):
            B[x, TERRACE, z] = "bamboo_mosaic" if (x + z) % 3 else "stripped_bamboo_block[axis=x]"
    for z in range(-3, 4):  # back wall, with a round window on the garden
        for y in range(TERRACE + 1, TERRACE + 5):
            hole = math.hypot(z, y - TERRACE - 2.5) < 1.7
            B[-14, y, z] = "@_stained_glass_pane" if hole else "stripped_birch_wood" if abs(z) < 3 else BEAM
    for z in (-2, 2):
        B[-13, TERRACE + 1, z] = "decorated_pot"
        B[-13, TERRACE + 4, z] = "lantern[hanging=true]"
    B[-10, TERRACE + 4, 0] = "ochre_froglight"
    for z in (-6, 6):  # rails
        for x in range(-14, -4):
            B[x, TERRACE + 1, z] = "mangrove_fence" if x % 3 else RED
    for z in (-5, 5):
        B[-5, TERRACE + 1, z] = RED
        B[-5, TERRACE + 2, z] = "lantern"
    # wide steps down to the bed
    for k in range(4):
        for z in range(-4, 5):
            for y in range(Y + 1, TERRACE - k):
                B[-4 + k, y, z] = "stone_bricks"
            B[-4 + k, TERRACE - k, z] = (
                "polished_andesite" if abs(z) == 4 else "stone_brick_stairs[facing=west]"
            )
        for z in (-4, 4):
            B[-4 + k, TERRACE - k + 1, z] = "polished_andesite_slab"
    # the paved way, the dais of the bed, a gate where the path begins
    for x in range(0, 14):
        for z in range(-2, 3):
            if (x, Y, z) in B:
                B[x, Y, z] = pick(
                    hsh(x, z, 313),
                    ("polished_andesite", 0.45),
                    ("stone_bricks", 0.35),
                    ("mossy_stone_bricks", 0.2),
                )
    for x in range(0, 7):
        for z in range(-3, 4):
            edge = x in (0, 6) or abs(z) == 3
            B[x, Y, z] = (
                "stripped_dark_oak_wood" if edge else "@_concrete" if (x + z) % 2 else "polished_blackstone"
            )
    for x, z in ((0, -3), (0, 3), (6, -3), (6, 3)):
        B[x, Y + 1, z] = "polished_blackstone"
        B[x, Y + 2, z] = "candle[candles=4,lit=true]"
    gate(B, 10, Y + 1, 0, 4, 7, 1)
    for x, z in ((12, 6), (12, -6), (2, 8), (2, -8)):
        if on(B, x, T.get((x, z), 0), z):
            lamp(B, x, z, T[x, z])
    # trees, stones, flowers
    keep = {(x, y, z) for x in range(-4, 17) for y in range(Y + 1, Y + 9) for z in range(-4, 5)}
    keep |= {(x, y, z) for x in range(-14, -4) for y in range(TERRACE + 1, TERRACE + 6) for z in range(-6, 7)}
    tree(B, -5, 11, T[-5, 11], "cerisier", "grand", 1, 2, keep)
    tree(B, -7, -11, T[-7, -11], "cerisier", "ancien", 2, 2, keep)
    tree(B, 6, -9, T[6, -9], "cerisier", "penche", 3, 1, keep)
    for x, z, r in ((7, 9, 1), (-1, 12, 1), (0, -12, 2)):
        if (x, z) in T:
            rocks(B, x, T[x, z] + 1, z, r, 314)
    scatter(
        B, T, 315, ("short_grass", 0.5), ("fern", 0.2), ("allium", 0.15), ("firefly_bush", 0.15), share=0.22
    )
    for (x, z), y in T.items():
        if on(B, x, y, z) and hsh(x, z, 316) < 0.35:
            B[x, y + 1, z] = petals("pink_petals", x, z)
    return B


def great_ring(B):
    """The path goes through it; wound with blossoms on one side."""
    W = {}
    for x in (-1, 0, 1):
        for a, b in ring(12.4 if x else 12.9, 0.8 if x else 1.1):
            W[x, Y + 3 + b, a] = 1
    for x, y, z in W:
        ang = math.atan2(y - Y - 3, z)
        lit = x == 0 and int((ang + math.pi) * 13 / math.pi) % 4 == 0
        B[x, y, z] = "pearlescent_froglight" if lit else "cherry_wood" if x else "stripped_cherry_wood"
    for x, y, z in W:
        ang = math.degrees(math.atan2(y - Y - 3, z))
        share = 0.5 if 20 < ang < 150 else 0.12 if ang > 150 or ang < -140 else 0
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for c in (-1, 0, 1):
                    k = (x + a * 2, y + b, z + c)
                    if hsh(k[0] * 7 + k[1] * 3, k[2] + k[1] * 11, 320) < share * 0.45 and k[1] > Y + 8:
                        B.setdefault(k, "cherry_leaves[persistent=true]")
    hanging(B, {k: 1 for k in W if k[1] > Y + 10}, 0, 0, Y + 9, 3)


def walls(B):
    """On both sides of the bridge, from a shrine to the other: paper below, glass above for those who watch. Too high
    to be jumped over from the last block that can be placed."""
    for x in range(-LONG, LONG + 1):
        post = x % 7 == 0
        for z in (-WALL, WALL):
            for h in range(LOW - Y, 10):
                if post:
                    block = (
                        "pearlescent_froglight" if h == 4 else "polished_blackstone" if h == LOW - Y else RED
                    )
                elif h in (LOW - Y, -4, 2, 8):
                    block = BEAM + "[axis=x]"
                elif h == 9:
                    block = "deepslate_tiles"
                elif h > 2:
                    block = "white_stained_glass"
                else:
                    block = "smooth_quartz"
                B[x, Y + h, z] = block
            for side in (-1, 1):  # a narrow roof along the top
                B[x, Y + 9, z + side] = "deepslate_tile_slab"


def islet(B, x, z, y, r, s, kind):
    """Out of reach, to give depth to the sky."""
    T = isle(B, ((x, z, r), (x + r // 2, z - r // 3, max(2, r - 2))), y, 12, s, MOON)
    if kind == "arbre":
        tree(B, x, z, y, "cerisier", "moyen", s, 1)
    elif kind == "torii":
        gate(B, x, y + 1, z, 2, 5, s % 2)
    else:
        post(B, x, z, y)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, s) < 0.4:
            B[a, h + 1, c] = petals("pink_petals", a, c)


def passerelle(g):
    B = {}
    side = shrine()
    paste(B, side, -SIDE, 0, "red")
    paste(B, spin(side, 2), SIDE, 0, "blue")
    great_ring(B)
    walls(B)
    for spec in (
        (-14, -31, Y + 6, 5, 331, "arbre"),
        (17, -36, Y - 5, 6, 332, "torii"),
        (-2, -44, Y + 14, 4, 333, "lampe"),
        (36, -28, Y + 9, 4, 334, "arbre"),
        (-38, -30, Y - 3, 4, 335, "lampe"),
        (-30, 30, Y - 4, 5, 336, "torii"),
        (31, 31, Y + 3, 5, 337, "arbre"),
    ):
        islet(B, *spec)
    seats = waiting_room(B, 0, Y + 10, 34, g["glass"])
    for x in range(-EDGE + 2, EDGE - 1):  # the foot of the ring: who falls between the walls is lost
        for z in range(1 - WALL, WALL):
            for y in range(LOW - 12, Y):
                B.pop((x, y, z), None)
    bridge = path()
    for x in range(-LONG, LONG + 1):  # down to where one is lost, up to the rock of both shrines
        bridge |= {(x, y, 0): "sandstone" for y in range(LOW, Y) if (x, y, 0) not in B}
    for k in bridge:
        B.pop(k, None)
    B[0, Y, 0] = MIDDLE
    cx = g["x"]
    at = lambda x: cx + x
    for side, dye, facing in ((-1, "red", "west"), (1, "blue", "east")):  # its foot towards the enemy
        for part, x in (("foot", BED), ("head", BED + 1)):
            B[side * x, Y + 1, 0] = f"{dye}_bed[part={part},facing={facing}]"
    g["bridge"] = {(at(x), y, z): b for (x, y, z), b in bridge.items()}
    g["wait"] = (cx, Y + 11, 35)
    g["starts"] = [(at(x), y, z, yaw) for x, y, z, yaw in seats]
    g["span"] = (-60, 150)
    g["view"] = (cx + 0.5, Y + 14, 21.5, 180, 32)
    g["low"] = LOW
    g["area"] = (at(-46), LOW, -17, at(46), HIGH, 17)
    g["bases"] = [
        dict(
            spawn=(at(-SIDE - 9) + 0.5, TERRACE + 1, 0.5, -90),
            bed=((at(-BED), Y + 1, 0), (at(-BED - 1), Y + 1, 0), "west"),
            gate=(at(-SIDE - 5), TERRACE + 1, -4, at(-SIDE - 5), TERRACE + 3, 4),
        ),
        dict(
            spawn=(at(SIDE + 9) + 0.5, TERRACE + 1, 0.5, 90),
            bed=((at(BED), Y + 1, 0), (at(BED + 1), Y + 1, 0), "east"),
            gate=(at(SIDE + 5), TERRACE + 1, -4, at(SIDE + 5), TERRACE + 3, 4),
        ),
    ]
    g["duel"] = dict(
        goal="touche le lit adverse !",
        clear=[  # nothing is built on the beds or in the rooms
            box
            for s in (-1, 1)
            for box in (
                (min(at(s * 23), at(s * 29)), Y + 1, -3, max(at(s * 23), at(s * 29)), Y + 4, 3),
                (min(at(s * 33), at(s * 43)), TERRACE + 1, -5, max(at(s * 33), at(s * 43)), TERRACE + 5, 5),
                # nor behind the walls, where one would go round everybody
                (
                    at(-LONG),
                    LOW,
                    min(s * (WALL + 1), s * (WALL + 3)),
                    at(LONG),
                    HIGH,
                    max(s * (WALL + 1), s * (WALL + 3)),
                ),
            )
        ],
    )
    return {(at(x), y, z): b for (x, y, z), b in B.items()}
