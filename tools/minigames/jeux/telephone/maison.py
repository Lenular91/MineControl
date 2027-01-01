"""The house of the painters, for the drawn telephone.

It holds eight workshops, on two floors, back to back: in each one a painter sits on a veranda and sees their canvas
(toile.py) beyond a small garden of their own. In front of it, the theatre of the last round.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import GARDEN, gate, haze, hipped, isle, lamp, petals, pine, post, rocks, tree
from outils.dessin.pagoda import RED, Draw
from outils.dessin.theatres import (
    BEAM,
    DARK,
    EYE,
    SIT,
    UP,
    A,
    H,
    W,
    Y,
    amphitheatre,
    finish,
    garden,
    grove,
    hides,
    moved,
    pond,
    seen_only,
    stage,
    sweets,
    terraces,
    view,
)
from outils.regles import toile

KEPT = 4  # drawings kept behind each canvas, after its states: those of one story
BACK = toile.DEEP + KEPT
FLOOR = H + 8  # from one floor to the next
DECK = UP  # the veranda, above the floor of the garden
EDGE = 48  # where the veranda begins, from the canvas: any farther back, it would hide the bottom
LONG = 55  # from the canvas to the wall behind the painter
SIDE = toile.AWAY + toile.POT + 2  # from a canvas to the walls of its workshop
SPAN = W + 2 * SIDE - 1  # from one workshop to the next
FACADE = 22
STOREY = FLOOR // 4  # what looks like one floor, from outside
FIRST = FACADE - LONG  # the canvases of the south row


def bonsai(B, x, y, z, leaf, wood, s):
    for k in range(1, 4):
        B[x + (k == 3) * (1 if s % 2 else -1), y + k, z] = wood
    top = x + (1 if s % 2 else -1)
    for a in range(-2, 3):
        for c in range(-2, 3):
            for k in (3, 4, 5):
                if a * a + c * c + (k - 4) ** 2 * 2 <= 5 - hsh(a + x, c + z + k, s):
                    B.setdefault((top + a, y + k, z + c), f"{leaf}[persistent=true]")


def season(theme, x, z, out):
    """The ground of a small garden, and what lies on it. ``out``: from the canvas."""
    q, r = noise(x + 200, z + 200, 6, theme), hsh(x, z, theme + 50)
    wet = lambda edge: noise(x + 90, z + 40, 12, theme + 7) > edge and 2 < out < EDGE - 4
    plant = lambda *more: pick(hsh(z, x, theme + 51), *more)
    if theme == 0:  # spring
        return "grass_block" if q < 0.7 else "moss_block", petals("pink_petals", x, z) if r < 0.45 else None
    if theme == 1:  # summer: a pond of lotus
        if wet(0.36):
            return "water", "lily_pad" if r < 0.22 else None
        return "moss_block", plant(
            ("fern", 0.5), ("short_grass", 0.3), ("blue_orchid", 0.2)
        ) if r < 0.3 else None
    if theme == 2:  # autumn
        return "podzol" if q < 0.6 else "coarse_dirt", petals("leaf_litter", x, z) if r < 0.5 else None
    if theme == 3:  # winter
        if wet(0.62):
            return "packed_ice", None
        return "snow_block", "snow[layers=2]" if r < 0.3 else None
    if theme == 4:  # a dry garden, raked around its stones
        wave = math.sin(z * 1.6 + 1.5 * math.sin(x * 0.35)) > 0.2
        return "smooth_sandstone" if wave else "calcite", None
    if theme == 5:  # bamboo
        return "moss_block" if q < 0.6 else "podzol", "fern" if r < 0.14 else None
    if theme == 6:  # the sea
        return "water", None
    return "grass_block" if q < 0.5 else "moss_block", plant(
        ("allium", 0.5), ("short_grass", 0.5)
    ) if r < 0.2 else None


def workshop(B, x0, y0, z0, s, theme):
    """x0: the west side of its canvas; s: 1 when one looks at it from the south. Returns where one paints."""
    west, east = x0 - SIDE, x0 + W + SIDE - 1
    at = lambda out: z0 + s * out
    accent = ("pink", "lime", "orange", "light_blue", "white", "green", "blue", "purple")[theme]
    for x in range(west, east + 1):
        for out in range(-BACK, LONG + 1):
            B[x, y0 - 1, at(out)] = DARK
            B[x, y0 + FLOOR - 1, at(out)] = BEAM if x % 6 == 0 or out % 6 == 0 else DARK
            side = x in (west, east)
            if side or out == LONG:
                for y in range(y0, y0 + FLOOR - 1):
                    h = y - y0
                    beam = h in (0, DECK, FLOOR - 2) or (out % 8 == 0 if side else (x - west) % 9 == 0)
                    B[x, y, at(out)] = BEAM if beam else "white_terracotta" if h < DECK else "birch_planks"
    toile.draw(B, x0, y0 + 2, z0, -s, deep=BACK)
    for x in range(west + 1, east):  # above and below the canvas
        for y in (y0, y0 + FLOOR - 3, y0 + FLOOR - 2):
            B[x, y, z0] = BEAM
        for out in range(-BACK + 1, 0):
            B[x, y0, at(out)] = DARK
    trees = {}
    for x in range(west + 1, east):
        for out in range(1, EDGE):
            ground, plant = season(theme, x, at(out), out)
            if abs(x - x0 - W // 2 - 9 * math.sin(out / 9 + theme)) < 1.6 and ground != "water" and out > 3:
                ground, plant = "andesite" if hsh(x, out, 62) < 0.7 else "stone_bricks", None  # a path
            B[x, y0, at(out)] = ground
            if ground == "water":
                below = "sea_lantern" if hsh(x, out, 60) < 0.08 else "prismarine"
                B[x, y0 - 1, at(out)] = below if y0 == Y else DARK  # or the ceiling of the floor below
            if plant:
                B[x, y0 + 1, at(out)] = plant
    middle = x0 + W // 2
    if theme in (0, 2, 3, 7):
        leaf, wood = {
            0: ("cherry_leaves", "cherry_wood"),
            2: ("mangrove_leaves", "dark_oak_wood"),
            3: ("spruce_leaves", "spruce_wood"),
            7: ("azalea_leaves", "oak_wood"),
        }[theme]
        for k in range(26):  # small ones near the canvas, where one looks down
            a, out = round(-50 + 100 * hsh(k, theme, 63)), 5 + round(36 * hsh(theme, k, 64))
            bonsai(trees, middle + a, y0, at(out), leaf, wood, k)
    kinds = {0: "cerisier", 1: "saule", 2: "erable", 7: "cerisier"}
    for k, (a, out) in enumerate(((-42, 30), (41, 33), (-30, 40), (29, 41)) if theme in kinds else ()):
        soil = {(middle + a + p, y0, at(out) + q): "dirt" for p in range(-4, 5) for q in range(-4, 5)}
        grown = dict(soil)
        tree(grown, middle + a, at(out), y0, kinds[theme], ("moyen", "grand")[k < 2], k + theme, 1)
        trees.update((p, b) for p, b in grown.items() if p not in soil)
    if theme in (1, 4, 6):
        for k in range(12):
            a, out = round(-48 + 96 * hsh(k, theme, 65)), 5 + round(36 * hsh(theme, k, 66))
            rocks(trees, middle + a, y0 + 1, at(out), 1 + k % 3, 20 + k)
    if theme == 6:
        gate(trees, middle, y0 + 1, at(24), 4, 7)
    if theme == 5:
        for x in range(west + 1, east):
            for out in range(3, EDGE - 3):
                if hsh(x, out, 71) < (0.34 if noise(x + 50, out + 50, 11, 72) > 0.45 else 0.03):
                    B[x, y0, at(out)] = "podzol"
                    tall = 8 + int(9 * hsh(out, x, 73))
                    for k in range(1, tall + 1):
                        trees[x, y0 + k, at(out)] = "bamboo[age=1,leaves=%s]" % (
                            "large" if k > tall - 2 else "small" if k > tall - 4 else "none"
                        )
    deck = y0 + DECK
    painter = (middle, deck + 1, at(SIT - 0.5) + 0.5)
    seen = view([painter], x0, y0 + 2, z0)
    for p, b in trees.items():  # inside the walls only, and never before the canvas
        inside = west < p[0] < east and y0 < p[1] < y0 + FLOOR - 1 and 0 < s * (p[2] - z0) < EDGE
        if inside and p not in seen:
            B[p] = b.replace("berries=true", "berries=false")
    grows = lambda p: B.get((p[0], p[1] - 1, p[2]), "").startswith(("bamboo[", "podzol"))
    for p in sorted(p for p, b in B.items() if b.startswith("bamboo[")):  # from the ground up
        if not grows(p):
            del B[p]
    for k, a in enumerate(range(-50, 51, 14)):  # lights in the garden
        for out in (4, 18, 32, 44):
            p = (middle + a + (k % 2), y0 + 1, at(out))
            if p not in seen and "water" not in B.get((p[0], y0, p[2]), ""):
                B[p] = "ochre_froglight" if theme % 2 else "pearlescent_froglight"
                B[p[0], p[1] + 1, p[2]] = "deepslate_tile_slab"
    for x in range(west + 1, east):  # the veranda
        for out in range(EDGE, LONG):
            edge = out == EDGE or x in (west + 1, east - 1)
            B[x, deck, at(out)] = (
                BEAM if edge else "bamboo_mosaic" if (x // 3 + out // 3) % 2 else "bamboo_planks"
            )
            if out == EDGE:
                for y in range(y0, deck):
                    B[x, y, at(out)] = BEAM if (x - west) % 9 == 0 else "stone_bricks" if y < y0 + 3 else DARK
                for k in range(1, 5):
                    B[x, deck + k, at(out)] = "barrier"
    for x in range(west + 5, east - 3, 9):  # paper doors lit from behind, and the colour of the workshop
        for a in range(4):
            for y in range(deck + 1, deck + 8):
                B[x + a, y, at(LONG)] = (
                    "ochre_froglight" if (a + y) % 4 == 0 else "white_wool" if a in (1, 2) else "birch_planks"
                )
        B[x + 1, deck + 9, at(LONG)] = B[x + 2, deck + 9, at(LONG)] = f"{accent}_wool"
    for a in (*range(-50, -10, 13), *range(11, 51, 13)):  # great paper lanterns
        for p in (-1, 0, 1):
            for q in (-1, 0, 1):
                for k in range(3):
                    glow = p == q == 0 or (abs(p) + abs(q) == 1 and k == 1)
                    here = middle + a + p, deck + 13 + k, at(EDGE + 2) + q
                    if abs(p) + abs(q) < 2 and here not in seen:
                        B[here] = "ochre_froglight" if glow else f"{accent}_wool"
        for y in range(deck + 16, y0 + FLOOR - 1):
            B[middle + a, y, at(EDGE + 2)] = "iron_chain"
    for a, b in ((-14, "bookshelf"), (13, "bookshelf"), (-9, "loom"), (8, "cartography_table")):
        for k in (0, 30, -30):
            B[middle + a + k, deck + 1, at(LONG - 1)] = b
    for a in (-34, -19, 18, 33):
        B[middle + a, deck + 1, at(LONG - 2)] = f"{accent}_wool"
        B[middle + a, deck + 2, at(LONG - 2)] = "lantern"
    assert not hides(B, (painter[0], painter[1] + EYE, painter[2]), x0, y0 + 2, z0), theme
    return painter


def shell(B):
    """The outside of the house: its posts, its lit windows, a skirt of tiles at each floor, and a great roof."""
    x1, x2 = -SPAN, SPAN
    z1, z2 = FIRST - 2 * BACK - LONG, FACADE
    top = Y + 2 * FLOOR
    for level in range(2):
        y0 = Y + level * FLOOR
        for y in range(y0, y0 + FLOOR):
            h = y - y0
            for x in range(x1, x2 + 1):
                for z, out in ((z1, -1), (z2, 1)):
                    a, up = (x - x1) % 9, h % STOREY
                    lit = hsh((x - x1) // 9, y // STOREY, 74 + out) < 0.78  # nobody in the other rooms
                    if a in (0, 1):
                        B[x, y, z + out] = RED if a == 0 else BEAM
                    elif 3 <= a <= 7 and 4 <= up <= 11:
                        B[x, y, z + out] = (
                            "stripped_birch_wood"
                            if a == 5 or up in (6, 9)
                            else "ochre_froglight"
                            if lit
                            else "brown_stained_glass"
                        )
                    elif up == 2:  # the rail of a gallery
                        B[x, y, z + out] = "red_terracotta"
                    else:
                        B[x, y, z + out] = "white_terracotta" if up else BEAM
            for z in range(z1 - 1, z2 + 2):
                for x, out in ((x1, -1), (x2, 1)):
                    B[x + out, y, z] = (
                        RED if (z - z1) % 9 == 0 else "white_terracotta" if h % STOREY else BEAM
                    )
    cz = (z1 + z2) // 2
    rx, rz = x2 + 1, (z2 - z1) // 2 + 1
    d = Draw(0, cz)
    for k in range(1, 2 * FLOOR // STOREY, 2):  # a skirt of tiles over every other row of windows
        wide = 5 if k % 4 == 3 else 3
        hipped(
            d, rx + wide, rz + wide, Y + k * STOREY + STOREY - 2, (0, 1, 2, 4, 6, 8), inner=(rx + 1, rz + 1)
        )
    hipped(d, rx + 6, rz + 6, top, tuple(int(k * 0.72) for k in range(90)))
    for p, b in d.B.items():
        B.setdefault(p, b)
    for x in range(-rx + rz, rx - rz + 1):  # the ridge
        y = max(y for y in range(top, 319) if (x, y, cz) in B)
        B[x, y + 1, cz] = "polished_blackstone"
    for x in (-rx + rz - 1, rx - rz + 1):
        for k in range(4):
            B[x, y + k, cz] = "gold_block"
    return x1, z1, x2, z2


def maison(g):
    """The drawn telephone: the blocks; fills ``g`` with what the rules need."""
    B, z = {}, FACADE + 2
    ground = isle(
        B,
        [(-82, -70, 62), (82, -70, 62), (0, -50, 78), (-82, -16, 60), (82, -16, 60), (0, 46, 62)],
        Y - 1,
        18,
        33,
        GARDEN,
        hill=lambda x, c, t: 1 + amphitheatre(z)(x, c, t) if c > FACADE - 4 else 1,
        rough=0.1,
    )
    canvas, painters = [], []
    for k in range(8):
        level, row, col = k // 4, k // 2 % 2, k % 2
        x0 = (1 - W - SIDE, SIDE)[col]
        y0, z0, s = Y + FLOOR * level, (FIRST, FIRST - 2 * BACK)[row], (1, -1)[row]
        x, y, c = workshop(B, x0, y0, z0, s, k)
        canvas.append((x0, y0 + 2, z0, -s))
        painters.append((x, y, c, 180 if s > 0 else 0))
    x1, z1, x2, z2 = shell(B)
    for x in range(x1 - 1, x2 + 2):  # nothing grows through the house
        for c in range(z1 - 1, z2 + 2):
            assert (x, c) in ground, ("the house is over the edge", x, c)
    pond(B, ground, z)
    front = {}
    for p in [
        p for p in B if FACADE + 1 < p[2] < FACADE + 11 and abs(p[0]) < A + 14 and Y < p[1] < Y + H + 10
    ]:
        del B[p]  # the skirts of the house stop on both sides of the theatre
    stage(front, z, False)  # it leans on the house: what goes deeper would come out in the workshops
    B.update({p: b for p, b in front.items() if p[2] > FACADE})
    seats = terraces(B, z)
    corner = (-W // 2, Y + 2, z)
    free = view(seats, *corner, step=2)
    grove(
        B,
        ground,
        (
            (-54, 66, "cerisier", "geant"),
            (54, 66, "cerisier", "geant"),
            (-34, 84, "erable", "geant"),
            (33, 86, "cerisier", "geant"),
            (-94, 34, "cerisier", "geant"),
            (94, 33, "erable", "geant"),
            (-112, 30, "cerisier", "grand"),
            (112, 31, "cerisier", "ancien"),
            (-128, -40, "cerisier", "grand"),
            (128, -42, "saule", "grand"),
            (-128, -80, "erable", "grand"),
            (128, -78, "cerisier", "grand"),
            (-10, 101, "cerisier", "ancien"),
            (12, 101, "erable", "grand"),
        ),
        free,
    )
    for k, (x, c) in enumerate(((-50, 54), (49, 54), (-46, 78), (45, 79))):
        sweets(B, x, c, max(ground[x + a, c + b] for a in range(-3, 4) for b in (-1, 0, 1)), k + 2)
    for x, c in ((-56, 50), (56, 50), (-34, 62), (33, 62), (-28, 74), (27, 74), (-28, 92), (27, 92)):
        if (x, c) in ground:
            lamp(B, x, c, ground[x, c])
    for x, c in (
        (-90, 28),
        (90, 28),
        (-104, 28),
        (104, 28),
        (-126, -20),
        (126, -20),
        (-126, -60),
        (126, -60),
    ):
        if (x, c) in ground:
            post(B, x, c, ground[x, c], ew=True)
    for x, c in ((-130, 0), (130, -2), (-74, 58), (74, 58)):
        if (x, c) in ground:
            pine(B, x, c, ground[x, c], 9, 3)
    garden(B, ground, z)
    for k, (x, y, c) in enumerate(
        ((-110, 82, 50), (108, 83, 54), (0, 76, 112), (-78, 78, -132), (82, 79, -130))
    ):
        haze(B, x, y, c, 22, 7, 960 + k)
    for x, y, c in seats:
        assert len(hides(B, (x, y + EYE, c), *corner, step=2)) <= W * H // 4 // 10, (x, c)
    B = seen_only("maison", B)
    cx = g["x"]
    g["canvas"] = moved(canvas, cx)
    g["painters"] = moved(painters, cx)
    g["screen"] = (corner[0] + cx, *corner[1:], -1)
    return finish(B, g, seats, painters)
