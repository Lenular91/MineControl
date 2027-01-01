"""Houses and what is in them, paths, and hidden lights so that nobody stands in the dark."""

from pagoda import Draw
from pagoda import RED
from collections import deque
from outils.dessin.bruit import hsh
import math
from outils.dessin.bruit import pick
from pagoda import turn

Y = 84  # ground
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


def paving(x, z):
    return pick(
        hsh(x, z, 9),
        ("polished_andesite", 0.35),
        ("andesite", 0.3),
        ("stone_bricks", 0.25),
        ("mossy_stone_bricks", 0.1),
    )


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
