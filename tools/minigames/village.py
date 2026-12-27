"""Hide and Seek: a Japanese village where players turn into its objects, drawn around (0, 0).

``check`` stops the build when a room cannot be reached, a corner is too dark, an object is too rare, or a
player could leave the village.
"""

import math
from collections import Counter, deque

from arenas import hsh, noise, pick
from hub import bed, rock, teahouse
from jump import cherry, gate, lodge, round_cells
from pagoda import RED, Draw, turn

Y = 84  # ground
EDGE = 43  # invisible wall
TERRACE = 3
ROOM = (0, 68, 0)  # where seekers wait, inside the rock
WAIT = (0, Y + 22, 57)  # the lodge of the Jump
# What a player can turn into. Nothing that opens or reacts to a click: it would give the real ones away.
# Nothing that needs earth below either: it would vanish on a floor.
PROPS = [
    ("hay_block", "une botte de paille"),
    ("bookshelf", "une bibliothèque"),
    ("composter", "un bac à compost"),
    ("cauldron", "un chaudron"),
    ("melon", "une pastèque"),
    ("pumpkin", "une citrouille"),
    ("jack_o_lantern", "une citrouille lumineuse"),
    ("lantern", "une lanterne"),
    ("shroomlight", "un lampion"),
    ("cherry_leaves[persistent=true]", "un buisson de cerisier"),
    ("flowering_azalea_leaves[persistent=true]", "un buisson d'azalée"),
    ("bee_nest", "une ruche"),
    ("dried_kelp_block", "un ballot d'algues"),
    ("cherry_log", "un rondin de cerisier"),
    ("chiseled_stone_bricks", "une pierre sculptée"),
    ("white_wool", "un ballot de laine"),
    ("bamboo_block", "un fagot de bambou"),
    ("red_wool", "un coussin rouge"),
]
(
    HAY,
    BOOK,
    COMP,
    CAUL,
    MEL,
    PUMP,
    JACK,
    LANT,
    LAMPION,
    BUSH,
    AZAL,
    BEE,
    KELP,
    LOG,
    STONE,
    WOOL,
    BAMB,
    CUSH,
) = (p[0] for p in PROPS)
# Blocks that react to a click, and what stands in their place
REACTS = {
    "barrel": BOOK,
    "decorated_pot": LANT,
    "brewing_stand": LANT,
    "candle": None,
    "flower_pot": AZAL,
    "potted": AZAL,
    "_shelf": None,
    "trapdoor": "dark_oak_fence",
}
OPEN = (  # walked through, and seen through by a search
    "light[",
    "short_grass",
    "fern",
    "pink_petals",
    "moss_carpet",
    "carpet",
    "ladder",
    "tulip",
    "allium",
    "bluet",
    "lily_of",
    "water",
    "poppy",
    "dead_bush",
    "pale_hanging_moss",
)
CLEAR = (*OPEN, "glass", "leaves", "azalea", "fence", "lantern", "slab", "stairs", "wall", "chain", "bamboo[")
CLEAR += ("cauldron", "composter", "barrier", "campfire", "ladder")
SHINE = {
    "lantern": 15,
    "shroomlight": 15,
    "ochre_froglight": 15,
    "pearlescent_froglight": 15,
    "jack_o_lantern": 15,
    "campfire": 15,
    "sea_lantern": 15,
    "soul_lantern": 10,
    "crying_obsidian": 10,
}


def far(x, z):
    return 0.55 * max(abs(x), abs(z)) + 0.45 * math.hypot(x, z)


def river(x):
    return 23 + 2 * math.sin(x / 9)


def wet(x, z):
    return abs(z - river(x)) < 2.6 and far(x, z) < EDGE - 0.5


def terrace(x, z):
    return abs(x) <= 20 and -40 <= z <= -18


def height(x, z):
    if terrace(x, z):
        return Y + TERRACE
    d = far(x, z)
    return Y if d < 37.5 else Y + int((d - 37.5) * 0.9 + 2.5 * noise(x + 70, z + 70, 6, 3))


def land(B):
    for x in range(-52, 53):
        for z in range(-52, 53):
            d = far(x, z)
            lim = 47 + 4 * noise(x + 60, z + 60, 7, 1)
            if d > lim:
                continue
            top = height(x, z)
            low = Y - 3 - int(17 * (1 - d / lim) ** 0.6 * (0.6 + 0.6 * noise(x + 90, z + 90, 8, 2)))
            if max(abs(x), abs(z)) < 8:
                low = min(low, ROOM[1] - 4)
            for y in range(low, top + 1):
                B[x, y, z] = (
                    ("moss_block" if noise(x + 40, z + 40, 5, 4) > 0.55 else "grass_block")
                    if y == top
                    else "dirt"
                    if y > top - 3
                    else pick(hsh(x + y * 3, z - y, 5), ("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2))
                )
            if wet(x, z):
                for y in range(Y + 1, top + 1):
                    B.pop((x, y, z), None)
                B[x, Y - 2, z] = "gravel" if hsh(x, z, 6) < 0.5 else "sand"
                B[x, Y - 1, z] = B[x, Y, z] = "water"
            elif top == Y and any(wet(x + a, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                B[x, Y, z] = "mossy_cobblestone" if hsh(x, z, 7) < 0.5 else "moss_block"
            if EDGE <= d < EDGE + 1.8:
                for y in range(max(top, Y) + 1, Y + 30):
                    B[x, y, z] = "barrier"
    for x in range(-20, 21):  # retaining wall
        for z in range(-40, -17):
            if (abs(x) == 20 or z == -18) and far(x, z) < EDGE:
                for y in range(Y + 1, Y + TERRACE + 1):
                    B[x, y, z] = "stone_bricks" if hsh(x + y, z, 8) < 0.7 else "mossy_stone_bricks"


def paving(x, z):
    return pick(
        hsh(x, z, 9),
        ("polished_andesite", 0.35),
        ("andesite", 0.3),
        ("stone_bricks", 0.25),
        ("mossy_stone_bricks", 0.1),
    )


def streets(B):
    for x in range(-37, 38):
        for z in range(-18, 38):
            r = math.hypot(x, z - 4)
            wave = noise(x + 20, z + 20, 4, 10)
            if (
                abs(x) <= 2.4 + wave
                or r < 9.5
                or abs(z - 4) <= 1.6 + wave
                or (z > 28 and abs(z - 31.5) <= 0.8 + wave and abs(x) < 34)
            ) and B.get((x, Y, z)) in ("grass_block", "moss_block", "mossy_cobblestone"):
                B[x, Y, z] = paving(x, z)
    for k in range(TERRACE):  # stairs to the temple, and one on each side of the terrace
        for x in range(-4, 5):
            z = -15 - k
            for y in range(Y + 1, Y + 1 + k):
                B[x, y, z] = "stone_bricks"
            B[x, Y + 1 + k, z] = "stone_bricks" if abs(x) == 4 else "stone_brick_stairs[facing=north]"
        for s in (-1, 1):
            for z in (-27, -26, -25):
                x = s * (23 - k)
                for y in range(Y + 1, Y + 1 + k):
                    B[x, y, z] = "stone_bricks"
                B[x, Y + 1 + k, z] = f"stone_brick_stairs[facing={'west' if s > 0 else 'east'}]"
    for s in (-1, 1):
        for y in range(Y + 1, Y + 6):  # no hill in front of the side stairs
            for x in range(21, 28):
                for z in range(-28, -23):
                    if y > Y + 1 + 22 - x or x > 23:
                        B.pop((s * x, y, z), None)
    for x in range(-19, 20):
        for z in range(-39, -18):
            if (x, Y + TERRACE, z) in B and (abs(x) <= 2 or abs(z + 28) <= 1):
                B[x, Y + TERRACE, z] = paving(x, z)


def bridge(B, cx, w):
    """An arched bridge over the river, along z."""
    m = round(river(cx))
    for z in range(m - 5, m + 6):
        t = abs(z - m)
        up = 1 if t >= 4 else 2
        for x in range(cx - w - 1, cx + w + 2):
            rail = abs(x - cx) == w + 1
            for y in range(Y + 1, Y + 7):
                B.pop((x, y, z), None)
            if t == 5:
                B[x, Y + 1, z] = (
                    "polished_blackstone"
                    if rail
                    else f"dark_oak_stairs[facing={'north' if z > m else 'south'}]"
                )
            elif t == 4 and not rail:
                B[x, Y + 1, z] = "dark_oak_planks"
                B[x, Y + 2, z] = f"dark_oak_stairs[facing={'north' if z > m else 'south'}]"
            else:
                B[x, Y + up, z] = "dark_oak_planks" if (z + x) % 5 else "stripped_dark_oak_wood"
            if rail and t < 5:
                B[x, Y + 2, z] = RED
                B[x, Y + 3, z] = "mangrove_fence"
                if t in (0, 4):
                    B[x, Y + 3, z] = RED
                    B[x, Y + 4, z] = "ochre_froglight" if t else "polished_blackstone_slab"


def lamp(B, x, z, y):
    """Stone lantern."""
    if (x, y + 1, z) in B and not B[x, y + 1, z].startswith(OPEN):
        return
    B[x, y + 1, z] = "polished_andesite"
    B[x, y + 2, z] = "andesite_wall"
    B[x, y + 3, z] = "ochre_froglight"
    B[x, y + 4, z] = "deepslate_tile_slab"


def spin(B, n):
    """The same drawing after ``n`` quarter turns."""
    out = {}
    for (x, y, z), b in B.items():
        for _ in range(n):
            x, z = -z, x
        out[x, y, z] = turn(b, n)
    return out


CURVE = (0, 0, 1, 2, 4, 6, 8, 10, 12, 14)


def gable(d, hw, hd, base, tile):
    """Curved two sided roof, its ridge along x, closed at both ends."""
    R = hd + 2
    for z in range(-R, R + 1):
        k = R - abs(z)
        S = base * 2 + 2 + CURVE[k]
        full = (S - 1) // 2 - 1 if S % 2 else S // 2 - 1
        for x in range(-hw - 2, hw + 3):
            tip = abs(x) == hw + 2
            if S % 2:
                d.p(x, full + 1, z, tile[1])
            d.p(x, full, z, "polished_blackstone" if tip else tile[0])
            if k:
                d.p(x, full - 1, z, "dark_oak_planks" if x % 3 else "stripped_dark_oak_wood")
        for s in (-1, 1):  # gable ends
            if abs(z) <= hd:
                for y in range(base, full - 1):
                    beam = z == 0 or y == base
                    d.p(s * hw, y, z, "stripped_dark_oak_log" if beam else "calcite")
        if k == R:
            for x in range(-hw - 2, hw + 3):
                d.p(x, full + 1, z, "polished_blackstone_slab" if abs(x) < hw + 1 else "polished_blackstone")
            for s in (-1, 1):
                d.p(s * (hw + 2), full + 2, z, "polished_blackstone_wall")


def house(hw, hd, up, theme, seed, tile=("deepslate_tiles", "deepslate_tile_slab"), wall="calcite"):
    """A house whose door faces south. ``up``: 0 no floor above, 1 a loft, 2 a whole floor."""
    d = Draw()
    F = Y + 1
    base = F + (5, 6, 8)[up]
    for x in range(-hw - 1, hw + 2):
        for z in range(-hd - 1, hd + 2):
            rim = abs(x) == hw + 1 or abs(z) == hd + 1
            d.p(x, F - 1, z, "stone_bricks")
            d.p(
                x,
                F,
                z,
                "dark_oak_slab[type=top]"
                if rim
                else "bamboo_mosaic"
                if (x + z) % 4
                else "stripped_bamboo_block[axis=x]",
            )
            for y in range(F + 1, base + 1):
                d.p(x, y, z, None)
    for x in range(-hw, hw + 1):
        for z in range(-hd, hd + 1):
            if abs(x) < hw and abs(z) < hd:
                continue
            a = z if abs(x) == hw else x
            side = hd if abs(x) == hw else hw
            post = abs(a) == side or a % 4 == 0 and abs(a) < side - 1
            for y in range(F + 1, base + 1):
                k = (y - F - 1) % 5 if up == 2 else y - F - 1
                d.p(
                    x,
                    y,
                    z,
                    (RED if abs(a) == side else "stripped_dark_oak_log")
                    if post
                    else "stripped_dark_oak_log[axis=%s]" % ("z" if abs(x) == hw else "x")
                    if y == base or k == 4
                    else "dark_oak_planks"
                    if k == 0
                    else "white_stained_glass"
                    if k in (1, 2) and a % 4 == 2
                    else wall,
                )
    for x in (-1, 0, 1):  # door, with its curtain and step
        for y in range(F + 1, F + 4):
            d.p(x, y, hd, None)
        d.p(x, F + 4, hd, "stripped_dark_oak_log[axis=x]")
        d.p(x, F, hd + 1, "dark_oak_planks")
        d.p(x, F, hd + 2, "stone_brick_stairs[facing=north]")
        d.p(x, F + 4, hd + 1, "red_wall_banner[facing=south]")
    for s in (-1, 1):
        d.p(s * 2, F + 5, hd + 1, "stripped_dark_oak_log[axis=z]")
        d.p(s * 2, F + 4, hd + 1, "lantern[hanging=true]")
    if up:  # floor above, ladder against the left wall
        top = F + 5
        for x in range(-hw + 1, hw):
            for z in range(-hd + 1, hd):
                d.p(x, top, z, "spruce_planks" if x % 3 else "stripped_spruce_log[axis=z]")
        for y in range(F + 1, top + 1):
            d.p(-hw + 1, y, -1, "ladder[facing=east]")
    gable(d, hw, hd, base, tile)
    if up == 1:  # light and a way to look out of the loft
        for s in (-1, 1):
            d.p(s * hw, base + 1, 1, "white_stained_glass")
            d.p(s * hw, base + 1, -1, "white_stained_glass")
    for x in (-hw // 2, hw // 2):
        for f, h in [(F, 5)] + ([(F + 5, base - F - 4)] if up == 2 else []):
            d.p(x, f + min(h, 5) - 1, 0, "lantern[hanging=true]")
            if not d.has(x, f + min(h, 5), 0):
                d.p(x, f + min(h, 5), 0, "stripped_dark_oak_log[axis=z]")
    furnish(d, hw, hd, F, theme, seed)
    if up:
        furnish(d, hw, hd if up == 2 else 3, F + 5, theme[::-1], seed + 5, True)
    return d.B


def furnish(d, hw, hd, F, theme, seed, above=False):
    """Objects of the house along its walls, some of them stacked; the middle stays free."""
    for x in range(-hw + 1, hw):
        for z in range(-hd + 1, hd):
            side = abs(x) == hw - 1 or abs(z) == hd - 1
            if not side or abs(x) <= 2 and z > 0 and not above or x < -hw + 3 and abs(z + 1) < 2:
                continue
            r = hsh(x + seed * 13, z - seed * 7, 21)
            if r < 0.5 and not d.has(x, F + 1, z) and (not above or not d.has(x, F + 2, z)):
                b = theme[int(r * 2 * len(theme))]
                d.p(x, F + 1, z, b)
                full = b not in (LANT, AZAL, CAUL, COMP)
                if full and hsh(x, z, seed) < 0.35 and not d.has(x, F + 2, z) and not above:
                    d.p(x, F + 2, z, b if hsh(z, x, seed) < 0.7 else LANT)


def middle(d, kind):
    """What makes each house different, in its middle (floor at Y + 1)."""
    F = Y + 2
    if kind == "livres":
        for x in (-3, 3):
            for z in (-2, -1, 1, 2):
                for y in (F, F + 1):
                    d[x, y, z] = BOOK
        d[0, F, -1] = "spruce_slab[type=top]"
        d[-1, F, -1] = d[1, F, -1] = CUSH
    elif kind == "auberge":
        for x in (-3, 0, 3):
            for z in (-1, 0):
                d[x, F, z] = "spruce_slab[type=top]"
            for z in (-2, 1):
                d[x, F, z] = CUSH if x else WOOL
    elif kind == "bains":
        for x in range(-3, 4):
            for z in range(-2, 2):
                rim = abs(x) == 3 or z in (-2, 1)
                d[x, F - 1, z] = "polished_andesite" if rim else "water"
                d[x, F - 2, z] = "polished_andesite"
                if rim and (x, z) in ((-3, -2), (3, -2), (-3, 1), (3, 1)):
                    d[x, F, z] = STONE
    elif kind == "grange":
        for x, z, h in ((-3, 0, 2), (-2, 0, 1), (-3, 1, 1), (3, -1, 3), (3, 0, 2), (2, -1, 1), (3, 1, 1)):
            for y in range(h):
                d[x, F + y, z] = HAY
    elif kind == "forge":
        for x in (-1, 0, 1):
            d[x, F, -2] = "polished_blackstone" if x else "campfire"
            d[x, F, -3] = "polished_blackstone"
            d[x, F + 1, -3] = "polished_blackstone"
        d[2, F, -1] = d[-2, F, -1] = CAUL
    elif kind == "lampions":
        for x, z in ((-3, -1), (3, 1), (3, -1), (-3, 1)):
            d[x, F, z] = LAMPION
            d[x, F + 1, z] = LANT
        d[0, F, -1] = JACK
    elif kind == "tisserand":
        for x in (-3, -2, 2, 3):
            for y in range(1 + (abs(x) == 3)):
                d[x, F + y, 0] = WOOL if x < 0 else CUSH
    else:
        d[0, F, -1] = d[1, F, -1] = "spruce_slab[type=top]"
        d[-1, F, -1] = d[2, F, -1] = CUSH


MUD = ("mud_bricks", "mud_brick_slab")
HOUSES = [  # x, z, quarter turns, half width, half depth, floor above, middle, objects along the walls
    (-15, -8, 0, 6, 5, 1, "livres", (BOOK, BOOK, LANT, LOG, CUSH)),
    (16, -9, 0, 7, 5, 2, "auberge", (CAUL, KELP, WOOL, CUSH, LANT, BOOK)),
    (-31, -7, 0, 5, 5, 0, "forge", (LOG, CAUL, STONE, COMP, LANT)),
    (32, -7, 0, 5, 5, 1, "maison", (WOOL, BOOK, AZAL, CUSH, BAMB)),
    (-16, 13, 2, 6, 4, 0, "lampions", (LAMPION, LANT, JACK, LOG)),
    (16, 14, 2, 6, 5, 1, "tisserand", (WOOL, CUSH, WOOL, CUSH, BAMB)),
    (-31, 14, 2, 5, 5, 1, "grange", (HAY, HAY, COMP, PUMP, BEE, MEL)),
    (31, 14, 2, 6, 4, 0, "bains", (BAMB, KELP, STONE, AZAL, CAUL)),
]


INSIDE = set()  # the air of the houses: no tree grows there


def houses(B):
    for i, (x, z, n, hw, hd, up, kind, theme) in enumerate(HOUSES):
        tile = MUD if kind in ("grange", "forge") else ("deepslate_tiles", "deepslate_tile_slab")
        H = house(hw, hd, up, theme, i, tile, "mushroom_stem" if i % 3 == 1 else "calcite")
        middle(H, kind)
        for (a, y, b), k in spin(H, n).items():
            B[x + a, y, z + b] = k
        for a in range(-hw, hw + 1):
            for b in range(-hd, hd + 1):
                for y in range(Y + 2, Y + 17):
                    if (x + a, y, z + b) not in B:
                        INSIDE.add((x + a, y, z + b))


def temple(B):
    T = {(x, Y + TERRACE, z): "stone" for x in range(-9, 10) for z in range(-9, 10)}
    teahouse(T, 0, 0)
    for (x, y, z), b in T.items():
        if y != Y + TERRACE:
            B[x, y - 100 + Y + TERRACE, z - 29] = b
    y = Y + TERRACE + 1
    for x in range(-6, 7):
        for z in range(-35, -22):
            for k in range(1, 9):
                if (x, y + k, z) not in B:
                    INSIDE.add((x, y + k, z))
    for s in (-1, 1):
        for z in (-19, -21):
            B[s * 5, y, z] = "polished_blackstone"
            B[s * 5, y + 1, z] = STONE
        for x, z in ((13, -22), (13, -34), (17, -30), (16, -20)):
            B[s * x, y, z] = STONE
        lamp(B, s * 12, -20, y - 1)
        lamp(B, s * 12, -36, y - 1)
        lamp(B, s * 17, -25, y - 1)


def bamboo(B):
    for x in range(-40, -21):
        for z in range(-39, -17):
            y = height(x, z)
            if terrace(x, z) or far(x, z) > EDGE - 1 or B.get((x, y + 1, z)):
                continue
            if B.get((x, y, z)) not in ("grass_block", "moss_block"):
                continue
            trail = abs(x + 30 - 4 * math.sin(z / 4)) < 1.6 or abs(z + 26) < 1.6
            if trail:
                B[x, y, z] = "podzol" if hsh(x, z, 30) < 0.7 else "coarse_dirt"
            elif hsh(x, z, 31) < 0.34:
                B[x, y, z] = "podzol"
                top = 7 + int(6 * hsh(x, z, 32))
                for k in range(1, top + 1):
                    leaf = "large" if k > top - 2 else "small" if k > top - 4 else "none"
                    B[x, y + k, z] = f"bamboo[leaves={leaf}]"
            elif hsh(x, z, 33) < 0.13:
                for k in range(1 + (hsh(z, x, 33) < 0.4)):
                    B[x, y + 1 + k, z] = BAMB


def garden(B):
    """Raked sand, rocks and bushes."""
    for x in range(22, 40):
        for z in range(-38, -17):
            d = math.hypot((x - 30) / 1.0, (z + 27) / 1.1)
            if d > 9 or far(x, z) > EDGE - 1:
                continue
            for y in range(Y + 1, height(x, z) + 1):
                B.pop((x, y, z), None)
            ring = min(math.hypot(x - a, z - b) for a, b in ((27, -24), (33, -30), (27, -32)))
            B[x, Y, z] = (
                "stripped_dark_oak_wood" if d > 8.2 else "smooth_sandstone" if int(ring) % 2 else "sandstone"
            )
            B[x, Y - 1, z] = "stone"
    rock(B, 27, Y + 1, -24, 1, 1)
    rock(B, 33, Y + 1, -30, 2, 2)
    rock(B, 27, Y + 1, -32, 1, 3)
    for x, z, b in (
        (35, -24, BUSH),
        (36, -25, BUSH),
        (31, -21, AZAL),
        (24, -28, AZAL),
        (30, -34, BUSH),
        (33, -22, STONE),
        (24, -31, STONE),
        (36, -28, AZAL),
        (29, -28, STONE),
        (31, -26, AZAL),
    ):
        B[x, Y + 1, z] = b
    lamp(B, 30, -19, Y)
    lamp(B, 23, -23, Y)
    lamp(B, 37, -31, Y)


def farm(B):
    """Rows of melons, pumpkins, hay and bushes, south west."""
    rows = (MEL, HAY, PUMP, AZAL, MEL, COMP, PUMP, HAY)
    for i, x in enumerate(range(-30, -7, 3)):
        for z in (*range(26, 31), *range(34, 39)):
            if far(x, z) > EDGE - 2 or height(x, z) != Y or wet(x, z) or B.get((x, Y + 1, z)):
                continue
            for a in (0, 1):
                if B.get((x + a, Y, z)) in ("grass_block", "moss_block"):
                    B[x + a, Y, z] = "rooted_dirt" if hsh(x + a, z, 40) < 0.5 else "coarse_dirt"
            if hsh(x, z, 41) < 0.6 and B[x, Y, z] in ("rooted_dirt", "coarse_dirt"):
                B[x, Y + 1, z] = rows[i % 8]
    for x, z in ((-33, 28), (-32, 34), (-6, 35)):
        B[x, height(x, z) + 1, z] = BEE


def market(B):
    """Stalls under coloured awnings, south east."""
    goods = ((MEL, PUMP), (KELP, CAUL), (CUSH, WOOL), (LANT, LAMPION), (JACK, PUMP), (LOG, BAMB))
    for i, (x, z, s) in enumerate(
        ((8, 29, 1), (16, 29, 1), (24, 29, 1), (9, 34, -1), (17, 34, -1), (30, 28, 1))
    ):
        a, b = goods[i]
        col = ("red", "white", "pink")[i % 3]
        for u in range(-2, 3):
            for v in range(-1, 2):
                if height(x + u, z + v) != Y or wet(x + u, z + v):
                    continue
                for y in range(Y + 1, Y + 6):
                    B.pop((x + u, y, z + v), None)
                B[x + u, Y, z + v] = "spruce_planks"
                B[x + u, Y + 4, z + v] = f"{col}_concrete" if u % 2 else "white_concrete"
                if abs(u) == 2 and v:
                    for y in (1, 2, 3):
                        B[x + u, Y + y, z + v] = "dark_oak_fence"
                elif v == s and abs(u) < 2:
                    B[x + u, Y + 1, z + v] = a if u else "spruce_slab[type=top]"
                elif v == -s and u in (-1, 1):
                    B[x + u, Y + 1, z + v] = b
        B[x, Y + 3, z] = "lantern[hanging=true]"


def plaza(B):
    """A well under its little roof, benches and trees."""
    for x in (-1, 0, 1):
        for z in (3, 4, 5):
            rim = (x, z) != (0, 4)
            B[x, Y, z] = "stone_bricks" if rim else "water"
            B[x, Y - 1, z] = "stone_bricks"
            if rim:
                B[x, Y + 1, z] = "stone_brick_wall" if x and z != 4 else "stone_bricks"
            if x and z != 4:
                B[x, Y + 2, z] = B[x, Y + 3, z] = "dark_oak_fence"
            B[x, Y + 4, z] = "deepslate_tiles" if not rim else "deepslate_tile_slab"
    B[0, Y + 3, 4] = "lantern[hanging=true]"
    for x, z, b in (
        (-5, -2, HAY),
        (-6, -2, COMP),
        (6, -2, LAMPION),
        (7, 9, LOG),
        (6, 10, LOG),
        (-7, 9, STONE),
        (-6, 10, AZAL),
        (7, -1, LANT),
    ):
        B[x, Y + 1, z] = b


def hills(B):
    """Trees, rocks and bushes on the slopes, on both sides of the invisible wall, and petals below."""
    n = 0
    for x, z in sorted(((x, z) for x in range(-50, 51) for z in range(-50, 51)), key=lambda c: hsh(*c, 60)):
        y = height(x, z)
        d = far(x, z)
        if d < 39 or B.get((x, y, z)) not in ("grass_block", "moss_block") or (x, y + 1, z) in B:
            continue
        k = hsh(z, x, 61)
        clear = all((x + a, y + 2, z + b) not in B or d > EDGE + 2 for a in (-1, 0, 1) for b in (-1, 0, 1))
        if n < 26 and clear and d < 47 and all(math.dist((x, z), t) > 9 for t in GROWN):
            GROWN.append((x, z))
            cherry(B, x, z, y, "petit" if k < 0.6 else "moyen", n)
            n += 1
        elif k < 0.012:
            rock(B, x, y + 1, z, 1, int(k * 9999))
        elif k < 0.05:
            B[x, y + 1, z] = AZAL if k < 0.03 else BUSH
        elif k < 0.2:
            B[x, y + 1, z] = "fern" if k < 0.1 else "short_grass"


GROWN = []


def petals(B):
    for x in range(-46, 47):
        for z in range(-46, 47):
            y = height(x, z)
            if B.get((x, y, z)) in ("grass_block", "moss_block") and (x, y + 1, z) not in B:
                under = any(B.get((x, y + k, z), "").startswith("cherry_leaves") for k in range(3, 14))
                if hsh(x, z, 62) < (0.3 if under else 0.02):
                    B[x, y + 1, z] = f"pink_petals[flower_amount={1 + int(4 * hsh(z, x, 63))}]"


ZONES = (  # what lies about, by part of the village
    (lambda x, z: z < -17 and x < -20, (BAMB, BAMB, LANT, STONE, LOG)),
    (lambda x, z: z < -17 and x > 20, (AZAL, BUSH, STONE, LANT)),
    (lambda x, z: z < -17, (STONE, LANT, AZAL, LAMPION, BUSH)),
    (lambda x, z: z > 25 and x < 0, (HAY, MEL, PUMP, COMP, BEE, JACK)),
    (lambda x, z: z > 25, (MEL, KELP, LOG, WOOL, CAUL, HAY)),
    (lambda x, z: True, (HAY, COMP, LOG, LANT, PUMP, AZAL, CAUL, LAMPION, KELP, BEE, BUSH, JACK)),
)


def scatter(B, seen, zones=ZONES, centre=(0, 4), most=210):
    """More objects against walls, trees and rocks, where they close no way."""
    n = 0
    solid = lambda c: c in B and not B[c].startswith(OPEN)
    for x, y, z in sorted(seen, key=lambda c: hsh(c[0] + c[1] * 7, c[2], 50)):
        if n == most or not Y < y <= Y + TERRACE + 2 or (x, y, z) in B or (x, y + 1, z) in B:
            continue
        if (
            B.get((x, y - 1, z), "water") in ("water", "barrier")
            or "slab" in B[x, y - 1, z]
            or "stairs" in B[x, y - 1, z]
        ):
            continue
        ring = [
            (x + a, y, z + b)
            for a, b in ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
        ]
        shut = [solid(c) or solid((c[0], y + 1, c[2])) for c in ring]
        ways = sum(shut[i] and not shut[(i + 1) % 8] for i in range(8))
        if ways != 1 or not any(shut[::2]) or any("ladder" in B.get(c, "") for c in ring):
            continue
        if math.dist((x, z), centre) < 4 or any("stairs" in B.get((c[0], y, c[2]), "") for c in ring):
            continue
        kinds = next(k for f, k in zones if f(x, z))
        B[x, y, z] = kinds[int(hsh(x, z, 51) * len(kinds)) % len(kinds)]
        n += 1


def cells(B, start, through=OPEN):
    """Where a player can stand, from ``start``: up one block at a time, down from anywhere."""
    solid = lambda c: c in B and not B[c].startswith(through)
    seen, todo = {start}, deque([start])
    while todo:
        x, y, z = todo.popleft()
        up = not solid((x, y + 2, z))
        near = [(x + a, y, z + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        if "ladder" in B.get((x, y, z), "") and not solid((x, y + 2, z)):
            near.append((x, y + 1, z))
        if "ladder" in B.get((x, y - 1, z), ""):
            near.append((x, y - 1, z))
        for c in near:
            a, k, b = c
            if solid(c):
                k += 1
                if not up or solid((a, k, b)):
                    continue
            if solid((a, k + 1, b)):
                continue
            while not solid((a, k - 1, b)) and "ladder" not in B.get((a, k, b), ""):
                k -= 1
                assert k > Y - 6, ("falls out", c)
            if (a, k, b) not in seen:
                seen.add((a, k, b))
                todo.append((a, k, b))
    return seen


def light(B):
    """Light of the blocks, without the sky."""
    L, todo = {}, deque()
    for c, b in B.items():
        n = b.split("[")[0]
        v = int(b[12:-1]) if b.startswith("light[level=") else SHINE.get(n, 0)
        if v:
            L[c] = v
            todo.append(c)
    while todo:
        c = todo.popleft()
        v = L[c] - 1
        for a, b, d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            k = (c[0] + a, c[1] + b, c[2] + d)
            if v > L.get(k, 0) and (k not in B or any(t in B[k] for t in CLEAR)):
                L[k] = v
                todo.append(k)
    return L


DARK = 8  # from 0 to 15, wherever one can stand


def village(g):
    GROWN.clear()
    INSIDE.clear()
    B = {}
    land(B)
    streets(B)
    houses(B)
    for x, w in ((0, 2), (-24, 1), (25, 1)):
        bridge(B, x, w)
    temple(B)
    bamboo(B)
    garden(B)
    farm(B)
    market(B)
    plaza(B)
    gate(B, 0, Y, 33, 4, 9, 0)
    gate(B, 0, Y + TERRACE, -19, 4, 8, 0)
    gate(B, -26, Y, 4, 3, 8, 1)
    gate(B, 26, Y, 4, 3, 8, 1)
    for i, (x, z, k) in enumerate(
        (
            (-8, 18, "moyen"),
            (9, 18, "petit"),
            (-24, -15, "moyen"),
            (25, -15, "petit"),
            (15, -35, "moyen"),
            (-15, -34, "moyen"),
            (-38, 3, "petit"),
            (38, 5, "petit"),
            (38, -20, "moyen"),
            (-8, -4, "petit"),
            (34, 29, "moyen"),
            (-36, 25, "petit"),
            (4, 37, "petit"),
        )
    ):
        y = height(x, z)
        if not B.get((x, y + 1, z)):
            cherry(B, x, z, y, k, i)
    hills(B)
    for c in INSIDE:
        B.pop(c, None)
    petals(B)
    for i, (x, z) in enumerate(
        ((-9, -17), (9, -17), (-24, 19), (23, 4), (-22, 7), (36, 21), (13, 28), (-37, -13))
    ):
        bed(B, x, z, height(x, z), 2, i)
    for x, z in (
        (-4, 12),
        (4, 12),
        (-4, -11),
        (4, -11),
        (-10, 1),
        (10, 1),
        (-20, 1),
        (21, 1),
        (-34, 1),
        (35, 1),
        (-4, 30),
        (5, 30),
        (-20, 30),
        (21, 30),
        (-23, -20),
        (-34, -30),
        (-27, -35),
        (0, 37),
        (-34, 32),
        (32, 31),
    ):
        lamp(B, x, z, height(x, z))
    return settle(B, g, "village")


def settle(
    B, g, name, props=PROPS, zones=ZONES, houses=HOUSES, start=(2, Y + 1, 9), centre=(0, 4), dark=None, glow=13, most=210,
    wall=("calcite", "bamboo_mosaic", "ochre_froglight"), lodge=lodge,
):  # fmt: skip
    """What every map of the game needs once drawn: the room of the seekers, objects, light and proofs."""
    dark = dark or DARK
    for c, b in list(B.items()):  # nothing that reacts to a click
        for k, new in REACTS.items():
            if k in b.split("[")[0]:
                B[c] = new
                if new is None:
                    del B[c]
                break
    # the room where seekers wait
    rx, ry, rz = ROOM
    for x in range(-5, 6):
        for z in range(-5, 6):
            for y in range(-1, 6):
                side = abs(x) == 5 or abs(z) == 5
                B[rx + x, ry + y, rz + z] = (
                    wall[1]
                    if y == -1
                    else wall[2]
                    if y == 5 and x % 3 == 0 and z % 3 == 0
                    else "dark_oak_planks"
                    if y in (0, 5) and (side or y == 5)
                    else (RED if (x if abs(z) == 5 else z) % 5 == 0 else wall[0])
                    if side
                    else None
                )
                if B[rx + x, ry + y, rz + z] is None:
                    del B[rx + x, ry + y, rz + z]
    scatter(B, cells(B, start), zones, centre, most)
    seen = cells(B, start)
    hidden = brighten(B, seen, dark, glow)
    lodge(B)
    check(B, seen, start, props, houses, dark)
    cx = g["x"]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["starts"] = [
        (cx + x, Y + 1, z)
        for x, z in sorted(round_cells(*centre, 8), key=lambda c: -math.dist(c, centre))
        if (x, Y + 1, z) in seen and (x, Y + 1, z) not in B and (x + z) % 2 == 0
    ][:20]
    assert len(g["starts"]) == 20, len(g["starts"])
    g["room"] = (cx + rx, ry, rz)
    g["plaza"] = (cx + start[0], start[1], start[2])
    g["props"] = props
    n = Counter(B.values())
    print(
        f"{name}: {len(seen)} places to stand, {sum(n[p] for p, _ in props)} objects, {hidden} hidden lights"
    )
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def brighten(B, seen, dark=DARK, glow=13):
    """Invisible lights at head height or above until no corner is dark."""
    n = 0
    L = light(B)
    for c in sorted(seen, key=lambda c: hsh(c[0], c[2], c[1])):
        x, y, z = c
        if L.get(c, 0) >= dark or L.get((x, y + 1, z), 0) >= dark + 1:
            continue
        for k in (3, 2, 1):
            if all((x, y + j, z) not in B for j in range(1, k + 1)):
                B[x, y + k, z] = f"light[level={glow}]"
                n += 1
                todo = deque([((x, y + k, z), glow)])
                while todo:
                    p, v = todo.popleft()
                    if v <= L.get(p, 0):
                        continue
                    L[p] = v
                    for a, b, d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                        q = (p[0] + a, p[1] + b, p[2] + d)
                        if q not in B or any(t in B[q] for t in CLEAR):
                            todo.append((q, v - 1))
                break
    return n


def check(B, seen, start, props, houses, least):
    again = cells(B, start)
    assert again == seen, "the lights changed the ways"
    for x, y, z in seen:
        assert far(x, z) < EDGE + 0.1, ("outside", x, y, z)
        back = B.get((x, y - 1, z), "")
        assert back != "barrier", ("on the invisible wall", x, y, z)
    L = light(B)
    dark = [
        c
        for c in seen
        if B.get(c) != "water" and max(L.get(c, 0), L.get((c[0], c[1] + 1, c[2]), 0)) < least - 1
    ]
    assert len(dark) < 5, ("dark", len(dark), dark[:5])
    for x, z, n, hw, hd, up, kind, _ in houses:
        for f in (Y + 2, *([Y + 7] if up else [])):
            inside = [
                c for c in seen if abs(c[0] - x) < min(hw, hd) and abs(c[2] - z) < min(hw, hd) and c[1] == f
            ]
            assert len(inside) > 12, ("closed", kind, f, len(inside))
    count = Counter()
    for (x, y, z), b in B.items():
        if any(
            (x + a, y + k, z + c) in seen for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1)) for k in (0, 1, -1)
        ):
            count[b] += 1
    rare = {p: count[p] for p, _ in props if count[p] < 12}
    assert not rare, ("too rare", rare)
    holds(B)


def holds(B):
    """Water stays in its basin, everything has its support, nothing reacts to a click."""
    for (x, y, z), b in B.items():
        name = b.split("[")[0]
        if b == "water":
            for a, k, c in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
                side = B.get((x + a, y + k, z + c), "light[")
                assert side == "water" or not side.startswith(OPEN), ("leak", x, y, z)
        hold = (
            (0, 1, 0)
            if "hanging=true" in b
            else (0, -1, 0)
            if name
            in (
                "lantern",
                "soul_lantern",
                "poppy",
                "red_tulip",
                "dead_bush",
                "bamboo",
                "pink_petals",
                "fern",
                "short_grass",
                "moss_carpet",
            )
            else {"south": (0, 0, -1), "north": (0, 0, 1), "east": (-1, 0, 0), "west": (1, 0, 0)}[
                b.split("facing=")[1][:-1]
            ]
            if name in ("ladder", "red_wall_banner")
            else None
        )
        if hold and name != "bamboo":
            on = B.get((x + hold[0], y + hold[1], z + hold[2]), "light[")
            assert not on.startswith(OPEN) and "leaves" not in on, ("no support", b, x, y, z, on)
        if name in ("azalea", "flowering_azalea"):
            assert B.get((x, y - 1, z)) in ("moss_block", "grass_block", "dirt"), ("no earth", x, y, z)
    odd = {b for b in B.values() if any(k in b.split("[")[0] for k in REACTS)}
    assert not odd, odd


if __name__ == "__main__":
    village(dict(x=0))
