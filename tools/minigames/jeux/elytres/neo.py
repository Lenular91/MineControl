"""Elytra race, fourth map: Neo-Edo, a city of the night under its neon signs.

One lap: from the garden on the roof of the highest tower, down between the towers, past the signs, the giant cat, the
bowl of ramen and the robot, through a building that has a hole, to the glass hall in the middle: its wind throws the
riders back over the roofs. Drawn around (0, 0), with relief.py.
"""

import math

from outils.dessin import decor
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, lamp, paste, pavilion, petals, tree
from outils.dessin.plane import hoops, opened, stage
from outils.dessin.relief import ROUND, Sky, course, lanterns, mist, shore
from outils.dessin.sculpte import ball, bend, body, stand

HALL = (0, 10)  # the glass hall, whose wind goes up
PLACES = [
    (30, 281, -65, 0),
    (78, 0, -62, 1),
    (122, 0, -76, 0),
    (160, 0, -54, 2),
    (168, 0, 0, 1),
    (146, 0, 50, 2),
    (164, 0, 102, 0),
    (134, 0, 148, 1),
    (80, 0, 160, 2),
    (38, 0, 122, 0),
    (-8, 0, 104, 1),
    (-54, 0, 130, 2),
    (-88, 0, 172, 0),
    (-138, 0, 156, 1),
    (-160, 0, 104, 2),
    (-150, 0, 56, 0),
    (-184, 0, 10, 1),
    (-182, 0, -46, 2),
    (-152, 0, -92, 2),
    (-108, 0, -128, 1),
    (-56, 0, -156, 0),
    (0, 0, -170, 2),
    (56, 0, -160, 1),
    (104, 0, -132, 2),
    (98, 0, -78, 0),
    (52, 0, -24, 0),
    (0, 0, 10, 4),
    (0, 146, 10, 4),
    (0, 184, 10, 4),
    (0, 222, 10, 4),
    (0, 257, 10, 4),
    (0, 274, 10, 5),
    (8, 288, -24, 0),
    (30, 285, -65, 1),
]
WAY = course(PLACES, 104)
GROUND = 70
END = 234  # half the side of the city, whose corners are round
PITCH, WIDE = 34, 12  # from one block of houses to the next, and half a block: streets of ten
ROOF = 262  # of the tower where the race starts
NEON = (  # (glass, light, plain)
    ("magenta_stained_glass", "pearlescent_froglight", "magenta_concrete"),
    ("light_blue_stained_glass", "sea_lantern", "light_blue_concrete"),
    ("lime_stained_glass", "verdant_froglight", "lime_concrete"),
    ("orange_stained_glass", "ochre_froglight", "orange_concrete"),
    ("red_stained_glass", "shroomlight", "red_concrete"),
)
SIGNS = {  # seven by seven, by hand
    "sun": "#####../#...#../#...#../#####../#...#../#...#../#####..",
    "hill": "...#.../...#.../#..#..#/#..#..#/#..#..#/#..#..#/#######",
    "fire": "...#.../.#.#.#./.#.#.#./...#.../..#.#../.#...#./#.....#",
    "tree": "...#.../...#.../#######/..###../.#.#.#./#..#..#/...#...",
    "book": "...#.../#######/..###../.#.#.#./#..#..#/..###../...#...",
    "great": "...#.../...#.../#######/...#.../..#.#../.#...#./#.....#",
    "sky": ".#####./...#.../#######/...#.../..#.#../.#...#./#.....#",
    "middle": "...#.../#######/#..#..#/#..#..#/#######/...#.../...#...",
    "king": "#######/...#.../...#.../.#####./...#.../...#.../#######",
    "field": "#######/#..#..#/#..#..#/#######/#..#..#/#..#..#/#######",
    "moon": ".#####./.#...#./.#####./.#...#./.#####./.#...#./#...##.",
    "gate": "###.###/#.#.#.#/###.###/#.....#/#.....#/#.....#/#.....#",
    "water": "...#.../...#..#/##.#.#./.#.##../#..#.#./#..#..#/..##...",
    "river": "#..#..#/#..#..#/#..#..#/#..#..#/#..#..#/#..#..#/#.....#",
    "yen": "#######/#..#..#/#..#..#/#######/#.....#/#.....#/#....##",
    "ra": ".#####./......./#######/......#/.....#./...##../.##....",
    "long": "...#.../...#.../...#.../...#.../...#.../...#.../...#...",
    "me": ".....#./....#../.#..#../..##.../...##../..#..#./##.....",
    "n": "#....../.#...../......#/.....#./....#../..##.../##.....",
    "su": ".#####./.....#./....#../...#.../..#.#../.#...#./#.....#",
    "shi": "##...../......#/##....#/.....#./....#../..##.../##.....",
}
WORDS = (
    ("ra", "long", "me", "n"),
    ("su", "shi"),
    ("sun", "book"),
    ("great", "sky"),
    ("moon", "gate"),
    ("fire", "hill"),
    ("king", "field", "water"),
    ("river", "yen"),
    ("middle", "tree"),
)


def inside(x, z):
    """How far inside the edge of the city."""
    return min(shore(x, z, 268, 8), END - max(abs(x), abs(z)))


# ---------------------------------------------------------------------- walls
def lit(t, k, s, share=0.42):
    """What shines behind a window."""
    q = hsh(t, k, s)
    if q > share:
        return "black_concrete" if q < 0.8 else "blue_concrete" if q < 0.93 else "gray_concrete"
    return ("ochre_froglight", "ochre_froglight", "shroomlight", "pearlescent_froglight", "sea_lantern")[
        int(5 * q / share)
    ]


def offices(t, k, wide, s, neon):
    if t in (0, wide):
        return "gray_concrete"
    if k % 5 == 0:
        return "light_gray_concrete" if s % 2 else "cyan_terracotta"
    return "gray_concrete" if t % 4 == 0 else lit(t // 4, k // 5, s)


def black(t, k, wide, s, neon):
    """All black, with lines of light."""
    if t in (0, wide) or abs(t - wide / 2) < 1 and s % 3 == 0:
        return neon[1] if k % 3 else neon[2]
    if k % 18 < 1:
        return neon[1]
    if k % 18 in (1, 17):
        return "black_concrete"
    return lit(t // 2, k // 3, s, 0.16) if t % 2 and k % 3 else "black_concrete"


def flats(t, k, wide, s, neon):
    if t in (0, wide):
        return "stone_bricks"
    if k % 4 == 0:
        return "smooth_stone"
    if t % 5 in (2, 3) and k % 4 in (2, 3):
        return lit(t // 5, k // 4, s, 0.6)
    return "bricks" if s % 2 else "mud_bricks"


def capsules(t, k, wide, s, neon):
    """Rooms piled up like boxes, each with its round window."""
    a, b = t % 6, k % 6
    if a == 0 or b == 0:
        return "gray_concrete"
    if a in (2, 3, 4) and b in (2, 3, 4):
        return lit(t // 6, k // 6, s, 0.6) if (a, b) == (3, 3) or a == 3 or b == 3 else "light_gray_concrete"
    return "white_concrete" if hsh(t // 6, k // 6, s + 1) < 0.7 else "light_gray_concrete"


def paper(t, k, wide, s, neon):
    """An old house that never stopped growing: wood and paper."""
    if t in (0, wide) or t % 6 == 0:
        return "stripped_mangrove_wood"
    if k % 12 == 0:
        return "dark_oak_planks"
    if k % 12 in (4, 8):
        return "stripped_dark_oak_wood"
    return (
        "white_terracotta" if hsh(t // 6, k // 4, s) < 0.4 else "ochre_froglight" if t % 2 else "birch_planks"
    )


STYLES = (offices, black, flats, capsules, paper, offices, black)


def tier(B, box, low, high, style, s, eaves=True):
    """Four walls and the roof over them."""
    x1, x2, z1, z2 = box
    neon = NEON[s % len(NEON)]
    for k in range(low, high + 1):
        for x in range(x1, x2 + 1):
            for z in (z1, z2):
                B[x, k, z] = style(x - x1, k - GROUND, x2 - x1, s, neon)
        for z in range(z1 + 1, z2):
            for x in (x1, x2):
                B[x, k, z] = style(z - z1, k - GROUND, z2 - z1, s, neon)
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            edge = x in (x1, x2) or z in (z1, z2)
            B[x, high, z] = (
                "polished_deepslate" if edge else "gray_concrete" if (x + z) % 9 else "cyan_terracotta"
            )
            if edge:
                B[x, high + 1, z] = neon[0] if s % 3 else "polished_deepslate_slab"
    if style is paper and eaves:
        for k in range(12 * (low // 12 + 1) + GROUND % 12, high, 12):
            skirt(B, box, k)
        skirt(B, box, high)


def skirt(B, box, y):
    """The eaves of a pagoda around a tower."""
    x1, x2, z1, z2 = box
    for d in (1, 2, 3):
        for x in range(x1 - d, x2 + d + 1):
            for z in range(z1 - d, z2 + d + 1):
                if x in (x1 - d, x2 + d) or z in (z1 - d, z2 + d):
                    corner = min(abs(x - x1), abs(x - x2)) <= d and min(abs(z - z1), abs(z - z2)) <= d
                    B[x, y + 1 - (d > 1) + (corner and d == 3), z] = "deepslate_tiles"
    for x in (x1 - 3, x2 + 3):
        for z in (z1 - 3, z2 + 3):
            B[x, y, z] = "lantern[hanging=true]"


# ---------------------------------------------------------------------- signs
def grid(name):
    return [[c == "#" for c in row] for row in SIGNS[name].split("/")]


def facing(cx, cz, x, z):
    """The side of a house that looks to a place."""
    dx, dz = x - cx, z - cz
    return (int(math.copysign(1, dx)), 0) if abs(dx) > abs(dz) else (0, int(math.copysign(1, dz)))


def banner(B, box, side, y, word, s, sky):
    """A sign that stands out from a wall and is read from both ends of the street."""
    x1, x2, z1, z2 = box
    neon, back = NEON[s % len(NEON)], "black_concrete"
    a, b = side
    x, z = (
        (x2 if a > 0 else x1 if a < 0 else (x1 + x2) // 2),
        (z2 if b > 0 else z1 if b < 0 else (z1 + z2) // 2),
    )
    cells = {}
    high = 8 * len(word) + 1
    for n, name in enumerate(word):
        rows = grid(name)
        for k in range(8):
            for w in range(9):
                on = k < 7 and 0 < w < 8 and rows[k][w - 1]
                for face in (-1, 0, 1):
                    # w goes away from the wall; from behind, the letter is turned round
                    far = w if face * (a - b) > 0 else 8 - w
                    c = (
                        x + a * (2 + far) + abs(b) * face,
                        y + high - 2 - 8 * n - k,
                        z + b * (2 + far) + abs(a) * face,
                    )
                    edge = w in (0, 8)
                    cells[c] = neon[2] if edge or not face else neon[1] if on else back
    for far in range(9):
        for face in (-1, 0, 1):
            for k in (y - 1, y + high - 1):
                cells[x + a * (2 + far) + abs(b) * face, k, z + b * (2 + far) + abs(a) * face] = neon[2]
    for k in (y + 2, y + high - 4):
        cells[x + a, k, z + b] = "gray_concrete"
    if any(c in sky.wide or c in B and c[1] > GROUND + 3 for c in cells):
        return False
    B.update(cells)
    return True


def fuji(p, k, w, h):
    if k < 0.5 * h - 0.62 * abs(p - w / 2) + 1:
        return "white_concrete" if k > 0.36 * h else "blue_concrete" if k % 3 else "light_blue_concrete"
    if math.hypot(p - 0.68 * w, k - 0.66 * h) < 0.2 * h:
        return "shroomlight"
    return ("magenta_concrete", "pink_concrete", "orange_concrete")[2 - int(2.99 * k / h)]


def flower(p, k, w, h):
    a, r = math.atan2(k - h / 2, p - w / 2), math.hypot(k - h / 2, p - w / 2)
    if r < 1.6:
        return "ochre_froglight"
    petal = 0.46 * h * (0.55 + 0.45 * abs(math.cos(2.5 * (a - math.pi / 2))))
    return (
        ("pearlescent_froglight" if r > petal - 1.6 else "pink_concrete") if r < petal else "purple_concrete"
    )


def wave(p, k, w, h):
    crest = h * (0.42 + 0.2 * math.sin(p * 0.62)) + 1.4 * math.sin(p * 1.7)
    if k > crest:
        return "black_concrete" if hsh(p, k, 7) > 0.05 else "sea_lantern"
    return (
        "sea_lantern" if k > crest - 1.3 else "light_blue_concrete" if (k + p) % 4 == 0 else "blue_concrete"
    )


def daruma(p, k, w, h):
    r = math.hypot((p - w / 2) / 1.05, k - h / 2) / (h / 2)
    if r > 0.96:
        return "yellow_concrete"
    if math.hypot(p - w / 2, (k - 0.58 * h) * 1.4) < 0.3 * h:
        for s in (-1, 1):
            if math.hypot(p - w / 2 - s * 0.13 * h, k - 0.6 * h) < 0.075 * h:
                return "black_concrete"
        return "white_concrete"
    return "gold_block" if abs(p - w / 2) < 1.2 and k < 0.3 * h else "red_concrete"


def screen(B, box, side, y, w, h, picture, sky):
    """A picture of light on a wall."""
    x1, x2, z1, z2 = box
    a, b = side
    mid = (z1 + z2) // 2 if a else (x1 + x2) // 2
    x, z = x2 + 1 if a > 0 else x1 - 1, z2 + 1 if b > 0 else z1 - 1
    cells = {}
    for p in range(-1, w + 1):
        for k in range(-1, h + 1):
            t = mid - w // 2 + (p if a - b < 0 else w - 1 - p)
            edge = p in (-1, w) or k in (-1, h)
            cells[(x, y + k, t) if a else (t, y + k, z)] = (
                "sea_lantern"
                if edge and (p + k) % 3 == 0
                else "black_concrete"
                if edge
                else picture(p, k, w, h)
            )
    if any(c in sky.wide for c in cells):
        return False
    B.update(cells)
    return True


# ---------------------------------------------------------------------- on the roofs
def cat():
    """The cat that calls for luck, 34 blocks high; looks to v > 0."""
    D = {}
    ball(D, 0, 9, 0, 10, 10, 9, "white_concrete")
    ball(D, 0, 23, 1, 9.4, 8, 8, "white_concrete")
    for s in (-1, 1):
        for k in range(7):
            w = 3 - k * 0.45
            for p in range(-3, 4):
                if abs(p) <= w:
                    for q in (0, 1):
                        D[s * 6 + p, 29 + k, q] = (
                            "pink_concrete"
                            if q and abs(p) < w - 1
                            else "orange_concrete"
                            if s > 0
                            else "white_concrete"
                        )
        ball(D, s * 6, 2, 8, 3.4, 2.4, 3.4, "white_concrete")
        for p in range(4):  # eyes that smile
            D[s * (2 + p), 25 + (p in (1, 2)), 9 - (p > 1)] = "black_concrete"
        ball(D, s * 6, 21, 6.6, 1.4, 1, 1, "pink_concrete")
    ball(D, 5, 28, 1, 4, 2.4, 6, "orange_concrete", lambda x, y, z: (x, y, z) in D)
    ball(D, 0, 22, 9, 1.2, 1, 1, "pink_concrete")
    for y in range(12, 30):  # the paw that calls
        ball(D, 10.6, y, 3, 2.8, 1, 2.8, "white_concrete")
    ball(D, 10.6, 30, 4, 3.4, 3.2, 3.6, "white_concrete")
    for p in (-2, 0, 2):
        D[11 + p, 31, 8] = "pink_concrete"
    for k in range(30):
        a = k * math.tau / 30
        ball(D, 8.6 * math.sin(a), 16.5, 0.6 + 7.6 * math.cos(a), 1.2, 1.1, 1.2, "red_concrete")
    ball(D, 0, 15, 9, 1.8, 1.8, 1.6, "ochre_froglight")
    ball(D, -3, 7, 10, 3.4, 5, 1.6, "gold_block")
    for k in (4, 6, 8, 10):
        D[-3, k, 12] = "black_concrete"
    return D


def ramen():
    """A bowl as wide as a house, that still steams."""
    D = {}
    for k in range(13):
        r = 7 + 7.5 * math.sqrt(k / 12)
        for a, b in ROUND(r):
            if a * a + b * b > (r - 1.6) ** 2 or k < 2:
                band = k in (9, 10)
                D[a, k, b] = (
                    "white_concrete"
                    if band and int(8 * math.atan2(b, a)) % 2
                    else "gold_block"
                    if k == 12
                    else "red_concrete"
                )
    for a, b in ROUND(12.8):
        noodle = math.sin(a * 1.1 + 2 * math.sin(b * 0.5))
        D[a, 10, b] = (
            "yellow_concrete" if noodle > 0.1 else "honeycomb_block" if noodle > -0.6 else "orange_terracotta"
        )
    for x, z in ((-5, 4), (-6, -3)):  # eggs
        ball(D, x, 11, z, 3.4, 1.4, 2.8, lambda x, y, z: "white_concrete")
        ball(D, x, 12, z, 1.8, 1.2, 1.5, "ochre_froglight")
    for a, b in ROUND(3.6):  # naruto
        r, t = math.hypot(a, b), math.atan2(b, a)
        D[4 + a, 12, 5 + b] = (
            "pink_concrete" if abs((t / math.tau * 3 + r) % 3 - 1) < 0.5 and r < 3 else "white_concrete"
        )
    for n in range(3):
        ball(D, 3 + 2 * n, 11 + n, -5 + n, 3.6, 1, 2.6, "brown_terracotta" if n % 2 else "granite")
    for k in range(10, 20):  # a leaf of nori
        for p in range(-4, 5):
            D[p, k, -11] = "green_terracotta" if hsh(p, k, 3) < 0.7 else "black_concrete"
    for s in (0, 2):
        for t in range(34):
            D[12 - t, 14 + round(t * 0.5) + (s and 1), 8 - round(t * 0.35) + s] = "stripped_mangrove_wood"
    for n in range(3):
        for k in range(22):
            x, z = 3 * math.sin(k / 3 + n * 2) + (n - 1) * 5, 2 * math.cos(k / 4 + n)
            for a, b in ROUND(1.6 * (1 - k / 26)):
                D.setdefault((round(x) + a, 16 + k, round(z) + b), "white_stained_glass")
    return D


def robot():
    """The guardian of the bay, 58 blocks high."""
    D = {}

    def box(x1, x2, y1, y2, z1, z2, b, both=True):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    if x in (x1, x2) or y in (y1, y2) or z in (z1, z2):
                        D[x, y, z] = b
                        if both:
                            D[-x, y, z] = b

    white, dark = "white_concrete", "gray_concrete"
    box(3, 10, 0, 3, -5, 7, "red_concrete")
    box(4, 9, 4, 14, -3, 4, white)
    box(3, 10, 8, 12, 3, 5, white)
    box(5, 8, 15, 17, -2, 2, dark)
    box(4, 9, 18, 27, -3, 3, white)
    box(3, 10, 14, 18, 2, 5, "light_gray_concrete")
    box(-6, 6, 27, 31, -3, 3, dark, False)
    box(3, 9, 25, 31, 3, 5, white)
    box(-2, 2, 26, 31, 3, 5, "red_concrete", False)
    box(-6, 6, 32, 36, -3, 4, "red_concrete", False)
    box(-9, 9, 37, 46, -5, 5, "blue_concrete", False)
    box(3, 8, 39, 43, 5, 7, "yellow_concrete")
    box(4, 7, 40, 42, 7, 7, "ochre_froglight")
    box(-2, 2, 37, 41, 5, 7, "red_concrete", False)
    box(11, 17, 38, 47, -5, 5, white)
    box(12, 16, 30, 37, -3, 3, dark)
    box(11, 17, 18, 30, -3, 4, white)
    box(12, 16, 14, 17, -2, 3, dark)
    box(-3, 3, 47, 48, -2, 3, dark, False)
    box(-4, 4, 49, 56, -4, 4, white, False)
    box(-3, 3, 52, 53, 4, 5, "verdant_froglight", False)
    box(-2, 2, 49, 50, 4, 6, "red_concrete", False)
    for t in range(9):
        for s in (-1, 1):
            D[s * (1 + t), 56 + t * 2 // 3, 5] = D[s * (1 + t), 57 + t * 2 // 3, 5] = "gold_block"
    box(-1, 1, 55, 57, 4, 5, "red_concrete", False)
    for s in (-1, 1):  # wings of light on its back
        for t in range(22):
            for k in range(5 - t // 5):
                D[s * (6 + t), 44 + t // 2 + k, -7 - t // 4] = (
                    "pearlescent_froglight" if k == 0 else "magenta_stained_glass"
                )
    return D


def koi(s):
    """A carp of light, as long as a bus; looks to v > 0."""
    glass, light, _ = NEON[s % 2]
    line = bend(
        [
            (3 * math.sin(t / 4 + s), 0, 16 - t, 0.8 + 4 * math.sin(math.pi * min(1, (t + 3) / 34) ** 0.7))
            for t in range(0, 33, 2)
        ]
    )
    D = {}
    body(
        D,
        line,
        lambda c, t, up: (
            light
            if hsh(c[0] // 2, c[2] // 2, s + 5) < 0.12
            else "white_stained_glass"
            if hsh(c[0] // 3, c[2] // 3, s) < 0.3
            else glass
        ),
    )
    x = 3 * math.sin(33 / 4 + s)
    for t in range(12):  # tail, fins, whiskers
        for w in range(-t // 2 - 1, t // 2 + 2):
            D[round(x), w, -16 - t] = light if abs(w) > t // 2 else glass
    for side in (-1, 1):
        for t in range(8):
            for w in range(t // 2 + 1):
                D[round(side * (3 + t)), -1 - t // 3, 6 - t // 2 - w] = glass if w else light
        for t in range(5):
            D[side * (2 + t), -t // 2, 17 + t // 2] = light
        D[side * 3, 1, 12] = "black_concrete"
    for t in range(9):
        for k in range(4 - abs(t - 4) // 2):
            D[0, 4 + k, 4 - t] = glass
    return D


def car(s):
    paint = (
        "red_concrete",
        "white_concrete",
        "yellow_concrete",
        "purple_concrete",
        "cyan_concrete",
        "black_concrete",
    )[s % 6]
    D = {}
    for p in (-1, 0, 1):
        for q in range(-3, 4):
            D[p, 0, q] = "ochre_froglight" if q == 3 and p else "redstone_block" if q == -3 and p else paint
            if -2 <= q <= 1:
                D[p, 1, q] = "tinted_glass" if p or q in (-2, 1) else paint
    for q in (-2, 2):
        for p in (-1, 1):
            D[p, -1, q] = "sea_lantern"
    return D


def painted(B, box, y, s):
    """A letter of light on a roof, for those who fly over it."""
    x1, x2, z1, z2 = box
    size = 2 if min(x2 - x1, z2 - z1) > 16 else 1
    x, z = (x1 + x2) // 2 - 4 * size + 1, (z1 + z2) // 2 - 4 * size + 1
    rows, neon = grid(sorted(SIGNS)[s % len(SIGNS)]), NEON[s // 7 % len(NEON)]
    for a in range(-1, 7 * size + 1):
        for b in range(-1, 7 * size + 1):
            on = 0 <= a < 7 * size and 0 <= b < 7 * size and rows[b // size][a // size]
            B[x + a, y, z + b] = neon[1] if on else "black_concrete"


def on_roof(B, box, y, s):
    """What people have put up there."""
    x1, x2, z1, z2 = box
    x, z = (x1 + x2) // 2, (z1 + z2) // 2
    w = min(x2 - x1, z2 - z1) // 2
    what = s % 7
    if what == 0 and w > 7:  # a garden and its tree
        for a in range(-w + 1, w):
            for b in range(-w + 1, w):
                B[x + a, y, z + b] = "grass_block" if hsh(a, b, s) < 0.7 else "moss_block"
                if hsh(b, a, s) < 0.3:
                    B[x + a, y + 1, z + b] = petals("pink_petals", a, b, s)
        tree(B, x, z, y, "cerisier", "grand", s, 2)
    elif what == 1 and w > 4:  # a tank on its feet
        for a in (-3, 3):
            for b in (-3, 3):
                for k in range(1, 5):
                    B[x + a, y + k, z + b] = "stripped_dark_oak_log"
        for k in range(5, 12):
            for a, b in ROUND(4.4 if k < 11 else 3):
                if a * a + b * b > 10 or k in (5, 11):
                    B[x + a, y + k, z + b] = (
                        "waxed_oxidized_copper" if k in (6, 9) else "waxed_weathered_copper"
                    )
    elif what in (2, 5):  # a mast, and the red light of the planes
        high = 14 + int(12 * hsh(s, 1, 5))
        for k in range(1, high):
            B[x, y + k, z] = "iron_block" if k < high * 0.6 else "iron_bars"
            if k % 5 == 0 and k < high * 0.7:
                for a, b in decor.AROUND:
                    B[x + a, y + k, z + b] = "iron_bars"
        B[x, y + high, z] = "shroomlight"
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                B[x + a, y + 1, z + b] = "gray_concrete"
    elif what == 3 and w > 6:  # a shrine between two machines
        gate(B, x, y + 1, z + 4, 3, 6, 0)
        paste(B, pavilion(0, 3, 4, over=2).B, x, z - 2, y=y + 1)
    elif what == 4 and w > 5:  # where the flying cars land
        for a, b in ROUND(w - 1):
            r = math.hypot(a, b)
            mark = abs(a) == 2 and abs(b) < 4 or b == 0 and abs(a) < 3
            B[x + a, y, z + b] = (
                "white_concrete" if mark else "ochre_froglight" if abs(r - w + 2) < 0.6 else "black_concrete"
            )
        stand(B, car(s), x + 1, y + 2, z, 90 * (s % 4))
    else:  # machines that hum
        for n in range(5):
            a, b = int((2 * w - 4) * hsh(n, s, 6)) - w + 2, int((2 * w - 4) * hsh(s, n, 7)) - w + 2
            for p in (0, 1, 2):
                for q in (0, 1):
                    B[x + a + p, y + 1, z + b + q] = "light_gray_concrete"
                    B[x + a + p, y + 2, z + b + q] = "iron_trapdoor" if p == 1 else "light_gray_concrete"


# ---------------------------------------------------------------------- the city
def streets(B, canal):
    """Black ground, white lines, canals under red bridges."""
    for x in range(-END, END + 1):
        for z in range(-END, END + 1):
            left = inside(x, z)
            if left <= 0:
                continue
            a, b = (x + 17) % PITCH - 17, (z - 10 + 17) % PITCH - 17
            ew, ns = abs(b) > WIDE, abs(a) > WIDE
            wet = ns and round((x - 17) / PITCH) in canal[0] or ew and round((z - 27) / PITCH) in canal[1]
            y = GROUND
            if wet and not (ns and ew):
                mid = 17 - abs(a) if ns else 17 - abs(b)
                across = min(abs(b) if ns else abs(a), 99)
                if mid < 4:
                    B[x, y - 3, z] = "sea_lantern" if hsh(x, z, 601) < 0.05 else "prismarine_bricks"
                    B[x, y - 2, z] = B[x, y - 1, z] = "water"
                    if across < 2:
                        B[x, y + 1 + (mid < 2), z] = "red_concrete" if across else "dark_oak_planks"
                else:
                    B[x, y, z] = B[x, y - 1, z] = B[x, y - 2, z] = "stone_bricks"
                continue
            if ew or ns:
                line = ew != ns and (17 - abs(b) if ew else 17 - abs(a)) < 1 and (x + z) % 6 < 3
                zebra = (
                    ew != ns
                    and WIDE + 1 <= max(abs(a) if ns else 0, abs(b) if ew else 0)
                    and (abs(b) if ns else abs(a)) in (10, 11, 12)
                    and (a + b) % 2
                )
                B[x, y, z] = (
                    "white_concrete"
                    if line or zebra
                    else pick(hsh(x, z, 602), ("gray_concrete", 0.75), ("cyan_terracotta", 0.25))
                )
            else:
                B[x, y, z] = "smooth_stone"
            if left < 3:
                for k in range(y - 6 - int(6 * hsh(x, z, 603)), y):
                    B[x, k, z] = "stone_bricks" if k % 5 else "magenta_concrete"


def roofs(sky):
    """The lowest place of the air of the way, for each column."""
    low = {}
    for x, y, z in sky.wide:
        if y < low.get((x, z), 999):
            low[x, z] = y
    return low


def city(B, sky, taken):
    low = roofs(sky)
    n = signs = screens = 0
    spots = []  # roofs under the way: places for a sculpture
    for i in range(-7, 8):
        for j in range(-7, 8):
            cx, cz = PITCH * i, 10 + PITCH * j
            s = int(9999 * hsh(i, j, 611))
            hx, hz = WIDE - int(3 * hsh(i, j, 612)), WIDE - int(3 * hsh(i, j, 613))
            box = cx - hx, cx + hx, cz - hz, cz + hz
            if min(inside(x, z) for x in box[:2] for z in box[2:]) < 3 or any(
                box[0] <= t[1] and t[0] <= box[1] and box[2] <= t[3] and t[2] <= box[3] for t in taken
            ):
                continue
            d, y, k = sky.bed.get((cx, cz), (60, 150, 0))
            cap = (
                min(
                    low.get((x, z), 999)
                    for x in range(box[0] - 4, box[1] + 5)
                    for z in range(box[2] - 4, box[3] + 5)
                )
                - 3
            )
            q = hsh(j, i, 614)
            if y > 215 and q < 0.45:
                high = 120 + 90 * hsh(i, j, 615)
            elif d < 56:
                high = y - 8 + 50 * hsh(i, j, 615)
            else:
                high = 100 + 100 * hsh(i, j, 615) ** 2
            high = int(min(high, 278, 150 + 4 * inside(cx, cz)))
            style = STYLES[s % len(STYLES)]
            if cap < 900:
                high = min(high, cap - 14)  # something still stands on it
                if len(spots) < 40 and 95 < high:
                    spots.append((k, cx, cz, high, cap))
            if high < GROUND + 8:
                continue
            tiers, y0, now = [], GROUND + 1, box
            if high > 150 and s % 3 and style is not capsules:
                y1 = y0 + int((high - y0) * (0.55 + 0.2 * hsh(i, j, 616)))
                tiers.append((now, y0, y1))
                now, y0 = (box[0] + 4, box[1] - 4, box[2] + 4, box[3] - 4), y1 + 1
            tiers.append((now, y0, high))
            for b, y1, y2 in tiers:
                tier(B, b, y1, y2, style, s)
            if cap > 900 or cap - high > 13 and (k, cx, cz, high, cap) not in spots:
                on_roof(B, now, high, s // 7)
            else:
                painted(B, now, high, s)
            n += 1
            x, yy, z = sky.way[k]
            side = facing(cx, cz, x, z)
            if d < 50 and high > yy + 4:
                word = WORDS[s % len(WORDS)]
                top = min(yy + 12, high - 2) - 8 * len(word)
                signs += banner(B, now, side, int(max(top, GROUND + 14)), word, s // 3, sky)
                for t in (-1, 1):  # and one down each street beside
                    q = (side[1] * t, side[0] * t)
                    word = WORDS[(s // 5 + t) % len(WORDS)]
                    signs += banner(
                        B,
                        now,
                        q,
                        int(max(yy - 26 + 20 * hsh(i + t, j, 617), GROUND + 14)),
                        word,
                        s // 11 + t,
                        sky,
                    )
            elif d < 50 and high > GROUND + 40:
                signs += banner(B, now, side, high - 30, WORDS[s % len(WORDS)][:3], s // 3, sky)
            if d < 58 and s % 2 and high > max(yy - 34, GROUND + 30):
                w = 2 * min(now[1] - now[0], now[3] - now[2]) // 2 - 3
                h = int(w * 0.72)
                base = min(int(yy) - 24 + s % 20, high - h - 2)
                if base > GROUND + 8 and style is not paper:
                    picture = (fuji, flower, wave, daruma)[s // 2 % 4]
                    q = side if s % 4 == 1 else (-side[1], -side[0])
                    screens += screen(B, now, q, base, w, h, picture, sky)
    return n, signs, screens, spots


def statues(B, sky, spots):
    """The cat, the bowl and the robot, each on a roof that the way flies over or beside."""
    n = len(sky.way)
    put = []
    for what, share, up in (
        (cat, 0.18, 0),
        (ramen, 0.33, 0),
        (robot, 0.47, 0),
        (cat, 0.6, 0),
        (ramen, 0.68, 0),
    ):
        D = what()
        for far in (30, 34, 27, 38, 42):
            done = False
            for step in range(-40, 41, 8):
                for side in (1, -1):
                    k = int(share * n) + step
                    x, y, z = map(round, sky.beside(k, side * far))
                    y = y - (30 if what is robot else 12)
                    if (
                        done
                        or y < GROUND + 20
                        or inside(x, z) < 20
                        or any(math.dist((x, z), p) < 70 for p in put)
                    ):
                        continue
                    if math.dist((x, z), HALL) < 45 or not sky.free(D, x, y, z, 5):
                        continue
                    r = 15
                    for c in [
                        c for c in B if abs(c[0] - x) < r + 7 and abs(c[2] - z) < r + 7 and c[1] > y - 3
                    ]:
                        del B[c]
                    tier(
                        B,
                        (x - r, x + r, z - r, z + r),
                        GROUND + 1,
                        y,
                        (offices, black)[len(put) % 2],
                        20 + len(put),
                    )
                    a, b, c = sky.way[k - 24]
                    yaw = math.degrees(math.atan2(-(a - x), c - z))
                    stand(B, D, x, y + 1, z, yaw, sky.wide)
                    put.append((x, z))
                    done = True
            if done:
                break
    return len(put)


def hall(B, sky):
    """The glass hall: galleries, trees, and a wind that goes up."""
    x0, z0 = HALL
    R, top = 17, 260
    neon = NEON[0]
    for y in range(GROUND + 1, top + 1):
        k = y - GROUND
        for a in range(-R, R + 1):
            for b in range(-R, R + 1):
                edge = max(abs(a), abs(b)) == R
                c = x0 + a, y, z0 + b
                t = a if abs(b) == R else b
                if edge:
                    if abs(a) == abs(b) or k % 24 == 0:
                        B[c] = neon[1]
                    elif t % 6 == 0 or k % 12 == 0:
                        B[c] = "white_concrete"
                    else:
                        B[c] = (
                            "light_blue_stained_glass"
                            if hsh(t // 6, k // 12, 621) < 0.75
                            else "magenta_stained_glass"
                        )
                elif k % 24 == 0 and math.hypot(a, b) > 14.6 and y > 92:
                    B[c] = "ochre_froglight" if (a + b) % 5 == 0 else "spruce_planks"
    for k in range(24, top - GROUND, 24):  # a tree in each corner of each gallery
        for s, t in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            x, z = x0 + s * 14, z0 + t * 14
            B[x, GROUND + k, z] = "moss_block"
            for p in range(1, 6):
                B[x, GROUND + k + p, z] = "cherry_log"
            for a, b in ROUND(3.3):
                for p in (5, 6, 7, 8):
                    c = x + a, GROUND + k + p + (a * a + b * b < 4), z + b
                    if math.dist(c[::2], HALL) > 14.4 and max(abs(c[0] - x0), abs(c[2] - z0)) < R:
                        B.setdefault(c, "cherry_leaves[persistent=true]")
    for a, b in ROUND(16.4):  # the pool under it all
        B[x0 + a, 86, z0 + b] = "sea_lantern" if hsh(a, b, 622) < 0.12 else "prismarine_bricks"
        B[x0 + a, 87, z0 + b] = "water" if a * a + b * b < 200 else "quartz_block"
    for a in range(-R - 3, R + 4):  # its crown
        for b in range(-R - 3, R + 4):
            d = max(abs(a), abs(b)) - R
            if d >= 0:
                up = 1 if abs(abs(a) - abs(b)) < 3 and d > 1 else 0
                B[x0 + a, top + 1 - d // 2 + up, z0 + b] = "deepslate_tiles" if d % 3 else neon[1]
    for c in sky.wide - sky.clear:  # the way in, framed with light
        a, b = c[0] - x0, c[2] - z0
        if max(abs(a), abs(b)) == R and c[1] < 125 and c in B:
            B[c] = "pearlescent_froglight" if (c[1] + a + b) % 3 else "magenta_concrete"


def pierced(B, sky):
    """A house with a hole: one flies through it."""
    k = min(
        range(len(sky.way)),
        key=lambda i: math.dist(sky.way[i][::2], (-184, -18)) + (sky.way[i][1] > 230) * 999,
    )
    x, y, z = map(round, sky.way[k])
    box = x - 23, x + 19, z - 11, z + 11
    tier(B, box, GROUND + 1, y + 34, offices, 41)
    lights = NEON[1]
    for a in range(-24, 21):
        for b in range(-12, 13):
            for p in range(-13, 14):
                c = x + a, y + p, z + b
                if c in sky.clear:
                    B.pop(c, None)
                elif c in sky.wide and abs(b) <= 12:
                    B[c] = lights[1] if abs(b) in (4, 8, 12) else "black_concrete"
    return box


def lattice(B, x, z, high=212):
    """The red and white tower, seen from the whole lap."""
    half = lambda k: 1.4 + 19 * (1 - k / high) ** 1.9
    for k in range(high):
        w = half(k)
        paint = "red_concrete" if k // 22 % 2 == 0 else "white_concrete"
        thick = 1 if k < 100 else 0
        for s in (-1, 1):
            for t in (-1, 1):
                for a in range(thick + 1):
                    for b in range(thick + 1):
                        B[x + s * (round(w) - a), GROUND + 1 + k, z + t * (round(w) - b)] = paint
        n = round(w)
        step = 10 if k < 100 else 6
        if k % step == 0:
            for a in range(-n, n + 1):
                for s in (-1, 1):
                    B[x + a, GROUND + 1 + k, z + s * n] = B[x + s * n, GROUND + 1 + k, z + a] = paint
        t = (k % (2 * step)) / step
        a = round(n * (1 - 2 * abs(t - 1)))  # its braces
        for s in (-1, 1):
            for p in (a, -a):
                B[x + p, GROUND + 1 + k, z + s * n] = B[x + s * n, GROUND + 1 + k, z + p] = paint
    for y, r in ((72, 12), (76, 12), (142, 6), (145, 6)):
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                edge = max(abs(a), abs(b)) == r
                B[x + a, GROUND + y, z + b] = "ochre_froglight" if edge else "white_concrete"
                if edge:
                    for k in (1, 2, 3):
                        B.setdefault((x + a, GROUND + y + k, z + b), "tinted_glass")
    B[x, GROUND + 1 + high, z] = B[x, GROUND + 2 + high, z] = "shroomlight"


def rails(B, sky, z, y=88):
    """The train of the sky, over a street."""
    for x in range(-END + 10, END - 9):
        if inside(x, z) < 6:
            continue
        for b in (-1, 0, 1):
            B.setdefault(
                (x, y, z + b),
                "light_gray_concrete" if b else "sea_lantern" if x % 6 == 0 else "gray_concrete",
            )
        if x % 17 == 0:
            for k in range(GROUND + 1, y):
                B.setdefault((x, k, z), "light_gray_concrete")
    for first in (-120, 60):
        for car_ in range(3):
            for a in range(19):
                x = first + car_ * 20 + a
                for b in range(-2, 3):
                    for k in range(5):
                        if abs(b) == 2 or k in (0, 4) or a in (0, 18):
                            window = k in (2, 3) and abs(b) == 2 and a % 4
                            c = x, y + 1 + k, z + b
                            if c not in sky.wide:
                                B[c] = (
                                    "ochre_froglight"
                                    if window
                                    else "lime_concrete"
                                    if k == 1
                                    else "white_concrete"
                                )


def traffic(B, sky, count=170):
    """Cars that fly in lanes over the streets."""
    put = 0
    for i in range(count * 3):
        ew = i % 2
        lane = PITCH * int(13 * hsh(i, 1, 631) - 6) + (27 if ew else 17)
        t = int(400 * hsh(i, 2, 631)) - 200
        x, z = (t, lane + 2 * (1 if i % 4 < 2 else -1)) if ew else (lane + 2 * (1 if i % 4 < 2 else -1), t)
        y = 92 + 12 * int(15 * hsh(i, 3, 631))
        D = car(i // 2)
        if inside(x, z) < 6 or put >= count or not sky.free(D, x, y, z):
            continue
        if any((x + a, y + k, z + b) in B for a in range(-4, 5) for k in (-1, 0, 1) for b in range(-4, 5)):
            continue
        stand(B, D, x, y, z, (90 if i % 4 < 2 else -90) if ew else (0 if i % 4 < 2 else 180))
        put += 1
    return put


def low_life(B, sky, canal):
    """Trees, lamps and strings of lanterns in the streets."""
    for i in range(-7, 7):
        for j in range(-7, 7):
            x, z = PITCH * i + 17, 10 + PITCH * j
            if inside(x, z) < 14 or i in canal[0]:
                continue
            for b in (-7, 7):
                if (x - 4, GROUND + 6, z + b) not in B and hsh(i, j + b, 641) < 0.5:
                    tree(B, x - 4, z + b, GROUND, "cerisier", "petit", i + j, 1, sky.clear)
            y = GROUND + 15 + int(6 * hsh(i, j, 642))
            for t in range(-5, 6):
                c = x + t, y - (abs(t) < 4), z
                B.setdefault(c, "iron_chain[axis=x]")
                if t % 2 == 0:
                    B.setdefault(
                        (x + t, c[1] - 1, z), "redstone_lamp[lit=true]" if t % 4 else "ochre_froglight"
                    )


def garden(B, sky):
    """The roof where the race starts: the highest garden of the city."""
    tier(B, (-26, 9, -86, -50), GROUND + 1, ROOF, black, 45)
    tier(B, (9, 27, -74, -56), GROUND + 1, ROOF, black, 45)
    for x in range(-25, 9):
        for z in range(-85, -50):
            path = abs(z + 65) < 2 or abs(x + 4) < 2
            q = noise(x + 300, z + 300, 8, 651)
            B[x, ROOF, z] = "polished_andesite" if path else "moss_block" if q > 0.55 else "grass_block"
            if not path and hsh(x, z, 652) < 0.35:
                B[x, ROOF + 1, z] = petals("pink_petals", x, z, 2)
    paste(B, pavilion(0, 6, 7, over=3).B, -16, -66, y=ROOF + 1)
    for x, z, size in ((-19, -80, "grand"), (3, -80, "moyen"), (-19, -54, "grand"), (3, -54, "moyen")):
        tree(B, x, z, ROOF, "cerisier", size, x, 1, sky.clear)
    for z in (-60, -70):
        lamp(B, 1, z, ROOF)
    gate(B, 5, ROOF + 1, -65, 5, 9, 1)


def neo(g):
    sky = Sky(WAY)
    sky.beds(lambda *a: 0)
    B = {}
    canal = ((-4, 2), (3, -4))
    streets(B, canal)
    towers, signs, screens, spots = city(
        B, sky, [(-22, 22, -12, 32), (-30, 31, -90, -46), (56, 104, 20, 68), (-212, -160, -34, -2)]
    )
    shown = statues(B, sky, spots)
    hall(B, sky)
    pierced(B, sky)
    lattice(B, 80, 44)
    rails(B, sky, 61)
    garden(B, sky)
    low_life(B, sky, canal)
    fish = 0
    for i, k in enumerate(range(60, len(sky.way) - 260, 110)):
        for side in (1, -1):
            x, y, z = sky.beside(k, side * 24, 12)
            D = koi(i)
            if y < 285 and not any(
                (round(x) + a, round(y) + b, round(z) + c) in B
                for a in (-9, 0, 9)
                for b in (-4, 0, 5)
                for c in (-9, 0, 9)
            ):
                stand(B, D, x, y, z, sky.yaw(k), sky.wide)
                fish += 1
                break
    cars = traffic(B, sky)
    lights = lanterns(
        B, sky, 160, 661, ("magenta_stained_glass", "red_stained_glass", "light_blue_stained_glass"), 130, 290
    )
    mist(B, 62)
    for c in sky.clear:
        B.pop(c, None)
    stage(B, ROOF)
    hoops(B, sky.way, sky.at, WAY, "magenta_concrete", "pearlescent_froglight")
    print(
        f"neo: {len(B)} blocks, {towers} towers, {signs} signs, {screens} screens, {shown} statues, {fish} carps,"
        f" {cars} cars, {lights} lanterns"
    )
    return opened(g, B, sky.way, sky.at, WAY, sky.clear, 72)
