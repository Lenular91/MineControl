"""Hide and Seek: a Japanese village where players turn into its objects, drawn around (0, 0).

``check`` stops the build when a room cannot be reached, a corner is too dark, an object is too rare, or a
player could leave the village.
"""

import math
from collections import Counter

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.jardin import bed, rock, teahouse
from outils.dessin.maisons import (
    AZAL,
    BAMB,
    BEE,
    BOOK,
    BUSH,
    CAUL,
    COMP,
    CUSH,
    DARK,
    HAY,
    JACK,
    KELP,
    LAMPION,
    LANT,
    LOG,
    MEL,
    OPEN,
    PROPS,
    PUMP,
    REACTS,
    STONE,
    WAIT,
    WOOL,
    Y,
    brighten,
    cells,
    far,
    holds,
    house,
    lamp,
    light,
    paving,
    spin,
)
from outils.dessin.pagoda import RED
from outils.dessin.pavillon import cherry, gate, lodge, round_cells

EDGE = 43  # invisible wall
TERRACE = 3
ROOM = (0, 68, 0)  # where seekers wait, inside the rock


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


if __name__ == "__main__":
    village(dict(x=0))
