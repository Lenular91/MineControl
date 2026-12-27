"""Hide and Seek, third map: a village abandoned to its ghosts, dark on purpose, drawn around (0, 0).

A way of old red gates leads to the well of Okiku. Under the well, a tunnel; at its other end, the crypt of
the graveyard. Around: a ruined temple, a dead forest, a black pond. The rules and the proofs are those of
``village.py``, with less light.
"""

import math

from arenas import hsh, noise, pick
from hub import rock
from jump import WATER, gate, lodge
from pagoda import Draw
from parcours import BLACK, dead, hand, moon, repaint
from village import EDGE, ROOM, Y, far, gable, house, settle, spin

DEEP = Y - 6  # floor of the tunnel: players stand one block above
PROPS = [
    ("carved_pumpkin", "une citrouille grimaçante"),
    ("jack_o_lantern", "une citrouille lumineuse"),
    ("bone_block", "un tas d'os"),
    ("soul_lantern", "une lanterne des âmes"),
    ("bookshelf", "des grimoires"),
    ("cauldron", "un chaudron"),
    ("hay_block", "une vieille paillasse"),
    ("white_wool", "un linceul"),
    ("red_wool", "un coussin taché"),
    ("black_wool", "un habit de deuil"),
    ("crying_obsidian", "une pierre qui pleure"),
    ("nether_wart_block", "un amas rouge"),
    ("chiseled_deepslate", "une stèle"),
    ("chiseled_stone_bricks", "une pierre sculptée"),
    ("pale_oak_log", "une souche morte"),
    ("composter", "un bac vide"),
    ("dried_kelp_block", "un ballot pourri"),
    ("sculk", "un bout de ténèbres"),
]
(
    FACE,
    JACK,
    BONES,
    SOUL,
    BOOK,
    CAUL,
    HAY,
    SHROUD,
    CUSH,
    MOURN,
    TEARS,
    WART,
    STELE,
    STONE,
    STUMP,
    TUB,
    ROTTEN,
    SCULK,
) = (p[0] for p in PROPS)
START = (2, Y + 1, 7)
HOUSES = [  # as in the village
    (-14, -8, 0, 5, 4, 0, "deuil", (SHROUD, MOURN, CUSH, SOUL, BOOK)),
    (-31, -6, 0, 5, 5, 1, "grimoires", (BOOK, BOOK, STELE, TEARS, SOUL)),
    (-15, 14, 3, 5, 4, 0, "boucher", (WART, CAUL, BONES, TUB, FACE)),
    (15, 25, 2, 6, 5, 1, "poupees", (HAY, FACE, CUSH, SHROUD, SOUL)),
    (31, 25, 2, 5, 4, 0, "vide", (ROTTEN, TUB, SCULK, HAY, BONES)),
]
POND = (-24, 28, 10)  # x, z, radius
TERRACE = 2
GRAVES = (12, 37, -13, 14)  # x1, x2, z1, z2


def pond(x, z):
    return math.dist((x, z), POND[:2]) + 1.5 * noise(x + 30, z + 30, 4, 201) < POND[2]


def terrace(x, z):
    return abs(x) <= 14 and -38 <= z <= -17


def height(x, z):
    if terrace(x, z):
        return Y + TERRACE
    d = far(x, z)
    if any(abs(x - h[0]) < h[3] + 4 and abs(z - h[1]) < h[4] + 4 for h in HOUSES):
        return Y
    return Y if d < 37.5 else Y + int((d - 37.5) * 1.0 + 3 * noise(x + 70, z + 70, 6, 202))


def land(B):
    for x in range(-52, 53):
        for z in range(-52, 53):
            d = far(x, z)
            lim = 47 + 4 * noise(x + 60, z + 60, 7, 203)
            if d > lim:
                continue
            top = height(x, z)
            low = Y - 9 - int(15 * (1 - d / lim) ** 0.6 * (0.6 + 0.6 * noise(x + 90, z + 90, 8, 204)))
            if max(abs(x), abs(z)) < 8:
                low = min(low, ROOM[1] - 4)
            path = abs(z - 1 - 2 * math.sin(x / 7)) < 1.6 and abs(x) < 36 or math.hypot(x, z) < 7.5
            for y in range(low, top + 1):
                B[x, y, z] = (
                    pick(hsh(x, z, 205), ("coarse_dirt", 0.45), ("gravel", 0.3), ("mossy_cobblestone", 0.25))
                    if y == top and path and not terrace(x, z)
                    else pick(
                        noise(x + 40, z + 40, 5, 206) * 0.7 + hsh(x, z, 207) * 0.3,
                        ("podzol", 0.42),
                        ("coarse_dirt", 0.12),
                        ("pale_moss_block", 0.46),
                    )
                    if y == top
                    else "dirt"
                    if y > top - 3
                    else pick(
                        hsh(x + y * 3, z - y, 208), ("deepslate", 0.5), ("tuff", 0.3), ("blackstone", 0.2)
                    )
                )
            if pond(x, z):
                for y in range(Y + 1, top + 1):
                    B.pop((x, y, z), None)
                B[x, Y - 2, z] = "black_concrete" if hsh(x, z, 209) < 0.7 else "mud"
                B[x, Y - 1, z] = B[x, Y, z] = "water"
            if EDGE <= d < EDGE + 1.8:
                for y in range(max(top, Y) + 1, Y + 30):
                    B[x, y, z] = "barrier"
    for x in range(-14, 15):  # the wall of the terrace, and its stairs
        for z in range(-38, -16):
            if abs(x) == 14 or z in (-17, -38):
                for y in range(Y + 1, Y + TERRACE + 1):
                    B[x, y, z] = "mossy_stone_bricks" if hsh(x + y, z, 210) < 0.6 else "cracked_stone_bricks"
    for k in range(TERRACE):
        for x in range(-3, 4):
            for y in range(Y + 1, Y + 1 + k):
                B[x, y, -15 - k] = "stone_bricks"
            B[x, Y + 1 + k, -15 - k] = "mossy_stone_brick_stairs[facing=north]"
        for s in (-1, 1):
            for z in (-29, -28, -27):
                for y in range(Y + 1, Y + 1 + k):
                    B[s * (16 - k), y, z] = "stone_bricks"
                B[s * (16 - k), Y + 1 + k, z] = (
                    f"mossy_stone_brick_stairs[facing={'west' if s > 0 else 'east'}]"
                )


def tunnel(B):
    """From the bottom of the well to the crypt, with its bones, its candles gone and what lives there."""
    line = [(x, round(2 * math.sin(x / 5))) for x in range(0, 27)]
    air = set()
    for x, z in line:
        for b in (-1, 0, 1):
            for k in (1, 2, 3):
                if k < 3 or b == 0:
                    air.add((x, DEEP + k, z + b))
    for cx, cz, r in ((13, round(2 * math.sin(13 / 5)) + 3, 3), (0, 0, 2)):  # a chamber on the way
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                for k in (1, 2, 3):
                    if math.hypot(a, b) <= r + 0.3:
                        air.add((cx + a, DEEP + k, cz + b))
    for x, y, z in air:
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for c in (-1, 0, 1):
                    k = (x + a, y + b, z + c)
                    if k not in air:
                        B[k] = pick(hsh(k[0] + k[1] * 5, k[2], 211), ("deepslate_bricks", 0.35), ("cracked_deepslate_bricks", 0.25), ("mossy_cobblestone", 0.2), ("deepslate", 0.2))  # fmt: skip
    for k in air:
        B.pop(k, None)
    for x, z, b in ((13, 7, STELE), (12, 7, BONES), (15, 5, SOUL), (11, 4, WART), (16, 3, SCULK), (6, 3, BONES), (20, -3, TEARS), (2, 1, SCULK), (-1, 1, BONES)):  # fmt: skip
        if (x, DEEP + 1, z) in air:
            B[x, DEEP + 1, z] = b
    for x in (5, 21):
        z = round(2 * math.sin(x / 5))
        B[x, DEEP + 3, z] = "soul_lantern[hanging=true]"


def well(B):
    """The well of Okiku, wide enough for one: a ladder goes down to the tunnel."""
    for x in (-1, 0, 1):
        for z in (-1, 0, 1):
            if x or z:
                for y in range(DEEP + 4, Y + 1):
                    B[x, y, z] = "mossy_stone_bricks"
                B[x, Y + 1, z] = "stone_bricks" if hsh(x, z, 212) < 0.5 else "cracked_stone_bricks"
            if x and z:
                for y in (2, 3, 4):
                    B[x, Y + y, z] = "dark_oak_fence"
            B[x, Y + 5, z] = "deepslate_tiles" if not (x and z) else "deepslate_tile_slab"
    B[0, Y + 6, 0] = "deepslate_tile_slab"
    for y in range(DEEP + 1, Y + 2):
        B[0, y, 0] = "ladder[facing=south]"
        if y < DEEP + 4:
            B[0, y, -1] = "mossy_stone_bricks"
    for x, z, b in ((-3, -3, SOUL), (4, -2, STUMP), (-4, 2, FACE)):
        B[x, Y + 1, z] = b


def crypt(B):
    """A small mausoleum in the graveyard, stairs going down to the tunnel."""
    cx, cz = 30, round(2 * math.sin(26 / 5))
    for x in range(-4, 5):
        for z in range(-3, 4):
            for y in range(Y + 1, Y + 9):
                B.pop((cx + x, y, cz + z), None)
            B[cx + x, Y, cz + z] = "polished_blackstone" if (x + z) % 2 else "deepslate_tiles"
            rim = abs(x) == 4 or abs(z) == 3
            if rim and not (x == 4 and abs(z) < 2):
                for y in range(1, 5):
                    B[cx + x, Y + y, cz + z] = (
                        "polished_blackstone_bricks" if abs(x) == 4 and abs(z) == 3 or y == 4 else "cracked_stone_bricks" if hsh(x + y, z, 213) < 0.4 else "stone_bricks"
                    )  # fmt: skip
    d = Draw(cx, cz)
    gable(d, 4, 3, Y + 5, ("deepslate_tiles", "deepslate_tile_slab"))
    for x in range(-4, 5):
        for z in range(-3, 4):
            d.p(x, Y + 5, z, "dark_oak_planks")
    B.update(d.B)
    for k in range(7):  # the way down, from the back wall to the front of the tunnel
        x = cx + 2 - k
        for z in (-1, 0, 1):
            for y in range(Y - k + 1, Y + (5 if k < 4 else -k + 4)):
                if y <= Y and (cx - 4 <= x):
                    B.pop((x, y, cz + z), None)
                elif y <= Y - k + 3:
                    B.pop((x, y, cz + z), None)
            B[x, Y - k, cz + z] = "deepslate_brick_stairs[facing=east]" if k else "polished_blackstone"
            B[x, Y - k - 1, cz + z] = "deepslate_bricks"
        for s in (-2, 2):
            for y in range(Y - k - 1, Y + 1):
                B[x, y, cz + s] = "deepslate_bricks"
    for x in range(cx - 7, cx - 4):  # its roof, outside the walls
        for z in (-1, 0, 1):
            B[x, Y, cz + z] = "podzol"
            B[x, Y - 1, cz + z] = "deepslate_bricks"
    for x, z, b in ((3, -2, STELE), (3, 2, SOUL), (-3, -2, TEARS), (-3, 2, BONES)):
        B[cx + x, Y + 1, cz + z] = b
    B[cx, Y + 4, cz + 2] = "soul_lantern[hanging=true]"


def graves(B):
    """Rows of tombs between low walls, red lilies on the earth."""
    x1, x2, z1, z2 = GRAVES
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            rim = x == x1 or z in (z1, z2)
            opening = x == x1 and abs(z - 3) < 3 or abs(x - 20) < 2 and z in (z1, z2)
            if far(x, z) > 37 or (x, Y, z) not in B:
                continue
            if rim and not opening:
                B[x, Y + 1, z] = "mossy_stone_bricks" if hsh(x, z, 214) < 0.6 else "cracked_stone_bricks"
                if (x + z) % 5 == 0:
                    B[x, Y + 2, z] = "polished_blackstone_wall"
                    if (x + z) % 10 == 0:
                        B[x, Y + 3, z] = "soul_lantern"
            elif not rim and abs(x - 30) > 6 and x % 3 == 0 and z % 4 == 0 and (x, Y + 1, z) not in B:
                q = hsh(x, z, 215)
                if abs(z - 1 - 2 * math.sin(x / 7)) < 1.8:
                    continue
                B[x, Y + 1, z] = STELE if q < 0.35 else STONE if q < 0.6 else "polished_blackstone_wall"
                if q < 0.8:
                    B[x, Y + 2, z] = (
                        "stone_brick_wall" if q < 0.4 else SOUL if q < 0.62 else "mossy_cobblestone_wall"
                    )
                B[x, Y, z + 1] = "podzol"
                if (x, Y + 1, z + 1) not in B:
                    B[x, Y + 1, z + 1] = "poppy" if q < 0.6 else "red_tulip"
    for x, z, b in (
        (15, -10, TUB),
        (24, 11, BONES),
        (17, 11, STUMP),
        (22, -11, SHROUD),
        (34, 11, MOURN),
        (14, 9, FACE),
    ):
        if (x, Y + 1, z) not in B:
            B[x, Y + 1, z] = b


def ruin(H, seed, hw, hd):
    """Time has gone through a house: holes in its roof and its walls, webs under its beams."""
    F = Y + 1
    for (x, y, z), b in list(H.items()):
        inside = abs(x) < hw and abs(z) < hd
        hole = noise(x + 60 + seed * 9, z + y + 60, 4, 216) > 0.66
        if y > F + 5 and hole and "ladder" not in b and "planks" not in b.replace("dark_oak_planks", ""):
            del H[x, y, z]
        elif not inside and F + 1 < y < F + 4 and "glass" in b and hsh(x + y, z, seed + 217) < 0.6:
            del H[x, y, z]
    for (x, y, z), b in list(H.items()):  # nothing hangs in the air
        if "hanging=true" in b and (x, y + 1, z) not in H:
            del H[x, y, z]
        elif "wall_banner" in b and (x, y, z - 1) not in H:
            del H[x, y, z]
        elif b == "lantern" and (x, y - 1, z) not in H:
            del H[x, y, z]


OLD = {
    "calcite": "stripped_pale_oak_wood",
    "stripped_mangrove_log": "dark_oak_log",
    "bamboo_mosaic": "spruce_planks",
    "stripped_bamboo_block": "stripped_spruce_wood",
    "white_stained_glass": "gray_stained_glass",
    "red_wall_banner": None,
}


def centre(d, kind):
    F = Y + 2
    if kind == "deuil":  # a wake: a shroud between four lanterns
        for z in (-2, -1, 0):
            d[0, F, z] = SHROUD
        for x, z in ((-2, -2), (2, -2), (-2, 1), (2, 1)):
            d[x, F, z] = SOUL
    elif kind == "grimoires":
        for x in (-2, 2):
            for z in (-2, -1, 1, 2):
                for y in (F, F + 1):
                    d[x, y, z] = BOOK if (z + y) % 3 else TEARS
        d[0, F, -2] = SCULK
    elif kind == "boucher":
        for x in (-1, 0, 1):
            d[x, F, -1] = "spruce_slab[type=top]"
        for x, b in ((-2, CAUL), (2, WART), (3, BONES)):
            d[x, F, -1] = b
    elif kind == "poupees":  # dolls sitting in rows, all looking at the door
        for x in (-3, -1, 1, 3):
            for k, z in enumerate((-1, -3)):
                d[x, F, z] = HAY if (x + k) % 4 else CUSH
                d[x, F + 1, z] = "carved_pumpkin[facing=south]" if (x + z) % 3 else JACK
    else:
        d[0, F, 0] = ROTTEN
        d[1, F, -1] = SCULK


def houses(B):
    air = set()
    for i, (x, z, n, hw, hd, up, kind, theme) in enumerate(HOUSES):
        H = house(hw, hd, up, theme, i + 60, ("deepslate_tiles", "deepslate_tile_slab"))
        repaint(H, OLD)
        ruin(H, i, hw, hd)
        centre(H, kind)
        for (a, y, b), k in spin(H, n).items():
            B[x + a, y, z + b] = "soul_lantern[hanging=true]" if k.startswith("lantern[") and i % 2 else k
        w, d = (hd, hw) if n % 2 else (hw, hd)
        air |= {
            (x + a, y, z + b)
            for a in range(-w, w + 1)
            for b in range(-d, d + 1)
            for y in range(Y + 2, Y + 17)
            if (x + a, y, z + b) not in B
        }
    return air


def temple(B):
    """A hall on its terrace, half of its roof fallen in; on the altar, two red eyes."""
    cx, cz, y = 0, -28, Y + TERRACE
    d = Draw(cx, cz)
    hw, hd = 8, 6
    for x in range(-hw - 1, hw + 2):
        for z in range(-hd - 1, hd + 2):
            d.p(x, y, z, "dark_oak_planks" if (x + z) % 4 else "stripped_dark_oak_wood")
    for x in range(-hw, hw + 1):
        for z in range(-hd, hd + 1):
            if abs(x) == hw or abs(z) == hd:
                post = (
                    (x % 4 == 0 and abs(z) == hd)
                    or (z % 4 == 2 and abs(x) == hw)
                    or (abs(x) == hw and abs(z) == hd)
                )
                for k in range(1, 8):
                    if post:
                        d.p(x, y + k, z, "crimson_stem")
                    elif z == hd and abs(x) < 4 or abs(x) == hw and abs(z) < 2 and k < 4:
                        if k == 7:
                            d.p(x, y + k, z, "stripped_dark_oak_log[axis=x]")
                    elif k in (1, 7) or noise(x + z + 90, k + 40, 3, 218) < 0.55:
                        d.p(
                            x,
                            y + k,
                            z,
                            "dark_oak_planks"
                            if k in (1, 7)
                            else "gray_stained_glass"
                            if (x + z) % 3
                            else "stripped_pale_oak_wood",
                        )
    gable(d, hw, hd, y + 8, ("deepslate_tiles", "deepslate_tile_slab"))
    for (x, k, z), _ in list(d.B.items()):
        if k > y + 7 and noise(x + 70, z + 70, 6, 219) > 0.55:
            del d.B[x, k, z]
    for x, z in ((-4, -2), (4, -2), (-4, 2), (4, 2)):
        d.p(x, y + 8, z, "stripped_dark_oak_log[axis=x]")
        for t in range(-8, 9):
            d.p(t, y + 8, z, "stripped_dark_oak_log[axis=x]")
        d.p(x, y + 7, z, "soul_lantern[hanging=true]")
    for x in range(-3, 4):  # the altar and the mask behind it
        d.p(x, y + 1, -4, "polished_blackstone")
        for k in range(2, 7):
            face = math.hypot(x / 3.2, (k - 4) / 2.6) < 1
            if face:
                eye = abs(x) in (1, 2) and k == 5
                mouth = k == 3 and abs(x) < 2
                d.p(
                    x, y + k, -5, "shroomlight" if eye else "black_concrete" if mouth else "red_nether_bricks"
                )
    for x, b in ((-3, SOUL), (3, SOUL), (0, BONES)):
        d.p(x, y + 2, -4, b)
    for x, z, b in ((-7, -5, STELE), (7, -5, BOOK), (-7, 4, TUB), (7, 4, SHROUD), (-6, 0, CUSH), (6, 1, MOURN), (-3, 0, CUSH), (3, 0, CUSH), (-3, 3, CUSH), (3, 3, WART)):  # fmt: skip
        d.p(x, y + 1, z, b)
    B.update(d.B)
    for s in (-1, 1):
        for x, z, b in ((12, -19, STONE), (12, -36, STELE), (11, -24, FACE)):
            B[s * x, y + 1, z] = b
        B[s * 5, y + 1, -18] = "polished_blackstone"
        B[s * 5, y + 2, -18] = JACK if s > 0 else FACE


def gates(B):
    """The way in: old gates one behind the other, some broken."""
    for k, z in enumerate(range(12, 37, 4)):
        T = {}
        gate(T, 0, Y, z, 3, 7 + k % 2, 0)
        gone = k in (2, 5)
        for (x, y, c), b in T.items():
            if gone and (x > 1 and y > Y + 3 or y > Y + 5 and noise(x + 30, c + y, 3, 220) > 0.4):
                continue
            if "lantern" in b:
                continue
            B[x, y, c] = b
    for z in range(9, 39):
        for x in (-1, 0, 1):
            if (x, Y, z) in B and height(x, z) == Y:
                B[x, Y, z] = "mossy_cobblestone" if hsh(x, z, 221) < 0.5 else "cracked_stone_bricks"
    for z in (14, 22, 30):
        for s in (-1, 1):
            B[s * 5, Y + 1, z] = "polished_blackstone_wall"
            B[s * 5, Y + 2, z] = SOUL


def swamp(B):
    """The black pond: a plank bridge, an islet with its small shrine, and a hand out of the water."""
    px, pz, r = POND
    for x in range(px - 2, px + 3):
        for z in range(pz - 10, pz - 5):
            if math.dist((x, z), (px + 1, pz - 8)) < 2.7:
                for y in range(Y - 2, Y + 1):
                    B[x, y, z] = "mud" if y < Y else "pale_moss_block"
    B[px + 1, Y + 1, pz - 9] = "polished_blackstone"
    B[px + 1, Y + 2, pz - 9] = SOUL
    B[px, Y + 1, pz - 7] = FACE
    for x in range(px + 2, px + r + 2):  # planks, one missing here and there
        for z in (pz, pz + 1):
            if B.get((x, Y, z)) == "water" and hsh(x, z, 222) < 0.85:
                B[x, Y, z] = "spruce_planks"
    T = {}
    hand(T, px - 3, pz + 3, -1)
    for (x, y, z), b in T.items():
        y += Y - WATER - 2
        if B.get((x, y, z), "water") == "water" and far(x, z) < EDGE - 1 and y >= Y - 1:
            B[x, y, z] = b


def forest(B):
    """Dead trees to the north west and on the hills; a few small places between them."""
    grown = []
    spots = sorted(((x, z) for x in range(-49, 50) for z in range(-49, 50)), key=lambda c: hsh(*c, 223))
    for x, z in spots:
        y, d = height(x, z), far(x, z)
        wood = x < -17 and z < -14
        if (
            not (wood or d > 39)
            or d > 47
            or (x, y, z) not in B
            or (x, y + 1, z) in B
            or terrace(x, z)
            or pond(x, z)
        ):
            continue
        q = hsh(z, x, 224)
        space = 5 if wood else 7
        if all(math.dist((x, z), t) > space for t in grown) and all(
            abs(x - h[0]) > h[3] + 3 or abs(z - h[1]) > h[4] + 3 for h in HOUSES
        ):
            grown.append((x, z))
            dead(B, x, y, z, 7 + int(6 * q), 900 + len(grown))
        elif q < 0.03:
            B[x, y + 1, z] = pick(
                hsh(x, z, 225), (STUMP, 0.35), (STONE, 0.2), (BONES, 0.15), (FACE, 0.15), (SOUL, 0.15)
            )
        elif q < 0.05:
            rock(B, x, y + 1, z, 1, int(q * 999))
        elif q < 0.14 and B[x, y, z] in ("podzol", "coarse_dirt"):
            B[x, y + 1, z] = "dead_bush"


def pavilion(B):
    T = {}
    lodge(T)
    repaint(T, BLACK)
    B.update(T)


ZONES = (
    (lambda x, z: x > 11 and -14 < z < 15, (STELE, STONE, BONES, SOUL, SHROUD, MOURN, STUMP)),
    (lambda x, z: x < -16 and z < -12, (STUMP, JACK, STONE, FACE, HAY, SCULK, BONES)),
    (lambda x, z: x < -10 and z > 14, (ROTTEN, TUB, JACK, STUMP, SCULK, CAUL, TEARS)),
    (lambda x, z: z < -14, (STONE, TEARS, TUB, SOUL, BOOK, MOURN, CUSH, JACK)),
    (lambda x, z: True, (TUB, HAY, CAUL, FACE, JACK, ROTTEN, WART, SHROUD, MOURN, TEARS, CUSH, SCULK, BOOK)),
)


def maudit(g):
    B = {}
    land(B)
    gates(B)
    graves(B)
    tunnel(B)
    well(B)
    crypt(B)
    air = houses(B)
    temple(B)
    swamp(B)
    forest(B)
    T = {}
    moon(T, Y + 26)
    B.update({(x + 8, y, z): b for (x, y, z), b in T.items()})
    for c in air:
        B.pop(c, None)
    for k, (x, z) in enumerate(((-6, -11), (7, -10), (-22, 2), (-7, 9), (8, 17), (23, 17), (-34, 6), (-24, -11), (37, 18), (6, 34), (-8, 33))):  # fmt: skip
        if (x, Y + 1, z) not in B and height(x, z) == Y and not pond(x, z):  # crooked lanterns
            B[x, Y + 1, z] = "dark_oak_fence"
            B[x, Y + 2, z] = "dark_oak_fence"
            B[x, Y + 3, z] = "soul_lantern" if k % 3 else "shroomlight"
    return settle(
        B, g, "maudit", PROPS, ZONES, HOUSES, START, (0, 0), dark=5, glow=10, most=240, wall=("deepslate_bricks", "crimson_planks", "shroomlight"), lodge=pavilion,
    )  # fmt: skip


if __name__ == "__main__":
    maudit(dict(x=0))
