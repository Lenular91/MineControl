"""What the places where players draw have in common: the stage, its garden, the rows of seats, and the checks.

Each game has its own place: the paper theatre (jeux/pictionary/theatre.py) and the house of the painters
(jeux/telephone/maison.py). ``hides`` stops the build when something stands in front of a canvas (toile.py).
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import (
    hipped,
    lamp,
    on,
    petals,
    rocks,
    scatter,
    tree,
)
from outils.dessin.formes import box
from outils.dessin.pagoda import RED, Draw
from outils.dessin.plane import FULL
from outils.regles import toile

Y = 100  # the ground
W, H = toile.WIDE, toile.HIGH
SIT = 51.5  # from the canvas to who paints: all of it in sight
UP = 18  # what they stand on: the height of the lower third of the canvas
A = W // 2 + toile.AWAY + toile.POT + 1  # from the middle of a canvas to the end of its pots
EYE = 1.62
DARK, BEAM = "dark_oak_planks", "stripped_dark_oak_wood"
SEATS = 20


def hides(B, eye, x, y, z, step=1):
    """What stands between an eye and the cells of a canvas."""
    lost = []
    for a in range(0, W, step):
        for b in range(0, H, step):
            to = (x + a + 0.5, y + b + 0.5, z + 0.5)
            n = int(math.dist(eye, to) * 3)
            for k in range(1, n):
                at = tuple(math.floor(p + (q - p) * k / n) for p, q in zip(eye, to))
                if at[2] == z:
                    break
                if B.get(at, "light[").split("[")[0] not in ("light", "barrier"):
                    lost.append(at)
                    break
    return lost


# ---------------------------------------------------------------------- the theatre
def sunrise(t, h):
    """The left shutter: the sun rises over the waves. t: from the hinge, h: from the bottom."""
    if h < 9:
        crest = 6 + 2 * math.sin(t * 1.3)
        return "white_wool" if abs(h - crest) < 0.7 else "light_blue_wool" if h > crest else "blue_wool"
    if math.hypot(t - 6, h - 16) < 4.3:
        return "red_wool"
    return "orange_wool" if h < 13 else "yellow_wool" if h < 17 else "pink_wool" if h < 22 else "magenta_wool"


def mountain(t, h):
    """The right shutter: the great mountain under the moon."""
    top = 18 - abs(t - 6) * 1.7
    if h < 5:
        return "green_wool" if hsh(t, h, 3) < 0.7 else "lime_wool"
    if h < top:
        return "white_wool" if h > 12 + (t % 3) * 0.8 else "blue_wool"
    if math.hypot(t - 9.5, h - 21) < 2.2:
        return "yellow_wool"
    return "purple_wool" if h < 14 else "gray_wool" if hsh(t, h, 5) > 0.08 else "white_wool"


def stage(B, z, painted):
    """A paper theatre as large as a castle; z: its canvas, seen from the south."""
    high = H + 5  # from the floor to the hangings
    box(B, -A - 5, Y, z - 9, A + 4, Y, z + 6, lambda x, _, c: BEAM if x % 8 == 0 or c == z + 6 else DARK)
    toile.draw(
        B,
        -W // 2,
        Y + 2,
        z,
        -1,
        frame=RED if not painted else DARK,
        paints=painted,
        deep=painted and toile.DEEP,
    )
    for s in (-1, 1):  # its posts, three blocks wide, their feet and their rings of metal
        for k in range(1, 4):
            x = s * (A + k) - (s < 0)
            box(
                B,
                x,
                Y + 1,
                z - 7,
                x,
                Y + high,
                z + 2,
                lambda _, y, c: (
                    "polished_blackstone"
                    if y < Y + 4
                    else "gold_block"
                    if (y - Y) % 14 == 0 and c == z + 2
                    else RED
                ),
            )
    if not painted:  # beside the canvas: a red curtain
        for a in range(W // 2 + 1, A + 1):
            for x in (a, -a - 1):
                box(B, x, Y + 1, z, x, Y + high - 1, z, "red_wool" if a % 3 else "red_nether_bricks")
                box(B, x, Y + 1, z - 1, x, Y + high - 1, z - 1, DARK)
    for x in range(-A - 1, A + 1):  # above it, the hangings
        long = 2 + (abs((x % 9) - 4) < 3) + (abs((x % 9) - 4) < 2)
        B[x, Y + high, z] = "gold_block" if x % 9 == 4 else "red_wool"
        for k in range(1, long - 1):
            B[x, Y + high - k, z + 1] = "red_wool"
    d = Draw(0, z - 3)
    hipped(d, A + 9, 12, Y + high + 1, (0, 0, 1, 2, 3, 5, 7, 9, 11, 13, 15, 17, 18))
    for (x, y, c), b in d.B.items():
        B.setdefault((x, y, c), b)
    box(
        B, -A - 4, Y + high + 1, z - 8, A + 3, Y + high + 1, z + 2, lambda x, *_: BEAM if x % 4 == 0 else DARK
    )
    for x in range(-A + 3, A, 8):  # a row of lights at its feet, and over it
        B[x, Y + 1, z + 5] = "lantern"
        if abs(x) > W // 2:
            B[x, Y + high, z + 4] = "lantern[hanging=true]"
    wide = 27
    for s, art in ((-1, sunrise), (1, mountain)):  # its shutters, wide open
        for t in range(wide):
            x = s * (A + 5 + round(t * 0.7)) - (s < 0)
            c = z + 3 + round(t * 0.7)
            for h in range(high):
                rim = t in (0, wide - 1) or h in (0, high - 1)
                B[x, Y + 1 + h, c] = BEAM if rim else art(t * 12 // (wide - 1), h * 26 // (high - 1))
                B.setdefault((x, Y + 1 + h, c - 1), DARK)
            for y in range(Y - 1, Y + 1):
                B[x, y, c] = "polished_blackstone"


def terraces(B, z):
    """Three wooden steps on the hillside; returns the place of each of the twenty who watch."""
    seats = []
    colours = ("red", "pink", "white", "orange", "magenta", "light_blue")
    for row in range(3):
        y, first = Y + UP + 2 * row, z + 58 + 4 * row
        for x in range(-24, 24):
            for c in range(first, first + 4):
                box(B, x, Y + UP - 6, c, x, y - 1, c, DARK)
                B[x, y, c] = (
                    BEAM
                    if c == first or x in (-24, 23)
                    else "cherry_planks"
                    if (x // 2 + c) % 3
                    else "spruce_planks"
                )
                for k in range(1, 7):
                    B.pop((x, y + k, c), None)
        for x in (-24, 23):
            B[x, y + 1, first] = "lantern"
        for x in (-22, -21, 20, 21) if row else ():  # half way up to this row
            B[x, y - 1, first - 1] = BEAM
        at = (-19, -13, -7, 6, 12, 18) if row < 2 else (-20, -14, -9, -4, 3, 8, 13, 19)
        for k, x in enumerate(at):
            c = first + 2
            B[x, y + 1, c] = f"{colours[(k + row) % 6]}_carpet"
            seats.append((x + 0.5, y + 1, c + 0.5))
    back = z + 70
    for x in range(-24, 24):  # a rail, and what nobody sees above it
        for c in (z + 57, back):
            for k in range(1, 7):
                B[x, Y + UP + 4 + k if c == back else Y + UP + k, c] = "barrier"
        B[x, Y + UP + 4, back] = BEAM
        B[x, Y + UP + 5, back] = "mangrove_fence" if x % 6 else "lantern"
    for c in range(z + 57, back + 1):
        for x in (-25, 24):
            for k in range(UP - 2, UP + 12):
                B.setdefault((x, Y + k, c), "barrier")
    assert len(seats) == len(set(seats)) == SEATS
    return [seats[k * 7 % SEATS] for k in range(SEATS)]


def amphitheatre(z):
    """The ground rises from the pond to the seats."""
    return lambda x, c, t: max(0, min(UP - 3, c - z - 42 - max(0, abs(x) - 32) // 2))


def pond(B, ground, z, wide=44):
    """The lake between the stage and who watches, with a path of lanterns, a red bridge and its stones."""
    for (x, c), y in ground.items():
        r = math.hypot(x / wide, (c - z - 25) / 15) + 0.25 * (noise(x + 60, c + 60, 9, 12) - 0.5)
        if r < 1 and y == Y:
            B[x, y, c] = B[x, y - 1, c] = "water"
            B[x, y - 2, c] = (
                "sea_lantern" if hsh(x, c, 13) < 0.06 else "smooth_quartz" if r > 0.85 else "prismarine"
            )
            if noise(x + 20, c + 90, 6, 17) > 0.62 and hsh(x, c, 14) < 0.45:
                B[x, y + 1, c] = "lily_pad"
        elif r < 1.12 and y == Y and hsh(x, c, 15) < 0.5:
            B[x, y, c] = pick(hsh(c, x, 16), ("andesite", 0.5), ("mossy_cobblestone", 0.5))
    for k, (x, c, r) in enumerate(((-26, 21, 2), (-30, 28, 1), (24, 30, 2), (31, 23, 1), (-9, 34, 1))):
        rocks(B, x, Y + 1, z + c, r, 80 + k)
    for x, c in ((-38, 17), (-17, 13), (16, 13), (37, 17), (-20, 36), (19, 36)):
        B[x, Y, z + c] = "polished_andesite"  # stone lanterns that stand in the water
        lamp(B, x, z + c, Y)
    for x in range(-15, 16):  # a bridge one crosses in a boat's length, round as the moon
        top = Y + 1 + round(3.2 * math.cos(x / 15 * math.pi / 2))
        for c in range(23, 28):
            B[x, top, z + c] = "red_terracotta" if c in (23, 27) else "mangrove_planks"
        for c in (23, 27):
            B[x, top + 1, z + c] = "gold_block" if x in (-10, 10) else "mangrove_fence"
            if x in (-10, 10):
                for y in range(Y - 1, top):
                    B[x, y, z + c] = "stripped_mangrove_log"


def sweets(B, x, z, y, n):
    """A stall of the garden, turned to the seats or to the stage."""
    one = ("red", "light_blue", "pink", "orange")[n % 4]
    for a in range(-3, 4):
        for c in (-1, 0, 1):
            B[x + a, y + 5, z + c] = f"{one if a % 2 else 'white'}_wool"
            for k in range(1, 5):
                B.pop((x + a, y + k, z + c), None)
        B[x + a, y + 1, z] = "stripped_spruce_wood" if a % 3 else "barrel[facing=up]"
        if abs(a) < 3:
            B[x + a, y + 2, z] = ("cake", "honeycomb_block", "melon", "pumpkin", "cake")[a + 2]
    for a in (-3, 3):
        for k in range(1, 5):
            B[x + a, y + k, z + 1] = B[x + a, y + k, z - 1] = "dark_oak_fence"
        B[x + a, y + 4, z] = "lantern[hanging=true]"


def grove(B, ground, spots, keep):
    for i, (x, z, kind, size) in enumerate(spots):
        if (x, z) in ground:
            tree(B, x, z, ground[x, z], kind, size, i, 2, away=keep)


def view(places, x, y, z, step=1):
    """The cells between each of the places and the canvas: no branch may grow there."""
    side = toile.AWAY + toile.POT + 2
    out = set()
    for px, py, pz in places:
        eye = (px, py + EYE, pz)
        for a in range(-side, W + side + 1, step):
            for b in range(-1, H + 2, step):
                to = (x + a + 0.5, y + b + 0.5, z + 0.5)
                n = int(math.dist(eye, to) * 1.6)
                out.update(
                    tuple(math.floor(p + (q - p) * k / n) for p, q in zip(eye, to)) for k in range(1, n)
                )
    return out


def garden(B, ground, z):
    """What grows around the theatre."""
    scatter(
        B,
        ground,
        91,
        ("short_grass", 0.5),
        ("fern", 0.2),
        ("pink_tulip", 0.12),
        ("allium", 0.08),
        ("azure_bluet", 0.1),
        share=0.32,
    )
    for (x, c), y in ground.items():
        if on(B, x, y, c) and hsh(x, c, 92) < 0.16:  # (low enough for who sits)
            B[x, y + 1, c] = petals("pink_petals", x, c)


def moved(places, cx):
    return [(x + cx, *more) for x, *more in places]


def finish(B, g, seats, painters):
    cx = g["x"]
    for p, b in B.items():
        if "berries=true" in b:  # a hand could pick them
            B[p] = b.replace("berries=true", "berries=false")
    for x, y, c, *_ in (*seats, *painters):  # nobody appears inside something
        feet = (math.floor(x), math.floor(y), math.floor(c))
        inside = [B.get((feet[0], feet[1] + k, feet[2]), "air").split("[")[0] for k in (0, 1)]
        assert all(b.endswith("_carpet") or b in ("air", "light", "short_grass") for b in inside), (
            feet,
            inside,
        )
        assert (feet[0], math.ceil(y) - 1, feet[2]) in B, (feet, "no floor")
    g["seats"] = moved(seats, cx)
    g["starts"] = [(math.floor(x), y, math.floor(z)) for x, y, z in g["seats"]]
    g["wait"] = g["starts"][0]
    g["low"] = Y - 12
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def seen_only(name, B):
    """Without what nobody sees: the inside of the ground and of thick walls."""
    full = {p for p, b in B.items() if b.split("[")[0] in FULL}
    sides = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    hidden = {p for p in full if all((p[0] + a, p[1] + k, p[2] + b) in full for a, k, b in sides)}
    print(f"{name}: {len(B) - len(hidden)} blocks, {len(hidden)} that nobody sees are left out")
    return {p: b for p, b in B.items() if p not in hidden}


# ---------------------------------------------------------------------- the house
