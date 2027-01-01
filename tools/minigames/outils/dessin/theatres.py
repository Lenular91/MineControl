"""The two places where players draw: a paper theatre in a garden (Pictionary), and the house of the painters.

The house holds eight workshops, on two floors, back to back: in each one a painter sits on a veranda and sees
their canvas (toile.py) beyond a small garden of their own. In front of it, the theatre of the last round.
``check`` stops the build when something hides a canvas.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import (
    GARDEN,
    bamboos,
    gate,
    haze,
    hipped,
    isle,
    lamp,
    on,
    petals,
    pine,
    post,
    rocks,
    scatter,
    tree,
)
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


def box(B, x1, y1, z1, x2, y2, z2, block):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for y in range(min(y1, y2), max(y1, y2) + 1):
            for z in range(min(z1, z2), max(z1, z2) + 1):
                B[x, y, z] = block(x, y, z) if callable(block) else block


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


def bicycle(B, x, z, y):
    """The bicycle of the teller, his box of sweets and his small theatre on the rack."""
    for c in (x, x + 5):
        for a, k, b in ((-1, 0, 1), (1, 0, 1), (0, -1, 1), (0, 1, 1)):
            B[c + a, y + 2 + k, z] = "polished_blackstone"
        B[c, y + 2, z] = "iron_block"
    for a in range(1, 5):
        B[x + a, y + 3 + (a > 2), z] = "red_wool"
    B[x + 5, y + 4, z] = B[x + 5, y + 5, z] = "iron_bars"
    B[x + 4, y + 6, z] = B[x + 5, y + 6, z] = "polished_blackstone_slab"
    B[x, y + 4, z] = B[x - 1, y + 4, z] = B[x + 1, y + 4, z] = "barrel[facing=up]"
    for a in (-1, 0, 1):
        B[x + a, y + 7, z] = BEAM
        for k in (5, 6):
            B[x + a, y + k, z] = "white_wool" if a == 0 else BEAM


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


def kamishibai(g):
    """Pictionary: the blocks; fills ``g`` with what the rules need."""
    B, z = {}, -42
    ground = isle(
        B,
        [(0, -18, 62), (-48, -34, 40), (48, -34, 40), (0, 22, 46)],
        Y,
        20,
        21,
        GARDEN,
        hill=amphitheatre(z),
    )
    pond(B, ground, z)
    stage(B, z, True)
    seats = terraces(B, z)
    # where the one who draws stands: a drum tower at the edge of the lake, right in front of the canvas
    deck = Y + UP
    cz = z + 51
    for x in range(-3, 3):
        for c in range(cz - 1, cz + 2):
            rim = x in (-3, 2) or c != cz
            B[x, deck, c] = BEAM if rim else "bamboo_mosaic"
            if x in (-3, 2) and c != cz:
                box(B, x, ground[x, c] + 1, c, x, deck - 1, c, RED)
            elif rim and (deck - 4) - ground[x, c] > 3:
                B[x, deck - 5, c] = BEAM
            for k in range(1, 4) if rim else ():
                B[x, deck + k, c] = "barrier"
    for x in (-3, 2):
        B[x, deck - 1, cz] = "lantern[hanging=true]"
    painter = (0.0, deck + 1, cz + 0.5)
    assert cz + 0.5 == z + SIT
    corner = (-W // 2, Y + 2, z)
    free = view([painter], *corner) | view(seats, *corner, step=2)
    grove(
        B,
        ground,
        (
            (-62, -8, "cerisier", "geant"),
            (62, -10, "cerisier", "geant"),
            (-46, 6, "erable", "ancien"),
            (45, 8, "saule", "ancien"),
            (-34, 22, "cerisier", "geant"),
            (34, 24, "cerisier", "geant"),
            (-33, 44, "erable", "grand"),
            (32, 45, "cerisier", "grand"),
            (-12, 54, "cerisier", "ancien"),
            (13, 55, "erable", "grand"),
            (-74, -48, "erable", "grand"),
            (74, -50, "cerisier", "grand"),
            (-40, -64, "cerisier", "grand"),
            (40, -65, "cerisier", "ancien"),
            (0, -70, "erable", "ancien"),
        ),
        free,
    )
    for k, (x, c) in enumerate(((-54, -14), (52, -16), (-44, -3), (43, -2), (-30, 33), (29, 34))):
        if (x, c) in ground:
            sweets(B, x, c, max(ground[x + a, c + b] for a in range(-3, 4) for b in (-1, 0, 1)), k)
    bicycle(B, -52, -26, max(ground[x, -26] for x in range(-54, -45)))
    for x, c in (
        *((-50, -20), (49, -20), (-56, -30), (56, -30), (-28, 4), (27, 4), (-12, 6), (11, 6)),
        *((-40, 16), (39, 17), (-28, 26), (27, 27), (-28, 40), (27, 41), (-66, -20), (66, -22)),
    ):
        if (x, c) in ground:
            lamp(B, x, c, ground[x, c])
    gate(B, 0, ground[0, 36] + 1, 36, 6, 11)
    bamboos(B, [(x, c) for (x, c) in ground if c < -54 and hsh(x, c, 95) < 0.35 and ground[x, c] == Y], Y, 95)
    garden(B, ground, z)
    for k, (x, y, c) in enumerate(((-68, 84, 6), (68, 86, 10), (0, 80, 62), (-30, 82, -80), (40, 83, -78))):
        haze(B, x, y, c, 16, 5, 940 + k)
    assert not hides(B, (painter[0], painter[1] + EYE, painter[2]), *corner)
    for x, y, c in seats:
        assert len(hides(B, (x, y + EYE, c), *corner, step=2)) <= W * H // 4 // 10, (x, c)
    B = seen_only("kamishibai", B)
    cx = g["x"]
    g["canvas"] = [(corner[0] + cx, *corner[1:], -1)]
    g["painters"] = [(painter[0] + cx, *painter[1:], 180)]
    return finish(B, g, seats, [painter])


# ---------------------------------------------------------------------- the house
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
