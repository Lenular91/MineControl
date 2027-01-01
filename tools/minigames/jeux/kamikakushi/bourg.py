"""Kamikakushi, chapters 3 to 5: a village, the house of its doctor and a great tree, high above the forest.

Drawn on the same ground as the other maps, around (0, 0), then lifted by ``UP`` blocks: nobody sees that the
forest is under their feet. The way goes one side only: the street to the north, through the house of the
doctor, then east to the tree. What the rules open or close is in ``g["bourg"]``, and « prove » walks it all.
"""

import math

from jeux.kamikakushi.foret import PLAIN, THROUGH, grow, off
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import crown, hipped, limb, paste, pavilion, tree
from outils.dessin.maisons import Y, cells, house, spin
from outils.dessin.pagoda import Draw
from outils.dessin.pavillon import gate

UP = 92
STREET = -40  # the street goes north along this line
HOMES = (  # x, z, quarter turns, whose house, what stands along its walls
    (-52, 24, 3, "l'instituteur", ("bookshelf",)),
    (-52, 7, 3, "la tisserande", ("red_wool", "yellow_wool", "light_blue_wool", "purple_wool")),
    (-52, -10, 3, "le pêcheur", ("dried_kelp_block", "dried_kelp_block", "cauldron")),
    (-52, -27, 3, "le forgeron", ("polished_blackstone", "iron_block", "coal_block")),
    (-28, 22, 1, "la fabricante de poupées", ("stripped_cherry_log", "stripped_cherry_wood")),
    (-28, 4, 1, "le riziculteur", ("hay_block", "hay_block", "composter")),
    (-28, -36, 1, "l'herboriste", ("flowering_azalea_leaves[persistent=true]", "moss_block", "brown_mushroom_block")),
)  # fmt: skip
ON, OFF = "lantern[hanging=true]", "iron_chain[axis=y]"  # a light of a house, and what is left of it
LOW = "lantern"  # the one of the porch, put away when the house sleeps
POSTS = ((-44, 16), (-44, -2), (-44, -19), (-44, -37), (-44, -54), (-36, 13), (-36, -8), (-36, -25), (-36, -46), (-36, -56))  # fmt: skip
SQUARE, KURA = (-26, -16), (-52, -46)  # the bell; the storehouse where one is kept
FENCE = -61  # the gate at the end of the street
CX, FRONT, BACK = STREET, -74, -98  # the house of the doctor: its middle, its two long walls
HALL, SPLIT, SIDE = 5, -86, 20  # half width of the hall, the wall across, half width of the house
BEDS = (-96, -92, -88)
PATH = [(-40, -102), (-6, -102), (18, -88), (36, -64), (46, -50)]
TREE, WIDE = (62, -32), 27  # the tree and the ground around it
RISE, TURN = 24, 330  # its stairs: blocks up, degrees around
RING, CAGE = 17, (76, -14)
WALL, DARK = "white_terracotta", "dark_oak_planks"
BARS = "iron_bars"


# ---------------------------------------------------------------------- the ground
def rect(x, z, x1, z1, x2, z2):
    return math.hypot(max(x1 - x, 0, x - x2), max(z1 - z, 0, z - z2))


def margin(x, z):
    """Blocks from where one may walk."""
    return min(
        rect(x, z, -62, -58, -18, 36),
        rect(x, z, STREET - 4, -66, STREET + 4, -56),
        rect(x, z, -64, -104, -16, -66),
        off((x, z), PATH) - 3,
        math.dist((x, z), TREE) - WIDE,
    )


def land(B):
    ground = {}
    for x in range(-90, 104):
        for z in range(-111, 56):
            m = margin(x, z)
            if m > 11:
                continue
            rise = 0 if m <= 1.5 else min(6, int((m - 1.5) * 0.6 + 2 * noise(x + 200, z + 200, 5, 501)))
            top = ground[x, z] = Y + rise
            street = abs(x - STREET) <= 2.6 + noise(x + 90, z + 200, 4, 502) and z > -72
            square = math.dist((x, z), SQUARE) < 6 + 2 * noise(x + 90, z + 200, 3, 503)
            trail = off((x, z), PATH) < 2 + noise(x + 90, z + 200, 4, 504) or math.dist((x, z), TREE) < 13
            q = noise(x + 300, z + 300, 5, 505) * 0.7 + hsh(x, z, 506) * 0.3
            for y in range(Y - 3, top + 1):
                B[x, y, z] = (
                    "dirt"
                    if y < top
                    else pick(hsh(x, z, 507), ("cobblestone", 0.3), ("mossy_cobblestone", 0.25), ("andesite", 0.2), ("gravel", 0.25))
                    if (street or square) and m <= 0
                    else pick(hsh(x, z, 508), ("coarse_dirt", 0.5), ("rooted_dirt", 0.3), ("podzol", 0.2))
                    if trail and m <= 1
                    else pick(q, ("podzol", 0.45), ("moss_block", 0.25), ("coarse_dirt", 0.12), ("pale_moss_block", 0.18))
                )  # fmt: skip
            if 2.2 <= m < 3.8:
                for y in range(top + 1, Y + 16):
                    B[x, y, z] = "barrier"
            elif B[x, top, z] in PLAIN:
                r = hsh(x, z, 509)
                plant = (
                    "fern"
                    if r < 0.1
                    else "short_grass"
                    if r < 0.2
                    else "dead_bush"
                    if r < 0.23
                    else f"leaf_litter[facing=north,segment_amount={1 + int(4 * hsh(z, x, 510))}]"
                    if r < 0.5
                    else None
                )
                if plant:
                    B[x, top + 1, z] = plant
    return ground


# ---------------------------------------------------------------------- the village
def place(k, a, y, b):
    """A point of the house k: a to the side, b towards the street, from its middle."""
    x, z, n = HOMES[k][:3]
    for _ in range(n):
        a, b = -b, a
    return x + a + 0.5, y, z + b + 0.5


def home(B, k):
    """Warm, tidy, set for a meal, and nobody. Returns its lanterns."""
    x, z, n, _, goods = HOMES[k]
    H = house(6, 5, 0, goods, 90 + k, ("deepslate_tiles", "deepslate_tile_slab"), "white_terracotta" if k % 2 else "calcite")  # fmt: skip
    F = Y + 1
    for c in list(H):
        if "wall_banner" in H[c]:
            H[c] = "gray_wall_banner[facing=south]"
        elif H[c] == LOW:
            H[c] = goods[0]
    clear = [(a, -4) for a in (-1, 0, 1)] + [(5, 0), (5, 1), (5, 2), (2, 4), (3, 4)]
    for a, b in clear:  # the photo, the telephone, the switch
        for y in range(F + 1, F + 4):
            H.pop((a, y, b), None)
    for a in range(-1, 2):
        for b in (-1, 0):
            H[a, F + 1, b] = "spruce_slab[type=top]"
    H[5, F + 1, 1] = "stripped_dark_oak_wood"
    few = [
        (a, F + 1, b) for a, b in ((-5, -4), (-4, -4), (-3, -4), (3, -4), (4, -4), (5, -4), (-5, 2), (-5, 3))
    ]
    for j, c in enumerate(few):  # whose house it is must be seen at once
        H[c] = goods[j % len(goods)]
    for a in (-3, 3):
        H[a, F + 1, 6] = LOW
    lit = [(c, b) for c, b in H.items() if b in (ON, LOW)]
    assert len(lit) == 4, "a house has four lanterns"
    for (a, y, b), block in spin(H, n).items():
        B[x + a, y, z + b] = block
    out = []
    for (a, y, b), block in lit:
        for _ in range(n):
            a, b = -b, a
        out.append(((x + a, y, z + b), block, OFF if block == ON else "air"))
    return sorted(out)


def kura(B):
    """A storehouse with thick walls: a window of bars, and somebody behind."""
    x, z = KURA
    for a in range(-2, 3):
        for b in range(-2, 3):
            B[x + a, Y, z + b] = DARK
            for k in range(1, 5):
                edge = abs(a) == 2 or abs(b) == 2
                B.pop((x + a, Y + k, z + b), None)
                if k == 4 or edge:
                    corner = abs(a) == abs(b) == 2
                    B[x + a, Y + k, z + b] = "dark_oak_log" if corner else WALL
    for b in (-1, 0, 1):
        for k in (1, 2, 3):
            B[x + 2, Y + k, z + b] = BARS
    for a in range(-3, 4):
        for b in range(-3, 4):
            low = max(abs(a), abs(b))
            B[x + a, Y + 6 - (low + 1) // 2, z + b] = "deepslate_tiles" if low < 3 else "deepslate_tile_slab"


def street(B):
    """The square with its bell and its well, the lamps, two trees, the last gate."""
    x, z = SQUARE
    P = {c: "polished_blackstone" if b == "gold_block" else b for c, b in pavilion(Y, 2, 6).B.items()}
    paste(B, P, x, z)
    for a in range(-3, 4):
        for b in range(-3, 4):
            if max(abs(a), abs(b)) <= 2:
                B.pop((x + a, Y + 1, z + b), None) if abs(a) < 2 and abs(b) < 2 else None
    wx, wz = x + 5, z - 6
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if a or b:
                B[wx + a, Y + 1, wz + b] = "mossy_stone_bricks" if a and b else "mossy_cobblestone"
    B[wx, Y, wz] = B[wx, Y - 1, wz] = "black_concrete"
    for px, pz in POSTS:
        for y in (1, 2, 3):
            B[px, Y + y, pz] = "dark_oak_fence"
        B[px, Y + 4, pz] = "lantern"
    for tx, tz, s in ((-21, -5, 3), (-24, -50, 7)):
        tree(B, tx, tz, Y, "cerisier", "moyen", s, 0)
    for gz, w in ((34, 4), (FENCE + 2, 4)):
        T = {}
        gate(T, STREET, Y, gz, w, 7, 0)
        B.update({c: b for c, b in T.items() if "lantern" not in b})


# ---------------------------------------------------------------------- the house of the doctor
def clinic(B):
    """A hall between two wings, a dark room behind it. The two wings are the same one, seen in a mirror."""
    x1, x2 = CX - SIDE, CX + SIDE
    put = lambda x, y, z, b: B.__setitem__((x, Y + y, z), b)
    for x in range(x1, x2 + 1):
        for z in range(BACK, FRONT + 1):
            for k in range(1, 6):
                B.pop((x, Y + k, z), None)
            put(x, 0, z, "polished_andesite" if (x + z) % 2 else "smooth_stone")
            put(x, 6, z, "spruce_planks")
            edge = x in (x1, x2) or z in (BACK, FRONT)
            inner = abs(x - CX) == HALL or z == SPLIT
            if not (edge or inner):
                continue
            along = z if x in (x1, x2) or abs(x - CX) == HALL else x - CX
            for k in range(1, 6):
                window = edge and k in (2, 3) and along % 4 == 2 and z != BACK
                post = edge and along % 4 == 0
                put(
                    x,
                    k,
                    z,
                    "stripped_dark_oak_log"
                    if post
                    else GLASS
                    if window
                    else DARK
                    if k == 1 or k == 5
                    else WALL,
                )
    arch = lambda box: [B.pop((x, y, z), None) for x, y, z in within(box)]
    for box in doors().values():
        arch(box)
    for s in (-1, 1):
        for a in (9, 10, 11):  # from the first room of a wing to its beds
            for k in (1, 2, 3):
                B.pop((CX + s * a, Y + k, SPLIT), None)
        for z in (-94, -90):
            for a in range(16, 20):
                for k in range(1, 6):
                    put(CX + s * a, k, z, WALL)
        for z in range(BACK + 1, SPLIT):
            for k in (4, 5):
                put(CX + s * 16, k, z, DARK)
        for z in BEDS:
            for a in (18, 19):
                put(CX + s * a, 1, z, "smooth_quartz_slab[type=bottom]")
            for box in curtains():
                for c in within(box):
                    B[c] = "white_wool"
        for z in (-76, -77):  # what doctors leave behind them
            put(CX + s * 19, 1, z, "bookshelf")
            put(CX + s * 19, 2, z, "bookshelf")
        put(CX + s * 6, 1, -96, "cauldron")
        put(CX + s * 6, 1, -88, "bookshelf")
        put(CX + s * 14, 1, -76, "smooth_quartz_slab[type=top]")
        put(CX + s * 13, 1, -76, "smooth_quartz_slab[type=top]")
    put(CX, 5, -80, ON)
    for a in (-4, 4):  # red light, for the pictures
        for z in (-88, -96):
            put(CX + a, 1, z, "spruce_planks")
            put(CX + a, 2, z, "redstone_torch")
    d = Draw(CX, SPLIT)
    hipped(d, SIDE + 2, 14, Y + 6, (0, 0, 1, 2, 4, 6, 8, 9, 10))
    B.update({c: b for c, b in d.B.items() if "lantern" not in b and "chain" not in b})
    for s in (-1, 1):  # nobody goes round it
        for a in range(SIDE + 1, SIDE + 11):
            for k in range(1, 9):
                if B.get((CX + s * a, Y + k, FRONT - 1), "barrier") == "barrier" or k < 7:
                    put(CX + s * a, k, FRONT - 1, "bamboo_block" if k < 6 else "barrier")
    for a in (-3, 3):
        put(CX + a, 1, FRONT + 3, "polished_blackstone_wall")
        put(CX + a, 2, FRONT + 3, "lantern")


GLASS = "gray_stained_glass"


def within(box):
    x1, y1, z1, x2, y2, z2 = box
    return [(x, y, z) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1) for z in range(z1, z2 + 1)]


def doors():
    """The openings of the house, each one closed by bars."""
    across = lambda z: (CX - 1, Y + 1, z, CX + 1, Y + 3, z)
    wing = lambda s: (CX + s * HALL, Y + 1, -83, CX + s * HALL, Y + 3, -81)
    return dict(entree=across(FRONT), ouest=wing(-1), est=wing(1), noire=across(SPLIT), arriere=across(BACK))


def curtains():
    """One before each bed: 1 to 3 in the west wing, 4 to 6 in the east wing."""
    return [(CX + s * 16, Y + 1, z - 1, CX + s * 16, Y + 3, z + 1) for s in (-1, 1) for z in BEDS]


# ---------------------------------------------------------------------- the tree
def around(x, z):
    """Degrees along the stairs, from their first step in the west; and how far from the trunk's heart."""
    a, b = x - TREE[0], z - TREE[1]
    return (math.degrees(math.atan2(b, a)) - 180) % 360, math.hypot(a, b)


def on_ring(turn, r):
    an = math.radians(180 + turn)
    return TREE[0] + r * math.cos(an), TREE[1] + r * math.sin(an)


def great_tree(B):
    tx, tz = TREE
    bark = "pale_oak_wood"
    for x in range(tx - 13, tx + 14):  # trunk and roots
        for z in range(tz - 13, tz + 14):
            _, r = around(x, z)
            an = math.atan2(z - tz, x - tx)
            for k in range(-1, 46):
                flare = max(0, 3 - k) * (0.6 + 0.9 * math.sin(an * 7 + 1))
                if r <= 5.2 - 0.045 * k + min(flare, 4 if around(x, z)[0] > 60 else 0.5):
                    B[x, Y + k, z] = bark
    W, L = {}, {}
    for i in range(16):  # branches, high above who walks
        an, h = 2.4 * i, Y + 30 + (i * 7) % 16
        n = 12 + 9 * hsh(i, 3, 520)
        tip = (tx + math.cos(an) * n, h + 5, tz + math.sin(an) * n)
        limb(W, (tx + 3 * math.cos(an), h, tz + 3 * math.sin(an)), tip, 2.5, an + 1.6, 1)
        crown(L, *map(round, tip), 5, 530 + i)
    crown(L, tx, Y + 46, tz, 8, 531)
    for c in W:
        B.setdefault(c, bark)
    for c in L:
        B.setdefault(c, "pale_oak_leaves[persistent=true]")
    n = 0
    for x, y, z in sorted(L):  # one lantern for each of those who were lost
        if (x, y - 1, z) in L or (x, y - 1, z) in B or hsh(x + y, z, 532) > 0.13:
            continue
        long = 1 + int(4 * hsh(z, x, 533))
        if y - long - 1 > Y + 27 and all((x, y - j, z) not in B for j in range(1, long + 2)):
            for j in range(1, long + 1):
                B[x, y - j, z] = "iron_chain[axis=y]"
            B[x, y - long - 1, z] = "soul_lantern[hanging=true]" if n % 3 else "lantern[hanging=true]"
            n += 1
    for x in range(tx - 13, tx + 14):  # the stairs, and the floor where they end
        for z in range(tz - 13, tz + 14):
            turn, r = around(x, z)
            if 4.4 <= r <= 9.4 and turn <= TURN:
                half = round(2 * RISE * turn / TURN)
                y = Y + (half + 1) // 2
                for k in range(1, 5):
                    if B.get((x, y + k, z)) != bark or r > 5.4:
                        B.pop((x, y + k, z), None)
                if half:
                    B[x, y, z] = "dark_oak_slab[type=bottom]" if half % 2 else DARK
                if turn < 75:  # nobody gets in from under them
                    for k in range(Y + 1, y):
                        B[x, k, z] = "mangrove_roots"
                elif round(turn) % 45 < 4 and r < 8:
                    B[x, y - 1, z] = "dark_oak_wood"
            elif 9.4 < r <= 10.5 and turn < 50:
                for k in range(1, 7):
                    B[x, Y + k, z] = "mangrove_roots"
            if (turn >= TURN or turn < 50) and 4.4 <= r <= 12.4:
                B[x, Y + RISE, z] = DARK if (x + z) % 5 else "stripped_dark_oak_wood"
                for k in range(1, 5):
                    if B.get((x, Y + RISE + k, z)) != bark or r > 5:
                        B.pop((x, Y + RISE + k, z), None)
                if r > 11.4 or 46 < turn < 50 or TURN <= turn < TURN + 4 and r > 9.4:
                    B[x, Y + RISE + 1, z] = "dark_oak_fence"
    return n


def cage(B):
    x, z = CAGE
    for a in range(-2, 3):
        for b in range(-2, 3):
            for k in range(1, 5):
                if k == 4 or abs(a) == 2 or abs(b) == 2:
                    B[x + a, Y + k, z + b] = "mangrove_roots" if (a + b + k) % 3 else "pale_oak_wood"
                else:
                    B.pop((x + a, Y + k, z + b), None)
    for a in (-1, 0, 1):
        for k in (1, 2, 3):
            B[x + a, Y + k, z - 2] = "mangrove_roots"


# ---------------------------------------------------------------------- all of it
def bourg(g):
    B = {}
    ground = land(B)
    spots = [(x, z, y) for (x, z), y in ground.items() if margin(x, z) > 4.4]
    n = grow(spots, lambda x, z, r: margin(x, z) > 4.6 + r, lambda x, z: 2.8, B)
    lights = [home(B, k) for k in range(len(HOMES))]
    kura(B)
    street(B)
    clinic(B)
    lost = great_tree(B)
    cage(B)
    for j in range(7):
        x, z = map(round, on_ring(20 + 360 * j / 7, RING))
        B[x, Y + 1, z] = "polished_blackstone_wall"
    ex, ez = PATH[-1]
    B[ex + 3, Y + 1, ez + 6] = "polished_blackstone_wall"
    B[ex + 3, Y + 2, ez + 6] = "lantern"
    prove(g, B, lights)
    print(f"bourg: {n} trees, {lost} lanterns in the tree, {len(B)} blocks")
    return {(x + g["x"], y + UP, z): b for (x, y, z), b in B.items()}


def prove(g, B, lights):
    cx, D = g["x"], doors()
    F = Y + 1
    lift = lambda c: (round(c[0] + cx, 2), round(c[1] + UP, 2), round(c[2], 2))
    span = lambda b: (b[0] + cx, b[1] + UP, b[2], b[3] + cx, b[4] + UP, b[5])
    fence = (STREET - 8, Y + 1, FENCE, STREET + 8, Y + 4, FENCE)
    roots = (TREE[0] - 11, Y + 1, TREE[1] + 1, TREE[0] - 4, Y + 5, TREE[1] + 1)
    free = [c for c in within(fence) if c not in B or B[c].startswith(THROUGH)]
    assert len({c[0] for c in free}) >= 9, "the gate of the street"
    fence = (min(c[0] for c in free), Y + 1, FENCE, max(c[0] for c in free), Y + 4, FENCE)
    for c in within(fence):  # nothing but air where the rules put something
        if not B.get(c, "").startswith("stripped"):
            B.pop(c, None)
    clear = [c for c in within(roots) if c not in B]
    roots = tuple(f(c[i] for c in clear) for f in (min, max) for i in range(3))
    for c in within(roots):
        B.pop(c, None)
    shut = {"rue": fence, **D, "souche": roots}
    start = (STREET, Y + 1, 31)
    solid = lambda *names: {c: "barrier" for k in names for c in within(shut[k])}
    reach = lambda *names, frm=start: cells({**B, **solid(*names)}, frm, THROUGH)
    top = tuple(math.floor(v) for v in on_ring(5, 8))
    top = (top[0], Y + RISE + 1, top[1])
    foot = (PATH[-1][0], Y + 1, PATH[-1][1])
    hall, dark = (CX, Y + 1, -79), (CX, Y + 1, -92)
    west, east = (CX - 10, Y + 1, -80), (CX + 10, Y + 1, -80)
    everywhere = reach()
    for name, c in dict(hall=hall, dark=dark, west=west, east=east, foot=foot, top=top).items():
        assert c in everywhere, ("out of reach", name, c)
    left = [c for c in everywhere if margin(c[0], c[2]) > 2.4]
    assert not left, ("one can leave the village", left[:3])
    assert hall not in reach("rue") and foot not in reach("arriere")
    assert dark not in reach("noire") and not {west, east} & reach("ouest", "est")
    assert hall not in reach("ouest", frm=west) and hall not in reach("est", frm=east)
    below = reach("souche", frm=foot)
    assert top not in below and max(c[1] for c in below) < Y + 5, (
        "the stairs can be climbed without the way in"
    )
    seen = reach("rue")
    for k in range(len(HOMES)):
        for a, b in ((0, -3), (4, 1), (2, 3), (0, 3)):
            x, _, z = place(k, a, 0, b)
            assert (math.floor(x), F + 1, math.floor(z)) in seen, ("a house", k, a, b)
    for x1, _, z1, _, _, _ in curtains():
        s = 1 if x1 < CX else -1
        assert (x1 + s, Y + 1, z1 + 1) in everywhere, "a bed out of reach"
    ring = [on_ring(20 + 360 * j / 7, RING) for j in range(7)]
    ring = [(round(x) + 0.5, Y + 2, round(z) + 0.5) for x, z in ring]
    ex, ez = PATH[-1]
    climb = [on_ring(t, 8.6) for t in (100, 200, 300)]
    high = lambda t: Y + 1 + RISE * t / TURN
    p = {}
    p["maisons"] = [
        dict(
            chez=HOMES[k][3],
            yaw=90 * HOMES[k][2],
            photo=lift(place(k, 0, F + 2.3, -4.42)),
            bols=[lift(place(k, a, F + 2, b)) for b in (0.2, -1.2) for a in (-1.05, 0, 1.05)],
            table=lift(place(k, 0, F + 2, -0.5)),
            telephone=lift(place(k, 5, F + 2, 1)),
            interrupteur=lift(place(k, 2.5, F + 2.2, 4.4)),
            porte=lift(place(k, 0, Y + 1, 7.5)),
            coins=[lift(place(k, a, F + 1, b)) for a, b in ((-3, -3), (-1, -3), (3, -3), (-4, 0))],
            dedans=box_of(k, cx),
            lumieres=[(lift(c), on, off) for c, on, off in lights[k]],
        )
        for k in range(len(HOMES))
    ]
    p["rues"] = [lift((x, Y + 4, z)) for x, z in POSTS]
    p["cloche"] = lift((SQUARE[0] + 0.5, Y + 3, SQUARE[1] + 0.5))
    p["arrivee"] = lift((STREET + 0.5, Y + 1, 31.5))
    p["place"] = lift((STREET + 0.5, Y + 1, SQUARE[1] + 0.5))
    p["bouts"] = (34, FENCE + 4)  # where the street begins and ends
    p["rue"] = cx + STREET + 0.5
    p["kura"] = dict(at=lift((KURA[0] + 0.5, Y + 1, KURA[1] + 0.5)), front=lift((KURA[0] + 4, Y + 1, KURA[1] + 0.5)), yaw=-90)  # fmt: skip
    p["fermetures"] = {k: span(b) for k, b in shut.items()}
    p["rideaux"] = [span(b) for b in curtains()]
    p["lits"] = [lift((CX + s * 18.4 + 0.5, Y + 1.5, z + 0.5)) for s in (-1, 1) for z in BEDS]
    p["ecrans"] = [lift((CX + s * 18.95 + 0.5, Y + 2.6, -79.5)) for s in (-1, 1)]
    p["dossiers"] = [lift((CX + s * 14.5 + 0.5, Y + 2, SPLIT + 1.04)) for s in (-1, 1)]
    p["reveil"] = [lift((CX + s * 9 + 0.5, Y + 1, -77.5)) for s in (-1, 1)]
    p["trace_lits"] = lift((CX - 7.5, Y + 1.6, -91.5))
    p["hall"] = lift((CX + 0.5, Y + 1, -79.5))
    p["noire"] = lift((CX + 0.5, Y + 1, -88.5))
    p["photos"] = [lift((CX + 0.5 + a, Y + 2.4, -92.5)) for a in (-3.2, -1.6, 0, 1.6, 3.2)]
    p["pied"], p["arbre"] = lift((ex + 0.5, Y + 1, ez + 0.5)), lift((TREE[0] + 0.5, Y + 1, TREE[1] + 0.5))
    p["feu_pied"] = lift((ex + 3.5, Y + 1, ez + 6.5))
    p["lampions"] = [lift(c) for c in ring]
    p["marches"] = [lift((x + 0.5, high(t) + 0.2, z + 0.5)) for (x, z), t in zip(climb, (100, 200, 300))]
    p["cime"] = lift((top[0] + 0.5, top[1], top[2] + 0.5))
    p["sans_nom"] = lift((*(lambda c: (c[0] + 0.5, Y + RISE + 2.6, c[1] + 0.5))(on_ring(5, 6.4)),))
    p["plaques"] = [
        (*lift((x + 0.5, Y + RISE + 2.2, z + 0.5)), round(90 - (180 + t) + 180, 1) % 360 - 180)
        for t in (-22, -4, 14, 32)
        for x, z in (on_ring(t, 10.6),)
    ]
    x, z = CAGE
    p["cage"] = dict(at=lift((x + 0.5, Y + 1, z + 0.5)), front=lift((x + 0.5, Y + 1, z - 3.2)), yaw=180)
    for name in ("kura", "cage"):
        a, b, c = p[name]["front"]
        assert (math.floor(a - cx), b - UP, math.floor(c)) in everywhere, name
        a, b, c = p[name]["at"]
        assert (math.floor(a - cx), b - UP, math.floor(c)) not in everywhere, name
    g["bourg"] = p
    low, high_ = Y + UP - 24, 255
    g["biomes"] += [
        (cx - 90, -112, cx + 20, 56, "kami_village", low, high_),
        (cx + 21, -112, cx + 104, 56, "kami_arbre", low, high_),
        (cx - 60, -98, cx - 20, -74, "kami_clinique", low, high_),
    ]


def box_of(k, cx):
    """Inside the house k, between its walls: two corners, for a selector."""
    x1, y, z1 = place(k, -5.4, Y + 1, -4.4)
    x2, _, z2 = place(k, 5.4, Y + 1, 4.9)
    return tuple(round(v, 2) for v in (cx + min(x1, x2), y + UP, min(z1, z2), abs(x2 - x1), 5, abs(z2 - z1)))


if __name__ == "__main__":
    bourg(dict(x=0, biomes=[]))
