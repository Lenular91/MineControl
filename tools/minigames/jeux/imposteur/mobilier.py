"""The furniture of the ship of the impostor (navire.py): models made of boxes, shown by ``item_display``.

A model is drawn as one looks at it: x towards its own left, y up from the ground, z the way it faces, sixteen to
a block. The largest side is 48; what must be larger is shown at a larger scale. What is tinted takes the
colour of a player.
"""

import math

from outils.regles import sculpture
from outils.regles.sculpture import Bone, Box, drawn, mix, over, stuff
from rendu.hud import GL

INK, SNOW, PAPER = (28, 22, 34), (250, 246, 244), (240, 226, 200)
RED, WINE, GOLD, BRASS = (190, 42, 48), (118, 24, 36), (240, 194, 88), (186, 134, 52)
WOOD, DARK, PALE = (142, 94, 60), (74, 48, 40), (206, 168, 112)
STONE, SLATE, IRON = (138, 138, 146), (72, 74, 88), (176, 184, 196)
PINK, ROSE, LEAF, MOSS = (250, 176, 208), (226, 104, 152), (104, 164, 78), (62, 108, 62)
BLUE, NIGHT, CYAN, TEAL = (62, 108, 200), (34, 42, 92), (104, 212, 226), (44, 128, 132)
PLUM, LILAC, ORANGE, FLAME = (92, 52, 128), (184, 132, 232), (238, 138, 48), (255, 222, 120)
CLOTH = (232, 232, 232)  # what takes a colour

INKS = {
    "k": INK, "w": SNOW, "r": RED, "R": WINE, "g": GOLD, "G": BRASS, "p": PINK, "P": ROSE, "v": LEAF, "V": MOSS,
    "b": BLUE, "n": NIGHT, "c": CYAN, "t": TEAL, "l": LILAC, "L": PLUM, "o": ORANGE, "y": FLAME, "s": STONE,
    "S": SLATE, "a": PAPER, "d": DARK, "m": WOOD, ".": None,
}  # fmt: skip

# The signs of the rooms, eleven by eleven, by hand
KANJI = {
    "vent": """
.#########.
.#.......#.
.#.#####.#.
.#...#...#.
.#.#####.#.
.#.#.#.#.#.
.#.#####.#.
.#...#...#.
#...###.#.#
#.##..#..##
#..........""",
    "eau": """
.....#.....
.....#...#.
.....#..#..
####.#.#...
...#.##....
..#..##....
..#..#.#...
.#...#..#..
#....#...##
...#.#.....
....#......""",
    "repas": """
.....#.....
....#.#....
..##.#.##..
##.......##
..#######..
..#.....#..
..#######..
..#.....#..
..#######..
..#..#.#...
..###...##.""",
    "feu": """
.....#.....
.....#.....
.#...#...#.
.#...#...#.
#....#..#..
.....#.....
....#.#....
....#.#....
...#...#...
..#.....#..
##.......##""",
    "coeur": """
...........
....##.....
......#....
..#....#...
..#......#.
#.#......#.
#.#.......#
#.#....#..#
#.#....#...
...#####...
...........""",
    "oeil": """
.#########.
.#.......#.
.#.......#.
.#########.
.#.......#.
.#.......#.
.#########.
.#.......#.
.#.......#.
.#########.
.#.......#.""",
    "fleur": """
...#...#...
###########
...#...#...
..#..#...#.
.##..#..#..
#.#..#.#...
..#..##....
..#.##.....
..#..#....#
..#..#....#
..#...####.""",
    "carte": """
###########
#.........#
#.#..#..#.#
#..#..#.#.#
#..#...#..#
#.....#...#
#..#.#....#
#...##....#
#..#..##..#
#.#......##
###########""",
    "arbre": """
.....#.....
.....#.....
###########
.....#.....
....###....
...#.#.#...
..#..#..#..
.#...#...#.
#....#....#
.....#.....
.....#.....""",
    "etoile": """
..#######..
..#.....#..
..#######..
..#.....#..
..#######..
..#..#.....
..#######..
.#...#.....
..#######..
.....#.....
###########""",
    "tonnerre": """
.#########.
.....#.....
###########
#.#..#..#.#
#..#.#.#..#
...........
.#########.
.#...#...#.
.#########.
.#...#...#.
.#########.""",
    "lumiere": """
.....#.....
.#...#...#.
..#..#..#..
...#.#.#...
###########
...#...#...
...#...#...
...#...#...
..#....#...
.#.....#..#
#.......###""",
    "riz": """
.....#.....
.#...#...#.
..#..#..#..
...#.#.#...
###########
....###....
...#.#.#...
..#..#..#..
.#...#...#.
#....#....#
.....#.....""",
    "plume": """
#####.#####
....#.....#
.#..#..#..#
..#.#...#.#
....#.....#
..#.#...#.#
.#..#..#..#
#...#.#...#
....#.....#
....#.....#
..##....##.""",
    "garde": """
.....#.....
.....#.....
###########
#.........#
#......#..#
.#########.
.......#...
..#....#...
...#...#...
.......#...
.....##....""",
}


def b(x1, y1, z1, x2, y2, z2, col, art=None, face="front", turn=None, fine=1, grain=0.1, tint=False):
    """A box; art: lines of letters drawn on one of its faces (INKS), or {face: lines}."""
    paint = stuff(col, grain, seed=round(x1 * 7 + y1 * 3 + z1))
    for side, text in (art if isinstance(art, dict) else {face: art} if art else {}).items():
        paint = over(paint, drawn(text, INKS) if isinstance(text, str) else text, side)
    box = Box((x1, y1, z1), (x2, y2, z2), paint, turn, fine)
    box.tint = tint
    return box


def rond(x, y, z, r, tall, col, axis="y", flat=1.0, n=2, tint=False, grain=0.1):
    """A round piece of eight sides (n = 2) or sixteen (n = 4), its axis along ``axis``, from y (or z, or x) on."""
    out, half = [], r * math.tan(math.pi / (4 * n))
    for k in range(n):
        for j, (p, q) in enumerate(((r, half), (half, r))):
            lift = 0.015 * (2 * k + j)  # never two faces in the same place
            if axis == "y":
                a, c = (x - p, y - lift, z - q * flat), (x + p, y + tall + lift, z + q * flat)
            elif axis == "z":
                a, c = (x - p, y - q, z - lift), (x + p, y + q, z + tall + lift)
            else:
                a, c = (x - lift, y - p, z - q), (x + tall + lift, y + q if False else y + p, z + q)
            turn = (axis, 90 / (2 * n) * k * (1 if n > 2 else 2) / 1, (x, y, z)) if k else None
            box = Box(a, c, stuff(col, grain, seed=k * 5 + j), turn)
            box.tint = tint
            out.append(box)
    return out


def boule(x, y, z, r, col, grain=0.08, tint=False):
    """Something round: three boxes through each other."""
    out = []
    for p, q, s in ((1, 0.72, 0.72), (0.72, 1, 0.72), (0.72, 0.72, 1), (0.88, 0.88, 0.5), (0.5, 0.88, 0.88), (0.88, 0.5, 0.88)):  # fmt: skip
        out.append(
            b(x - r * p, y - r * q, z - r * s, x + r * p, y + r * q, z + r * s, col, grain=grain, tint=tint)
        )
    return out


def pieds(w, d, tall, col, thick=2):
    """Four legs."""
    return [
        b(sx * w - thick / 2, 0, sz * d - thick / 2, sx * w + thick / 2, tall, sz * d + thick / 2, col)
        for sx in (-1, 1)
        for sz in (-1, 1)
    ]


def ecrit(text, x, y, col, out):
    """Pixels of a text, in the letters of the pills."""
    for c in text.replace("œ", "oe"):
        if c == " ":
            x += 3
            continue
        for j, line in enumerate(GL[c]):
            for k, bit in enumerate(line):
                if bit == "1":
                    out[x + k, y + j] = col
                    out.setdefault((x + k + 1, y + j + 1), mix(col, INK, 0.8))
        x += len(GL[c][0]) + 1
    return x


large = lambda text: sum(3 if c == " " else len(GL[c][0]) + 1 for c in text.replace("œ", "oe")) - 1


# ---------------------------------------------------------------------- the players
MASK = """
.wwwwwwwwwwww.
wwwwwwwwwwwwww
wwwrwwwwwwrwww
wwrrwwwwwwrrww
wwwwwwrrwwwwww
wwwwwwrrwwwwww
wkkkwwwwwwkkkw
wwkkkwwwwkkkww
wPwwwwwwwwwwPw
PPPwwwkkwwwPPP
wwwwwkkkkwwwww
wwwwkwkkwkwwww
wwwwwkwwkwwwww
.wwwwwwwwwwww.
"""


def capuche(s=1.0, x=0, y=0, z=0):
    """A hood with the ears of a fox, and its white mask. Around the middle of the head."""
    q = lambda x1, y1, z1, x2, y2, z2, col, **more: b(
        x + x1 * s, y + y1 * s, z + z1 * s, x + x2 * s, y + y2 * s, z + z2 * s, col, **more
    )
    dye = dict(tint=True, grain=0.14)
    turn = lambda angle, px: ("z", angle, (x + px * s, y + 9 * s, z))
    return [
        q(-9.2, -8.6, -9.4, 9.2, 9.4, 4, CLOTH, **dye),
        q(-9.6, -8.2, 4, -7.2, 9.8, 9.4, CLOTH, **dye),
        q(7.2, -8.2, 4, 9.6, 9.8, 9.4, CLOTH, **dye),
        q(-9.4, 6.8, 3.9, 9.4, 9.9, 10, CLOTH, **dye),
        q(-7.6, 9.4, -8, 7.6, 11, 6, CLOTH, **dye),
        q(-10.2, -10.6, -10, 10.2, -7.8, 8.4, CLOTH, **dye),  # around the neck
        q(-7, -10, 8, 7, -7.6, 9.6, CLOTH, **dye),
        q(-7, -7, 7.6, 7, 7, 9.2, SNOW, art=MASK, fine=1 / s, grain=0.03),
        *(
            piece
            for d in (-1, 1)
            for piece in (
                q(min(d * 3.4, d * 9), 9, -2, max(d * 3.4, d * 9), 14.4, 2.4, CLOTH, turn=turn(-d * 22.5, d * 6), **dye),
                q(min(d * 4.4, d * 8), 14.4, -1.6, max(d * 4.4, d * 8), 17.4, 2, CLOTH, turn=turn(-d * 22.5, d * 6), **dye),
                q(min(d * 4.6, d * 7.8), 10, 2.3, max(d * 4.6, d * 7.8), 14.2, 2.8, PINK, turn=turn(-d * 22.5, d * 6)),
            )
        ),
        q(-1.6, -9.4, 9.4, 1.6, -7, 10.6, GOLD),
    ]  # fmt: skip


def ninja():
    """A whole small character, for the windows, the shelves and the exile."""
    dye = dict(tint=True, grain=0.12)
    return [
        b(-5, 0, -2.6, -1, 3, 3, DARK),
        b(1, 0, -2.6, 5, 3, 3, DARK),
        b(-7, 2.4, -4.4, 7, 7, 4.4, CLOTH, **dye),
        b(-6, 7, -3.8, 6, 15, 3.8, CLOTH, **dye),
        b(-6.4, 7.2, -4.2, 6.4, 9.6, 4.2, GOLD),
        b(-2, 7, -6, 2, 10, -4, GOLD),
        b(-3, 11, 3.6, 3, 15.2, 4.4, SNOW, art="w....w\n.w..w.\n..ww..\n..ww.."),
        b(-9, 7.4, -3, -6, 14.6, 3, CLOTH, **dye),
        b(6, 7.4, -3, 9, 14.6, 3, CLOTH, **dye),
        b(-8.6, 6, -2, -6.4, 7.6, 2, PAPER),
        b(6.4, 6, -2, 8.6, 7.6, 2, PAPER),
        *capuche(0.82, 0, 23, 0),
    ]


# ---------------------------------------------------------------------- signs over the doors
def panneau(name, sign, col):
    """A lacquered board that hangs from two chains: a seal, and the name of the room."""
    fine, w, h = 4, 40, 12
    W, H = w * fine, h * fine
    dots = {}
    deep = mix(col, INK, 0.72)
    for x in range(W):
        for y in range(H):
            edge = min(x, y, W - 1 - x, H - 1 - y)
            wave = (x + 3 * abs((y // 3) % 4 - 2)) % 24 == 0 and edge > 7
            dots[x, y] = (
                mix(GOLD, BRASS, (x * 7 + y * 3) % 5 / 5)
                if edge < 3
                else INK
                if edge == 3
                else mix(col, INK, 0.35)
                if edge == 5
                else mix(deep, col, 0.16 if wave else 0.05 * ((x * 5 + y * 11) % 3))
            )
    cx, cy, r = 27, H // 2, 19  # the seal
    for x in range(W):
        for y in range(H):
            far = math.hypot(x - cx, y - cy)
            if far < r:
                dots[x, y] = GOLD if far > r - 2 else mix(PAPER, SNOW, (x * 3 + y) % 4 / 4)
    for j, line in enumerate(KANJI[sign].strip("\n").split("\n")):
        for k, c in enumerate(line):
            if c == "#":
                for p in range(2):
                    for q in range(2):
                        dots[cx - 11 + 2 * k + p, cy - 11 + 2 * j + q] = WINE
    size = next(s for s in (3, 2, 1) if large(name) * s <= W - 62)
    words = {}
    ecrit(name, 0, 0, SNOW, words)
    left = 54 + (W - 62 - large(name) * size) // 2
    top = cy - 4 * size + (size > 1)
    for (x, y), c in words.items():
        for p in range(size):
            for q in range(size):
                dots[left + x * size + p, top + y * size + q] = c
    back = stuff(deep, 0.08)
    face = lambda f, wide, tall: dict(dots) if f in ("front", "back") else back(f, wide, tall)
    board = Box((-w / 2, 0, -0.8), (w / 2, h, 0.8), face, None, fine)
    board.tint = False
    return [
        board,
        b(-w / 2 - 1.6, -1, -1.4, -w / 2, h + 1, 1.4, RED),
        b(w / 2, -1, -1.4, w / 2 + 1.6, h + 1, 1.4, RED),
        b(-w / 2 - 2.4, h, -1.8, w / 2 + 2.4, h + 1.8, 1.8, DARK),
        b(-w / 2 - 3.6, h + 1.8, -2.2, w / 2 + 3.6, h + 3, 2.2, SLATE),
        b(-16.6, h + 3, -0.5, -15.4, h + 7, 0.5, BRASS),
        b(15.4, h + 3, -0.5, 16.6, h + 7, 0.5, BRASS),
        b(-w / 2 - 2, -5, -0.6, -w / 2 + 0.4, -1, 0.6, ROSE),
        b(w / 2 - 0.4, -5, -0.6, w / 2 + 2, -1, 0.6, ROSE),
    ]


# ---------------------------------------------------------------------- what the rules move or change
FEUILLE = """
gggggggggggggggggggggggg
gggggggggggggggggggggggg
ggggGGgggggggggggggggggg
gggGGGGGgggggggggggggggg
ggggggggggggggrrrrgggggg
gggggggggggggrrrrrrggggg
gggggggggggggrrrrrrggggg
ggggggggggggggrrrrgggggg
gggVVVgggggggggggggggggg
ggVVVVVVgggggggggggwwggg
gVVVVVVVVggggggggwwwgggg
gggggdggggggggggwwwggggg
gggVVdVVggggggwwwwgggggg
ggVVVdVVVVgggwwwwwwkgggg
gggggdggggggwwwwwwkkgggg
gggggddgggggggwwwkkggggg
ggggggdggggggggwwkgggggg
gVVVVgdgggggggggwggggggg
VVVVVVddggggggggwggggggg
ggggggdgggggggggrggggggg
ggggggdggggggggkgkgggggg
gggggddgggggggggkkgggggg
gggggdgggGGGgggggkgggggg
ggggddggGGGGGggggkgggggg
gGGgddgggggggGGggkggGGgg
GGGGdddggggggggggkkGGGGG
ggggdddgggggbbbbbbbbbbgg
gggdddddgbbbwwbbbbwwbbbb
bbbddddbbbwbbbwbbwbbbwbb
bbddbddbbbbbbbbbbbbbbbbb
bwwbbbbwwbbbwwbbbbbwwbbb
bbbbbbbbbbbbbbbbbbbbbbbb
bbbbwwbbbbbbbbwwbbbbbbbb
bwwbbbbbwwbbbbbbbbwwbbbb
"""


def paravent(side):
    """A leaf of a golden screen; it slides when the impostor goes through."""
    art = FEUILLE if side < 0 else "\n".join(line[::-1] for line in FEUILLE.strip("\n").split("\n"))
    return [
        b(-11, 1.5, -0.6, 11, 44, 0.6, GOLD, art=art, fine=24 / 22, grain=0.04),
        b(-12, 0, -1, 12, 1.6, 1, INK),
        b(-12, 44, -1, 12, 45.6, 1, INK),
        b(-12, 1.6, -1, -10.8, 44, 1, INK),
        b(10.8, 1.6, -1, 12, 44, 1, INK),
        b(-side * 10 - 1.4, 21, 0.9, -side * 10 + 1.4, 25, 1.6, BRASS),
    ]


OEIL = """
.....rrrr.....
...rrwwwwrr...
..rwwwwwwwwr..
.rwwwwbbwwwwr.
.rwwwbkkbwwwr.
rwwwwbkkbwwwwr
rwwwwwbbwwwwwr
.rwwwwwwwwwwr.
..rwwwwwwwwr..
...rrwwwwrr...
.....rrrr.....
"""


def oeil(on):
    """A paper lantern with one eye: it watches a corridor, and glows while somebody looks through it."""
    paper = (255, 120, 96) if on else (222, 206, 178)
    return [
        *rond(0, 3, 0, 8, 13, paper),
        *(piece for y in (5.6, 8.8, 12) for piece in rond(0, y, 0, 8.4, 0.6, WINE if on else BRASS)),
        *rond(0, 1.4, 0, 5.4, 1.8, INK),
        *rond(0, 15.8, 0, 5.4, 1.8, INK),
        b(-0.6, 17, -0.6, 0.6, 24, 0.6, INK),
        b(-7, 4.4, 7.4, 7, 15.4, 9.2, paper, art=OEIL),
        b(-2, -2.6, 6.6, 2, 3, 8, RED),
        b(-1, -1.2, -1, 1, 1.4, 1, GOLD),
    ]


def cloche():
    """The bell of the table, on its cushion."""
    metal = (206, 150, 62)
    return [
        b(-9, 0, -9, 9, 2.4, 9, RED),
        b(-7.6, 2.2, -7.6, 7.6, 3.4, 7.6, WINE),
        *(b(x - 1, 1, z - 1, x + 1, 3.4, z + 1, GOLD) for x in (-9, 9) for z in (-9, 9)),
        *rond(0, 3.6, 0, 7.2, 2.2, mix(metal, INK, 0.2), n=4),
        *rond(0, 5.6, 0, 6.4, 6, metal, n=4),
        *rond(0, 8, 0, 6.7, 0.8, GOLD, n=4),
        *rond(0, 11.6, 0, 5.4, 2, metal, n=4),
        *rond(0, 13.4, 0, 3.6, 1.4, mix(metal, SNOW, 0.2)),
        b(-1, 14.6, -1, 1, 17, 1, GOLD),
        b(-2.4, 16.6, -1, 2.4, 18.4, 1, GOLD),
        b(-2.6, 7, 6, 2.6, 11.4, 6.9, WINE, art=".g.g.\nggggg\n.ggg.\n..g.."),
    ]


def rotor(blades, col, tip, n=8):
    """A wheel that turns, seen from the front."""
    out = [*rond(0, 0, -2, 6, 5, GOLD, "z"), *rond(0, 0, 2.6, 3.6, 1.6, RED, "z")]
    for k in range(n):
        turn = ("z", 360 / n * k, (0, 0, 0))
        out.append(b(-2.6, 5, -0.8, 2.6, blades - 5, 0.8, mix(col, INK, 0.12 * (k % 2)), turn=turn))
        out.append(b(-4, blades - 6, -1.1, 4, blades, 1.1, tip, turn=turn))
    return out


TOMOE = """
......kkkkkkkk......
....kkwwwwwwwwkk....
...kwwwwwwwwwwwwk...
..kwwwwrrrrrwwwwwk..
.kwwwrrrrrrrrwwwwwk.
.kwwrrrrwwrrrrwwwwk.
kwwwrrrwwwwrrrwwwwwk
kwwwrrrwwwwrrrwwrrwk
kwwwwrrrrrrrrwwrrrwk
kwwwwwrrrrrrwwwrrrwk
kwrrrwwwwwwwwwwrrrwk
kwrrrrwwwwwwwwrrrrwk
kwwrrrrrwwwwrrrrrwwk
kwwwrrrrrrrrrrrrwwwk
.kwwwwrrrrrrrrwwwwk.
.kwwwwwwwwwwwwwwwwk.
..kwwwwwwwwwwwwwwk..
...kwwwwwwwwwwwwk...
....kkwwwwwwwwkk....
......kkkkkkkk......
"""


def peau(face, w, h):
    """The skin of a drum, round."""
    return {at: c for at, c in drawn(TOMOE, INKS).items() if c} if face == "front" else {}


def tambours():
    """The ring of drums of the thunder: eight of them around a great one."""
    out = [
        *rond(0, 0, -5, 11, 8, WINE, "z", n=4),
        *rond(0, 0, 2.6, 10, 1, PAPER, "z", n=4),
        b(-10, -10, 3.7, 10, 10, 4, PAPER, art=TOMOE),
    ]
    out[-1].paint = peau
    for k in range(8):
        a = math.radians(45 * k)
        x, y = 18 * math.cos(a), 18 * math.sin(a)
        out += rond(x, y, -2, 4.6, 5, RED, "z")
        out += rond(x, y, 3, 3.9, 0.6, PAPER, "z")
        out.append(b(-1, 10, -1, 1, 15, 1, GOLD, turn=("z", 45 * k + 90, (0, 0, 0))))
    return out


def anneau(r, col, n=16, thick=2):
    """A ring that lies flat, made of n pieces."""
    long = r * math.tan(math.pi / n)
    return [
        b(-long, -thick / 2, r - thick, long, thick / 2, r + thick / 2, col if k % 2 else mix(col, SNOW, 0.35),
          turn=("y", 360 / n * k, (0, 0, 0)))
        for k in range(n)
    ]  # fmt: skip


def cristal(col):
    """A crystal in its golden claws, on a pillar."""
    turn = ("y", 45, (0, 0, 0))
    return [
        *rond(0, 0, 0, 7, 3, SLATE),
        *rond(0, 3, 0, 4.6, 10, WINE),
        *rond(0, 12.4, 0, 6.6, 2, GOLD),
        b(-3.4, 14, -3.4, 3.4, 23, 3.4, col, turn=turn, grain=0.25),
        b(-2.4, 22, -2.4, 2.4, 27, 2.4, mix(col, SNOW, 0.35), turn=turn, grain=0.25),
        b(-4.4, 16, -1.6, 4.4, 20.4, 1.6, mix(col, SNOW, 0.2), grain=0.25),
        *(
            b(x - 0.8, 13.6, z - 0.8, x + 0.8, 18, z + 0.8, GOLD)
            for x, z in ((-5, 0), (5, 0), (0, -5), (0, 5))
        ),
    ]


MAIN = """
......w.......
...w..w..w....
...w..w..w.w..
...w..w..w.w..
...w..w..w.w..
...wwwwwwwww..
.w.wwwwwwwww..
.wwwwwwwwwww..
..wwwwwwwwww..
...wwwwwwww...
....wwwwwww...
....wwwwww....
"""


def main():
    """A stone with the print of a hand."""
    return [
        b(-8, 0, -7, 8, 4, 7, SLATE),
        b(-6.4, 4, -5.4, 6.4, 15, 5.4, WINE),
        b(-8, 15, -7, 8, 17.4, 7, GOLD),
        b(-7, 17.2, -6, 7, 18.4, 6, (120, 40, 150), art=MAIN, face="up"),
        b(-3, 6, 5.2, 3, 12, 6, GOLD, art="..rr..\n.rrrr.\nrrwwrr\nrrwwrr\n.rrrr.\n..rr.."),
    ]


def pupitre(col, art, feet=DARK):
    """A lectern of lacquered wood: what it is for is painted on its slope."""
    slope = ("x", 22.5, (0, 14, 0))
    return [
        b(-10, 0, -5, 10, 2.4, 6, feet),
        b(-7.6, 2.4, -4, 7.6, 13, 4, col),
        b(-6, 4, 3.8, 6, 11, 4.6, mix(col, INK, 0.35), art=".g........g.\n.gg......gg.\n..gggggggg..\n.....gg.....\n....gggg....\n.....gg....."),
        b(-11.4, 13, -8, 11.4, 15, 8, GOLD, turn=slope),
        b(-10.4, 14.8, -7, 10.4, 15.8, 7, INK, art=art, face="up", turn=slope, fine=1),
        b(-12, 13.4, 7.2, 12, 16, 8.8, mix(col, SNOW, 0.1), turn=slope),
    ]  # fmt: skip


SCREENS = {
    "sceaux": """
....................
.gggg.gggg.gggg.ggg.
.gwwg.gwwg.gwwg.gwg.
.gwwg.gwwg.gwwg.gwg.
.gggg.gggg.gggg.ggg.
....................
.gggg.gggg.gggg.ggg.
.grrg.gwwg.gwwg.gwg.
.grrg.gwwg.gwwg.gwg.
.gggg.gggg.gggg.ggg.
....................
""",
    "message": """
....................
..aaaaaaaaaaaaaaaa..
..akkaakaaakkaaaka..
..aakaakakaakaakka..
..akaaakkaakkaaaka..
..aaaaaaaaaaaaaaaa..
..aaaaaaaaaaaaraaa..
..aaaaaaaaaaaarraa..
..aaaaaaaaaaaaaaaa..
......wwwwwwww......
....................
""",
    "archives": """
....................
..mmaaaaaaaaaaaamm..
..mmaakkkkkkkaaamm..
..mmaaaaaaaaaaaamm..
..mmaakkkkkaaaaamm..
..mmaaaaaaaaaaaamm..
..mmaakkkkkkkkaamm..
..mmaaaaaaaaaaaamm..
....................
....vvvvvvvvvv......
....................
""",
    "code": """
....................
..ccc..ccc..ccc..r..
..cwc..cwc..cwc..r..
..ccc..ccc..ccc..r..
....................
..ccc..ccc..ccc..v..
..cwc..cwc..cwc..v..
..ccc..ccc..ccc..v..
....................
..cccccccccccccc.g..
....................
""",
    "etoiles": """
..w......y.......w..
....w........w......
.......yyy......w...
..w..yyy.yyy........
....yy.....yy...y...
.y.y.........yyyy...
..yy....w......yy...
...........w........
..w...w........w....
.........w........w.
....w........w......
""",
}

FILS = """
................
.rrrrrr..rrrrrr.
......rrrr......
.bbbbbb....yyyy.
......bbbbyy....
..........bbbbb.
.yyyyyyyyyy.....
.PPPPPPPPPPPPPP.
................
"""


def coffret():
    """The open box where the cords of the lanterns meet."""
    return [
        b(-10, 0, -4, 10, 24, 2, DARK),
        b(-8.6, 1.4, 1.8, 8.6, 22.6, 2.6, INK, art="\n" * 3 + FILS.strip("\n"), fine=1),
        b(-10.4, 24, -5, 10.4, 26, 4, RED),
        b(-13, 26, -6, 13, 27.6, 5, SLATE),
        b(-19, 1, 1.6, -10.4, 23, 2.8, RED, art=".g....g.\n..gggg..", turn=None),
        b(10.4, 1, 1.6, 19, 23, 2.8, RED, art=".g....g.\n..gggg.."),
        b(-6, 15, 2.4, -3, 19, 5, FLAME),
        b(3, 15, 2.4, 6, 19, 5, ORANGE),
        b(-6.6, 19, 2, -2.4, 20, 5.4, GOLD),
        b(2.4, 19, 2, 6.6, 20, 5.4, GOLD),
    ]


def canon():
    """A mortar for fireworks: bamboo bound with rope, on a red carriage."""
    up = ("x", -22.5, (0, 12, 0))
    return [
        b(-9, 3, -13, 9, 6, 10, RED),
        b(-7, 6, -9, -4.6, 13, 3, WINE),
        b(4.6, 6, -9, 7, 13, 3, WINE),
        *(piece for x in (-12, 9.4) for piece in rond(x, 6, -3, 6, 2.6, DARK, "x")),
        *(piece for x in (-12.4, 11.4) for piece in rond(x, 6, -3, 2, 1, GOLD, "x")),
        *(
            b(*box, turn=up)
            for box in (
                (-5.4, 8, -14, 5.4, 18, 16, LEAF),
                (-4.4, 7, -14, 4.4, 19, 16, mix(LEAF, SNOW, 0.12)),
                (-6, 7.2, -11, 6, 18.8, -8.6, PALE),
                (-6, 7.2, 2, 6, 18.8, 4.4, PALE),
                (-6.4, 6.8, 13, 6.4, 19.2, 16.6, GOLD),
                (-3.4, 10, 16.4, 3.4, 16, 17, INK),
                (-1, 18, -9, 1, 22, -7, FLAME),
            )
        ),
    ]


def barre():
    """The wheel of the ship: eight handles."""
    out = [*rond(0, 0, -1.4, 4.4, 3.4, GOLD, "z"), *rond(0, 0, 2, 2.4, 1, RED, "z")]
    for k in range(8):
        turn = ("z", 45 * k, (0, 0, 0))
        out.append(b(-1, 3, -0.8, 1, 19, 0.8, WOOD, turn=turn))
        out.append(b(-1.5, 19, -1.3, 1.5, 23, 1.3, RED, turn=turn))
        out.append(b(-5.8, 12, -1.2, 5.8, 14.4, 1.2, DARK, turn=turn))
        out.append(b(-1.4, 11.6, -1.5, 1.4, 14.8, 1.5, GOLD, turn=turn))
    return out


def pied_barre():
    return [
        b(-7, 0, -7, 7, 3, 7, DARK),
        b(-3.4, 3, -6, 3.4, 20, -1.6, WOOD),
        b(-4.4, 18, -6.6, 4.4, 27, -1, RED),
        b(-5, 27, -7, 5, 29, -0.6, GOLD),
    ]


def globe():
    """The sky in a golden cage, for the one who steers."""
    return [
        *rond(0, 0, 0, 7, 2, DARK),
        *rond(0, 2, 0, 2, 7, GOLD),
        *boule(0, 17, 0, 8, NIGHT, 0.3),
        *(b(-0.7 + dx, 7, -10, 0.7 + dx, 27, 10, GOLD, turn=("y", angle, (0, 17, 0))) for dx, angle in ()),
        *(
            Box((-10, 16.2, -10), (10, 17.8, 10), lambda f, w, h: hoop(f, w, h), ("z", 22.5, (0, 17, 0)))
            for _ in range(1)
        ),
        *(
            b(x, y, 7.4, x + 1.2, y + 1.2, 8.6, FLAME)
            for x, y in ((-4, 19), (2, 21), (4, 15), (-2, 13), (0, 17))
        ),
    ]


def hoop(face, w, h):
    """The edge of a square plate only."""
    if face in ("up", "down"):
        return {(x, y): GOLD for x in range(w) for y in range(h) if min(x, y, w - 1 - x, h - 1 - y) < 2}
    return {(x, y): BRASS for x in range(w) for y in range(h)}


OFUDA = """
rrrrrrrrrr
raaaaaaaar
rakkkkkkar
raaakkaaar
rakkkkkkar
raaakkaaar
rakakkakar
rakakkakar
raaakkaaar
raaaaaaaar
raarrrraar
raarrrraar
raaaaaaaar
rrrrrrrrrr
"""


def bouclier():
    """Seven strips of paper on a great round shield."""
    out = [*rond(0, 24, -3, 23, 2.4, WINE, "z", n=4), *rond(0, 24, -1, 20, 1, INK, "z", n=4)]
    places = [
        (0, 24),
        *(
            (15 * math.cos(math.radians(60 * k + 30)) * 0.86, 24 + 13.4 * math.sin(math.radians(60 * k + 30)))
            for k in range(6)
        ),
    ]
    for x, y in places:
        out.append(b(x - 3.6, y - 5.2, 0.2, x + 3.6, y + 5.2, 1, PAPER, art=OFUDA, fine=10 / 7.2))
    return out  # fmt: skip


def bonsai():
    return [
        b(-13, 0, -9, 13, 1.6, 9, DARK),
        b(-12, 1.6, -8, 12, 8, 8, BLUE, art="........................\n..ww..ww..ww..ww..ww..ww\n.w..ww..ww..ww..ww..ww..\n........................"),
        b(-13, 8, -9, 13, 9.6, 9, NIGHT),
        b(-11, 9, -7, 11, 10.4, 7, MOSS, grain=0.3),
        b(-2.6, 10, -2.4, 2.6, 18, 2.4, DARK, turn=("z", 22.5, (0, 10, 0))),
        b(-5.6, 16, -2, -1.4, 26, 2, DARK, turn=("z", -22.5, (-4, 17, 0))),
        b(-2, 21, -1.4, 10, 23, 1.4, DARK, turn=("z", 22.5, (0, 22, 0))),
        *(
            b(x - r, y, z - r, x + r, y + t, z + r, c, grain=0.35)
            for x, y, z, r, t, c in (
                (8, 26, 0, 7, 4, PINK), (8, 29.6, 0, 5, 3, (255, 206, 226)), (-1, 30, 0, 9, 4, PINK),
                (-1, 34, 1, 6.6, 3.4, (255, 206, 226)), (-9, 22, 1, 6, 3.4, ROSE), (-9, 25, 1, 4, 2.6, PINK), (3, 19, 6, 4, 3, ROSE),
            )
        ),
        *(b(x, 10.4, z, x + 1.4, 11, z + 1.4, PINK) for x, z in ((-8, 3), (6, -4), (3, 4), (-4, -5), (9, 2))),
    ]  # fmt: skip


def panier():
    """The bamboo filter of the greenhouse, full of dead leaves."""
    r = stuff((196, 160, 92), 0.1)

    def weave(face, w, h):
        out = r(face, w, h)
        for (x, y), c in list(out.items()):
            if (x // 2 + y // 2) % 2:
                out[x, y] = mix(c, DARK, 0.4)
        return out

    out = [b(-13, 0, -8, 13, 2, 8, STONE), b(-14, 21, -9, 14, 23, 9, DARK)]
    for x in (-13, 11):
        out.append(b(x, 2, -8, x + 2, 21, 8, DARK))
    box = Box((-11, 2, -6), (11, 21, 6), weave)
    out.append(box)
    for k, (x, y, c) in enumerate(
        ((-8, 5, ORANGE), (-3, 14, RED), (4, 6, LEAF), (7, 15, ORANGE), (0, 9, RED), (-7, 16, LEAF))
    ):
        out.append(b(x - 2, y - 2, 6, x + 2, y + 2, 6.8, c, turn=("z", 45 if k % 2 else 22.5, (x, y, 6))))
    return out  # fmt: skip


def grue(col=SNOW, belly=PINK):
    """A crane folded in paper; it hangs from a thread."""
    wing = lambda d: [
        b(min(d * 2, d * 11), 6, -4, max(d * 2, d * 11), 6.8, 4, col, turn=("z", d * 22.5, (0, 6, 0))),
        b(min(d * 9, d * 17), 6.2, -2.4, max(d * 9, d * 17), 6.8, 2.4, mix(col, belly, 0.35), turn=("z", d * 22.5, (0, 6, 0))),
    ]  # fmt: skip
    return [
        b(-2.4, 2, -5, 2.4, 7, 5, col),
        b(-1.4, 0.6, -3, 1.4, 2.4, 3, belly),
        *wing(1),
        *wing(-1),
        b(-0.8, 6, 4, 0.8, 13, 5.6, col, turn=("x", 22.5, (0, 6, 5))),
        b(-0.7, 12, 6, 0.7, 13.2, 11, RED),
        b(-0.8, 6, -11, 0.8, 7.6, -4, col, turn=("x", 22.5, (0, 6, -4))),
        b(-0.15, 7, -0.15, 0.15, 24, 0.15, INK),
    ]


def miroir():
    """A bronze mirror that shows somewhere else."""
    glass = lambda f, w, h: {
        (x, y): mix(mix(PLUM, LILAC, (x + y) / (w + h)), SNOW, 0.5 if (x - y) % 13 in (0, 1) else 0)
        for x in range(w)
        for y in range(h)
    }
    out = [
        *rond(0, 16, -1.6, 13, 2.4, BRASS, "z", n=4),
        *rond(0, 16, 0.6, 11.4, 0.8, GOLD, "z", n=4),
        b(-9, 0, -4, 9, 2, 4, DARK),
        b(-7, 2, -1.6, -5, 8, 1.6, RED),
        b(5, 2, -1.6, 7, 8, 1.6, RED),
        b(-3, 28, -1.4, 3, 31, 1.8, GOLD),
    ]
    for box in rond(0, 16, 1.3, 9.6, 0.5, LILAC, "z", n=4):
        box.paint = glass
        out.append(box)
    return out


def navire_modele():
    """The ship itself, small, over the table of the plan."""
    out = []
    for k, (half, x1, x2) in enumerate(((3, -14, 13), (5.4, -18, 17), (7.4, -21, 19), (8.4, -22, 21))):
        out.append(b(x1, 2.4 * k, -half, x2, 2.4 * k + 2.4, half, mix(DARK, RED, 0.12 * k)))
    out += [
        b(17, 7.4, -4.6, 23.6, 9.8, 4.6, DARK),
        b(-22.6, 9.6, -8.8, 21, 10.4, 8.8, GOLD),
        b(21, 9, -1.2, 24, 15, 1.2, GOLD),
        b(20, 14, -1.6, 24, 17, 1.6, RED),
    ]
    for x, z, w, d, h in ((-1, -5, 5, 2.6, 5), (-16, -5, 3, 2.4, 4), (-16, 5, 3, 2.4, 4), (9, -5, 3, 2.4, 4),
                          (-2, 5, 4, 2.6, 4), (11, 4.6, 3, 2.6, 4), (-20, 0, 2, 2.4, 6), (6, 0, 2.6, 2.2, 3.4), (15, 0, 2.6, 2, 3.4)):  # fmt: skip
        out.append(b(x - w, 10.4, z - d, x + w, 10.4 + h - 1.6, z + d, PAPER))
        out.append(b(x - w - 1, 8.8 + h, z - d - 1, x + w + 1, 9.8 + h, z + d + 1, SLATE))
        out.append(b(x - w + 1, 9.8 + h, z - d + 1, x + w - 1, 10.8 + h, z + d - 1, TEAL))
    for x in (-9, 3):
        out.append(b(x - 0.5, 10, -0.5, x + 0.5, 25, 0.5, WOOD))
        out.append(
            b(
                x - 0.4,
                14,
                -5,
                x + 0.8,
                24,
                5,
                SNOW,
                art={"right": "..........\n...rrrr...\n..rrrrrr..\n..rrrrrr..\n..rrrrrr..\n...rrrr..."},
            )
        )
    return out  # fmt: skip


HUILE = """
.kk....k....
...k...k....
.k..kkkkkkk.
..k.k..k..k.
....k..k..k.
..k.kkkkkkk.
.k..k..k..k.
k...k..k..k.
k...kkkkkkk.
"""


def bidon():
    """A jar of lamp oil, with a rope around its neck."""
    return [
        *rond(0, 0, 0, 7, 14, ORANGE),
        *rond(0, 14, 0, 5, 2, mix(ORANGE, INK, 0.3)),
        *rond(0, 16, 0, 3, 3, PALE),
        *rond(0, 19, 0, 3.8, 1.2, DARK),
        b(-6, 2, 6.6, 6, 12, 7.4, PAPER, art=HUILE),
        *rond(0, 15, 0, 5.4, 1, PALE),
    ]


PIN = """
...............
.....rrrrr.....
...rrrrrrrrr...
..rrrrwwwrrrr..
..rrwwwrwwwrr..
..rrrrwwwrrrr..
..rrrwrrrwrrr..
..rrwrrrrrwrr..
...rrrrrrrrr...
.....rrrrr.....
"""


def tonneau(art=PIN):
    """A barrel of sake wrapped in straw."""
    return [
        *rond(0, 1, 0, 8, 14, PAPER, n=2),
        *rond(0, 0, 0, 8.6, 1.6, PALE),
        *rond(0, 14.4, 0, 8.6, 1.6, PALE),
        *rond(0, 7, 0, 8.3, 0.8, PALE),
        b(-7.5, 2.4, 7.8, 7.5, 12.4, 8.6, PAPER, art=art, grain=0.04),
    ]


def pile():
    """Three barrels, one on two."""
    move = lambda boxes, x, y: [shifted(q, x, y, 0) for q in boxes]
    small = "\n".join(["...............", ".....bbbbb.....", "...bbbwwwbbb...", "..bbwwbbbwwbb..", "..bwbbbbbbbwb..", "..bbwwbbbwwbb..", "...bbbwwwbbb...", ".....bbbbb....."])  # fmt: skip
    return move(tonneau(), -9.4, 0) + move(tonneau(small), 9.4, 0) + move(tonneau(), 0, 16.4)


def shifted(box, x, y, z):
    turn = box.turn and (box.turn[0], box.turn[1], tuple(p + q for p, q in zip(box.turn[2], (x, y, z))))
    out = Box(tuple(p + q for p, q in zip(box.a, (x, y, z))), tuple(p + q for p, q in zip(box.b, (x, y, z))), box.paint, turn, box.fine, box.skip)  # fmt: skip
    out.tint = box.tint
    return out


def scaled(boxes, s, x=0, y=0, z=0):
    out = []
    for q in boxes:
        turn = q.turn and (q.turn[0], q.turn[1], tuple(p * s for p in q.turn[2]))
        box = Box(tuple(p * s for p in q.a), tuple(p * s for p in q.b), q.paint, turn, q.fine / s, q.skip)
        box.tint = q.tint
        out.append(shifted(box, x, y, z))
    return out


def caisse():
    frame = [
        b(x, 0, z, x + 2, 16, z + 2, DARK) for x in (-8.4, 6.4) for z in (-8.4, 6.4)
    ]  # fmt: skip
    return [
        b(-7.6, 0.6, -7.6, 7.6, 15.4, 7.6, WOOD, art="\n" * 5 + "....rrrrrr.....\n...rrwwwwrr....\n...rwwrrwwr....\n...rwrrrrwr....\n...rrwwwwrr....\n....rrrrrr....."),
        *frame,
        *(b(-8.2, y, -8.2, 8.2, y + 1.8, 8.2, DARK) for y in (0, 14.2)),
    ]  # fmt: skip


def sacs():
    """Bales of rice in straw."""
    bale = lambda x, y, z: [
        *rond(x - 9, y, z, 5, 18, PALE, "x"),
        *(p for k in (-6.6, -0.8, 5) for p in rond(x + k, y, z, 5.4, 1.4, WOOD, "x")),
    ]
    return [*bale(0, 5, -5.4), *bale(0, 5, 5.4), *bale(0, 13.6, 0)]


def fioles():
    """Five glass phials on their rack."""
    out = [
        b(-12, 0, -4, 12, 2, 5, DARK),
        b(-12, 9, -3, 12, 10.4, 3, WOOD),
        b(-12, 2, -2.6, -10.4, 14, 2.6, WOOD),
        b(10.4, 2, -2.6, 12, 14, 2.6, WOOD),
    ]
    for k, c in enumerate((CYAN, LILAC, RED, FLAME, LEAF)):
        x = -8 + 4 * k
        out += [
            b(x - 1.4, 2.4, -1.4, x + 1.4, 11, 1.4, c, grain=0.2),
            b(x - 1.2, 11, -1.2, x + 1.2, 14, 1.2, (214, 234, 240)),
            b(x - 1.6, 14, -1.6, x + 1.6, 15.6, 1.6, PALE),
        ]
    return out  # fmt: skip


def repas(kind):
    """What stands on the tables."""
    if kind == 0:  # sushi on a board
        out = [b(-11, 0, -6, 11, 1.4, 6, DARK), b(-10, 1.4, -5, 10, 2, 5, WOOD)]
        for k, c in enumerate((ORANGE, RED, SNOW, FLAME, ORANGE, RED, (90, 70, 90), PINK)):
            x, z = -7.6 + 5 * (k % 4), -2.6 + 5.4 * (k // 4)
            out += [
                b(x - 1.9, 2, z - 1.4, x + 1.9, 4, z + 1.4, SNOW),
                b(x - 2.2, 4, z - 1.6, x + 2.2, 5.2, z + 1.6, c),
            ]
        return [*out, b(8.4, 2, 1.4, 9.8, 3.6, 3.4, LEAF)]
    if kind == 1:  # ramen
        return [
            *rond(0, 0, 0, 4, 1.4, RED),
            *rond(0, 1.4, 0, 7, 2.6, RED),
            *rond(0, 4, 0, 8, 2.4, RED),
            *rond(0, 5.6, 0, 7.2, 1, (232, 178, 96)),
            b(-5, 6.4, -2, 1, 7.4, 3, FLAME),
            *rond(3.4, 6.4, -2, 2, 0.8, SNOW),
            b(2.8, 7.2, -2.6, 4, 7.6, -1.4, PINK),
            b(-4, 6.2, -6.6, 3, 11, -5.8, (30, 50, 40)),
            b(1, 6.4, 2, 5, 7.6, 5, (180, 96, 66)),
            b(7, 7.4, -8, 8, 8.2, 9, WOOD, turn=("y", 22.5, (7, 7, 0))),
            b(9, 7.4, -8, 10, 8.2, 9, WOOD, turn=("y", 22.5, (7, 7, 0))),
        ]
    if kind == 2:  # tea
        return [
            b(-11, 0, -7, 11, 1.2, 7, DARK),
            *rond(-3.4, 1.2, 0, 5, 6, TEAL),
            *rond(-3.4, 7, 0, 3.4, 1.2, mix(TEAL, INK, 0.3)),
            b(-4.2, 8, -0.8, -2.6, 9.6, 0.8, GOLD),
            b(1, 3.6, -0.8, 4.4, 5.2, 0.8, TEAL, turn=("z", 22.5, (1, 4, 0))),
            b(-4, 9.4, -4.6, -2.8, 13.4, -3.4, WOOD),
            b(-4, 9.4, 3.4, -2.8, 13.4, 4.6, WOOD),
            b(-4, 12.6, -4.6, -2.8, 13.8, 4.6, WOOD),
            *rond(7, 1.2, 4, 2, 3, SNOW),
            *rond(7, 3.6, 4, 1.6, 0.8, LEAF),
            *rond(7, 1.2, -3.4, 2, 3, SNOW),
            *rond(7, 3.6, -3.4, 1.6, 0.8, LEAF),
        ]
    out = [*rond(0, 0, 0, 8, 1.2, SNOW), *rond(0, 1.1, 0, 6, 0.4, BLUE)]  # dango
    for k in range(3):
        z = -4 + 4 * k
        out.append(b(-9, 2.6, z - 0.4, 6, 3.4, z + 0.4, PALE))
        out += [
            b(-6 + 4 * j, 1.4, z - 1.7, -2.6 + 4 * j, 4.8, z + 1.7, c)
            for j, c in enumerate((PINK, SNOW, LEAF))
        ]
    return out  # fmt: skip


def masque(kind):
    """Masks on the walls: a fox, an oni, a laughing face."""
    art, col = {
        "renard": (MASK, SNOW),
        "oni": (
            """
.rrrrrrrrrrrr.
rrRrrrrrrrrRrr
rrRRrrrrrrRRrr
rkkkRrrrrRkkkr
rgkkgrrrrgkkgr
rrgggrrrrgggrr
rrrrrrRRrrrrrr
RrrrrRkkRrrrrR
RRrrrrrrrrrrRR
rRkkkkkkkkkkRr
rRwkwkkkkwkwRr
rrkkkkkkkkkkrr
rrRwkkkkkkwRrr
.rrRRRRRRRRrr.
""",
            RED,
        ),
        "rire": (
            """
.aaaaaaaaaaaa.
aaaaaaaaaaaaaa
aakkaaaaaakkaa
akaakaaaakaaka
aaaaaaaaaaaaaa
aPPaaaddaaaPPa
aPPaaaddaaaPPa
aaaaaaaaaaaaaa
akaaaaaaaaaaka
aakkkkkkkkkkaa
aaakrrrrrrkaaa
aaaakkkkkkaaaa
aaaaaaaaaaaaaa
.aaaaaaaaaaaa.
""",
            PAPER,
        ),
    }[kind]
    out = [b(-7, 0, 0, 7, 14, 2, col, art=art, grain=0.04), b(-5, 3, 1.8, 5, 9, 2.6, col, art=None)]
    out = out[:1]
    if kind == "oni":
        out += [
            b(-6, 13, 0.4, -4, 18, 2, GOLD, turn=("z", 22.5, (-5, 13, 1))),
            b(4, 13, 0.4, 6, 18, 2, GOLD, turn=("z", -22.5, (5, 13, 1))),
        ]
    if kind == "renard":
        out += [
            b(-6.6, 13, 0.4, -3, 18, 1.8, SNOW),
            b(3, 13, 0.4, 6.6, 18, 1.8, SNOW),
            b(-5.8, 13.4, 1.6, -3.8, 16.6, 2.2, ROSE),
            b(3.8, 13.4, 1.6, 5.8, 16.6, 2.2, ROSE),
        ]
    return [*out, b(-8, 6, 0.2, -7, 7.4, 1.4, RED), b(7, 6, 0.2, 8, 7.4, 1.4, RED), b(-9, 0, 0.4, -8, 7, 1.2, RED), b(8, 0, 0.4, 9, 7, 1.2, RED)]  # fmt: skip


KAKEMONO = {
    "mont": """
aaaaaaaaaaaaaa
aaaaaaaaarraaa
aaaaaaaarrrraa
aaaaaaaarrrraa
aaaaaaaaarraaa
aaaaaaaaaaaaaa
aaaaaawwaaaaaa
aaaaawwwwaaaaa
aaaaawbwwaaaaa
aaaabbbwbbaaaa
aaabbbbbbbbaaa
aaabbbbbbbbbaa
aabbbbbbbbbbba
abbbbbbbbbbbbb
aaaaaaaaaaaaaa
aawwwaaawwwwaa
wwwwwwwwwwwwww
aaaaaaaaaaaaaa
aakaaaaaaaaaaa
akkkaaaaaaaaaa
aakaaaaaaaaraa
aakkaaaaaaarra
aaaaaaaaaaaaaa
""",
    "vague": """
aaaaaaaaaaaaaa
aaaawwwwwaaaaa
aawwwbbbwwaaaa
awwbbbbbbwwaaa
awbbbnnbbbwaaa
wbbbnnnbbwwwaa
wbbnnnnbwaawaa
bbbnnnnbwaaaaa
bbnnnnnbbwaaaa
bbnnnnnnbwaaaa
bnnnnnnnbbwaaa
bnnnbbnnnbwwaa
nnnbwwbnnnbbww
nnbwaawbnnnnbb
nnbaaaabnnnnnn
nnnbbbbnnnnnnn
nnnnnnnnnnbbnn
nbbnnnnnnbwwbn
bwwbnnnnnnbbnn
nbbnnnnnnnnnnn
aaaaaaaaaaaaaa
aaaaaaaaaaarra
aaaaaaaaaaarra
""",
    "grue": """
aaaaaaaaaaaaaa
aaaaarrrrraaaa
aaaarrrrrrraaa
aaaarrrrrrraaa
aaaarrrrrrraaa
aaaaarrrrraaaa
aaaaaaaaaaaaaa
aaaaaaaaaraaaa
aaaaaaaaakkkaa
aaaaaaaakaaaaa
aaawwwwwkaaaaa
aawwwwwwwaaaaa
awwwwwwwwaaaaa
kkwwwwwwaaaaaa
kkkwwwaaaaaaaa
aaaaakaaaaaaaa
aaaaakaaaaaaaa
aaaakaaaaaaaaa
aaaakaaaaaVaaa
aaakkaaaaVVaaa
aaaaaaaaVVaVaa
VVVVVVVVVVVVVV
aaaaaaaaaaaaaa
""",
}


def kakemono(kind):
    """A scroll on the wall."""
    return [
        b(-8, 2, 0, 8, 40, 0.8, {"mont": BLUE, "vague": WINE, "grue": MOSS}[kind]),
        b(-7, 7, 0.6, 7, 33, 1.2, PAPER, art=KAKEMONO[kind], fine=1, grain=0.03),
        b(-9.6, 0, -0.2, 9.6, 2.2, 2, DARK),
        b(-10.4, 0.2, 0, -9.4, 2, 1.8, GOLD),
        b(9.4, 0.2, 0, 10.4, 2, 1.8, GOLD),
        b(-9, 40, -0.2, 9, 41.6, 1.6, DARK),
        b(-4.6, 34, 0.7, -3.8, 40, 1.3, GOLD),
        b(3.8, 34, 0.7, 4.6, 40, 1.3, GOLD),
    ]


def ombrelle(col=RED, ring=PAPER):
    """An open umbrella, laid on its side against a wall, or over a table."""
    out = [b(-0.6, 0, -0.6, 0.6, 26, 0.6, WOOD), b(-1, 25.4, -1, 1, 28, 1, GOLD)]
    for k, r in enumerate((20, 16, 12, 8, 4)):
        out += rond(0, 18 + 1.7 * k, 0, r, 1.9, ring if k == 1 else col, n=4)
    return out


def andon():
    """A lamp of paper that stands on the floor."""
    return [
        b(-7, 0, -7, 7, 2, 7, INK),
        b(-5, 2, -5, 5, 22, 5, (255, 226, 160), art={f: "\n" * 6 + "...pp.....\n..ppPp....\n...pp..pp.\n......ppPp\n.......pp.\n..d....d..\n..dddddd.." for f in ("front", "back", "left", "right")}),
        *(b(x, 1, z, x + 1.4, 24, z + 1.4, INK) for x in (-6, 4.6) for z in (-6, 4.6)),
        b(-6.6, 22, -6.6, 6.6, 23.4, 6.6, INK),
        b(-6, 11, -5.6, 6, 12, -5, INK),
        b(-6, 11, 5, 6, 12, 5.6, INK),
    ]  # fmt: skip


def chochin(col=(255, 96, 72), art="...kk...\n.kkkkkk.\n...kk...\n..kkkk..\n.k.kk.k.\nk..kk..k"):
    """A round paper lantern that hangs."""
    return [
        *rond(0, 2, 0, 7, 14, col, n=2),
        *(p for y in (5, 8.6, 12.2) for p in rond(0, y, 0, 7.4, 0.5, mix(col, INK, 0.3))),
        *rond(0, 0.6, 0, 4.4, 1.6, INK),
        *rond(0, 15.6, 0, 4.4, 1.6, INK),
        b(-4, 5, 6.8, 4, 13, 7.8, mix(col, SNOW, 0.35), art=art),
        b(-0.4, 17, -0.4, 0.4, 24, 0.4, INK),
        b(-0.8, -4, -0.8, 0.8, 0.8, 0.8, GOLD),
    ]


def daruma():
    face = """
..rrrrrrrrrr..
.rrkkrrrrkkrr.
.rkkaaaaaakkr.
rrawwaaaawwarr
rrawkaaaakwarr
rraaaaddaaaarr
rrakaaaaaakarr
rrkkaakkaakkrr
.rrkaaaaaakrr.
.rrrrrrrrrrrr.
.rggrrrrrrggr.
..rrggrrggrr..
"""
    return [
        *boule(0, 8, 0, 8.6, RED),
        b(-7, 2, 7.8, 7, 14, 9, RED, art=face, grain=0.04),
        *rond(0, 0, 0, 6, 1.6, GOLD),
    ]


def maneki():
    """The cat that calls good luck."""
    face = """
.wwwwwwwwww.
wwwwwwwwwwww
wwkwwwwwwkww
wkwkwwwwkwkw
wwwwwPPwwwww
wPwwkwwkwwPw
wwwwwkkwwwww
.wwwwwwwwww.
"""
    return [
        b(-7, 0, -6, 7, 1.6, 7, RED),
        b(-6, 1.6, -5, 6, 12, 5, SNOW),
        b(-6.6, 11, -5.4, 6.6, 12.8, 5.4, RED),
        b(-1.4, 9.6, 5, 1.4, 12.2, 6.8, GOLD),
        b(-6, 12.6, -4.6, 6, 21, 4.6, SNOW, art=face, fine=1),
        *(b(x, 21, -2, x + 3, 24, 1.4, SNOW) for x in (-6, 3)),
        *(b(x, 21, 0.8, x + 1.6, 23, 1.8, PINK) for x in (-5.4, 3.8)),
        b(5.4, 9, -1.6, 9, 19, 2.4, SNOW),
        b(5.2, 18.6, -2, 9.4, 22.4, 3, SNOW),
        b(-4, 3, 5, 3, 9.4, 6.4, GOLD, art="..kkkk.\n.k.kk.k\n..kkkk.\n.k.kk.k\n..kkkk."),
        b(-6.4, 1.6, 3, -3, 4.4, 7, SNOW),
        b(3, 1.6, 3, 6.4, 4.4, 7, SNOW),
    ]


def taiko():
    """A great drum on its stand, with its sticks."""
    skin = b(-10, 5, 9.6, 10, 25, 10.4, PAPER)
    skin.paint = peau
    return [
        *rond(0, 15, -9, 11, 18, WINE, "z", n=4),
        *rond(0, 15, 8.4, 11.4, 1.4, GOLD, "z", n=4),
        *rond(0, 15, -9.8, 11.4, 1.4, GOLD, "z", n=4),
        *rond(0, 15, 9.4, 10, 0.8, PAPER, "z", n=4),
        skin,
        b(-13, 0, -7, -9, 9, 7, DARK, turn=("z", -22.5, (-11, 0, 0))),
        b(9, 0, -7, 13, 9, 7, DARK, turn=("z", 22.5, (11, 0, 0))),
        b(-13, 0, -8, 13, 2, 8, DARK),
    ]


def eventail():
    """A great fan on the wall."""
    out = [b(-2, 0, 0, 2, 3, 2.4, GOLD)]
    for k in range(-4, 5):
        col = (RED, GOLD, SNOW)[abs(k) % 3]
        turn = ("z", -17 * k, (0, 1, 0))
        out.append(b(-3.3, 8, 0.2 + 0.05 * abs(k), 3.3, 22, 1.2 + 0.05 * abs(k), col, turn=turn))
        out.append(b(-0.7, 1, 0.1, 0.7, 23, 0.8, DARK, turn=turn))
    return out


def coussin():
    return [
        b(-8, 0, -8, 8, 3, 8, CLOTH, tint=True, grain=0.16),
        b(-7, 3, -7, 7, 3.8, 7, CLOTH, tint=True),
        b(-1, 3.6, -1, 1, 4.4, 1, GOLD),
        *(b(x - 1, 0, z - 1, x + 1, 2, z + 1, GOLD) for x in (-8, 8) for z in (-8, 8)),
    ]


def levier(down):
    """A lever on the wall: it opens the hatch."""
    turn = ("x", 45 if down else -45, (0, 12, 3))
    return [
        b(-7, 0, 0, 7, 24, 3, SLATE),
        b(
            -5,
            2,
            2.8,
            5,
            22,
            3.6,
            INK,
            art="....gg....\n...gggg...\n..gg..gg..\n" + "\n" * 11 + "..rr..rr..\n...rrrr...\n....rr....",
        ),
        b(-2, 9, 3, 2, 15, 6, BRASS),
        b(-1, 11, 4, 1, 25 if not down else 25, 6, WOOD, turn=turn),
        b(-2.6, 23, 3, 2.6, 27, 7, RED, turn=turn),
    ]


def entonnoir(col):
    """Where the oil is poured, on the side of an engine."""
    return [
        b(-8, 0, -6, 8, 14, 4, SLATE),
        b(-6, 2, 3.8, 6, 12, 4.8, col, art=HUILE),
        *rond(0, 14, -1, 3, 3, BRASS),
        *rond(0, 17, -1, 5, 2, BRASS),
        *rond(0, 19, -1, 7, 2, GOLD),
        *rond(0, 20.2, -1, 5.6, 1, INK),
    ]


def yokai():
    """A lantern that laughs, one eye open, its tongue out: what the mortars aim at."""
    face = """
.kkk......kkk.
kwwwk....k...k
kwkwk....kkkkk
.kkk..........
......kk......
kkkkkkkkkkkkkk
kwkwkwkwkwkwkk
.kkkkkkkkkkkk.
"""
    col = (150, 220, 160)
    return [
        *rond(0, 2, 0, 9, 17, col, n=2),
        *(p for y in (5, 9, 13, 17) for p in rond(0, y, 0, 9.5, 0.6, mix(col, INK, 0.35))),
        *rond(0, 0.4, 0, 6, 1.8, INK),
        *rond(0, 18.6, 0, 6, 1.8, INK),
        b(-7, 6, 8.6, 7, 14, 9.8, col, art=face, grain=0.03),
        b(-2.4, -4, 9, 2.4, 6.6, 10.4, ROSE),
        b(-14, 6, -1, -9, 8, 1, col, turn=("z", 22.5, (-9, 7, 0))),
        b(9, 6, -1, 14, 8, 1, col, turn=("z", -22.5, (9, 7, 0))),
    ]


def portant():
    """The rail where the kimonos hang: one chooses a colour there."""
    out = [b(-22, 0, -4, -20, 34, 4, RED), b(20, 0, -4, 22, 34, 4, RED), b(-24, 33, -1, 24, 35, 1, GOLD)]
    for k, c in enumerate((RED, BLUE, FLAME, PINK, LEAF)):
        x = -15.6 + 7.8 * k
        out += [
            b(x - 3.4, 9, -2, x + 3.4, 30, 2, c),
            b(x - 3.7, 16, -2.4, x + 3.7, 19, 2.4, GOLD if k % 2 else SNOW),
            b(x - 1.6, 24, 1.8, x + 1.6, 30.2, 2.6, SNOW),
            b(x - 0.4, 30, -0.4, x + 0.4, 33.4, 0.4, INK),
            b(x - 3.8, 20, -4, x + 3.8, 29, -1, mix(c, INK, 0.2)),
        ]
    return out


def marmite():
    """The great pot of the kitchen, over its fire."""
    return [
        b(-13, 0, -11, 13, 8, 11, (150, 74, 56), art="\n\n" + ".." + "k" * 22 + "\n" + ".." + "koyokoyokoyokoyokoyoko" + "\n" + ".." + "oyoyoyoyoyoyoyoyoyoyoy"),
        *rond(0, 8, 0, 11, 9, SLATE, n=4),
        *rond(0, 16.6, 0, 12, 1.6, INK, n=4),
        *rond(0, 17.4, 0, 10.4, 1.2, (214, 150, 84), n=4),
        *(b(x, 18.4, z, x + 2.6, 19.6, z + 2.6, c) for x, z, c in ((-5, -3, ORANGE), (2, 2, LEAF), (3, -5, SNOW), (-4, 4, PINK), (-1, -1, ORANGE))),
        b(5, 17, 1, 6.4, 32, 2.4, WOOD, turn=("z", -22.5, (6, 18, 2))),
    ]  # fmt: skip


def perle():
    """The heart of the dragon: a pearl that burns inside."""
    return [
        *boule(0, 0, 0, 15, (255, 116, 84), 0.3),
        *(b(-15.6 * p, -15.6 * q, -15.6 * s, 15.6 * p, 15.6 * q, 15.6 * s, (255, 206, 120), grain=0.5) for p, q, s in ((0.4, 1, 0.4), (1, 0.4, 0.4), (0.4, 0.4, 1))),
    ]  # fmt: skip


def griffe():
    """Three claws that hold the pearl."""
    out = [*rond(0, 0, 0, 14, 3, WINE, n=4), *rond(0, 3, 0, 10, 3, GOLD, n=4)]
    for k in range(3):
        turn = ("y", 120 * k, (0, 0, 0))
        for y, z, t in ((4, 10, 8), (11, 14, 9), (19, 14, 8)):
            piece = b(-2.4, y, z - 2, 2.4, y + t, z + 2.4, GOLD, turn=turn)
            out.append(piece)
        out.append(b(-1.6, 26, 10, 1.6, 30, 14.6, SNOW, turn=turn))
    return out


def feuillage():
    """A branch of cherry in a vase."""
    return [
        *rond(0, 0, 0, 5, 3, NIGHT), *rond(0, 3, 0, 6, 7, NIGHT), *rond(0, 10, 0, 3.4, 4, NIGHT), *rond(0, 13.4, 0, 4.4, 1, GOLD),
        b(-0.8, 14, -0.8, 0.8, 32, 0.8, DARK, turn=("z", 22.5, (0, 14, 0))), b(-0.7, 20, -0.7, 0.7, 34, 0.7, DARK, turn=("z", -22.5, (0, 16, 0))),
        *(b(x - r, y - r, z - r, x + r, y + r, z + r, c, grain=0.3) for x, y, z, r, c in ((-6, 30, 0, 3, PINK), (-3, 25, 2, 2.4, ROSE), (3, 30, -1, 2.8, PINK), (6, 34, 1, 3, (255, 214, 230)), (-8, 35, 1, 2.6, (255, 214, 230)), (1, 24, -2, 2, PINK))),
    ]  # fmt: skip


def rouleaux():
    """A shelf full of scrolls."""
    out = [
        b(-14, 0, -6, 14, 2, 6, DARK),
        b(-14, 40, -6, 14, 42, 6, DARK),
        b(-14, 0, -6, -12, 42, 6, WOOD),
        b(12, 0, -6, 14, 42, 6, WOOD),
        b(-13, 1, -6, 13, 41, -5, DARK),
    ]
    for k in range(3):
        y = 2 + 13 * k
        if k:
            out.append(b(-13, y - 2, -6, 13, y, 6, WOOD))
        for j in range(5):
            x = -9.6 + 4.8 * j
            c = (RED, BLUE, MOSS, PLUM, ORANGE)[(k * 2 + j) % 5]
            if (k + j) % 4 != 3:
                out += [
                    b(x - 1.9, y, -4, x + 1.9, y + 3.8, 5.4, PAPER, grain=0.05),
                    b(x - 1.1, y + 0.8, 5, x + 1.1, y + 3, 6.6, c),
                ]
                if (k * j) % 3 == 0:
                    out += [
                        b(x - 1.9, y + 3.9, -4, x + 1.9, y + 7.6, 5, PAPER, grain=0.05),
                        b(x - 1.1, y + 4.7, 4.6, x + 1.1, y + 6.8, 6.2, GOLD),
                    ]
    return out  # fmt: skip


ROOMS = {  # name on the board, sign, colour
    "vent": ("Moteur du vent", "vent", (52, 150, 150)),
    "source": ("Source chaude", "eau", (58, 120, 190)),
    "banquet": ("Grand banquet", "repas", (196, 52, 56)),
    "poudre": ("Artificerie", "feu", (214, 96, 44)),
    "coeur": ("Cœur du dragon", "coeur", (170, 40, 90)),
    "miroirs": ("Salle des miroirs", "oeil", (118, 70, 176)),
    "pont": ("Pont du cerisier", "fleur", (226, 110, 160)),
    "plan": ("Salle du plan", "carte", (52, 86, 170)),
    "serre": ("Serre", "arbre", (76, 140, 70)),
    "proue": ("Proue", "etoile", (44, 56, 130)),
    "tonnerre": ("Moteur du tonnerre", "tonnerre", (196, 150, 40)),
    "lanternes": ("Lanternerie", "lumiere", (224, 134, 44)),
    "reserve": ("Réserve", "riz", (134, 92, 58)),
    "voliere": ("Volière", "plume", (206, 118, 168)),
    "talismans": ("Talismans", "garde", (186, 46, 60)),
}
GEMS = ((236, 74, 74), (255, 208, 84), (120, 216, 112), (96, 176, 255))

MODELS = {
    "capuche": capuche,
    "ninja": ninja,
    "cloche": cloche,
    "paravent_g": lambda: paravent(-1),
    "paravent_d": lambda: paravent(1),
    "oeil": lambda: oeil(False),
    "oeil_ouvert": lambda: oeil(True),
    "helice": lambda: rotor(23, TEAL, GOLD),
    "tambours": tambours,
    "perle": perle,
    "griffe": griffe,
    "anneau": lambda: anneau(22, GOLD),
    "halo": lambda: anneau(20, CYAN, thick=1.4),
    **{f"cristal_{k}": (lambda c=c: cristal(c)) for k, c in enumerate(GEMS, 1)},
    "main": main,
    **{
        f"pupitre_{name}": (lambda art=art, c=c: pupitre(c, art))
        for (name, art), c in zip(SCREENS.items(), (NIGHT, ROSE, PLUM, TEAL, NIGHT))
    },
    "coffret": coffret,
    "canon": canon,
    "barre": barre,
    "pied_barre": pied_barre,
    "globe": globe,
    "bouclier": bouclier,
    "bonsai": bonsai,
    "panier": panier,
    "grue_1": lambda: grue(SNOW, PINK),
    "grue_2": lambda: grue(PINK, ROSE),
    "grue_3": lambda: grue((150, 196, 250), BLUE),
    "grue_4": lambda: grue(GOLD, ORANGE),
    "miroir": miroir,
    "modele": navire_modele,
    "bidon": bidon,
    "tonneau": tonneau,
    "pile": pile,
    "caisse": caisse,
    "sacs": sacs,
    "fioles": fioles,
    **{f"repas_{k}": (lambda k=k: repas(k)) for k in range(4)},
    **{f"masque_{k}": (lambda k=k: masque(k)) for k in ("renard", "oni", "rire")},
    **{f"kakemono_{k}": (lambda k=k: kakemono(k)) for k in KAKEMONO},
    "ombrelle": ombrelle,
    "ombrelle_bleue": lambda: ombrelle(BLUE, SNOW),
    "ombrelle_rose": lambda: ombrelle(PINK, SNOW),
    "andon": andon,
    "chochin": chochin,
    "chochin_blanc": lambda: chochin((255, 238, 206), "...rr...\n.rrrrrr.\n...rr...\n..rrrr..\n.r.rr.r.\nr..rr..r"),
    "chochin_vert": lambda: chochin((130, 214, 170)),
    "daruma": daruma,
    "maneki": maneki,
    "taiko": taiko,
    "eventail": eventail,
    "coussin": coussin,
    "levier": lambda: levier(False),
    "levier_bas": lambda: levier(True),
    "entonnoir_vent": lambda: entonnoir((140, 214, 210)),
    "entonnoir_tonnerre": lambda: entonnoir(FLAME),
    "yokai": yokai,
    "portant": portant,
    "marmite": marmite,
    "vase": feuillage,
    "rouleaux": rouleaux,
    **{f"panneau_{k}": (lambda v=v: panneau(*v)) for k, v in ROOMS.items()},
}  # fmt: skip
CENTRED = {"capuche", "helice", "tambours", "perle", "anneau", "halo", "barre"}  # around their own middle
DYED = {"capuche", "coussin"}  # they take the colour of the item, as leather does
GLOW = {
    "oeil_ouvert": 15, "perle": 15, "halo": 15, "andon": 15, "chochin": 14, "chochin_blanc": 14, "chochin_vert": 14,
    "yokai": 15, "coffret": 12, **{f"panneau_{k}": 13 for k in ROOMS}, **{f"cristal_{k}": 13 for k in range(1, 5)},
    "miroir": 12, "marmite": 11, "cloche": 13, "bouclier": 12, "paravent_g": 12, "paravent_d": 12, "globe": 11,
}  # fmt: skip


def figure(name):
    """The bone of a model, and how high its middle is, in sixteenths."""
    boxes = MODELS[name]()
    low, high = (pick(q[1] for box in boxes for q in (box.a, box.b)) for pick in (min, max))
    middle = 0 if name in CENTRED else round((low + high) / 2, 2)
    return Bone(None, (0, middle, 0), boxes), middle


class Piece:
    """What ``sculpture.sculpt`` wants: a name and bones."""

    def __init__(self, name):
        bone, self.middle = figure(name)
        self.name, self.bones = f"im_{name}", {"m": bone}


PIECES = {}


def piece(name):
    if name not in PIECES:
        PIECES[name] = Piece(name)
    return PIECES[name]


COLOURS = [  # of the players: name, dye, colour
    ("rouge", "red", 0xC8323C), ("bleu", "blue", 0x3A55C8), ("vert", "green", 0x3F8F3A),
    ("jaune", "yellow", 0xF2CE3E), ("rose", "pink", 0xF28FB8), ("orange", "orange", 0xF07F28),
    ("violet", "purple", 0x8A3FC0), ("blanc", "white", 0xF2F2F2), ("noir", "black", 0x2E2E36),
    ("cyan", "cyan", 0x2AA5A5), ("citron", "lime", 0x8FD838), ("marron", "brown", 0x7A4E2C),
]  # fmt: skip


def files(light_file):
    """path -> picture or JSON, for the pack."""
    colours = [colour for *_, colour in COLOURS]  # for the small characters
    out = {}
    for name in MODELS:
        made = piece(name)
        im, models = sculpture.sculpt(made)
        model = models["m"]
        for box, element in zip(made.bones["m"].boxes, model["elements"]):
            if getattr(box, "tint", False):
                for face in element["faces"].values():
                    face["tintindex"] = 0
        if name == "ninja":
            model["display"] = {
                "gui": {"rotation": [12, 205, 0], "translation": [0, -0.2, 0], "scale": [0.44] * 3},
                "ground": {"scale": [0.5] * 3},
            }
        out[f"assets/minijeux/textures/item/monstre/{made.name}.png"] = light_file(im)
        out[f"assets/minijeux/models/im/{name}.json"] = model
        plain = {"type": "minecraft:model", "model": f"minijeux:im/{name}"}
        dye = {"type": "minecraft:dye", "default": -1}
        out[f"assets/minijeux/items/im/{name}.json"] = {
            "model": plain | ({"tints": [dye]} if name in DYED or name == "ninja" else {})
        }
        if name == "ninja":
            for k, col in enumerate(colours, 1):
                out[f"assets/minijeux/items/im/ninja_{k}.json"] = {
                    "model": plain | {"tints": [{"type": "minecraft:constant", "value": col}]}
                }
            out["assets/minijeux/items/im/ninja_0.json"] = {
                "model": plain | {"tints": [{"type": "minecraft:constant", "value": 0x4A4A55}]}
            }
    return out


def nbt(name, tags=(), yaw=0, pitch=0, size=1.0, tilt=None, more="", colour=None):
    """What « summon item_display » needs; its feet are where it is summoned, unless it is drawn around its middle."""
    up = round(piece(name).middle * size / 16, 4)
    turned = sculpture.turned(*(tilt or (0, 0, 0)))
    row = sculpture.row
    parts = [f'"minecraft:item_model":"minijeux:im/{name}"']
    if colour is not None:
        parts.append(f'"minecraft:dyed_color":{colour}')
    glow = f"brightness:{{sky:0,block:{GLOW[name]}}}," if name in GLOW else ""
    return (
        f"{{Tags:[{','.join(tags)}],Rotation:[{yaw:g}f,{pitch:g}f],{glow}{more}"
        f'item:{{id:"minecraft:leather_helmet",count:1,components:{{{",".join(parts)}}}}},'
        f"transformation:{{left_rotation:{row(turned)},right_rotation:[0f,0f,0f,1f],"
        f"translation:{row((0, up, 0))},scale:{row([size] * 3)}}}}}"
    )
