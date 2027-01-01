"""Bataille de peinture: a sheet of paper on the desk of a giant calligrapher, drawn around (0, 0).

The red side is to the west; the other one is the same after half a turn. Only the paper takes the paint: every
block of it can be seen, so that what is painted is what is counted (``check``).
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import lamp, paste, spin, tree, waiting_room
from outils.dessin.pagoda import RED

Y = 100  # the sheet: players stand one block higher
LONG, WIDE = 36, 23  # half of the sheet
DESK = (58, 42)
PAPER = "white_concrete"
INK = {1: "pink_concrete", 2: "light_blue_concrete"}
CORE = "calcite"  # what is inside a block of paper, never painted
WOOD = (("dark_oak_planks", 0.7), ("stripped_dark_oak_wood", 0.3))
COVER = ("purple_terracotta", "cyan_terracotta", "brown_terracotta", "green_terracotta")
LOW = 90


def box(B, x1, y1, z1, x2, y2, z2, block):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            for z in range(min(z1, z2), max(z1, z2) + 1):
                B[x, y, z] = block(x, y, z) if callable(block) else block


def desk(B):
    """The table itself, its legs, and the tatami far below."""
    a, b = DESK
    grain = lambda x, y, z: (
        "stripped_dark_oak_wood[axis=x]"
        if noise(x + 90, z * 5 + 200, 9, 641) > 0.62
        else pick(hsh(x // 5, z, 642), *WOOD)
    )
    box(B, -a, Y - 3, -b, a, Y - 1, b, grain)
    for x in range(-a, a + 1):
        for z in range(-b, b + 1):
            if abs(x) == a or abs(z) == b:
                B[x, Y - 1, z] = (
                    "gold_block"
                    if abs(x) > a - 5 and abs(z) > b - 5
                    else "dark_oak_log[axis=%s]" % ("z" if abs(x) == a else "x")
                )
                B[x, Y - 4, z] = "dark_oak_log[axis=%s]" % ("z" if abs(x) == a else "x")
    for sx in (-1, 1):
        for sz in (-1, 1):
            for k in range(26):  # legs that bend, as those of the low tables
                off = round(3 * math.sin(k / 26 * math.pi))
                box(
                    B,
                    sx * (a - 4 + off) - 2,
                    Y - 4 - k,
                    sz * (b - 4 + off) - 2,
                    sx * (a - 4 + off) + 2,
                    Y - 4 - k,
                    sz * (b - 4 + off) + 2,
                    "dark_oak_wood",
                )
    for x in range(-a - 8, a + 9):
        for z in range(-b - 8, b + 9):
            edge = (x + 200) % 22 in (0, 1) or (z + 200) % 44 in (0, 1)
            B[x, Y - 31, z] = (
                "green_terracotta"
                if edge
                else "bamboo_mosaic"
                if (x + z) % 5
                else "stripped_bamboo_block[axis=x]"
            )


def sheet(B):
    """The paper, a felt mat under it, and two rulers that keep it flat."""
    for x in range(-LONG - 3, LONG + 4):
        for z in range(-WIDE - 3, WIDE + 4):
            inside = abs(x) <= LONG and abs(z) <= WIDE
            B[x, Y, z] = PAPER if inside else "black_wool" if (abs(x) + abs(z)) % 9 else "gray_wool"
            if max(abs(x) - LONG, abs(z) - WIDE) == 3:
                B[x, Y + 1, z] = "polished_blackstone_slab"
                for k in range(2, 24):
                    B[x, Y + k, z] = "barrier"


def book(B, x, z, a, b, y, h, cover, back=True):
    """A closed book, 2a + 1 by 2b + 1: its covers, its pages. Its top takes the paint.
    back: the side that holds the pages, which the two books of the middle do without: both teams get the same."""
    for u in range(-a, a + 1):
        for w in range(-b, b + 1):
            edge = abs(u) == a or abs(w) == b
            for k in range(h):
                spine = back and u == -a
                B[x + u, y + k, z + w] = (
                    cover if spine or k == 0 and edge else PAPER if edge or k == h - 1 else CORE
                )


def step(B, x, z, y, block="smooth_quartz"):
    B[x, y, z] = block


def seal(B, x, z, h):
    """A carved seal, standing: hard cover."""
    for u in range(-1, 2):
        for w in range(-1, 2):
            for k in range(1, h + 1):
                B[x + u, Y + k, z + w] = (
                    "red_nether_bricks"
                    if k == 1
                    else PAPER
                    if k == h
                    else "polished_diorite"
                    if (k + u) % 3
                    else "diorite"
                )


def screen(B, x, z, long, h=3):
    """A folded sheet that stands, in zigzag."""
    for k in range(long):
        a, c = k, (0, 1, 2, 1)[k % 4]
        for y in range(1, h + 1):
            B[x + c, Y + y, z + a] = PAPER


def scroll(B, x, z, half, r=1):
    """A rolled scroll on the ground, its ends of dark wood."""
    for w in range(-half, half + 1):
        end = abs(w) == half
        for u in range(-1, 2):
            for k in range(3):
                heart = u == 0 and k == 1
                B[x + u, Y + 1 + k, z + w] = "stripped_dark_oak_wood[axis=z]" if end or heart else PAPER
    for w in (-half - 1, half + 1):
        B[x, Y + 2, z + w] = "gold_block"


def half(B):
    """The west side, but for what stands in the very middle."""
    # the inkwell behind where they appear, in their colour
    for u in range(-3, 4):
        for w in range(-3, 4):
            r = math.hypot(u, w)
            if r < 3.6:
                for k in range(1, 5):
                    B[-LONG + 1 + u, Y + k, w] = "polished_blackstone" if r > 2.4 or k == 1 else "@_wool"
    # the ink stone: a step, a slope, a shallow basin
    for u in range(-4, 5):
        for w in range(-3, 4):
            x, z = -22 + u, 13 + w
            edge = abs(u) == 4 or abs(w) == 3
            B[x, Y + 1, z] = (
                "polished_blackstone" if edge else "black_concrete" if u < 2 else "deepslate_tiles"
            )
    for u, w in ((-4, -3), (4, 3), (-4, 3), (4, -3)):
        B[-22 + u, Y + 2, 13 + w] = "polished_blackstone_slab"
    # books to climb: a shelf of two levels to the north, one alone to the south
    book(B, -20, -14, 6, 5, Y + 1, 2, COVER[0])
    book(B, -21, -16, 4, 2, Y + 3, 2, COVER[1])
    step(B, -13, -14, Y + 1)
    step(B, -20, -8, Y + 1)
    step(B, -17, -13, Y + 3)
    book(B, -9, 16, 3, 4, Y + 1, 2, COVER[3])
    step(B, -5, 16, Y + 1)
    step(B, -9, 11, Y + 1)
    # to hide behind
    seal(B, -27, -4, 4)
    seal(B, -15, 5, 3)
    seal(B, -30, 17, 3)
    screen(B, -25, 4, 7)
    screen(B, -11, -7, 9)
    screen(B, -31, -19, 6)
    scroll(B, -14, -1, 3)
    for x, z in ((-28, -12), (-18, 19), (-6, 5), (-33, 9)):  # crumpled balls of paper
        ball_of_paper(B, x, z)


def ball_of_paper(B, x, z):
    for u in range(-1, 2):
        for w in range(-1, 2):
            for k in range(2):
                if hsh(x + u * 3, z + w * 7 + k, 643) < 0.85 - 0.45 * k:
                    B[x + u, Y + 1 + k, z + w] = PAPER


def middle(B):
    """Two great books, one on the other, open to whoever climbs first; a brush lies over them, as a bridge."""
    book(B, 0, 0, 6, 8, Y + 1, 2, "gray_terracotta", False)
    book(B, 0, 0, 4, 5, Y + 3, 2, "brown_terracotta", False)
    for s in (-1, 1):
        step(B, s * 7, s * 3, Y + 1)
        step(B, s * 3, s * 9, Y + 1)
        step(B, s * 5, s * 5, Y + 3)
        step(B, s * 2, s * 6, Y + 3)
        step(B, s * 7, s * -5, Y + 1)
    # the brush: bamboo to walk on, from the top of the books towards both sides of the sheet
    for z in range(-20, 21):
        if abs(z) > 5:
            for u in (-1, 0, 1):
                B[u, Y + 5, z] = "bamboo_planks" if u else "stripped_bamboo_block[axis=z]"
    for z in (-20, 20):  # its two rests
        for u in range(-2, 3):
            for k in range(1, 5):
                B[u, Y + k, z] = "polished_blackstone" if abs(u) < 2 or k < 3 else "polished_blackstone_wall"
        s = 1 if z > 0 else -1
        for k in range(1, 5):  # and the way up
            for u in (-1, 0, 1):
                B[u, Y + k, z - s * (6 - k)] = "bamboo_planks"
                for q in range(1, k):
                    B[u, Y + q, z - s * (6 - k)] = "bamboo_block"


def crane(B, x, y, z, s, n):
    """A paper crane as large as a house, outside the sheet."""
    C = {}
    for k in range(-7, 8):  # body
        w = max(0, 2 - abs(k) // 3)
        for a in range(-w, w + 1):
            C[k, 2 - abs(a), a] = 1
    for side in (-1, 1):  # wings
        for a in range(1, 11):
            for k in range(-4 + a // 3, 5 - a // 3):
                C[k, 2 + round(a * 0.75), side * a] = 1
    for k in range(8):  # neck, head, tail
        C[6 + k // 2, 2 + k, 0] = 1
        C[-6 - k // 2, 2 + k, 0] = 1
    for k in range(3):
        C[10 + k, 9 - k, 0] = 1
    for (a, b, c), _ in spin({p: "stone" for p in C}, n).items():
        B[x + a, y + b, z + c] = s if hsh(a + b, c, 644) < 0.85 else "white_wool"


def around(B):
    """What else lies on the desk: a cup of tea, the brushes in their pot, a lamp, a small tree, a pile of books."""
    # the cup
    cx, cz = -49, 26
    for u in range(-7, 8):
        for w in range(-7, 8):
            r = math.hypot(u, w)
            for k in range(0, 11):
                R = 4.6 + 2.2 * (k / 10) ** 0.6
                if r <= R and (k == 0 or r > R - 1.3):
                    B[cx + u, Y + k, cz + w] = (
                        "light_gray_glazed_terracotta"
                        if k in (6, 7)
                        else "smooth_quartz"
                        if k > 1
                        else "calcite"
                    )
                elif r <= R - 1.3 and k == 8:
                    B[cx + u, Y + k, cz + w] = "green_concrete" if hsh(u, w, 645) < 0.15 else "moss_block"
    # the pot of brushes
    px, pz = 47, -26
    for u in range(-6, 7):
        for w in range(-6, 7):
            r = math.hypot(u, w)
            for k in range(0, 14):
                if r <= 5.6 and (k < 2 or r > 4.3):
                    B[px + u, Y + k, pz + w] = "polished_blackstone_bricks" if k % 6 else "gold_block"
    for a, (dx, dz, h) in enumerate(((-2, -1, 26), (2, 1, 30), (0, 3, 23), (1, -3, 27))):
        for k in range(2, h):
            x, z = px + dx + round(dx * k / 14), pz + dz + round(dz * k / 14)
            for u in (0, 1):
                for w in (0, 1):
                    B[x + u, Y + k, z + w] = "stripped_bamboo_block" if k % 7 else "bamboo_block"
        x, z = px + dx + round(dx * h / 14), pz + dz + round(dz * h / 14)
        for k in range(8):  # their hair, still wet
            r = 1.9 * math.sin((k + 1.5) / 9.5 * math.pi)
            for u in range(-2, 3):
                for w in range(-2, 3):
                    if math.hypot(u, w) <= r + 0.3:
                        B[x + u, Y + h + k, z + w] = (
                            ("black_wool", "pink_wool", "white_wool", "light_blue_wool")[a]
                            if k > 3
                            else "white_wool"
                        )
    # the lamp: paper on a frame of wood
    lx, lz = -47, -26
    for u in range(-6, 7):
        for w in range(-6, 7):
            m = max(abs(u), abs(w))
            for k in range(0, 26):
                corner = abs(u) == abs(w) == 6
                if corner or m == 6 and k in (3, 14, 25):
                    B[lx + u, Y + k, lz + w] = RED if k % 11 != 3 else "stripped_dark_oak_wood"
                elif m == 5 and 3 < k < 25:
                    B[lx + u, Y + k, lz + w] = "white_stained_glass" if (u + k) % 7 else "birch_planks"
                elif m <= 2 and 4 < k < 22:
                    B[lx + u, Y + k, lz + w] = "ochre_froglight"
    # the small tree in its tray
    tx, tz = 48, 26
    for u in range(-9, 10):
        for w in range(-6, 7):
            edge = abs(u) == 9 or abs(w) == 6
            B[tx + u, Y, tz + w] = B[tx + u, Y + 1, tz + w] = "polished_deepslate" if edge else "dirt"
            B[tx + u, Y + 2, tz + w] = "polished_deepslate" if edge else "moss_block"
    tree(B, tx - 1, tz, Y + 2, "cerisier", "ancien", 4, 2)
    lamp(B, tx + 6, tz + 2, Y + 2)
    # books, a stick of ink, cranes
    for k, (x, z, a, b) in enumerate(((-20, -35, 9, 4), (-21, -34, 8, 4), (-19, -35, 7, 3))):
        for u in range(-a, a + 1):
            for w in range(-b, b + 1):
                for q in range(3):
                    edge = q != 1 or u == -a
                    B[x + u, Y + 3 * k + q, z + w] = COVER[(k + 1) % 4] if edge else "bone_block"
    for u in range(-6, 7):
        for w in range(-1, 2):
            for q in range(3):
                B[22 + u, Y + q, 35 + w] = (
                    "gold_block" if q == 2 and w == 0 and u % 3 == 0 else "black_concrete"
                )
    crane(B, 20, Y, -34, "snow_block", 0)
    crane(B, -20, Y, 35, "snow_block", 2)
    crane(B, 0, Y + 24, -30, "snow_block", 1)


def check(B):
    """Every sheet of paper shows at least one face, on the ground that players see."""
    around_ = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1))
    for (x, y, z), b in list(B.items()):
        if b != PAPER:
            continue
        free = [B.get((x + a, y + c, z + d)) for a, c, d in around_]
        if all(
            f is not None and f.split("[")[0] not in ("light", "barrier") and "slab" not in f for f in free
        ):
            B[x, y, z] = CORE


def encre(g):
    B = {}
    desk(B)
    sheet(B)
    side = {}
    half(side)
    paste(B, side, 0, 0, "pink")
    paste(B, spin(side, 2), 0, 0, "light_blue")
    middle(B)
    around(B)
    check(B)
    seats = waiting_room(B, 0, Y + 14, 47, g["glass"])
    cx = g["x"]
    at = lambda x: cx + x
    paper = [p for p, b in B.items() if b == PAPER]
    top = max(p[1] for p in paper)
    print("encre:", len(B), "blocks,", len(paper), "of paper")
    g["sheet"] = (at(-LONG), Y, -WIDE, at(LONG), top, WIDE)
    g["pads"] = [(at(-LONG + 5), Y, -4, at(-LONG + 9), Y, 4), (at(LONG - 9), Y, -4, at(LONG - 5), Y, 4)]
    g["wait"] = (cx, Y + 15, 48)
    g["starts"] = [(at(x), y, z, yaw) for x, y, z, yaw in seats]
    g["view"] = (cx + 0.5, Y + 22, 24.5, 180, 45)
    g["low"] = LOW
    g["area"] = (at(-LONG - 4), LOW, -WIDE - 4, at(LONG + 4), Y + 22, WIDE + 4)
    g["bases"] = [
        dict(spawn=(at(-LONG + 7) + 0.5, Y + 1, 0.5, -90)),
        dict(spawn=(at(LONG - 7) + 0.5, Y + 1, 0.5, 90)),
    ]
    g["duel"] = dict(goal="peins le plus de papier possible !", clear=[])
    return {(at(x), y, z): b for (x, y, z), b in B.items() if b != "air"}
