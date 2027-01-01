"""Hide and Seek, second map: a fishing harbour in the evening, drawn around (0, 0).

A quay with its workshops and its fish market, three wharfs, boats one can board, a lighthouse on its rock
and a breakwater that closes the cove. The rules and the proofs are those of ``village.py``.
"""

import math

from jeux.hide_seek.village import EDGE, ROOM, middle, settle
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.jardin import rock
from outils.dessin.maisons import OPEN, Y, far, gable, house, paving, spin
from outils.dessin.maisons import lamp as stone_lamp
from outils.dessin.pagoda import RED, Draw
from outils.dessin.pavillon import cherry, gate

SEA = Y  # the water is level with the quay, so that whoever swims can climb out
FLOOR = Y - 4
PROPS = [
    ("dried_kelp_block", "un ballot d'algues"),
    ("packed_ice", "un bloc de glace"),
    ("sponge", "une éponge"),
    ("sea_lantern", "une lampe marine"),
    ("cauldron", "un chaudron"),
    ("composter", "un casier à crabes"),
    ("white_wool", "une voile pliée"),
    ("blue_wool", "un filet bleu"),
    ("red_wool", "une bouée rouge"),
    ("spruce_log", "un rondin"),
    ("bone_block", "un tas d'arêtes"),
    ("coal_block", "un tas de charbon"),
    ("hay_block", "une botte de paille"),
    ("bamboo_block", "un fagot de bambou"),
    ("lantern", "une lanterne"),
    ("shroomlight", "un lampion"),
    ("fletching_table", "une caisse à outils"),
    ("waxed_cut_copper", "une caisse de cuivre"),
]
(
    KELP,
    ICE,
    SPONGE,
    MARINE,
    CAUL,
    CRAB,
    SAIL,
    NET,
    BUOY,
    LOG,
    FISH,
    COAL,
    HAY,
    BAMB,
    LANT,
    LAMPION,
    TOOLS,
    COPPER,
) = (p[0] for p in PROPS)
START = (2, Y + 1, -1)
HOUSES = [  # as in the village: x, z, quarter turns, half width, half depth, floor above, middle, objects
    (-28, -12, 0, 6, 5, 2, "entrepot", (SAIL, NET, HAY, TOOLS, COPPER, KELP)),
    (-11, -12, 0, 6, 5, 1, "auberge", (CAUL, LAMPION, KELP, LANT, BUOY)),
    (25, -12, 0, 6, 5, 1, "brasserie", (CAUL, COPPER, LOG, BAMB, LANT)),
    (-22, -28, 0, 5, 4, 0, "filets", (NET, NET, BUOY, CRAB, BAMB)),
    (1, -29, 0, 7, 5, 1, "chantier", (LOG, TOOLS, COAL, SAIL, LOG)),
    (22, -28, 0, 5, 4, 1, "maison", (SPONGE, LAMPION, KELP, BUOY, LANT)),
]
PIERS = ((-16, 2, 30), (4, 2, 34), (23, 2, 25))  # x of the middle, half width, z of the end
LIGHTHOUSE = (35, 10)


def headland(x, z):
    d = math.hypot(x - LIGHTHOUSE[0], z - LIGHTHOUSE[1]) + 2 * noise(x + 30, z + 30, 4, 101)
    return 0 if d > 9.5 else min(3, 1 + int((9.5 - d) * 0.7))


def shore(x):
    """z where the water starts: a straight quay, then a beach to the west."""
    return 3 if x > -26 else 3 + min(9, (-26 - x) * 1.3) + 1.5 * noise(x + 50, 7, 4, 102)


def sea(x, z):
    return z > shore(x) and not headland(x, z) and far(x, z) < 40.5 + 1.5 * noise(x + 11, z + 11, 5, 103)


def height(x, z):
    d = far(x, z)
    if headland(x, z):
        return Y + headland(x, z)
    if z > shore(x):
        return Y + 1 + int(2.6 * noise(x + 70, z + 70, 4, 104))  # the breakwater
    if any(abs(x - h[0]) < h[3] + 4 and abs(z - h[1]) < h[4] + 4 for h in HOUSES):
        return Y
    return Y if d < 38 else Y + int((d - 38) * 0.9 + 2.5 * noise(x + 70, z + 70, 6, 105))


def land(B):
    for x in range(-52, 53):
        for z in range(-52, 53):
            d = far(x, z)
            lim = 47 + 4 * noise(x + 60, z + 60, 7, 106)
            if d > lim:
                continue
            wet, south = sea(x, z), z > shore(x)
            top = FLOOR if wet else height(x, z)
            low = FLOOR - 3 - int(17 * (1 - d / lim) ** 0.6 * (0.6 + 0.6 * noise(x + 90, z + 90, 8, 107)))
            if max(abs(x), abs(z)) < 8:
                low = min(low, ROOM[1] - 4)
            beach = x < -26 and shore(x) - 8 < z <= shore(x)
            for y in range(low, top + 1):
                B[x, y, z] = (
                    pick(hsh(x + y, z, 108), ("sand", 0.6), ("gravel", 0.25), ("clay", 0.15))
                    if wet and y == top
                    else "sandstone"
                    if beach and y < top
                    else "sand"
                    if beach
                    else pick(hsh(x + y * 3, z - y, 109), ("stone", 0.4), ("andesite", 0.35), ("mossy_cobblestone", 0.25))
                    if south or y < top - 2
                    else ("moss_block" if noise(x + 40, z + 40, 5, 110) > 0.6 else "grass_block")
                    if y == top
                    else "dirt"
                )  # fmt: skip
            if wet:
                for y in range(FLOOR + 1, SEA + 1):
                    B[x, y, z] = "water"
            if EDGE <= d < EDGE + 1.8:
                for y in range(max(top, Y) + 1, Y + 30):
                    B[x, y, z] = "barrier"


def quay(B):
    """The paved street along the water, the lane behind the workshops and the ways between them."""
    for x in range(-38, 40):
        for z in range(-38, 4):
            if far(x, z) > 38 or height(x, z) != Y or sea(x, z) or headland(x, z):
                continue
            wave = noise(x + 20, z + 20, 4, 111)
            street = -5.4 - wave < z <= 3 and x > -28 + wave * 3
            lane = (
                abs(z + 20.5) < 1.4 + wave or abs(x + 19.5) < 1.5 and z < 0 or abs(x - 15.5) < 1.6 and z < 0
            )
            if z == 3 and x > -26:
                B[x, Y, z] = "polished_andesite"
            elif street or lane:
                B[x, Y, z] = paving(x, z)
    for x in range(-24, 32, 4):  # bollards
        if all(abs(x - p[0]) > p[1] + 1 for p in PIERS) and not headland(x, 3):
            B[x, Y + 1, 3] = LOG


def free(B, x, z, y=Y + 1):
    return all((x, y + k, z) not in B for k in (0, 1))


def pier(B, cx, w, end):
    for z in range(3, end + 1):
        for x in range(cx - w, cx + w + 1):
            rim = abs(x - cx) == w
            B[x, Y + 1, z] = (
                "spruce_stairs[facing=south]"
                if z == 3
                else "stripped_spruce_log[axis=z]"
                if rim
                else "spruce_planks"
                if (z + x) % 7
                else "stripped_spruce_wood"
            )
            if rim and z > 3 and (end - z) % 6 == 0:
                for y in range(FLOOR + 1, Y + 1):
                    B[x, y, z] = "spruce_log"
                B[x, Y + 2, z] = "spruce_log"
                B[x, Y + 3, z] = "lantern" if (end - z) % 12 == 0 else "spruce_slab"


def hull(B, cx, cz, half, beam, deep, high, wood="dark_oak_planks"):
    """A boat along z, dry inside: ``deep`` blocks under the water line, ``high`` above. Returns its inside."""
    inside = set()
    shape = lambda z, y: (beam - 0.35 * max(0, Y - y)) * (1 - (abs(z) / (half + 0.5 * (y - Y) + 0.8)) ** 2.6)
    for z in range(-half - 2, half + 3):
        for y in range(Y - deep, Y + high + 1):
            w = shape(z, y)
            for x in range(-beam - 1, beam + 2):
                if abs(x) > w + 0.2 or w <= 0:
                    continue
                core = y > Y - deep and all(
                    abs(x + a) <= shape(z + b, y) + 0.2 and shape(z + b, y) > 0
                    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
                )
                k = (cx + x, y, cz + z)
                if core and abs(x) <= shape(z, y - 1) + 0.2:
                    B.pop(k, None)
                    inside.add(k)
                else:
                    B[k] = "stripped_dark_oak_log[axis=z]" if y == Y + high else wood
    return inside


def merchant(B):
    """The big sailing boat between two wharfs: a hold, a deck, a cabin and a sail."""
    cx, cz = 13, 17
    inside = hull(B, cx, cz, 11, 5, 3, 3, "dark_oak_planks")
    deck = Y + 2
    for x, y, z in inside:
        if y == deck:
            B[x, y, z] = "spruce_planks" if (x + z) % 5 else "stripped_spruce_wood"
    for x, z in ((cx, cz + 3), (cx + 1, cz + 3)):  # the hatch
        B.pop((x, deck, z), None)
    for y in range(Y - 2, deck + 1):
        B[cx, y, cz + 3] = "ladder[facing=south]"
        B[cx, y, cz + 2] = "stripped_dark_oak_log"
    low = [(x, z) for x, y, z in inside if y == Y - 2]
    for x, z in low:  # cargo along the sides
        side = (x + 1, Y - 2, z) not in inside or (x - 1, Y - 2, z) not in inside
        if side and hsh(x, z, 112) < 0.55:
            B[x, Y - 2, z] = (KELP, CRAB, SAIL, HAY, COPPER, TOOLS)[int(hsh(z, x, 113) * 6)]
            if hsh(x, z, 114) < 0.4:
                B[x, Y - 1, z] = B[x, Y - 2, z]
    for z in (cz - 5, cz + 6):
        B[cx, Y + 1, z] = "lantern[hanging=true]"
    for x in range(-2, 3):  # the cabin at the stern
        for z in range(-8, -4):
            wall = abs(x) == 2 or z in (-8, -5)
            for y in range(1, 4):
                door = z == -5 and x == 0 and y < 3
                if wall and not door:
                    B[cx + x, deck + y, cz + z] = (
                        RED
                        if abs(x) == 2 and z in (-8, -5)
                        else "white_stained_glass"
                        if y == 2
                        else "dark_oak_planks"
                    )
                else:
                    B.pop((cx + x, deck + y, cz + z), None)
            B[cx + x, deck + 4, cz + z] = "deepslate_tiles" if abs(x) < 2 else "deepslate_tile_slab"
    B[cx, deck + 3, cz - 7] = "lantern[hanging=true]"
    B[cx - 1, deck + 1, cz - 7] = LAMPION
    B[cx + 1, deck + 1, cz - 7] = TOOLS
    for y in range(1, 19):  # mast and sail
        B[cx, deck + y, cz - 1] = "stripped_spruce_log"
    for y in range(6, 17):
        w = 5 if y < 15 else 4
        for x in range(-w, w + 1):
            bulge = 1 if 7 < y < 15 and abs(x) < w - 1 else 0
            B[cx + x, deck + y, cz + bulge] = (
                "red_concrete" if math.hypot(x, y - 11) < 2.6 else "white_concrete"
            )
    for y in (5, 17):
        for x in range(-5, 6):
            B[cx + x, deck + y, cz] = "stripped_spruce_log[axis=x]"
    for x, z, b in (
        (-3, 5, CRAB),
        (3, 5, KELP),
        (3, 1, NET),
        (-3, -3, BUOY),
        (2, 8, LOG),
        (-2, 8, SAIL),
        (3, -1, MARINE),
    ):
        if (cx + x, deck, cz + z) in B and free(B, cx + x, cz + z, deck + 1):
            B[cx + x, deck + 1, cz + z] = b
    for x in range(7, cx - 3):  # the gangway
        y = Y + 1 if x == 7 else Y + 2 if x == 8 else Y + 3
        for z in (cz, cz + 1):
            for k in range(1, 4):
                B.pop((x, y + k, z), None)
            if B.get((x, Y + 3, z), "").startswith("stripped_dark_oak_log"):
                B.pop((x, Y + 3, z))
                continue
            B[x, min(y, Y + 2), z] = "spruce_planks"


def houseboat(B):
    """A pleasure boat under a long roof, its lanterns in a row."""
    cx, cz = -6, 16
    inside = hull(B, cx, cz, 9, 4, 2, 1, "mangrove_planks")
    for x, y, z in inside:
        if y == Y:
            B[x, y, z] = "bamboo_mosaic" if (x + z) % 4 else "stripped_bamboo_block[axis=x]"
        elif y < Y:
            B[x, y, z] = "dark_oak_planks"
    for z in range(-6, 7):
        for s in (-1, 1):
            if z % 3 == 0:
                for y in range(1, 5):
                    B[cx + 3 * s, Y + y, cz + z] = RED
                B[cx + 4 * s, Y + 4, cz + z] = "lantern[hanging=true]"
            elif abs(z) > 1:
                B[cx + 3 * s, Y + 1, cz + z] = "mangrove_planks"
        for x in range(-4, 5):
            B[cx + x, Y + 5, cz + z] = "dark_oak_planks" if abs(x) < 4 else "stripped_dark_oak_log[axis=z]"
            B[cx + x, Y + 6, cz + z] = "deepslate_tiles" if abs(x) < 3 else "deepslate_tile_slab"
        B[cx, Y + 7, cz + z] = "polished_blackstone_slab"
    for z in (-4, 0, 4):
        B[cx, Y + 4, cz + z] = "lantern[hanging=true]"
        B[cx, Y + 1, cz + z] = "spruce_slab[type=top]"
        for x in (-1, 1):
            B[cx + x, Y + 1, cz + z] = BUOY if z else LAMPION
    B[cx - 2, Y + 1, cz + 5] = CAUL
    B[cx + 2, Y + 1, cz - 5] = LANT
    for x in range(cx + 3, 3):  # gangway to the middle wharf
        for z in (cz - 1, cz + 1, cz):
            if (x, Y + 1, z) not in B or "planks" in B[x, Y + 1, z] or "log[axis=z]" in B[x, Y + 1, z]:
                B[x, Y + 1, z] = "spruce_planks"


def skiff(B, cx, cz, load):
    """A small open boat against a wharf."""
    inside = hull(B, cx, cz, 4, 2, 2, 1, "spruce_planks")
    for x, y, z in inside:
        if y <= Y:
            B[x, y, z] = "spruce_planks"
    B[cx, Y + 1, cz - 2] = load[0]
    B[cx, Y + 1, cz + 2] = load[1]
    B[cx, Y + 2, cz + 2] = "lantern"


def hall(B):
    """The fish market, open on all sides under one great roof."""
    cx, cz, hw, hd = 7, -12, 6, 5
    d = Draw(cx, cz)
    for x in range(-hw - 1, hw + 2):
        for z in range(-hd - 1, hd + 2):
            for y in range(Y + 1, Y + 14):
                d.p(x, y, z, None)
            d.p(x, Y, z, "polished_andesite" if (x + z) % 2 else "smooth_stone")
    for x in (-hw, -2, 2, hw):
        for z in (-hd, hd):
            for y in range(Y + 1, Y + 7):
                d.p(x, y, z, RED)
    for x in range(-hw, hw + 1):
        for z in (-hd, hd):
            d.p(x, Y + 6, z, "stripped_dark_oak_log[axis=x]")
    gable(d, hw, hd, Y + 6, ("oxidized_cut_copper", "oxidized_cut_copper_slab"))
    for x in (-4, 0, 4):
        d.p(x, Y + 6, 0, "stripped_dark_oak_log[axis=z]")
        d.p(x, Y + 5, 0, "lantern[hanging=true]")
    goods = (ICE, FISH, ICE, SPONGE, KELP, ICE, CRAB, FISH, MARINE)
    for i, z in enumerate((-3, 0, 3)):  # the counters
        for x in range(-4, 5):
            if abs(x) == 2:
                continue
            d.p(x, Y + 1, z, goods[(x * 5 + i * 4) % 9])
            if hsh(x, z, 115) < 0.3:
                d.p(x, Y + 2, z, goods[(x * 7 + i) % 9])
    B.update(d.B)
    for x in range(-hw - 1, hw + 2):
        for z in range(-hd - 1, hd + 2):
            for y in range(Y + 1, Y + 14):
                if (x + cx, y, z + cz) not in d.B:
                    B.pop((x + cx, y, z + cz), None)


def lighthouse(B):
    """A wooden tower on its rock: a ladder inside, a gallery and its light on top."""
    cx, cz = LIGHTHOUSE
    y0 = Y + 3
    for x in range(-3, 4):
        for z in range(-3, 4):
            for y in range(Y - 2, y0 + 1):
                B[cx + x, y, cz + z] = "stone_bricks" if hsh(x + y, z, 116) < 0.7 else "mossy_stone_bricks"
            for y in range(y0 + 1, y0 + 24):
                B.pop((cx + x, y, cz + z), None)
    for y in range(1, 14):
        r = 3 if y < 5 else 2
        for x in range(-r, r + 1):
            for z in range(-r, r + 1):
                rim = max(abs(x), abs(z)) == r
                door = x == -r and abs(z) < 1 and y < 3
                if rim and not door:
                    post = abs(x) == abs(z)
                    B[cx + x, y0 + y, cz + z] = (
                        RED
                        if post
                        else "stone_bricks"
                        if y < 5
                        else "white_stained_glass"
                        if y % 4 == 3 and 0 in (x, z)
                        else "white_concrete"
                    )
                elif y == 5 and r == 2 and max(abs(x), abs(z)) == 2:
                    B[cx + x, y0 + y, cz + z] = "dark_oak_planks"
    top = y0 + 14
    for x in range(-4, 5):
        for z in range(-4, 5):
            m = max(abs(x), abs(z))
            if m == 4 and abs(x) == abs(z):
                continue
            B[cx + x, top, cz + z] = "dark_oak_planks" if (x + z) % 3 else "stripped_dark_oak_wood"
            if m == 4 or (abs(x), abs(z)) == (3, 3):
                B[cx + x, top + 1, cz + z] = "mangrove_fence"
            if m <= 3:
                B[cx + x, top + 6, cz + z] = "deepslate_tiles" if m < 3 else "deepslate_tile_slab"
            if m <= 1:
                B[cx + x, top + 7, cz + z] = "deepslate_tiles" if m == 0 else "deepslate_tile_slab"
    for x in (-2, 2):
        for z in (-2, 2):
            for y in range(1, 6):
                B[cx + x, top + y, cz + z] = RED
    for y in range(2, 5):
        B[cx, top + y, cz] = MARINE
    B[cx, top + 1, cz] = "polished_blackstone"
    B[cx, top + 5, cz] = "polished_blackstone"
    for y in range(1, 15):
        B[cx + 1, y0 + y, cz + 1] = "ladder[facing=west]"
        if y < 5:
            B[cx + 2, y0 + y, cz + 1] = "stone_bricks"
    for k, (x, z, b) in enumerate(((-1, -1, COAL), (1, -1, LOG), (-1, 1, LANT))):
        B[cx + x, y0 + 1, cz + z] = b
        B[cx + 3 * x, top + 1, cz + 2 * z] = (CRAB, SPONGE, BUOY)[k]


def inside(d, kind):
    """The middle of a workshop, its floor at Y + 1."""
    F = Y + 2
    if kind == "entrepot":
        for x, z, h, b in ((-3, -1, 3, HAY), (-3, 1, 2, SAIL), (-2, 0, 1, NET), (3, -1, 2, COPPER), (3, 1, 3, KELP), (2, 0, 1, TOOLS)):  # fmt: skip
            for y in range(h):
                d[x, F + y, z] = b
    elif kind == "brasserie":  # tall vats
        for x in (-3, 3):
            for a in (0, 1):
                for z in (-2, -1, 1, 2):
                    d[x - a * (x > 0) + a * (x < 0), F, z] = COPPER
                    d[x - a * (x > 0) + a * (x < 0), F + 1, z] = CAUL if (z + a) % 2 else COPPER
    elif kind == "filets":
        for x in (-2, 0, 2):
            for y in range(3):
                d[x, F + y, -1] = "dark_oak_fence" if y != 1 else NET
    elif kind == "chantier":  # the ribs of a boat being built
        for x in range(-4, 5):
            d[x, F, 0] = "stripped_oak_log[axis=x]"
            if x % 2 == 0:
                for s in (-1, 1):
                    d[x, F, s] = "stripped_oak_log[axis=z]"
                    if abs(x) < 4:
                        d[x, F + 1, 2 * s] = "oak_fence"
                        d[x, F, 2 * s] = "stripped_oak_log"
    else:
        middle(d, kind)


def workshops(B):
    air = set()
    for i, (x, z, n, hw, hd, up, kind, theme) in enumerate(HOUSES):
        tile = (
            ("oxidized_cut_copper", "oxidized_cut_copper_slab")
            if kind == "brasserie"
            else ("mud_bricks", "mud_brick_slab")
            if kind in ("filets", "chantier")
            else ("deepslate_tiles", "deepslate_tile_slab")
        )
        H = house(hw, hd, up, theme, i + 20, tile, "white_concrete" if i % 2 else "stripped_oak_wood")
        inside(H, kind)
        for (a, y, b), k in spin(H, n).items():
            B[x + a, y, z + b] = k
        air |= {
            (x + a, y, z + b)
            for a in range(-hw, hw + 1)
            for b in range(-hd, hd + 1)
            for y in range(Y + 2, Y + 17)
            if (x + a, y, z + b) not in B
        }
    return air


def heap(B, x, z, y, kinds, seed):
    """A few objects thrown together."""
    for a, b, h in ((0, 0, 2), (1, 0, 1), (0, 1, 1), (-1, 0, 1)):
        for k in range(h):
            if (
                hsh(x + a, z + b, seed) < 0.75
                and (x + a, y + k, z + b) in B
                and (x + a, y + k + 1, z + b) not in B
            ):
                if not B[x + a, y + k, z + b].startswith(OPEN):
                    B[x + a, y + k + 1, z + b] = kinds[int(hsh(x + a + k, z + b, seed + 1) * len(kinds))]


def beach(B):
    """Nets drying, boats pulled up on the sand, and a torii in the water at the end of stepping stones."""
    for x0, z0 in ((-36, 4), (-31, 1)):
        for k in range(5):
            for y in (1, 2):
                if (x0 + k, Y, z0) in B and free(B, x0 + k, z0):
                    B[x0 + k, Y + 1, z0] = "spruce_fence" if k % 4 == 0 else NET
            if (x0 + k, Y + 1, z0) in B:
                B[x0 + k, Y + 2, z0] = "spruce_fence" if k % 4 == 0 else NET if k % 2 else SAIL
    cx, cz = -29, 25
    for x in range(-6, 7):
        for z in range(-3, 4):
            if math.hypot(x / 2, z) < 2.6:
                for y in range(FLOOR + 1, Y + 1):
                    B[cx + x, y, cz + z] = "mossy_cobblestone" if hsh(x + y, z, 117) < 0.5 else "andesite"
    gate(B, cx, Y, cz, 3, 9, 0)
    for k, z in enumerate(range(10, 23, 2)):  # stepping stones from the beach
        x = -31 + (k % 2)
        for y in range(FLOOR + 1, Y + 1):
            if B.get((x, y, z)) == "water":
                B[x, y, z] = "andesite"
    for x, z, b in ((-33, 25, BUOY), (-25, 24, LANT), (-32, 24, SPONGE)):
        if not B.get((cx + x + 29, Y, z), "water").startswith("water"):
            B[x, Y + 1, z] = b


def ropes(B):
    """Strings of lanterns across the quay."""
    for x in (-23, -4, 15, 28):
        for y in range(Y + 1, Y + 6):
            B[x, y, -4] = "stripped_spruce_log"
        B[x, Y + 6, -4] = LAMPION
    for a, b in ((-23, -4), (-4, 15), (15, 28)):
        for x in range(a + 1, b):
            t = (x - a) / (b - a)
            y = Y + 6 - round(1.6 * math.sin(math.pi * t))
            B[x, y, -4] = "iron_chain[axis=x]"
            if (x - a) % 4 == 2:
                B[x, y - 1, -4] = "lantern[hanging=true]"


ZONES = (
    (lambda x, z: z > 3, (CRAB, NET, BUOY, KELP, LOG, SPONGE, LANT, SAIL, FISH, TOOLS)),
    (lambda x, z: x < -26 and z > -6, (NET, BUOY, CRAB, SPONGE, BAMB, FISH)),
    (lambda x, z: z < -17, (BAMB, LOG, HAY, COAL, LANT, CAUL, COPPER, TOOLS)),
    (lambda x, z: True, (KELP, ICE, FISH, CRAB, COAL, HAY, LAMPION, MARINE, CAUL, SPONGE, COPPER, NET)),
)


def port(g):
    B = {}
    land(B)
    quay(B)
    air = workshops(B)
    hall(B)
    for p in PIERS:
        pier(B, *p)
    merchant(B)
    houseboat(B)
    skiff(B, -21, 13, (CRAB, NET))
    skiff(B, -21, 25, (KELP, BUOY))
    skiff(B, 28, 21, (SPONGE, FISH))
    lighthouse(B)
    beach(B)
    ropes(B)
    for i, (x, z, k) in enumerate(((-36, -20, "moyen"), (13, -21, "petit"), (34, -20, "moyen"), (-10, -36, "moyen"), (12, -36, "petit"), (-37, -4, "petit"), (33, -5, "petit"), (31, -34, "petit"), (-32, -34, "moyen"))):  # fmt: skip
        y = height(x, z)
        if (x, y + 1, z) not in B:
            cherry(B, x, z, y, k, i + 40)
    grown = [(-36, -20), (34, -20), (-10, -36), (12, -36), (-37, -4), (31, -34), (-32, -34)]
    spots = sorted(((x, z) for x in range(-48, 49) for z in range(-48, 49)), key=lambda c: hsh(*c, 118))
    for x, z in spots:  # the hill behind, and the rocks of the breakwater
        d, y = far(x, z), height(x, z)
        if d < 39.5 or (x, y, z) not in B or (x, y + 1, z) in B or sea(x, z):
            continue
        q = hsh(z, x, 119)
        if z < -2 and d < 47 and all(math.dist((x, z), t) > 8 for t in grown):
            grown.append((x, z))
            cherry(B, x, z, y, "petit" if q < 0.5 else "moyen", len(grown))
        elif z > 6 and q < 0.05:
            rock(B, x, y + 1, z, 1, int(q * 999))
        elif z < -2 and q < 0.2 and B[x, y, z] in ("grass_block", "moss_block"):
            B[x, y + 1, z] = "fern" if q < 0.1 else "short_grass"
    for (x, y, z), b in list(B.items()):  # pines among the cherry trees
        if b.startswith("cherry_leaves") and z < 0 and noise(x + 80, z + 80, 9, 120) > 0.42:
            B[x, y, z] = "oak_leaves[persistent=true]"
    for c in air:
        B.pop(c, None)
    for k, (x, z) in enumerate(((-25, -2), (-17, -4), (1, -4), (16, -7), (30, -4), (-3, -22), (10, -21), (-14, -21), (28, -21), (-29, -20))):  # fmt: skip
        heap(B, x, z, Y, (CRAB, KELP, COAL, HAY, FISH, COPPER, SAIL, BAMB), 130 + k)
    for k, (cx, w, end) in enumerate(PIERS):
        for z in range(9, end, 6):
            s = 1 if (z // 3 + k) % 2 else -1
            heap(B, cx + s * (w - 1), z, Y + 1, (CRAB, NET, KELP, BUOY, SPONGE, LOG, FISH), 140 + k + z)
    for x, z in (
        (-20, -8),
        (15, -14),
        (-20, -17),
        (15, -26),
        (-12, -21),
        (30, -21),
        (-31, -1),
        (31, 1),
        (-6, -36),
    ):
        stone_lamp(B, x, z, height(x, z))
    return settle(
        B, g, "port", PROPS, ZONES, HOUSES, START, (2, -1), most=190, wall=("white_concrete", "spruce_planks", "ochre_froglight")
    )  # fmt: skip


if __name__ == "__main__":
    port(dict(x=0))
