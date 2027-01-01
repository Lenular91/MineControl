"""Rush: two shrines on the water, a few strides apart, on a clear morning above the clouds.

Each side is a phoenix hall: a great hall, two covered galleries that open their arms around a lagoon and, in the
middle of the water, the bed on its deck. Vermilion under the cherry trees for the red team, teal under the
wisterias for the blue one. Between them a great gate stands in its pool, where gold appears. In the distance,
the red mountain of the prints. Drawn around (0, 0); a side is drawn once, looking east.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import (
    AROUND,
    BEAM,
    GARDEN,
    KINDS,
    Draw,
    far,
    flag,
    haze,
    hipped,
    isle,
    lamp,
    on,
    paste,
    pavilion,
    petals,
    pine,
    rocks,
    scatter,
    spin,
    tiled,
    tree,
    waiting_room,
)
from outils.dessin.pagoda import RED

Y = 100  # ground, decks: players stand one block higher; the water is one block below
HOME = 45  # from the middle to the heart of a side
LOW = 84  # who falls below is lost
TOP = 124  # nothing is built above
FORGE = (-13, 0)
# One pile for each player of a team, by how many they are
PILES = (
    (FORGE,),
    ((-14, -2), (-14, 2)),
    ((-14, -2), (-14, 2), (-11, 0)),
    ((-14, -2), (-14, 2), (-11, -2), (-11, 2)),
    ((-14, -2), (-14, 2), (-11, -2), (-11, 2), FORGE),
)
SPAWN = (-9, 0)
# Four shopkeepers along the two sides of the hall, behind their counters
STALLS = {"batisseur": (-12, -5), "artificier": (-8, -5), "tavernier": (-8, 5), "armurier": (-12, 5)}
CHEST, SAFE = (-6, -3), (-6, 3)  # of the team, of the player
ISLET = 31  # from the middle, north and south: where diamonds fall
BED = 4  # its foot; the head is one block further
HALL = (-10, 0)  # its centre
WING = 15  # the galleries, on both sides

SHORE = dict(
    GARDEN,
    turf=(("grass_block", 0.86), ("moss_block", 0.14)),
    rock=(("stone", 0.3), ("andesite", 0.26), ("calcite", 0.22), ("tuff", 0.22)),
    deep=(("deepslate", 0.35), ("prismarine", 0.2), ("tuff", 0.3), ("dark_prismarine", 0.15)),
    gem=("light_blue_stained_glass", "sea_lantern", "light_blue_stained_glass_pane"),
)
KINDS["glycine"] = ("dark_oak_wood", (("oak_leaves", 0.7), ("mangrove_leaves", 0.3)), "pearlescent_froglight")
STYLES = dict(
    rivages=dict(tree="cerisier", floor="pink_petals", more={}),
    glycines=dict(
        tree="glycine",
        floor="wildflowers",
        more={
            "stripped_mangrove_log": "stripped_warped_stem",
            "mangrove_planks": "warped_planks",
            "mangrove_fence": "warped_fence",
            "deepslate_tiles": "dark_prismarine",
            "deepslate_tile_slab": "dark_prismarine_slab",
        },
    ),
)


def gallery(d, x1, x2, z, out, base):
    """A covered way along x, open on the lagoon: « out » is the side of its railing."""
    for x in range(x1, x2 + 1):
        post_ = (x - x1) % 4 == 0
        for b in range(-2, 3):
            d.p(x, Y, z + b, "stripped_dark_oak_wood" if abs(b) == 2 else "spruce_planks")
            if abs(b) == 2:
                d.p(x, Y - 1, z + b, "dark_oak_log" if post_ else "dark_oak_slab[type=top]")
                for k in range(1, base - Y):
                    if post_:
                        d.p(x, Y + k, z + b, "polished_blackstone" if k == 1 else RED)
                d.p(x, base, z + b, f"{BEAM}[axis=x]")
                if post_:
                    d.p(x, base - 1, z + b, RED)
                elif (x - x1) % 4 in (1, 3):
                    side = "west" if (x - x1) % 4 == 1 else "east"
                    d.p(x, base - 1, z + b, f"dark_oak_stairs[facing={side},half=top]")
        if not post_:
            d.p(x, Y + 1, z + 2 * out, "mangrove_fence")
        for b in range(-4, 5):
            k = 4 - abs(b)
            half = base * 2 + 1 + (0, 1, 2, 4, 5)[k]
            y = tiled(d, x, z + b, half, k)
            if k > 1:
                d.p(x, y - 1, z + b, "dark_oak_planks" if x % 2 else "stripped_dark_oak_wood")
        if (x - x1) % 4 == 2:
            d.p(x, base, z, "lantern[hanging=true]")


def phoenix(d, x, y, z, s):
    """A golden bird on the ridge, its wings open; s: the way it looks at."""
    ahead, back = ("south", "north") if s > 0 else ("north", "south")
    for a, b, c, k in (
        (0, 0, 0, "gold_block"),
        (0, 1, 0, "gold_block"),
        (0, 2, 1, "gold_block"),
        (0, 2, 2, f"bamboo_stairs[facing={back}]"),
        (0, 1, -1, f"bamboo_stairs[facing={ahead}]"),
        (0, 2, -2, "raw_gold_block"),
        (0, 3, -3, "bamboo_slab"),
        (-1, 1, 0, "bamboo_slab[type=top]"),
        (1, 1, 0, "bamboo_slab[type=top]"),
        (-2, 2, 0, "bamboo_slab"),
        (2, 2, 0, "bamboo_slab"),
        (0, 3, 1, "lightning_rod[facing=up]"),
    ):
        d.p(x + a, y + b, z + c * s, k)


# ---------------------------------------------------------------------- a side
def hall():
    """The great hall, open on the lagoon: forge, shops and chests under two roofs and two golden birds."""
    d = Draw(*HALL)
    rx, rz = 5, 8
    for x in range(-rx, rx + 1):
        for z in range(-rz, rz + 1):
            edge = abs(x) == rx or abs(z) == rz
            d.p(
                x,
                Y,
                z,
                "stripped_dark_oak_wood" if edge else "spruce_planks" if (x + 30) % 3 else "dark_oak_planks",
            )
            d.p(x, Y - 1, z, "dark_oak_planks")
    posts = [(x, z) for x in (-rx, 0, rx) for z in (-rz, -4, 4, rz) if x or abs(z) == rz]
    top = Y + 6
    for x, z in posts:
        for k in range(1, 7):
            d.p(x, Y + k, z, "polished_blackstone" if k == 1 else RED)
        d.p(x, Y - 1, z, "dark_oak_log")
    for x in range(-rx, rx + 1):
        for z in range(-rz, rz + 1):
            if abs(x) == rx or abs(z) == rz:
                d.p(x, top, z, BEAM + ("[axis=z]" if abs(x) == rx else "[axis=x]"))
                if (x, z) not in posts:
                    d.p(x, top - 1, z, "mangrove_planks" if (x + z) % 2 else "birch_planks")
    for z in range(-rz + 1, rz):  # the wall at the back: paper and wood
        if abs(z) != 4:
            for k in range(1, 5):
                d.p(
                    -rx,
                    Y + k,
                    z,
                    BEAM + "[axis=z]"
                    if k in (1, 4)
                    else "white_stained_glass"
                    if abs(z) % 4 == 2
                    else "white_concrete",
                )
    for s in (-1, 1):  # half of the sides, so that the galleries go in
        for x in range(-rx + 1, 0):
            if x > -rx + 3:
                continue
            for k in range(1, 5):
                d.p(x, Y + k, s * rz, BEAM + "[axis=x]" if k in (1, 4) else "white_concrete")
    # a painted ceiling, its lanterns
    for x in range(-rx + 1, rx):
        for z in range(-rz + 1, rz):
            d.p(x, top + 1, z, "dark_oak_planks" if x % 3 and z % 4 else "stripped_mangrove_log[axis=z]")
    for x, z in ((-2, -4), (-2, 4), (2, 0), (3, -4), (3, 4)):
        d.p(x, top, z, "lantern[hanging=true]")
    hipped(d, rx + 3, rz + 3, top, (0, 0, 1, 2, 3, 4, 4), (3, 6))
    # the second floor
    b = top + 4
    for x in range(-2, 3):
        for z in range(-5, 6):
            if abs(x) == 2 or abs(z) == 5:
                corner = abs(x) == 2 and abs(z) in (5, 2)
                for k in range(-1, 4):
                    d.p(
                        x,
                        b + k,
                        z,
                        RED
                        if corner
                        else "ochre_froglight"
                        if k in (0, 1) and (abs(z) in (0, 4) if abs(x) == 2 else x == 0)
                        else "white_concrete"
                        if k < 3
                        else BEAM + ("[axis=z]" if abs(x) == 2 else "[axis=x]"),
                    )
    hipped(d, 6, 9, b + 3, (0, 0, 1, 2, 4, 6, 7))
    ridge = max(y for (x, y, z) in d.B if (x, z) == (HALL[0], HALL[1]))
    for z in range(-3, 4):
        d.p(0, ridge + 1, z, "polished_blackstone" if abs(z) < 3 else "chiseled_polished_blackstone")
    for s in (-1, 1):
        phoenix(d, 0, ridge + 2, 3 * s, s)
    # the forge: where bronze, iron and gold appear
    fx = FORGE[0] - HALL[0]
    for a in range(-1, 2):
        for c in range(-2, 3):
            d.p(
                fx + a,
                Y,
                c,
                "chiseled_polished_blackstone"
                if (a, c) == (0, 0)
                else "@_concrete"
                if abs(a) == 1 and abs(c) == 2
                else "waxed_copper_block"
                if abs(c) < 2
                else "polished_blackstone_bricks",
            )
    # the counters of the shops, the chests on both sides of the way in
    for s in (-1, 1):
        for a in range(-4, 4):
            d.p(
                a,
                Y + 1,
                s * 4,
                "chiseled_copper"
                if a % 4 == 0
                else f"spruce_trapdoor[facing={'south' if s < 0 else 'north'},half=top,open=false]",
            )
            d.p(a, Y + 1, s * 7, "bamboo_block[axis=y]" if a % 2 else "hay_block")
            for c, up in ((4, 4), (5, 5)):
                d.p(a, Y + up, s * c, "@_concrete" if a % 2 == 0 else "white_concrete")
    for (x, z), k in ((CHEST, "barrel[facing=up]"), (SAFE, "ender_chest[facing=west]")):
        d.p(x - HALL[0], Y + 1, z, k)
        d.p(x - HALL[0], Y, z, "stone_bricks")
    return d.B


def lagoon(B, T):
    """Turquoise water inside the arms of the shrine, over sand and a few lights."""
    wet = set()
    for (x, z), y in list(T.items()):
        d = math.hypot((x - 1) / 11.5, z / 13.2) + 0.1 * (noise(x + 60, z + 60, 4, 611) - 0.5)
        if d < 1:
            wet.add((x, z))
            for k in range(Y, y + 5):
                B.pop((x, k, z), None)
            deep = 1 + (d < 0.88) + (d < 0.6)
            for k in range(1, deep + 1):
                B[x, Y - k, z] = "water"
            B[x, Y - deep - 1, z] = (
                "sea_lantern"
                if hsh(x, z, 612) < 0.03
                else pick(hsh(x, z, 613), ("sand", 0.7), ("prismarine", 0.12), ("gravel", 0.18))
            )
            B[x, Y - deep - 2, z] = "stone"
            if hsh(x, z, 614) < 0.05 and abs(z) > 4:
                B[x, Y, z] = "lily_pad"
        elif d < 1.16:
            for k in range(Y + 1, y + 5):
                B.pop((x, k, z), None)
            B[x, Y, z] = pick(hsh(x, z, 615), ("sand", 0.8), ("grass_block", 0.2))
    return wet


def deck(B):
    """The bed in the middle of the water, a way to the hall and one to the shore."""
    planks = lambda x, z: pick(hsh(x, z, 621), ("spruce_planks", 0.7), ("stripped_spruce_wood", 0.3))
    for x in range(-5, 15):
        for z in range(-1, 2):
            B[x, Y, z] = planks(x, z) if abs(z) < 1 or x % 4 else "stripped_dark_oak_wood"
            if abs(z) == 1 and x % 4 == 0:
                for k in (1, 2):
                    if B.get((x, Y - k, z)) == "water":
                        B[x, Y - k, z] = "dark_oak_log"
    for x in range(BED - 3, BED + 5):
        for z in range(-3, 4):
            edge = x in (BED - 3, BED + 4) or abs(z) == 3
            B[x, Y, z] = (
                "stripped_dark_oak_wood" if edge else "@_concrete" if (x + z) % 2 else "smooth_quartz"
            )
            if x in (BED - 3, BED + 4) and abs(z) == 3:
                for k in (1, 2, 3):
                    if B.get((x, Y - k, z)) == "water":
                        B[x, Y - k, z] = "dark_oak_log"


def side(kind):
    """An isle, its shrine and its garden, around its heart; the front looks to the east."""
    B, style = {}, STYLES[kind]
    s = 601 + len(kind)

    def hill(x, z, t):
        out = max(0, -x - 17) * 0.5 + max(0, abs(z) - 18) * 0.6
        return round(min(2, out) * min(1, t * 4))

    T = isle(
        B,
        ((0, 0, 18), (-9, 9, 13), (-9, -9, 13), (5, 11, 10), (5, -11, 10)),
        Y,
        20,
        s,
        SHORE,
        hill,
        rough=0.12,
    )
    wet = lagoon(B, T)
    # the quay one leaves from
    for x in range(12, 21):
        for z in range(-3, 4):
            edge = abs(z) == 3 or x == 20
            for k in range(1, 5):
                B.pop((x, Y + k, z), None)
            if x > 14 or (x, z) not in wet:
                B[x, Y, z] = (
                    "stripped_dark_oak_wood" if edge else "spruce_planks" if x % 4 else "dark_oak_planks"
                )
                if x > 15:
                    B.setdefault(
                        (x, Y - 1, z), "dark_oak_log" if edge and x % 4 == 0 else "dark_oak_slab[type=top]"
                    )
                    if edge and x % 4 == 0 and abs(z) == 3:
                        for k in (2, 3, 4):
                            B.setdefault((x, Y - k, z), "dark_oak_fence")
    deck(B)
    h = Draw()
    for z in (-WING, WING):
        out = 1 if z > 0 else -1
        gallery(h, -12, 7, z, out, Y + 5)
    across = Draw()
    gallery(across, -WING + 1, -8, HALL[0], 0, Y + 5)
    arms = {}
    for (x, y, z), b in across.B.items():  # the same way, along z, on both sides of the hall
        q = b.replace("axis=x", "axis=q").replace("axis=z", "axis=x").replace("axis=q", "axis=z")
        q = q.replace("facing=west", "facing=north").replace("facing=east", "facing=south")
        arms[z, y, x] = q
        f = q.replace("facing=north", "facing=q").replace("facing=south", "facing=north")
        arms[z, y, -x] = f.replace("facing=q", "facing=south")
    B.update(arms)
    for c, b in h.B.items():
        if not (c in arms and "slab" in b and "tile" not in b):
            B[c] = b
    for x, z in ((HALL[0], -WING), (HALL[0], WING), (9, -WING), (9, WING)):
        p = pavilion(Y, 3, 6, over=2, floor="spruce_planks")
        for c in [c for c in B if abs(c[0] - x) <= 5 and abs(c[2] - z) <= 5 and c[1] > Y]:
            if max(abs(c[0] - x), abs(c[2] - z)) <= 3 or c[1] > Y + 5:
                del B[c]
        paste(B, p.B, x, z)
        for a in (-3, 3):
            for c in (-3, 3):
                B.setdefault((x + a, Y - 1, z + c), "dark_oak_log")
        B[x, Y + 5, z] = "lantern[hanging=true]"
    B.update(hall())
    return B, T, style, wet


def garden(B, T, style, wet, s):
    """Trees behind the shrine and on the shore, stones, petals."""
    keep = {(x, y, z) for x in range(-18, 22) for y in range(Y + 1, Y + 9) for z in range(-6, 7)}
    keep |= {(x, y, z) for x in range(-16, 13) for y in range(Y + 1, Y + 6) for z in range(-18, 19)}
    kind = style["tree"]
    free = lambda x, z: (x, z) in T and (x, z) not in wet and (x, Y + 1, z) not in B
    for x, z, size, k in (
        (-19, 6, "ancien", 1),
        (-19, -7, "grand", 2),
        (13, 9, "pleureur" if kind == "glycine" else "grand", 3),
        (13, -9, "pleureur" if kind == "glycine" else "moyen", 4),
        (-2, 20, "moyen", 5),
        (-1, -20, "moyen", 6),
    ):
        if (x, z) in T:
            tree(B, x, z, T[x, z], kind, size, k + s, 1, keep)
    for x, z in ((15, 5), (15, -5)):
        if free(x, z):
            lamp(B, x, z, T[x, z])
    for x, z, r in ((14, 13, 1), (-17, 14, 1), (-18, -13, 2), (10, 6, 1), (9, -7, 1)):
        if (x, z) in T:
            rocks(B, x, Y - 1 if (x, z) in wet else T[x, z], z, r, 631 + s)
    for x, z, f in ((17, 5, 1), (17, -5, 1), (13, 5, 1), (13, -5, 1)):
        if (x, z) in T and (x, Y + 1, z) not in B:
            flag(B, x, Y, z, f)
    scatter(B, T, 632 + s, ("short_grass", 0.45), ("fern", 0.3), ("bush", 0.25), share=0.22)
    for (x, z), y in T.items():
        if on(B, x, y, z) and hsh(x, z, 633 + s) < 0.5:
            B[x, y + 1, z] = petals(style["floor"], x, z)


# ---------------------------------------------------------------------- the middle
def great_gate(B):
    """The gate that stands in the water, as high as a house: two trunks, four posts that hold them."""
    red, dark = RED, "deepslate_tiles"
    for s in (-1, 1):
        for y in range(Y - 2, Y + 12):  # the trunks lean a little towards each other
            w = 7 - (y > Y + 5)
            for a, c in ((0, 0), (1, 0), (0, 1), (1, 1)):
                B[a, y, s * w + (c if s > 0 else -c)] = "polished_blackstone" if y < Y + 1 else red
        for x in (-4, 5):
            for y in range(Y - 2, Y + 7):
                B[x, y, s * 7 + (s > 0) * 0] = "polished_blackstone" if y < Y + 1 else red
            B[x, Y + 7, s * 7] = "deepslate_tile_slab"
        for x in range(-4, 6):
            for y in (Y + 3, Y + 6):
                B[x, y, s * 7] = "stripped_mangrove_log[axis=x]"
    for z in range(-9, 10):  # the lower beam, wedges at its ends
        for x in (0, 1):
            B[x, Y + 9, z] = "stripped_mangrove_log[axis=z]"
    for x in (0, 1):
        for y in (Y + 10, Y + 11):
            B[x, y, 0] = "gold_block" if y == Y + 10 else "chiseled_polished_blackstone"
    for z in range(-12, 13):  # the lintel, that rises towards its ends
        k = max(0, abs(z) - 5)
        up = round(k * k / 26)
        for x in range(-1, 3):
            y = Y + 12 + up
            if x in (0, 1):
                B[x, y, z] = "stripped_mangrove_log[axis=z]"
                B[x, y + 1, z] = "stripped_mangrove_log[axis=z]"
                B[x, y + 2, z] = dark
            else:
                B[x, y + 1, z] = "dark_oak_planks"
                B[x, y + 2, z] = "deepslate_tile_slab"
        if abs(z) == 12:
            for x in (0, 1):
                B[x, Y + 13 + up, z] = "polished_blackstone"
    for z in (-4, -2, 2, 4):  # a rope of straw and its papers
        for x in (0, 1):
            B[x, Y + 8, z] = "hay_block[axis=z]"
        B[0, Y + 7, z] = "white_concrete"
    for z in (-3, -1, 1, 3):
        for x in (0, 1):
            B[x, Y + 8, z] = "hay_block[axis=z]"
    for x in (0, 1):
        B[x, Y + 8, 0] = "hay_block[axis=z]"
    for z in (-5, 5):
        B[0, Y + 8, z] = "iron_chain"
        B[0, Y + 7, z] = "lantern[hanging=true]"


def middle():
    B = {}
    T = isle(B, ((0, 0, 12), (0, 7, 9), (0, -7, 9)), Y, 19, 641, SHORE, lambda x, z, t: 0, rough=0.12)
    for (x, z), y in list(T.items()):
        d = math.hypot(x / 8.4, z / 11.5) + 0.1 * (noise(x + 60, z + 60, 4, 642) - 0.5)
        if d < 1:
            deep = 1 + (d < 0.8)
            B.pop((x, Y, z), None)
            for k in range(1, deep + 1):
                B[x, Y - k, z] = "water"
            B[x, Y - deep - 1, z] = "sea_lantern" if hsh(x, z, 643) < 0.05 else "sand"
            B[x, Y - deep - 2, z] = "stone"
        elif d < 1.2:
            B[x, Y, z] = pick(hsh(x, z, 644), ("sand", 0.75), ("grass_block", 0.25))
    for x in range(-13, 14):  # the way through the gate
        for z in range(-2, 3):
            if (x, z) in T and (abs(z) < 2 or hsh(x, z, 645) < 0.55):
                B[x, Y, z] = pick(
                    hsh(x, z, 646),
                    ("polished_andesite", 0.4),
                    ("stone_bricks", 0.36),
                    ("mossy_stone_bricks", 0.24),
                )
    great_gate(B)
    for x in range(-4, 5):  # where gold appears
        for z in range(-4, 5):
            d = far(x, z)
            if d < 4.3:
                B[x, Y, z] = (
                    "gold_block"
                    if d < 0.5
                    else "polished_deepslate"
                    if d < 1.6
                    else "ochre_froglight"
                    if (x == 0 or z == 0) and d < 2.5
                    else "polished_blackstone_bricks"
                    if d < 3.3
                    else "polished_andesite"
                )
    keep = {(x, y, z) for x in range(-14, 15) for y in range(Y + 1, Y + 8) for z in range(-7, 8)}
    pine(B, -4, 14, Y, 9, 3, keep)
    pine(B, 4, -14, Y, 9, 4, keep)
    tree(B, 7, 13, Y, "cerisier", "moyen", 7, 1, keep)
    tree(B, -7, -13, Y, "cerisier", "moyen", 8, 1, keep)
    for x, z in ((9, 4), (9, -4), (-9, 4), (-9, -4)):
        if (x, z) in T:
            lamp(B, x, z, Y)
    for x, z, r in ((-6, 9, 1), (6, -9, 1), (3, 11, 1), (-3, -11, 1)):
        rocks(B, x, Y - 1, z, r, 647)
    scatter(B, T, 648, ("short_grass", 0.5), ("fern", 0.5), share=0.25)
    for (x, z), y in T.items():
        if on(B, x, y, z) and hsh(x, z, 649) < 0.45:
            B[x, y + 1, z] = petals("pink_petals", x, z)
    return B


def islet():
    """Between the two sides, off the way: an open pavilion where diamonds fall, under a single tree."""
    B = {}
    T = isle(B, ((0, 0, 7), (6, -6, 5)), Y, 13, 691, SHORE, lambda x, z, t: 0, rough=0.12)
    house = pavilion(Y, 3, 6, over=2, floor="spruce_planks")
    paste(B, house.B, 0, 0)
    for x in range(-1, 2):
        for z in range(-1, 2):
            B[x, Y, z] = "diamond_block" if (x, z) == (0, 0) else "polished_deepslate"
    B[0, Y + 5, 0] = "lantern[hanging=true]"
    keep = {(x, y, z) for x in range(-3, 4) for y in range(Y + 1, Y + 8) for z in range(-3, 4)}
    tree(B, 8, -8, Y, "cerisier", "petit", 9, 1, keep)
    scatter(B, T, 692, ("short_grass", 0.5), ("fern", 0.5), share=0.25)
    for (x, z), y in T.items():
        if on(B, x, y, z) and hsh(x, z, 693) < 0.45:
            B[x, y + 1, z] = petals("pink_petals", x, z)
    return B


# ---------------------------------------------------------------------- far away
def mountain(B, cx, cz, y0, h, r):
    """The red mountain at dawn, hollow: green feet in the clouds, snow in its furrows."""
    H = {}
    for a in range(-r, r + 1):
        for c in range(-r, r + 1):
            d = far(a, c)
            an = math.atan2(c, a)
            fold = noise(math.cos(an) * 40 + 80, math.sin(an) * 40 + 80, 5, 651) - 0.5
            t = 1 - d * (1 + 0.1 * fold) / r
            if t > 0:
                H[a, c] = min(h - (d < 3) * 1.2, h * 1.06 * t**1.4), fold
    for (a, c), (y, fold) in H.items():
        low = min((H.get((a + i, c + j), (0, 0))[0] for i, j in AROUND), default=0)
        for k in range(int(y), max(-1, int(min(low, y - 1))) - 1, -1):
            u = (k + 2.5 * noise(a + 90, c + 90, 5, 652)) / h
            snow = 0.72 + 0.42 * fold + 0.05 * hsh(a, c, 653)
            q = hsh(a + k * 3, c - k, 654)
            if u > snow:
                b = pick(q, ("snow_block", 0.75), ("calcite", 0.25))
            elif u > 0.62:
                b = pick(q, ("brown_terracotta", 0.5), ("granite", 0.3), ("terracotta", 0.2))
            elif u > 0.34:
                b = pick(q, ("terracotta", 0.45), ("orange_terracotta", 0.35), ("granite", 0.2))
            elif u > 0.24:
                b = pick(q, ("packed_mud", 0.5), ("green_terracotta", 0.5))
            else:
                b = pick(q, ("green_terracotta", 0.6), ("moss_block", 0.4))
            B[cx + a, y0 + k, cz + c] = b


def ship(B, cx, y, cz):
    """A treasure ship that sails on the clouds, its hold full of gold."""
    P = lambda a, b, c, k: B.__setitem__((cx + a, y + b, cz + c), k)
    for a in range(-11, 12):
        u = abs(a) / 11
        w = 4 * (1 - u**3) + (a < -7) * 0.8
        keel = round(5.5 * max(0, u - 0.45) ** 1.5 * 2.4)
        rail = 4 + round(6 * max(0, u - 0.5) ** 1.4 * (1.5 if a < 0 else 1.9))
        for b in range(keel, rail + 1):
            v = min(1, 0.45 + 0.55 * (b - keel) / max(1, rail - keel - 1))
            n = round(w * v)
            for c in range(-n, n + 1):
                skin = abs(c) == n or b == keel
                if skin:
                    P(
                        a,
                        b,
                        c,
                        "stripped_mangrove_wood"
                        if b == rail
                        else "dark_oak_planks"
                        if b % 2
                        else "spruce_planks",
                    )
                elif b == min(rail - 1, keel + 2):
                    P(a, b, c, "spruce_planks")
    for a, b in ((-12, 9), (12, 10)):  # its two ends, that rise to a golden ball
        P(a, b - 2, 0, "stripped_mangrove_wood")
        P(a, b - 1, 0, "stripped_mangrove_wood")
        P(a, b, 0, "gold_block")
    for b in range(3, 20):  # the mast and its great sail, swollen by the wind
        P(-1, b, 0, "stripped_dark_oak_log")
    for b in range(7, 18):
        for c in range(-6, 7):
            swell = round(2.4 * math.cos(c / 6 * 1.3) * math.sin((b - 6.5) / 11 * math.pi) ** 0.7)
            sun = far(b - 12, c) < 3.3
            P(1 + swell, b, c, "red_concrete" if sun else "white_concrete" if c % 3 else "smooth_quartz")
    for c in range(-7, 8):
        P(0, 18, c, "stripped_dark_oak_log[axis=z]")
        P(0, 6, c, "stripped_dark_oak_log[axis=z]")
    P(-1, 20, 0, "gold_block")
    for a, c, k in ((4, -1, 2), (5, 0, 3), (4, 1, 2), (6, 0, 2), (5, 1, 1), (5, -1, 2), (6, 1, 1)):
        for b in range(k):
            P(a, 3 + b, c, pick(hsh(a + b, c, 661), ("gold_block", 0.6), ("raw_gold_block", 0.4)))
    for a in range(-9, -4):  # the cabin at the stern
        for c in range(-2, 3):
            for b in range(3, 8):
                if abs(c) == 2 or a in (-9, -5):
                    P(
                        a,
                        b,
                        c,
                        RED
                        if abs(c) == 2 and a in (-9, -5)
                        else "ochre_froglight"
                        if b == 5 and (a + c) % 2 == 0
                        else "white_concrete",
                    )
            P(a, 8, c, "deepslate_tiles")
    for a in range(-10, -3):
        for c in range(-3, 4):
            if abs(c) == 3 or a in (-10, -4):
                P(a, 8, c, "deepslate_tile_slab")
        P(a, 9, 0, "deepslate_tile_slab")
    for a in (-7, 3, 8):
        for s in (-1, 1):
            n = max((c for (x, b, c) in B if x == cx + a and b == y + 5 and abs(c - cz) < 6), default=None)
            if n is not None:
                P(a, 5, s * (n - cz), "lantern") if (cx + a, y + 5, cz + s * (n - cz)) not in B else None


def beyond(B, x, z, y, r, s, kind):
    """Out of reach, to give depth to the sky."""
    T = isle(B, ((x, z, r), (x + r // 2, z - r // 3, max(2, r - 2))), y, 12, s, SHORE)
    if kind == "pin":
        pine(B, x, z, T[x, z], 8, s)
    else:
        tree(B, x, z, T[x, z], "cerisier", "moyen", s, 1)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, s) < 0.35:
            B[a, h + 1, c] = petals("pink_petals", a, c)


MIST = (  # x, y, z, length and width on each side
    (-16, 72, -44, 24, 6),
    (18, 76, -47, 20, 5),
    (-29, 85, -59, 17, 4),
    (27, 91, -64, 16, 4),
    (-26, 99, -74, 13, 3),
    (24, 104, -80, 10, 3),
    (-46, 78, -70, 16, 5),
    (47, 81, -74, 17, 5),
    (-14, 77, 57, 17, 5),
    (6, 78, 66, 15, 5),
    (-24, 81, 66, 11, 3),
    (24, 83, 58, 10, 3),
)
PLACES = (("rivages", "red", -HOME, 0), ("glycines", "blue", HOME, 2))


def zone(x, z):
    """The biome of a place: the wisterias have their own leaves."""
    return "glycines" if abs(x - HOME) <= 27 and abs(z) <= 30 else None


def rivages(g):
    B = {}
    cx = g["x"]
    mountain(B, 0, -72, 66, 48, 34)
    ship(B, -6, 78, 62)
    for spec in (
        (-62, 52, Y - 12, 5, 671, "pin"),
        (58, 50, Y - 6, 4, 672, "arbre"),
        (-82, -44, Y + 6, 4, 673, "arbre"),
        (84, -42, Y - 4, 5, 674, "pin"),
    ):
        beyond(B, *spec)
    for k, bank in enumerate(MIST):
        haze(B, *bank, 680 + k)
    paste(B, middle(), 0, 0)
    paste(B, islet(), 0, -ISLET)
    paste(B, spin(islet(), 2), 0, ISLET)
    bases, clear = [], []
    for kind, dye, x, n in PLACES:
        D, T, style, wet = side(kind)
        garden(D, T, style, wet, len(kind))
        for c, b in D.items():
            name, _, rest = b.partition("[")
            D[c] = style["more"].get(name, name) + (_ + rest if _ else "")
        paste(B, spin(D, n), x, 0, dye)
        way = 1 if n == 0 else -1
        spot = lambda k, h=1, x=x, way=way: (cx + x + way * k[0], Y + h, way * k[1])

        def box(a, c, r, h, rz=None):
            p, q = spot((a - r, c - (rz or r))), spot((a + r, c + (rz or r)))
            return min(p[0], q[0]), Y + 1, min(p[2], q[2]), max(p[0], q[0]), Y + h, max(p[2], q[2])

        yaw = -90 if n == 0 else 90
        piles = [[spot(k) for k in spots] for spots in PILES]
        sx, _, sz = spot(SPAWN)
        bases.append(
            dict(
                kind=kind,
                spawn=(sx + 0.5, Y + 1, sz + 0.5, yaw),
                bed=(spot((BED, 0)), spot((BED + 1, 0)), "east" if n == 0 else "west"),
                piles=piles,
                under={(a, b, c): B[a - cx, b - 1, c] for spots in piles for a, b, c in spots},
                heart=spot((-3, 0)),
                **{
                    page: (*spot(place), yaw + (90 if place[1] < 0 else -90))
                    for page, place in STALLS.items()
                },
                chest=spot(CHEST),
                safe=spot(SAFE),
            )
        )
        clear += [
            box(*HALL, 4, 4, 7),  # the whole hall: spawn, forge, shops and chests
        ]
    g["gold"] = (cx, Y + 1, 0)
    g["diamonds"] = [(cx, Y + 1, z) for z in (-ISLET, ISLET)]
    clear += [(cx - 2, Y + 1, z - 2, cx + 2, Y + 4, z + 2) for z in (0, -ISLET, ISLET)]
    seats = waiting_room(B, 0, Y + 40, 0, g["glass"])
    g["wait"] = (cx, Y + 41, 1)
    g["starts"] = [(cx + x, y, z, yaw) for x, y, z, yaw in seats]
    g["span"] = (-150, 60)
    g["view"] = (cx + 0.5, Y + 26, 34.5, 180, 34)
    g["low"] = LOW
    g["area"] = (cx - HOME - 30, LOW, -44, cx + HOME + 30, TOP, 44)
    g["bases"] = bases
    g["biomes"] = [(cx + HOME - 27, -30, cx + HOME + 27, 30, "glycines")]
    g["duel"] = dict(goal="fais sauter le lit d'en face !", clear=clear)
    return {(cx + x, y, z): b for (x, y, z), b in B.items()}
