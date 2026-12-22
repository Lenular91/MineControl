"""Great pagoda: four floors and a shrine, drawn around (0,0) then moved in place."""

import re

G = 100
PITCH = 9
F0 = G + 2
RS = (11, 10, 9, 8, 6)  # half width of each floor at the pillars; walls stand one block back
PIL = ((2, 6), (2, 6), (2, 5), (2, 5), (2,))  # pillars between the corners
NEXT = {"south": "west", "west": "north", "north": "east", "east": "south"}


def turn(b, n):
    """Turn a block state by n quarter turns (south -> west -> north -> east)."""
    for _ in range(n % 4):
        b = re.sub(r"facing=(\w+)", lambda m: "facing=" + NEXT.get(m[1], m[1]), b)
        b = re.sub(r"axis=([xz])", lambda m: "axis=" + "xz"["zx".index(m[1])], b)
    return b


RED = "stripped_mangrove_log"
TILE = "deepslate_tiles"
DO = "dark_oak"


class Draw:
    def __init__(s, cx=0, cz=0):
        s.B = {}
        s.c = (cx, cz)

    def p(s, x, y, z, b):
        k = (x + s.c[0], y, z + s.c[1])
        if b is None:
            s.B.pop(k, None)
        else:
            s.B[k] = b

    def has(s, x, y, z):
        return (x + s.c[0], y, z + s.c[1]) in s.B

    def box(s, x1, y1, z1, x2, y2, z2, b):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    s.p(x, y, z, b(x, y, z) if callable(b) else b)

    def four(s, a, y, m, b):
        """The same block on the four sides: a along the side, m outwards, written for the south side."""
        x, z = a, m
        for n in range(4):
            s.p(x, y, z, turn(b, n) if b else None)
            x, z = -z, x


def roof(d, R, inner, base, H, open_=False):
    """Curved roof: H = height in half blocks for each ring from the edge, corners lifted."""
    for x in range(-R, R + 1):
        for z in range(-R, R + 1):
            m = max(abs(x), abs(z))
            if m < inner:
                continue
            k = R - m
            c = m - min(abs(x), abs(z))
            lift = max(0, (4 - c) * (1 - k / 5)) if k < 5 else 0
            S = base * 2 + 2 + H[min(k, len(H) - 1)] + round(lift)
            hip = c == 0
            if S % 2:
                d.p(x, (S - 1) // 2, z, "deepslate_tile_slab")
                y = (S - 1) // 2 - 1
                d.p(x, y, z, TILE if k else "dark_oak_slab[type=top]")
            else:
                y = S // 2 - 1
                d.p(x, y, z, TILE)
            if 0 < k:
                d.p(
                    x,
                    y - 1,
                    z,
                    "dark_oak_planks" if (x if abs(z) == m else z) % 2 else "stripped_dark_oak_wood",
                )
            if hip and k < len(H):
                t = (S + 1) // 2
                d.p(
                    x,
                    t - (0 if S % 2 == 0 else 0),
                    z,
                    "polished_blackstone_slab" if S % 2 == 0 else "polished_blackstone_slab",
                ) if S % 2 == 0 else d.p(x, (S - 1) // 2, z, "polished_blackstone")
    # raised tips: the ridge ends in a small horn, a lantern hangs right below the corner
    for n in range(4):
        x, z = [(R, R), (-R, R), (-R, -R), (R, -R)][n]
        T = max(y for y in range(base, base + 9) if d.has(x, y, z))
        lo = min(y for y in range(base - 2, base + 9) if d.has(x, y, z))
        d.p(x, T, z, "polished_blackstone")
        d.p(x, T + 1, z, "polished_blackstone_wall")
        d.p(x, lo, z, "dark_oak_planks") if lo < T else None
        d.p(x, lo - 1, z, "iron_chain")
        d.p(x, lo - 2, z, "lantern[hanging=true]")


def floor_shell(d, i):
    r, w, F = RS[i], RS[i] - 1, F0 + i * PITCH
    pil = sorted({q for p in PIL[i] for q in (p, -p)} | {r, -r})
    for a in range(-w, w + 1):  # recessed wall
        P = a in pil or abs(a) == w
        for y in range(F + 1, F + 8):
            k = y - F
            if P or k in (1, 6, 7):
                b = (
                    "stripped_dark_oak_log"
                    if P
                    else "stripped_dark_oak_log[axis=x]"
                    if k in (1, 6)
                    else "stripped_birch_wood"
                )
            elif k == 5:
                b = "dark_oak_fence"
            else:
                b = "birch_trapdoor[open=true,facing=south,half=bottom]"
            d.four(a, y, w, b)
    for a in pil:  # red pillars in front
        for y in range(F + 1, F + 7):
            d.four(a, y, r, RED)
        if abs(a) < r:
            d.four(a, F + 6, r + 1, "dark_oak_stairs[facing=north,half=top]")
    for a in range(-r + 1, r):
        if a not in pil:
            d.four(a, F + 6, r, "mangrove_planks")
            d.four(a, F + 5, r, "dark_oak_trapdoor[half=top,facing=south]")
            if not (abs(a) < 2):
                d.four(a, F + 1, r, "dark_oak_trapdoor[open=true,facing=south]")
    for a in range(-r, r + 1):
        d.four(a, F + 7, r, "stripped_dark_oak_log[axis=x]")


def pagoda_shell(d):
    r = RS[0]
    # stone base, deck and steps
    for x in range(-r - 4, r + 5):
        for z in range(-r - 4, r + 5):
            m = max(abs(x), abs(z))
            c = min(abs(x), abs(z))
            if m == r + 4 and c == r + 4:
                continue
            h = (x * 7 + z * 13) % 5
            d.p(x, G, z, "stone_bricks" if m > r + 2 else "stone")
            if m <= r + 3:
                d.p(
                    x,
                    G + 1,
                    z,
                    "polished_andesite"
                    if m == r + 3 and c % 4 == 0
                    else "stone_bricks"
                    if h
                    else "mossy_stone_bricks",
                )
            if m <= r + 2:
                d.p(
                    x,
                    F0,
                    z,
                    ("stripped_spruce_log[axis=x]" if abs(z) == m else "stripped_spruce_log[axis=z]")
                    if m > r
                    else "dark_oak_planks",
                )
    for a in range(-r - 2, r + 3):  # railing around the deck
        if abs(a) > 3:
            d.four(
                a, F0 + 1, r + 2, "mangrove_fence" if a % 4 or abs(a) == r + 2 else "stripped_mangrove_log"
            )
    for a in (-3, 3):
        for y in (F0 + 1,):
            d.four(a, y, r + 2, RED)
        d.four(a, F0 + 2, r + 2, "lantern")
    for x in (-r - 2, r + 2):
        for z in (-r - 2, r + 2):
            d.p(x, F0 + 1, z, RED)
            d.p(x, F0 + 2, z, "lantern")
    for a in range(-2, 3):
        d.four(a, F0, r + 3, "stone_brick_stairs[facing=north]")
        d.four(a, G + 1, r + 4, "stone_brick_stairs[facing=north]")
        d.four(a, G + 1, r + 3, "stone_bricks")
    for a in (-3, 3):
        d.four(a, G + 1, r + 4, "polished_andesite")
        d.four(a, G + 2, r + 4, "polished_andesite_slab")
        d.four(a, F0, r + 3, "polished_andesite")
    for i in range(5):
        floor_shell(d, i)
    for i in range(4):
        F = F0 + i * PITCH
        n = RS[i + 1]
        for x in range(-n, n + 1):
            for z in range(-n, n + 1):
                d.p(x, F + PITCH, z, "dark_oak_planks")
        roof(d, RS[i] + 4, n + 1 if RS[i] - n == 1 else n + 1, F + 7, (0, 0, 1, 2, 4, 5, 5, 5))
        q = RS[i] - 1  # ceiling
        for x in range(-q + 1, q):
            for z in range(-q + 1, q):
                d.p(x, F + 8, z, "dark_oak_planks")
    # balconies on the third floor and around the shrine
    for i in (2, 4):
        n, F = RS[i] + 2, F0 + i * PITCH
        for a in range(-n, n + 1):
            for m in range(RS[i] + 1, n + 1):
                if abs(a) <= m:
                    d.four(a, F, m, "stripped_mangrove_log[axis=x]" if m == n else "spruce_planks")
                    for y in range(F + 1, F + 3):
                        d.four(a, y, m, None)
            d.four(a, F + 1, n, RED if abs(a) == n or a % 4 == 0 else "mangrove_fence")
        for y in range(F + 1, F + 4):
            for a in (-1, 0, 1):
                d.four(a, y, RS[i] - 1, None)
                d.four(a, y, RS[i], None)
        for a in (-1, 0, 1):
            d.four(a, F + 4, RS[i] - 1, "stripped_dark_oak_log[axis=x]")
        for x in (-n, n):
            for z in (-n, n):
                d.p(x, F + 2, z, "lantern")
    # doors on the ground floor
    for a in (-1, 0, 1):
        for y in range(F0 + 1, F0 + 5):
            d.four(a, y, RS[0] - 1, None)
            d.four(a, y, RS[0], None)
    # last roof and spire
    F = F0 + 4 * PITCH
    roof(d, RS[4] + 4, 0, F + 7, (0, 0, 1, 2, 4, 6, 8, 11, 14, 17, 20))
    for x in range(-4, 5):
        for z in range(-4, 5):
            d.p(x, F + 8, z, "dark_oak_planks")
    y = F + 7 + 11
    d.box(-1, y - 1, -1, 1, y - 1, 1, "polished_blackstone")
    d.p(0, y, 0, "gold_block")
    for a in (0,):
        d.four(a, y, 1, "polished_blackstone_stairs[facing=north]")
    for k in range(1, 14):
        d.p(0, y + k, 0, "waxed_cut_copper" if k % 2 else "waxed_copper_block")
        if k % 2:
            d.four(
                0,
                y + k,
                1,
                "waxed_cut_copper_stairs[facing=north,half=top]" if k < 12 else "waxed_cut_copper_slab",
            )
    d.p(0, y + 14, 0, "gold_block")
    d.p(0, y + 15, 0, "lightning_rod")


STX = (-4, -3)


def stairs_all(d):
    for i in range(4):
        F = F0 + i * PITCH
        for x in STX:
            for k in range(PITCH):
                z = 4 - k
                for y in range(F + 1, F + PITCH + 1):
                    if y >= F + 1 + k:
                        d.p(x, y, z, None)
                d.p(x, F + 1 + k, z, "spruce_stairs[facing=north]")
                if k:
                    d.p(x, F + k, z, "spruce_stairs[facing=south,half=top]")
        for k in range(PITCH):  # hand rails, on the steps and around the opening above
            z = 4 - k
            for x in (-5, -2):
                if k < 8 and (i < 3 or x == -2):
                    d.p(x, F + PITCH + 1, z, "dark_oak_fence")
        for k in range(1, PITCH - 1):
            z = 4 - k
            for x in (-5, -2):
                if k < 6:
                    d.p(x, F + 1 + k, z, "dark_oak_fence")
                    d.p(x, F + 2 + k, z, "dark_oak_fence")


def furnish(d):
    P = d.p

    def lamp(x, y, z, n=1):
        for k in range(n):
            P(x, y - k, z, "iron_chain")
        P(x, y - n, z, "lantern[hanging=true]")

    def beams(F, q, step, b="stripped_dark_oak_log"):
        for a in range(-q, q + 1):
            for t in range(-q, q + 1):
                if a % step == 0 or t % step == 0:
                    if -6 <= a <= -1 and -5 <= t <= 5:
                        continue
                    P(a, F + 7, t, b + ("[axis=z]" if a % step == 0 else "[axis=x]"))
                elif not (-6 <= a <= -1 and -5 <= t <= 5):
                    P(
                        a,
                        F + 8,
                        t,
                        "ochre_froglight"
                        if a % step == step // 2 and t % step == step // 2
                        else "birch_planks"
                        if (a // step + t // step) % 2
                        else "stripped_birch_wood",
                    )

    # ---- ground floor: welcome hall
    F = F0
    q = 9
    beams(F, q, 4)
    for x in range(-q, q + 1):
        for z in range(-q, q + 1):
            m = max(abs(x), abs(z))
            P(
                x,
                F,
                z,
                "polished_blackstone_bricks"
                if m == q
                else "stripped_dark_oak_wood"
                if m == q - 1
                else "spruce_planks"
                if (x // 2 + z // 2) % 2
                else "stripped_spruce_wood",
            )
    for z in range(-4, 12):
        for x in (-1, 0, 1):
            P(x, F, z, "red_wool" if x == 0 else "red_nether_bricks") if False else None
    for z in range(-4, 11):
        for x in (-1, 0, 1):
            P(
                x,
                F + 1,
                z,
                "red_carpet" if x == 0 or z in (-4,) else "yellow_carpet" if z % 4 == 0 else "red_carpet",
            )
    for x in range(2, 11):
        for z in (-1, 0, 1):
            P(x, F + 1, z, "red_carpet")
    for x in (-7, 7):
        for z in (-7, 7):
            for y in range(F + 1, F + 7):
                P(x, y, z, RED if y > F + 1 else "polished_blackstone")
            for a, b, f in ((1, 0, "west"), (-1, 0, "east"), (0, 1, "north"), (0, -1, "south")):
                P(x + a, F + 6, z + b, f"dark_oak_stairs[facing={f},half=top]")
    # counter and alcove behind it
    for x in range(-1, 8):
        P(
            x,
            F + 1,
            -6,
            "dark_oak_planks"
            if x in (-1, 7)
            else "barrel[facing=south]"
            if x % 2
            else "stripped_dark_oak_log[axis=x]",
        )
        P(x, F + 2, -6, "spruce_slab" if x not in (1, 5) else "spruce_slab")
    P(7, F + 1, -7, "dark_oak_planks")
    P(7, F + 2, -7, "spruce_slab")
    P(1, F + 2, -6, "dark_oak_planks")
    P(1, F + 3, -6, "lantern")
    P(5, F + 2, -6, "dark_oak_planks")
    P(5, F + 3, -6, "potted_cherry_sapling")
    P(3, F + 2, -6, "lectern[facing=north]") if False else None
    for x in range(-1, 8):
        P(x, F + 1, -9, "dark_oak_planks")
        for y in range(F + 2, F + 6):
            P(
                x,
                y,
                -9,
                "stripped_dark_oak_log"
                if x in (-1, 2, 4, 7)
                else "smooth_sandstone"
                if y < F + 5
                else "dark_oak_planks",
            )
    for x, b in (
        (0, "potted_bamboo"),
        (1, "decorated_pot"),
        (3, "bell[attachment=floor,facing=south]"),
        (5, "decorated_pot"),
        (6, "potted_azalea_bush"),
    ):
        P(x, F + 1, -8, "dark_oak_slab[type=top]")
        P(x, F + 2, -8, b)
    for x in (2, 4):
        P(x, F + 1, -8, "dark_oak_slab[type=top]")
        P(x, F + 2, -8, "candle[candles=3,lit=true]")
    for x in (1, 5):
        P(x, F + 5, -8, "red_wall_banner[facing=south]")
    # great chandelier
    for y in (F + 6, F + 5):
        P(3, y, 3, "iron_chain")
    P(3, F + 7, 3, "stripped_dark_oak_log")
    P(3, F + 4, 3, "dark_oak_fence")
    for a, b, ax in ((1, 0, "x"), (-1, 0, "x"), (0, 1, "z"), (0, -1, "z")):
        P(3 + a, F + 4, 3 + b, "dark_oak_fence")
        P(3 + 2 * a, F + 4, 3 + 2 * b, "dark_oak_fence")
        P(3 + 2 * a, F + 3, 3 + 2 * b, "lantern[hanging=true]")
        P(3 + a, F + 5, 3 + b, "candle[candles=4,lit=true]")
    P(3, F + 3, 3, "lantern[hanging=true]")
    # benches, plants and shelves along the walls
    for z in (-4, -3, 3, 4):
        P(9, F + 1, z, "spruce_stairs[facing=east]")
        P(-9, F + 1, z, "spruce_stairs[facing=west]")
    for x, z in ((9, -6), (9, 6), (-9, 6), (-9, -6), (9, 2), (9, -2)):
        P(x, F + 1, z, "decorated_pot" if z in (6, -6) else "potted_cherry_sapling")
    for x in (3, 4, 5):
        P(x, F + 1, 9, "spruce_stairs[facing=south]")
    for x in (-3, -4, -5):
        P(x, F + 1, 9, "spruce_stairs[facing=south]")
    for x in (-9, -8, -6, -5, -4, -3):
        for y in range(F + 1, F + 4):
            P(
                x,
                y,
                -9,
                "barrel[facing=south]"
                if (x + y) % 3 == 0
                else "chiseled_bookshelf[facing=south,slot_0_occupied=true,slot_2_occupied=true,slot_4_occupied=true]"
                if (x + y) % 3 == 1
                else "bookshelf",
            )
        P(x, F + 4, -9, "dark_oak_slab")
    P(-7, F + 1, -9, "decorated_pot")
    for x, z in ((-8, 0), (8, -4), (8, 4), (-8, -4), (-8, 4), (4, -8), (0, 8), (-4, 8), (-4, -8), (0, -4)):
        lamp(x, F + 6, z, 1)
    # ---- first floor: tea room
    F = F0 + PITCH
    q = 8
    beams(F, q, 4)
    for x in range(-q, q + 1):
        for z in range(-q, q + 1):
            m = max(abs(x), abs(z))
            e = x % 4 == 0 or z % 4 == 0
            P(
                x,
                F,
                z,
                "stripped_dark_oak_wood"
                if m == q or (e and m < q) and (x % 4 == 0 and z % 4 == 0)
                else "dark_oak_planks"
                if e
                else "bamboo_mosaic"
                if ((x // 4) + (z // 4)) % 2
                else "stripped_bamboo_block[axis=x]",
            )
    for x, z in ((2, -5), (5, -1), (2, 4), (6, 4)):
        for a in (0, 1):
            P(x + a, F + 1, z, "spruce_slab[type=top]")
        P(x, F + 2, z, "flower_pot")
        P(x + 1, F + 2, z, "candle[candles=2,lit=true]")
        for a in (0, 1):
            P(x + a, F + 1, z - 1, "pink_carpet")
            P(x + a, F + 1, z + 1, "pink_carpet")
    for z in (-3, -2, 6, 7):
        for y in (1, 2, 3):
            P(4 if z < 0 else 4, F + y, z, "pale_oak_trapdoor[open=true,facing=east]")
    for x in range(-8, -5):
        for y in (1, 2, 3):
            P(x, F + y, 0, "pale_oak_trapdoor[open=true,facing=south]")
    P(-7, F + 1, 3, "spruce_slab[type=top]")
    P(-7, F + 2, 3, "decorated_pot")
    P(-7, F + 1, 4, "lime_carpet")
    P(-7, F + 1, 2, "lime_carpet")
    P(-7, F + 1, -4, "spruce_slab[type=top]")
    P(-7, F + 2, -4, "candle[candles=3,lit=true]")
    P(-7, F + 1, -5, "lime_carpet")
    P(-7, F + 1, -3, "lime_carpet")
    for x in range(-1, 9):
        P(x, F + 1, -8, "barrel[facing=up]" if x % 3 == 0 else "stripped_dark_oak_log[axis=x]")
        P(x, F + 4, -8, "dark_oak_slab")
        P(
            x,
            F + 2,
            -8,
            {
                0: "potted_bamboo",
                1: "flower_pot",
                2: "water_cauldron[level=3]",
                3: "decorated_pot",
                4: "candle[candles=3,lit=true]",
                5: "flower_pot",
                6: "brewing_stand",
                7: "potted_cherry_sapling",
            }.get(x, "flower_pot"),
        )
        if x % 2 == 0:
            P(x, F + 3, -8, "dark_oak_shelf[facing=south]")
    for x, z in ((3, 0), (6, -4), (0, 7), (4, 3), (-7, -7), (-7, 7), (7, 7)):
        lamp(x, F + 7, z, 2) if z % 4 and x % 4 else lamp(x, F + 6, z, 1)
    for x, z in ((8, 8), (-8, 8), (-8, -8)):
        P(x, F + 1, z, "decorated_pot")
    # ---- second floor: library and trophies
    F = F0 + 2 * PITCH
    q = 7
    beams(F, q, 3)
    for x in range(-q, q + 1):
        for z in range(-q, q + 1):
            m = max(abs(x), abs(z))
            P(
                x,
                F,
                z,
                "stripped_dark_oak_wood"
                if m == q
                else "polished_blackstone_bricks"
                if m == q - 1
                else "spruce_planks"
                if (x + z) % 2
                else "stripped_oak_wood",
            )
    for z in range(-5, 6):
        for x in (1, 2, 3):
            P(
                x,
                F + 1,
                z,
                "purple_carpet" if x == 2 else "magenta_carpet" if abs(z) == 5 else "purple_carpet",
            )
    for a in range(-7, 8):  # books in front of the wall, windows kept free
        for x, z, f in ((a, -7, "south"), (-7, a, "east")):
            if abs(a) < 2:
                continue
            for y in range(1, 6):
                P(
                    x,
                    F + y,
                    z,
                    "chiseled_bookshelf[facing=%s,slot_1_occupied=true,slot_3_occupied=true,slot_5_occupied=true]"
                    % f
                    if (a + y) % 4 == 0
                    else "bookshelf"
                    if y < 5
                    else f"dark_oak_stairs[facing={'north' if f == 'south' else 'west'},half=top]",
                )
    for z in (-4, -3, 3, 4):  # reading desks
        P(6, F + 1, z, "dark_oak_slab[type=top]")
        P(5, F + 1, z, "spruce_stairs[facing=west]")
        P(6, F + 2, z, "candle[candles=2,lit=true]" if z in (-4, 4) else "flower_pot")
    P(0, F + 1, -4, "lectern[facing=south]")
    # trophies: podium on the south side, and a free wall for the rankings
    for x, h, b in ((4, 2, "gold_block"), (3, 1, "iron_block"), (5, 1, "copper_block")):
        P(x, F + 1, 6, "polished_blackstone")
        P(x, F + 1 + h - 1, 6, "chiseled_polished_blackstone" if h == 1 else "polished_blackstone")
        P(
            x,
            F + 1 + h,
            6,
            b
            if False
            else {
                "gold_block": "gold_block",
                "iron_block": "iron_block",
                "copper_block": "waxed_copper_block",
            }[b],
        )
    for x in range(-6, -1):
        for y in range(2, 5):
            P(x, F + y, 7, "stripped_dark_oak_log" if x in (-6, -2) else "black_concrete")
        P(x, F + 1, 7, "stripped_dark_oak_log[axis=x]")
        P(x, F + 5, 7, "stripped_dark_oak_log[axis=x]")
    for x, z in ((3, -3), (3, 3), (6, 0), (-6, -3), (-6, 3), (0, 6)):
        lamp(x, F + 6, z, 1)
    # ---- third floor: dojo
    F = F0 + 3 * PITCH
    q = 6
    beams(F, q, 3)
    for x in range(-q, q + 1):
        for z in range(-q, q + 1):
            m = max(abs(x), abs(z))
            P(
                x,
                F,
                z,
                "stripped_dark_oak_wood"
                if m == q
                else "bamboo_mosaic"
                if -1 < x and (x % 3 and z % 3)
                else "stripped_bamboo_block[axis=z]"
                if x > -2
                else "spruce_planks",
            )
    for x in (1, 2, 3, 4):
        for z in (-3, 3):
            P(x, F, z, "red_wool")
    for z in (-3, -2, -1, 0, 1, 2, 3):
        for x in (1, 4):
            P(x, F, z, "red_wool")
    I = lambda *n: (
        "{Items:[" + ",".join('{Slot:%db,id:"minecraft:%s",count:1}' % (k, i) for k, i in enumerate(n)) + "]}"
    )
    for z in (-4, -3, 3, 4):
        for y, n in ((2, ("iron_sword", "golden_sword", "iron_sword")), (3, ("bow", "trident", "crossbow"))):
            P(6, F + y, z, "dark_oak_shelf[facing=west]" + I(*n))
    for x in (-6,):
        for z in (-3, -2, 2, 3):
            P(x, F + 1, z, "stripped_dark_oak_log[axis=z]")
            P(x, F + 2, z, "dark_oak_shelf[facing=east]" + I("iron_axe", "iron_spear", "mace"))
    P(2, F + 1, -6, "dark_oak_planks")
    P(3, F + 1, -6, "dark_oak_planks")
    P(1, F + 1, -6, "target")
    P(4, F + 1, -6, "target")
    P(2, F + 2, -6, "potted_azalea_bush")
    P(3, F + 2, -6, "candle[candles=4,lit=true]")
    for x in (0, 5):
        P(x, F + 4, -6, "red_wall_banner[facing=south]")
    for x in (1, 4):
        P(x, F + 4, 6, "white_wall_banner[facing=north]")
    for x, z in ((3, -3), (3, 3), (0, 0), (6, 0), (-6, 0), (0, -6), (0, 6)):
        lamp(x, F + 6, z, 1)
    # ---- shrine
    F = F0 + 4 * PITCH
    q = 4
    for x in range(-q, q + 1):
        for z in range(-q, q + 1):
            if x in STX and z < 5 and z >= -4:
                continue
            P(
                x,
                F,
                z,
                "polished_blackstone_bricks"
                if max(abs(x), abs(z)) == q
                else "crimson_planks"
                if (x + z) % 2
                else "mangrove_planks",
            )
            if x % 2 == 0:
                P(x, F + 7, z, "stripped_mangrove_log[axis=z]")
    for z in (-3, -2, 2, 3):
        P(4, F + 1, z, "polished_blackstone_bricks")
    for z in (-3, 3):
        P(4, F + 2, z, "candle[candles=4,lit=true]")
    for z in (-2, 2):
        P(4, F + 2, z, "gold_block")
        P(4, F + 3, z, "amethyst_cluster[facing=up]")
    P(2, F + 7, 0, "stripped_mangrove_log[axis=z]")
    P(2, F + 6, 0, "iron_chain")
    P(2, F + 5, 0, "bell[attachment=ceiling]")
    for x, z in ((0, -3), (0, 3), (2, -3), (2, 3)):
        lamp(x, F + 6, z, 1)


def pagoda():
    d = Draw()
    pagoda_shell(d)
    furnish(d)
    stairs_all(d)
    return d.B


def place(B, P, cx, cz, r=17):
    for x in range(-r, r + 1):
        for z in range(-r, r + 1):
            for y in range(G + 1, G + 70):
                B.pop((cx + x, y, cz + z), None)
    for (x, y, z), b in P.items():
        B[cx + x, y, cz + z] = b
