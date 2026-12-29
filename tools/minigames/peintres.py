"""The two places where players draw: a paper theatre in a garden (Pictionary), and the house of the painters.

The house holds eight workshops, on two floors, back to back: in each one a painter sits on a veranda and sees
their canvas (toile.py) beyond a small garden of their own. In front of it, the theatre of the last round.
``check`` stops the build when something hides a canvas.
"""

import math

import toile
from arenas import hsh, noise, pick
from decor import (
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
from pagoda import RED, Draw

Y = 100  # the ground
W, H = toile.WIDE, toile.HIGH
SIT = 21.5  # from the canvas to who paints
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
    """A paper theatre as large as a house; z: its canvas, seen from the south."""
    box(B, -31, Y, z - 9, 30, Y, z + 4, lambda x, _, c: BEAM if x % 8 == 0 or c == z + 4 else DARK)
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
    for x in (-29, -28, 27, 28):  # its posts
        box(B, x, Y + 1, z - 7, x, Y + 27, z + 1, RED if x in (-28, 27) else "polished_blackstone")
    for x1, x2 in ((-27, -21 - 6 * painted), (20 + 6 * painted, 26)):  # beside the canvas: a red curtain
        if x1 <= x2:
            for x in range(x1, x2 + 1):
                box(B, x, Y + 1, z, x, Y + 26, z, "red_wool" if x % 3 else "red_nether_bricks")
                box(B, x, Y + 1, z - 1, x, Y + 26, z - 1, DARK)
    for x in range(-27, 27):  # above it, the hangings
        long = 2 + (abs((x % 9) - 4) < 3)
        B[x, Y + 27, z] = "gold_block" if x % 9 == 4 else "red_wool"
        for k in range(1, long - 1):
            B[x, Y + 27 - k, z + 1] = "red_wool"
    d = Draw(0, z - 3)
    hipped(d, 33, 9, Y + 28, (0, 0, 1, 2, 3, 5, 7, 9, 11, 13, 14))
    for (x, y, c), b in d.B.items():
        B.setdefault((x, y, c), b)
    box(B, -28, Y + 28, z - 8, 28, Y + 28, z + 1, lambda x, _, c: BEAM if x % 4 == 0 else DARK)
    for x in range(-24, 25, 8):  # a row of lights at its feet
        B[x, Y + 1, z + 3] = "lantern"
        if abs(x) > 20:
            B[x, Y + 27, z + 3] = "lantern[hanging=true]"
    for s, art in ((-1, sunrise), (1, mountain)):  # its shutters, wide open
        for t in range(13):
            x = (-30 if s < 0 else 29) + s * round(t * 0.75)
            c = z + 2 + round(t * 0.75)
            for h in range(27):
                rim = t in (0, 12) or h in (0, 26)
                B[x, Y + 1 + h, c] = BEAM if rim else art(t, h)
                B.setdefault((x, Y + 1 + h, c - 1), DARK)
            for y in range(Y - 1, Y + 1):
                B[x, y, c] = "polished_blackstone"


def terraces(B, z):
    """Three wooden steps on the hillside; returns the place of each of the twenty who watch."""
    seats = []
    colours = ("red", "pink", "white", "orange", "magenta", "light_blue")
    for row in range(3):
        y, first = Y + 11 + 2 * row, z + 25 + 4 * row
        for x in range(-24, 24):
            for c in range(first, first + 4):
                box(B, x, Y + 5, c, x, y - 1, c, DARK)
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
    back = z + 37
    for x in range(-24, 24):  # a rail, and what nobody sees above it
        for c in (z + 24, back):
            for k in range(1, 7):
                B[x, Y + 15 + k if c == back else Y + 11 + k, c] = "barrier"
        B[x, Y + 15, back] = BEAM
        B[x, Y + 16, back] = "mangrove_fence" if x % 6 else "lantern"
    for c in range(z + 24, back + 1):
        for x in (-25, 24):
            for k in range(9, 23):
                B.setdefault((x, Y + k, c), "barrier")
    assert len(seats) == len(set(seats)) == SEATS
    return [seats[k * 7 % SEATS] for k in range(SEATS)]


def amphitheatre(z):
    """The ground rises from the pond to the seats."""
    return lambda x, c, t: max(0, min(8, c - z - 16 - max(0, abs(x) - 32) // 2))


def pond(B, ground, z, wide=19):
    for (x, c), y in ground.items():
        r = math.hypot(x / wide, (c - z - 10) / 5.2) + 0.25 * (noise(x + 60, c + 60, 5, 12) - 0.5)
        if r < 1 and y == Y:
            B[x, y, c] = B[x, y - 1, c] = "water"
            B[x, y - 2, c] = (
                "sea_lantern" if hsh(x, c, 13) < 0.06 else "smooth_quartz" if r > 0.85 else "prismarine"
            )
            if hsh(x, c, 14) < 0.1:
                B[x, y + 1, c] = "lily_pad"
        elif r < 1.25 and y == Y and hsh(x, c, 15) < 0.5:
            B[x, y, c] = pick(hsh(c, x, 16), ("andesite", 0.5), ("mossy_cobblestone", 0.5))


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


def view(places, x, y, z):
    """The cells between each of the places and the canvas: no branch may grow there."""
    out = set()
    for px, py, pz in places:
        eye = (px, py + EYE, pz)
        for a in range(-7, W + 8):
            for b in range(-1, H + 2):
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


def kamishibai(g):
    """Pictionary: the blocks; fills ``g`` with what the rules need."""
    B, z = {}, -26
    ground = isle(
        B,
        [(0, -8, 46), (-30, -22, 22), (30, -22, 22), (0, 14, 30)],
        Y,
        22,
        21,
        GARDEN,
        hill=amphitheatre(z),
    )
    pond(B, ground, z)
    stage(B, z, True)
    seats = terraces(B, z)
    # where the one who draws stands: a small deck on posts, right in front of the canvas
    deck = Y + 11
    cz = z + 21
    for x in range(-3, 3):
        for c in range(cz - 1, cz + 2):
            rim = x in (-3, 2) or c != cz
            B[x, deck, c] = BEAM if rim else "bamboo_mosaic"
            if x in (-3, 2) and c != cz:
                box(B, x, ground[x, c] + 1, c, x, deck - 1, c, RED)
            for k in range(1, 4) if rim else ():
                B[x, deck + k, c] = "barrier"
    for x in (-3, 2):
        B[x, deck - 1, cz] = "lantern[hanging=true]"
    painter = (0.0, deck + 1, cz + 0.5)
    corner = (-W // 2, Y + 2, z)
    free = view([painter, *seats], *corner)
    grove(
        B,
        ground,
        (
            (-39, -12, "cerisier", "geant"),
            (38, -14, "cerisier", "geant"),
            (-34, 12, "cerisier", "ancien"),
            (33, 14, "saule", "ancien"),
            (-30, 26, "erable", "grand"),
            (29, 27, "cerisier", "grand"),
            (-8, 29, "cerisier", "ancien"),
            (12, 30, "erable", "grand"),
            (-44, -26, "erable", "grand"),
            (44, -28, "cerisier", "grand"),
        ),
        free,
    )
    for k, (x, c) in enumerate(((-34, 0), (33, 1), (-29, 18), (28, 19))):
        if (x, c) in ground:
            sweets(B, x, c, max(ground[x + a, c + b] for a in range(-3, 4) for b in (-1, 0, 1)), k)
    bicycle(B, -26, -15, max(ground[x, -15] for x in range(-28, -19)))
    for x, c in ((-23, -17), (22, -17), (-15, -7), (14, -7), (-40, -2), (39, -3), (-27, 8), (26, 8)):
        if (x, c) in ground:
            lamp(B, x, c, ground[x, c])
    gate(B, 0, Y + 9, 18, 5, 9)
    bamboos(B, [(x, c) for (x, c) in ground if c < -37 and hsh(x, c, 95) < 0.35 and ground[x, c] == Y], Y, 95)
    garden(B, ground, z)
    for k, (x, y, c) in enumerate(((-50, 84, 6), (48, 86, 10), (0, 80, 44), (-20, 82, -56), (30, 83, -54))):
        haze(B, x, y, c, 12, 4, 940 + k)
    assert not hides(B, (painter[0], painter[1] + EYE, painter[2]), *corner)
    for x, y, c in seats:
        assert len(hides(B, (x, y + EYE, c), *corner, step=2)) <= W * H // 4 // 10, (x, c)
    print("kamishibai:", len(B), "blocks")
    cx = g["x"]
    g["canvas"] = [(corner[0] + cx, *corner[1:], -1)]
    g["painters"] = [(painter[0] + cx, *painter[1:], 180)]
    return finish(B, g, seats, [painter])


# ---------------------------------------------------------------------- the house
KEPT = 4  # drawings kept behind each canvas, after its states: those of one story
BACK = toile.DEEP + KEPT
FLOOR = 30  # from one floor to the next
DECK = 11  # the veranda, above the floor of the garden
EDGE = 19  # where the veranda begins, from the canvas: any farther back, it would hide the bottom
LONG = 25  # from the canvas to the wall behind the painter
SPAN = 53  # from one workshop to the next
FACADE = 15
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
    wet = lambda edge: noise(x + 90, z + 40, 9, theme + 7) > edge and 2 < out < 17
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
    west, east = x0 - 7, x0 + W + 6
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
        for k, (a, out) in enumerate(((-21, 14), (-13, 10), (12, 11), (20, 14), (-4, 7), (5, 12))):
            bonsai(trees, middle + a, y0, at(out), leaf, wood, k)
    if theme in (4, 6):
        for k, (a, out, r) in enumerate(((-17, 7, 2), (-4, 10, 1), (9, 6, 2), (19, 11, 2), (2, 4, 1))):
            rocks(trees, middle + a, y0 + 1, at(out), r, 20 + k)
    if theme == 6:
        gate(trees, middle, y0 + 1, at(8), 3, 5)
    if theme == 5:
        for x in range(west + 1, east):
            for out in range(2, 18):
                if hsh(x, out, 71) < (0.4 if abs(x - middle) > 16 else 0.12):
                    B[x, y0, at(out)] = "podzol"
                    for k in range(1, 9):
                        trees[x, y0 + k, at(out)] = "bamboo[age=1,leaves=%s]" % (
                            "large" if k > 6 else "small" if k > 4 else "none"
                        )
    deck = y0 + DECK
    painter = (middle, deck + 1, at(SIT - 0.5) + 0.5)
    seen = view([painter], x0, y0 + 2, z0)
    for p, b in trees.items():
        if p not in seen:
            B[p] = b
    grows = lambda p: B.get((p[0], p[1] - 1, p[2]), "").startswith(("bamboo[", "podzol"))
    for p in sorted(p for p, b in B.items() if b.startswith("bamboo[")):  # from the ground up
        if not grows(p):
            del B[p]
    for k, a in enumerate((-24, -8, 8, 23)):  # lights in the garden
        for out in (3, 16):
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
    for a in (-22, -12, 11, 21):
        x = middle + a
        B[x, y0 + FLOOR - 2, at(20)] = "iron_chain"
        B[x, y0 + FLOOR - 3, at(20)] = f"{accent}_stained_glass"
        B[x, y0 + FLOOR - 4, at(20)] = "ochre_froglight"
        B[x, y0 + FLOOR - 5, at(20)] = f"{accent}_stained_glass"
    for a, b in ((-14, "bookshelf"), (13, "bookshelf"), (-9, "loom"), (8, "cartography_table")):
        B[middle + a, deck + 1, at(23)] = b
    for a in (-19, 18):
        B[middle + a, deck + 1, at(22)] = f"{accent}_wool"
        B[middle + a, deck + 2, at(22)] = "lantern"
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
                    a = (x - x1) % 9
                    if a in (0, 1):
                        B[x, y, z + out] = RED if a == 0 else BEAM
                    elif 3 <= a <= 7 and (4 <= h <= 9 or 15 <= h <= 23):
                        B[x, y, z + out] = (
                            "stripped_birch_wood" if a == 5 or h in (17, 21) else "ochre_froglight"
                        )
                    else:
                        B[x, y, z + out] = "white_terracotta" if h % 13 else BEAM
            for z in range(z1 - 1, z2 + 2):
                for x, out in ((x1, -1), (x2, 1)):
                    B[x + out, y, z] = RED if (z - z1) % 9 == 0 else "white_terracotta" if h % 13 else BEAM
    cz = (z1 + z2) // 2
    rx, rz = x2 + 1, (z2 - z1) // 2 + 1
    d = Draw(0, cz)
    hipped(d, rx + 5, rz + 5, Y + FLOOR, (0, 1, 2, 4, 6, 8), inner=(rx + 1, rz + 1))
    hipped(d, rx + 6, rz + 6, top, tuple(int(k * 0.9) for k in range(60)))
    for p, b in d.B.items():
        B.setdefault(p, b)
    for x in range(-rx + rz, rx - rz + 1):  # the ridge
        y = max(y for y in range(top, top + 50) if (x, y, cz) in B)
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
        [(0, -22, 54), (-30, -36, 39), (30, -36, 39), (-30, 0, 38), (30, 0, 38), (0, 32, 32)],
        Y - 1,
        30,
        33,
        GARDEN,
        hill=lambda x, c, t: 1 + amphitheatre(z)(x, c, t) if c > FACADE - 4 else 1,
        rough=0.1,
    )
    canvas, painters = [], []
    for k in range(8):
        level, row, col = k // 4, k // 2 % 2, k % 2
        x0 = (-W - 6, 7)[col]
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
    stage(front, z, False)  # it leans on the house: what goes deeper would come out in the workshops
    B.update({p: b for p, b in front.items() if p[2] > FACADE})
    seats = terraces(B, z)
    corner = (-W // 2, Y + 2, z)
    free = view(seats, *corner)
    grove(
        B,
        ground,
        (
            (-44, 34, "cerisier", "geant"),
            (43, 34, "cerisier", "geant"),
            (-34, 48, "erable", "grand"),
            (33, 49, "cerisier", "ancien"),
            (-61, 10, "cerisier", "grand"),
            (61, 9, "erable", "grand"),
            (-62, -32, "cerisier", "grand"),
            (62, -34, "saule", "grand"),
            (-8, 60, "cerisier", "ancien"),
            (10, 60, "erable", "grand"),
        ),
        free,
    )
    for k, (x, c) in enumerate(((-38, 24), (37, 24))):
        sweets(B, x, c, max(ground[x + a, c + b] for a in range(-3, 4) for b in (-1, 0, 1)), k + 2)
    for x, c in ((-23, 27), (22, 27), (-34, 36), (33, 36)):
        if (x, c) in ground:
            lamp(B, x, c, ground[x, c])
    for x, c in ((-58, -4), (58, -4), (-58, -46), (58, -46)):
        if (x, c) in ground:
            post(B, x, c, ground[x, c], ew=True)
    for x, c in ((-61, -10), (62, -12)):
        if (x, c) in ground:
            pine(B, x, c, ground[x, c], 9, 3)
    garden(B, ground, z)
    for k, (x, y, c) in enumerate(((-58, 82, 24), (58, 83, 28), (0, 74, 62), (-38, 78, -68), (42, 79, -67))):
        haze(B, x, y, c, 14, 5, 960 + k)
    for x, y, c in seats:
        assert len(hides(B, (x, y + EYE, c), *corner, step=2)) <= W * H // 4 // 10, (x, c)
    print("maison:", len(B), "blocks")
    cx = g["x"]
    g["canvas"] = moved(canvas, cx)
    g["painters"] = moved(painters, cx)
    g["screen"] = (corner[0] + cx, *corner[1:], -1)
    return finish(B, g, seats, painters)
