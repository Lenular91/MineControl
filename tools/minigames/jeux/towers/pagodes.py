"""The Towers: two bases over the void, three open pagodas between them, and nothing to reach them.

As on the map the game is named after: each side is a grid of small roofed platforms on three levels, linked by narrow
walks and stairs, with its pool at the far end. Players build the bridges, from the pier of a
base to the quay of a pagoda: flat in the middle; on each side of it, one team comes in
at the top of a pagoda and the other one at its foot. Here the platforms are gardens on floating rocks.
Drawn around (0, 0), the red side to the west; the blue one is the same after half a turn.
"""

from outils.dessin.bruit import hsh
from outils.dessin.decor import (
    BEAM,
    GARDEN,
    flag,
    haze,
    isle,
    on,
    paste,
    pavilion,
    petals,
    pine,
    scatter,
    spin,
    tree,
    waiting_room,
)
from outils.dessin.pagoda import RED, Draw, roof

Y = 100  # the middle level: players stand one block higher
STEP = 5  # from a level to the next one
ROW = 24  # from the middle, the two other ways
COLUMNS = (40, 58, 76)  # the platforms of a side, from the front to the back
POOL = 98
SPAWN, STORE = (COLUMNS[2], 0), (COLUMNS[1], 0)
WISDOM = (COLUMNS[1], -ROW)  # where one enchants
R = 4  # of a platform
PIER, QUAY = 30, 9  # from the middle, where the walk of a base ends and the one of a pagoda begins
LOW = 76  # who falls below is lost
TOP = 119  # nothing is built above
CHESTS = ((-2, -3), (2, -3), (-2, 3), (2, 3))  # in the store, from its middle
ROCK = dict(
    GARDEN,
    rock=(("tuff", 0.4), ("stone", 0.25), ("andesite", 0.2), ("mossy_cobblestone", 0.15)),
    deep=(("deepslate", 0.5), ("tuff", 0.2), ("smooth_basalt", 0.3)),
)
level = lambda z: Y + STEP * (z < 0) - STEP * (z > 0)  # of a row, on the red side


def chain(B, x, y, z, s):
    """Under the walks: a chain in the void, a light at its end."""
    n = 4 + int(9 * hsh(x, z, s))
    if any((x, y - k, z) in B for k in range(1, n + 2)):
        return
    for k in range(1, n + 1):
        B[x, y - k, z] = "iron_chain"
    B[x, y - n - 1, z] = "lantern[hanging=true]"


def walk(B, start, end, y1, y2, s):
    """A walk three blocks wide between two places in line; if the levels differ, half steps in its middle."""
    (x1, z1), (x2, z2) = start, end
    along_x = z1 == z2
    n = abs(x2 - x1) + abs(z2 - z1)
    way = ((x2 > x1) - (x2 < x1), (z2 > z1) - (z2 < z1))
    rise = 2 * abs(y2 - y1)
    first = (n - rise) // 2 + 1  # the step where it starts to change
    for k in range(n + 1):
        half = 2 * y1 + min(max(0, k - first + 1), rise) * (1 if y2 > y1 else -1)
        full, y = half % 2 == 0, half // 2
        for w in range(-2, 3):
            x, z = (x1 + way[0] * k, z1 + w) if along_x else (x1 + w, z1 + way[1] * k)
            for up in range(1, 5):
                B.pop((x, y + up, z), None)
            if abs(w) == 2:  # the side: a beam, a railing, sometimes a post
                B[x, y + (not full), z] = BEAM + ("[axis=x]" if along_x else "[axis=z]")
                B[x, y, z] = BEAM + ("[axis=x]" if along_x else "[axis=z]")
                top = y + (not full) + 1
                post = k % 6 == 3
                B[x, top, z] = RED if post else "mangrove_fence"
                if post:
                    B[x, top + 1, z] = "lantern" if k % 12 == 3 else "deepslate_tile_slab"
                    chain(B, x, y, z, s)
            else:
                if full:
                    B[x, y, z] = "spruce_planks" if (k + w) % 5 else "stripped_spruce_wood"
                else:
                    B[x, y, z] = "dark_oak_planks"
                    B[x, y + 1, z] = "spruce_slab"
                if k % 3 == 0:
                    B[x, y - 1, z] = "dark_oak_slab[type=top]"


def rail(B, x, z, y, r, doors):
    """Around a platform, but where a walk comes in. doors: (1, 0) for the east side..."""
    for a in range(-r + 1, r):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (dx, dz) in doors and abs(a) < 2:
                continue
            c = (x + dx * r + dz * a, y + 1, z + dz * r + dx * a)
            B[c] = RED if (dx, dz) in doors and abs(a) == 2 else "mangrove_fence"


def platform(B, x, z, y, s, doors, floor="spruce_planks", trees=()):
    """A garden on a floating rock, a roof on four posts in its middle."""
    T = isle(B, ((x, z, 7), (x + (s % 3 - 1) * 3, z - 3, 5)), y, 13, 700 + s, ROCK, rough=0.14)
    keep = {(x + a, y + k, z + c) for a in range(-R, R + 1) for c in range(-R, R + 1) for k in range(1, 7)}
    keep |= {  # the ways in
        (x + dx * m + dz * w, y + k, z + dz * m + dx * w)
        for dx, dz in doors
        for m in range(R, 14)
        for w in (-2, -1, 0, 1, 2)
        for k in range(1, 6)
    }
    for a, c, size in trees:
        if (x + a, z + c) in T:
            tree(B, x + a, z + c, y, "cerisier", size, s, 1, keep)
    scatter(B, T, 720 + s, ("short_grass", 0.5), ("fern", 0.3), ("azalea", 0.2), share=0.3)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, 740 + s) < 0.5:
            B[a, h + 1, c] = petals("pink_petals", a, c)
    for a in range(-R, R + 1):
        for c in range(-R, R + 1):
            for k in range(1, 7):
                B.pop((x + a, y + k, z + c), None)
    house = pavilion(y, R, 6, over=2, floor=floor)
    paste(B, house.B, x, z)
    rail(B, x, z, y, R, doors)
    B[x, y + 5, z] = "lantern[hanging=true]"


# ---------------------------------------------------------------------- a side
def store(B):
    """Chests full of gear, a bench to craft on: what the forge of the other games is here."""
    x, z = -STORE[0], STORE[1]
    for a, c in CHESTS:
        B[x + a, Y + 1, z + c] = f"chest[facing={'south' if c < 0 else 'north'}]"
    for c in (-3, 3):
        B[x, Y + 1, z + c] = "crafting_table"
        for a in (-1, 1):
            B[x + a, Y + 1, z + c] = "@_carpet"
        B[x, Y + 5, z + c // 3 * 4] = "@_concrete"


def study(B):
    """Books around the table where one enchants; the way goes past it on both sides."""
    x, z = -WISDOM[0], WISDOM[1]
    y = level(z)
    B[x, y + 1, z] = "enchanting_table"
    for a in range(-2, 3):
        for c in (-2, 2):
            B[x + a, y + 1, z + c] = "bookshelf"
            if abs(a) == 2:
                B[x + a, y + 2, z + c] = "candle[candles=3,lit=true]"


def pool(B):
    """At the far end, open on two sides: a square of water between walls of paper."""
    x, r = -POOL, 6
    T = isle(B, ((x, 0, 10), (x - 5, 4, 7), (x - 5, -4, 7)), Y, 18, 761, ROCK, rough=0.12)
    keep = {(x + a, Y + k, c) for a in range(-7, 8) for c in range(-14, 15) for k in range(1, 9)}
    tree(B, x - 9, 5, Y, "cerisier", "grand", 5, 1, keep)
    tree(B, x - 9, -5, Y, "cerisier", "moyen", 6, 1, keep)
    scatter(B, T, 762, ("short_grass", 0.5), ("fern", 0.5), share=0.3)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, 763) < 0.5:
            B[a, h + 1, c] = petals("pink_petals", a, c)
    for a in range(-r, r + 1):
        for c in range(-r, r + 1):
            for k in range(1, 8):
                B.pop((x + a, Y + k, c), None)
    d = Draw(x, 0)
    for a in range(-r, r + 1):
        for c in range(-r, r + 1):
            m = max(abs(a), abs(c))
            if m <= 2:
                for k in range(2):
                    d.p(a, Y - k, c, "water")
                d.p(a, Y - 2, c, "sea_lantern" if (a + c) % 2 == 0 else "prismarine_bricks")
                d.p(a, Y - 3, c, "deepslate_bricks")
            else:
                d.p(
                    a,
                    Y,
                    c,
                    "stripped_dark_oak_wood"
                    if m == r
                    else ("@_concrete" if (a + c) % 2 else "smooth_quartz")
                    if m == 3
                    else "polished_andesite",
                )
                if m == 3:
                    for k in (1, 2, 3):
                        d.p(a, Y - k, c, "deepslate_bricks")
    for a in (-r, r):
        for c in range(-r, r + 1):
            post = c % 3 == 0
            for k in range(1, 6):
                d.p(
                    a,
                    Y + k,
                    c,
                    ("polished_blackstone" if k == 1 else RED)
                    if post
                    else BEAM + "[axis=z]"
                    if k in (1, 5)
                    else "white_stained_glass"
                    if k == 3
                    else "white_concrete",
                )
    for c in (-r, r):
        for a in (-3, 3):
            for k in range(1, 6):
                d.p(a, Y + k, c, "polished_blackstone" if k == 1 else RED)
        for a in (-5, -4, 4, 5):
            d.p(a, Y + 1, c, "mangrove_fence")
    for a in range(-r, r + 1):
        d.four(a, Y + 6, r, BEAM + "[axis=x]")
    roof(d, r + 3, 0, Y + 6, (0, 0, 1, 2, 4, 6, 8, 10, 12, 14))
    t = max(q for (a, q, c) in d.B if (a, c) == (x, 0))
    d.p(0, t, 0, "polished_blackstone")
    for k, b in enumerate(("gold_block", "gold_block", "lightning_rod[facing=up]"), 1):
        d.p(0, t + k, 0, b)
    for a, c in ((-4, -4), (-4, 4), (4, -4), (4, 4)):
        d.p(a, Y + 5, c, "lantern[hanging=true]")
    B.update(d.B)


def corner(B, x, z, y, s):
    """Where a walk turns, on a rock of its own."""
    isle(B, ((x, z, 5),), y, 10, 770 + s, ROCK)
    for a in range(-3, 4):
        for c in range(-3, 4):
            edge = max(abs(a), abs(c)) == 3
            for k in range(1, 5):
                B.pop((x + a, y + k, z + c), None)
            B[x + a, y, z + c] = "stripped_dark_oak_wood" if edge else "polished_andesite"
    rail(B, x, z, y, 3, ((1, 0), (0, 1 if z < 0 else -1)))
    for a, c in ((-3, -3), (-3, 3), (3, 3), (3, -3)):
        B[x + a, y + 1, z + c] = "polished_blackstone"
        B[x + a, y + 2, z + c] = "lantern"


def side():
    B = {}
    front, middle, back = COLUMNS
    for z in (-ROW, 0, ROW):
        y, turned = level(z), (0, 1 if z < 0 else -1)
        ways = {front: [(1, 0), (-1, 0)], middle: [(1, 0), (-1, 0)], back: [(1, 0)]}
        for x in (front, back):
            ways[x] += [turned] if z else [(0, 1), (0, -1)]
        if z:
            ways[back].append((-1, 0))
        for k, x in enumerate(COLUMNS):
            trees = {
                0: ((5, 5, "petit"), (-5, -5, "petit")),
                1: ((-5, 5, "moyen"),) if z else ((-6, -5, "petit"),),
                2: ((-5, -6, "moyen"),) if z else ((-6, 0, "moyen"),),
            }[k]
            floor = "bamboo_mosaic" if (x, z) in (SPAWN, STORE) else "spruce_planks"
            platform(B, -x, z, y, k + 3 * (z > 0) + 6 * (z < 0), ways[x], floor, trees)
    for x, z in ((front, -ROW), (front, ROW), (back, -ROW), (back, ROW)):  # up and down
        s = 1 if z > 0 else -1
        walk(B, (-x, s * (R + 1)), (-x, s * (ROW - R - 1)), Y, level(z), 781)
    for z in (-ROW, 0, ROW):
        y = level(z)
        for a, b in ((back, middle), (middle, front)):
            walk(B, (-a + R + 1, z), (-b - R - 1, z), y, y, 782)
        walk(B, (-front + R + 1, z), (-PIER, z), y, y, 783)
        walk(B, (-QUAY, z), (-6, z), y, y, 783)
    pool(B)
    for z in (-ROW, ROW):
        y, s = level(z), 1 if z > 0 else -1
        corner(B, -POOL, z, y, s)
        walk(B, (-back - R - 1, z), (-POOL + 4, z), y, y, 784)
        walk(B, (-POOL, z - s * 4), (-POOL, s * 7), y, Y, 785)
    store(B)
    study(B)
    x, z = -SPAWN[0], SPAWN[1]
    for a in range(-1, 2):
        for c in range(-1, 2):
            B[x + a, Y, z + c] = "@_concrete" if (a + c) % 2 == 0 else "smooth_quartz"
    for c in (-3, 3):  # the colours of the house
        flag(B, x - 3, Y, z + c, 1 if c > 0 else -1)
    return B


# ---------------------------------------------------------------------- the three pagodas
def tower(z, heart, s):
    """Three open floors around (0, z), two ramps between them; heart: the block under what appears there."""
    d, r = Draw(0, z), 5
    floors = (Y - STEP, Y, Y + STEP)
    for n, f in enumerate(floors):
        for a in range(-r, r + 1):
            for c in range(-r, r + 1):
                m = max(abs(a), abs(c))
                climb = a if c > 0 else -a  # the ramps of the two sides go opposite ways
                if n and abs(c) in (3, 4) and climb >= -1 and abs(a) < r:
                    continue  # open above the ramp, from where a head would hit the floor
                d.p(
                    a,
                    f,
                    c,
                    heart
                    if m == 0
                    else "polished_blackstone_bricks"
                    if m == 1
                    else "stripped_dark_oak_wood"
                    if m == r
                    else "spruce_planks"
                    if (a + 9) % 3
                    else "dark_oak_planks",
                )
        for a in range(-r + 1, r):  # railings, but for the two doors
            for side_ in (-r, r):
                d.p(a, f + 1, side_, "mangrove_fence")
                if abs(a) > 1:
                    d.p(side_, f + 1, a, RED if abs(a) == 2 else "mangrove_fence")
                    if abs(a) == 2:
                        d.p(side_, f + 2, a, "deepslate_tile_slab")
        for a in (-r, r):
            for c in (-r, r):
                for k in range(1, 5):
                    d.p(a, f + k, c, "polished_blackstone" if k == 1 else RED)
        for a in range(-r, r + 1):
            d.four(a, f + 4, r, BEAM + "[axis=x]")
        if n < 2:
            for c in (3, 4):  # half steps from one end to the other
                for k in range(9):
                    half, a = k + 1, k - 4
                    for sign in (-1, 1):
                        y = f + half // 2
                        if half % 2:
                            d.p(sign * a, y + 1, sign * c, "dark_oak_slab")
                            if k:
                                d.p(sign * a, y, sign * c, "dark_oak_slab[type=top]")
                        else:
                            d.p(sign * a, y, sign * c, "dark_oak_slab[type=top]")
            roof(d, r + 2, r, f + 4, (0, 0, 1))
            for a in (r, r + 1):  # its beams hang lower than it: not across the doors
                for c in range(-2, 3):
                    for sign in (-1, 1):
                        d.B.pop((sign * a, f + 3, z + c), None)
        for a, c in ((-2, 0), (2, 0)):
            d.p(a, f + 4, c, "lantern[hanging=true]")
    top = floors[2] + STEP
    for a in range(-r + 1, r):
        for c in range(-r + 1, r):
            d.p(a, top - 1, c, "dark_oak_planks" if a % 3 and c % 3 else "stripped_mangrove_log[axis=z]")
    for a in (-2, 2):
        d.p(a, top - 2, 0, "lantern[hanging=true]")
    roof(d, r + 3, 0, top, (0, 0, 1, 2, 4, 6, 8, 11, 14))
    t = max(q for (a, q, c) in d.B if (a, c) == (0, z))
    d.p(0, t, 0, "polished_blackstone")
    for k, b in enumerate(
        ("gold_block", "gold_block", "iron_chain", "gold_block", "lightning_rod[facing=up]"), 1
    ):
        d.p(0, t + k, 0, b)
    B = {}
    isle(B, ((0, z, 9), (3, z - 3, 7), (-3, z + 3, 7)), Y - STEP, 22, s, ROCK, rough=0.12)
    T = {(x, c): y for (x, y, c) in B if y == Y - STEP}
    for (x, c), y in T.items():
        if on(B, x, y, c) and max(abs(x), abs(c - z)) > r and hsh(x, c, s) < 0.55:
            B[x, y + 1, c] = petals("pink_petals", x, c)
    B.update(d.B)
    return B


def beyond(B, x, z, y, r, s, kind):
    """Out of reach, to give depth to the sky."""
    T = isle(B, ((x, z, r), (x + r // 2, z - r // 3, max(2, r - 2))), y, 13, s, ROCK)
    if kind == "pin":
        pine(B, x, z, y, 9, s)
    elif kind == "pagode":
        house = pavilion(y, 3, 5, over=2)
        paste(B, house.B, x, z)
        small = pavilion(y + 7, 2, 4, over=2)
        paste(B, small.B, x, z)
    else:
        tree(B, x, z, y, "cerisier", "grand", s, 1)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, s) < 0.4:
            B[a, h + 1, c] = petals("pink_petals", a, c)


def pagodes(g):
    B, cx = {}, g["x"]
    for k, bank in enumerate(
        (
            (-60, 70, -58, 26, 7),
            (52, 66, -64, 28, 7),
            (-8, 62, -70, 30, 8),
            (-70, 68, 60, 22, 6),
            (30, 64, 62, 30, 7),
        )
    ):
        haze(B, *bank, 790 + k)
    for spec in (
        (-26, -62, Y + 6, 7, 801, "pagode"),
        (30, -66, Y - 8, 8, 802, "arbre"),
        (-72, -60, Y - 6, 6, 803, "pin"),
        (78, -58, Y + 4, 6, 804, "arbre"),
        (24, 62, Y + 5, 7, 805, "pagode"),
        (-30, 66, Y - 7, 7, 806, "arbre"),
        (70, 60, Y - 5, 6, 807, "pin"),
        (-80, 58, Y + 3, 5, 808, "arbre"),
    ):
        beyond(B, *spec)
    B.update(tower(-ROW, "raw_iron_block", 811))
    B.update(spin(tower(-ROW, "raw_iron_block", 811), 2))
    B.update(tower(0, "gold_block", 812))
    half = side()
    paste(B, half, 0, 0, "red")
    paste(B, spin(half, 2), 0, 0, "blue")
    at = lambda x: cx + x
    bases, clear = [], []
    for s, yaw in ((-1, -90), (1, 90)):
        place = lambda x, y, z, s=s: (at(s * x), y, -s * z)
        px, _, pz = place(POOL, 0, 0)
        sx, _, sz = place(SPAWN[0], 0, SPAWN[1])
        ox, _, oz = place(STORE[0], 0, STORE[1])
        bases.append(
            dict(
                spawn=(sx + 0.5, Y + 1, sz + 0.5, yaw),
                pool=(px - 2, Y - 1, pz - 2),
                chests=[(ox - s * a, Y + 1, oz - s * c) for a, c in CHESTS],
                store=(ox, Y + 1, oz),
                study=(at(s * WISDOM[0]), level(WISDOM[1]) + 1, -s * WISDOM[1]),
            )
        )
        clear += [
            (sx - 4, Y + 1, sz - 4, sx + 4, Y + 5, sz + 4),
            (px - 6, Y + 1, pz - 6, px + 6, Y + 6, pz + 6),
            (ox - 3, Y + 1, oz - 3, ox + 3, Y + 3, oz + 3),
        ]
    # what appears on each floor: iron on both sides, the rest in the middle
    down, up = Y - STEP + 1, Y + STEP + 1
    rows = (-ROW, ROW)
    g["iron"] = [(cx, y, z) for z in rows for y in (down, up)]
    g["lapis"] = [(cx, Y + 1, z) for z in rows]
    g["wisdom"], g["gold"], g["diamonds"] = [(cx, down, 0)], [(cx, Y + 1, 0)], [(cx, up, 0)]
    for x, y, z in (*g["iron"], *g["lapis"], *g["wisdom"], *g["gold"], *g["diamonds"]):
        clear.append((x - 1, y, z - 1, x + 1, y + 2, z + 1))
    seats = waiting_room(B, 0, Y + 46, 0, g["glass"])
    g["wait"] = (cx, Y + 47, 1)
    g["starts"] = [(at(x), y, z, yaw) for x, y, z, yaw in seats]
    g["span"] = (-110, 90)
    g["view"] = (cx + 0.5, Y + 32, 46.5, 180, 34)
    g["low"] = LOW
    g["area"] = (at(-112), LOW, -42, at(112), TOP, 42)
    g["bases"] = bases
    g["duel"] = dict(goal="plonge dans le bassin d'en face !", clear=clear)
    return {(at(x), y, z): b for (x, y, z), b in B.items()}
