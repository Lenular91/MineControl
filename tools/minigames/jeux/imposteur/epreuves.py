"""The impostor: every window of the game, drawn. What moves in them is a letter of our own font, laid by the title.

A window never counts anything: a click sends 300 and the number of its square, and the rules (besognes.py) know which
one was right. ``SUITES`` gives them the right squares in order, ``VIEWS`` what each step of a window shows.
"""

import math
import random

from jeux.imposteur.navire import BOARDS, COLOURS, FREE, ROOMS, width
from rendu import fenetres
from rendu.fenetres import LEFT, SLOT, TOP, Sheet, mix
from rendu.hud import GL

FONT, IM = "minijeux:epreuve", "minijeux:im/"
INK, PAPER, GOLD, RED = (24, 18, 34), (244, 230, 202), (240, 194, 88), (200, 50, 54)
WOOD, BARK, NIGHT, CLICK = (126, 80, 54), (74, 46, 40), (20, 20, 52), 300
VARIANTS = 4
CORDS = {"rouge": (226, 60, 60), "bleu": (82, 130, 240), "jaune": (250, 206, 74), "vert": (96, 200, 104)}
FOOD = [
    ("salmon", "Saumon"), ("egg", "Œuf"), ("carrot", "Carotte"), ("beetroot", "Radis"),
    ("sweet_berries", "Baies"), ("brown_mushroom", "Champignon"), ("dried_kelp", "Algue"), ("honey_bottle", "Miel"),
    ("pumpkin", "Potiron"), ("bamboo", "Pousse de bambou"), ("wheat", "Riz"), ("potato", "Patate douce"),
]  # fmt: skip
SIGNS = {  # their strokes, in a square of 64
    "arbre": [
        [(8, 22), (56, 21)],
        [(32, 4), (32, 60)],
        [(31, 24), (22, 38), (7, 50)],
        [(33, 24), (42, 38), (57, 50)],
    ],
    "feu": [
        [(13, 20), (19, 33)],
        [(51, 17), (43, 31)],
        [(32, 5), (30, 32), (9, 59)],
        [(33, 30), (42, 46), (56, 58)],
    ],
    "ciel": [
        [(15, 14), (49, 13)],
        [(7, 31), (57, 30)],
        [(32, 14), (28, 38), (9, 59)],
        [(34, 32), (42, 46), (56, 58)],
    ],
    "lune": [
        [(18, 8), (18, 40), (9, 59)],
        [(18, 8), (47, 8), (47, 57), (40, 53)],
        [(20, 23), (45, 23)],
        [(20, 38), (45, 38)],
    ],
}
STARS = {  # squares of each figure, in the order they are joined
    "la casserole": [(1, 0), (0, 2), (1, 3), (2, 4), (4, 4), (4, 7), (2, 7)],
    "la grue": [(3, 0), (2, 2), (1, 4), (0, 6), (2, 6), (3, 8), (4, 5)],
    "le dragon": [(0, 1), (2, 0), (3, 2), (1, 3), (2, 5), (4, 6), (1, 8)],
    "la barque": [(1, 1), (3, 2), (4, 4), (3, 6), (1, 7), (0, 4), (2, 4)],
}
LEAVES = [(0, 1), (0, 5), (1, 3), (1, 7), (2, 0), (2, 5), (3, 2), (3, 8), (4, 4), (4, 6)]
SEALS = [(1, 3), (1, 5), (2, 2), (2, 4), (2, 6), (3, 3), (3, 5)]
VIALS = [(1, c) for c in range(2, 7)]
SWITCHES = [(1, c) for c in range(2, 7)]
KEYS = [(4, 4)] + [(1 + k // 3, 3 + k % 3) for k in range(9)]  # of 0 to 9
DIGITS = 4  # of a code
STAMPS = [(r, c) for r in (1, 2) for c in range(2, 7)]
SHELF = [(r, c) for r in (2, 3, 4) for c in range(4)]
BRUSH = [(4, c) for c in (1, 3, 5, 7)]
# The map: where the button of each room is; a dot of the picture is a block
PLACES = {
    "vent": (1, 1), "source": (1, 2), "banquet": (1, 4), "poudre": (1, 5), "coeur": (2, 0), "miroirs": (2, 1), "pont": (2, 3),
    "plan": (2, 4), "serre": (2, 6), "proue": (2, 7), "tonnerre": (3, 1), "lanternes": (3, 2), "reserve": (3, 3),
    "voliere": (3, 4), "talismans": (3, 6),
}  # fmt: skip
MAP_X, MAP_Y, FLAT = (
    78,
    TOP + 2 * SLOT + 3,
    0.83,
)  # the middle of the ship on that picture; its depth is reduced
SABOTAGES = [  # number sent, name of the picture, name, what it does
    (201, "lumieres", "Éteindre les lanternes", "Les autres n'y voient plus, jusqu'à la réparation à la Lanternerie"),
    (202, "coeur", "Réveiller le cœur du dragon", "Deux mains de pierre à toucher ensemble en 45 secondes, ou tu gagnes"),
    (203, "serre", "Empoisonner la serre", "Deux codes à taper, à la serre et à la salle du plan, en 45 secondes"),
    (204, "messages", "Brouiller les messages", "Plus de liste de tâches, jusqu'à la réparation à la Volière"),
]  # fmt: skip
DOOR = 210  # and the number of the room

# ---------------------------------------------------------------------- letters that are pictures
GLYPHS = {}  # name -> (picture, how high it starts over the line of the text)
STEP = {n: chr(0xF820 + k) for k, n in enumerate(s * 2**p for p in range(8) for s in (1, -1))}


def go(n):
    """Moves the pen by n dots."""
    out, s = "", 1 if n > 0 else -1
    for p in range(7, -1, -1):
        while abs(n) >= 2**p:
            out += STEP[s * 2**p]
            n -= s * 2**p
    return out


STAY = STEP[1] + STEP[-1]


def glyph(name, im, y):
    """y: from the top of the window."""
    GLYPHS[name] = (im, 13 - y)


char = lambda name: chr(0xE200 + list(GLYPHS).index(name))


def wide(name):
    """What the pen moves by: to the last column with something in it."""
    return GLYPHS[name][0].getbbox()[2] + 1


def lay(name, x, col=None):
    """That picture x dots from the left of the window, then back to where the text starts."""
    text = go(x - 8) + char(name) + go(8 - x - wide(name))
    return f"<{col}>{text}</{col}>" if col else text


def canvas(w, h):
    from PIL import Image, ImageDraw

    im = Image.new("RGBA", (w, h))
    return im, ImageDraw.Draw(im)


def cord(i, j):
    """From the square i on the left to the square j on the right: white, it takes its colour from the text."""
    w, h = 6 * SLOT, 4 * SLOT
    im, _ = canvas(w, h)
    y1, y2 = 9 + SLOT * i, 9 + SLOT * j
    for x in range(w):
        t = x / (w - 1)
        s = t * t * (3 - 2 * t)
        y = y1 + (y2 - y1) * s + 7 * math.sin(math.pi * t)
        for k, v in ((-2, 90), (-1, 255), (0, 235), (1, 200), (2, 150), (3, 60)):
            py = round(y) + k
            if 0 <= py < h:
                shade = v if (x + k) % 6 > 1 or k in (-2, 3) else int(v * 0.72)  # a twisted cord
                im.putpixel((x, py), (shade, shade, shade, 255))
    return im


def stroke(d, points, size=64, box=64, col=INK, thick=5.0):
    """One stroke of a brush: thick where it lands, thin where it leaves."""
    s = size / box
    pts = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        n = max(2, int(math.dist((x1, y1), (x2, y2)) * s * 2))
        pts += [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n)]
    for k, (x, y) in enumerate(pts):
        t = k / len(pts)
        r = thick * s * (1.05 - 0.5 * t + 0.25 * math.sin(7 * t)) / 1.6
        d.ellipse((x * s - r, y * s - r, x * s + r, y * s + r), fill=(*col, 255))


def text(im, x, y, words, col, size=1):
    for c in words.replace("œ", "oe"):
        if c == " ":
            x += 3 * size
            continue
        for j, line in enumerate(GL[c]):
            for k, bit in enumerate(line):
                if bit == "1":
                    for a in range(size):
                        for b in range(size):
                            p = (x + k * size + a, y + j * size + b)
                            if 0 <= p[0] < im.width and 0 <= p[1] < im.height:
                                im.putpixel(p, (*col, 255))
        x += (len(GL[c][0]) + 1) * size
    return x


def overlays():
    for i in range(4):
        for j in range(4):
            glyph(f"cordon_{i}{j}", cord(i, j), TOP)
    for name, strokes in SIGNS.items():
        for k, points in enumerate(strokes):
            im, d = canvas(64, 64)
            stroke(d, points)
            glyph(f"trait_{name}_{k}", im, TOP + 4)
        im, d = canvas(64, 64)  # the model, with the order of its strokes
        for points in strokes:
            stroke(d, points, col=(150, 124, 120))
        for k, points in enumerate(strokes, 1):
            (x, y), (u, v) = points[0], points[1]
            x, y = min(56, max(0, x + (u - x) * 0.12 - 3)), min(56, max(0, y + (v - y) * 0.12 - 4))
            d.rectangle((x - 1, y - 1, x + 6, y + 8), fill=(*RED, 255))
            text(im, round(x + 1), round(y), str(k), (255, 244, 230))
        glyph(f"modele_{name}", im, TOP + 4)
    for name, squares in STARS.items():
        spot = lambda at: (LEFT + SLOT * at[1] + 9, SLOT * at[0] + 9)
        for k, (a, c) in enumerate(zip(squares, squares[1:])):
            (x1, y1), (x2, y2) = spot(a), spot(c)
            im, _ = canvas(176, 5 * SLOT)
            n = int(math.dist((x1, y1), (x2, y2)))
            for q in range(7, n - 6):
                x, y = x1 + (x2 - x1) * q / n, y1 + (y2 - y1) * q / n
                im.putpixel((round(x), round(y)), (255, 240, 190, 255) if q % 4 else (255, 200, 110, 255))
                if q % 9 == 0:
                    im.putpixel((round(x), round(y) + 1), (180, 190, 255, 255))
            glyph(f"ligne_{list(STARS).index(name)}_{k}", im, TOP)
    for level in range(1, 5):  # the pot fills up
        im, d = canvas(72, 26)
        y = 24 - level * 4
        d.ellipse((8, y - 5, 63, y + 5), fill=(222, 134, 62, 255), outline=(150, 78, 40, 255))
        for k in range(level * 3):
            x, z = 14 + (k * 17) % 42, y - 3 + (k * 5) % 6
            d.rectangle(
                (x, z, x + 3, z + 2), fill=(*[(240, 220, 160), (120, 190, 90), (240, 120, 90)][k % 3], 255)
            )
        glyph(f"soupe_{level}", im, TOP + 32)
    for k in range(10):  # the figures of the codes
        im, _ = canvas(10, 14)
        text(im, 0, 0, str(k), INK, 2)
        glyph(f"chiffre_{k}", im, TOP + 30)
        im, _ = canvas(10, 14)
        text(im, 0, 0, str(k), (150, 255, 190), 2)
        glyph(f"tape_{k}", im, TOP + 3)
    for y in range(0, 80, 2):  # « you are here »
        im, d = canvas(9, 9)
        d.ellipse((0, 0, 8, 8), fill=(*INK, 255))
        d.ellipse((1, 1, 7, 7), fill=(255, 255, 255, 255))
        d.ellipse((2, 2, 6, 6), fill=(255, 70, 110, 255))
        glyph(f"ici_{y // 2}", im, MAP_Y - 40 + y - 4)


# ---------------------------------------------------------------------- the small pictures of what one clicks
def icon():
    return canvas(16, 16)


def rim(im, col=INK):
    """A dark line around a picture."""
    from PIL import Image

    out = Image.new("RGBA", im.size)
    for x in range(im.width):
        for y in range(im.height):
            if im.getpixel((x, y))[3]:
                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if 0 <= x + a < im.width and 0 <= y + b < im.height:
                        out.putpixel((x + a, y + b), (*col, 255))
    out.alpha_composite(im)
    return out


def icons():
    """name -> picture of sixteen dots."""
    out = {}
    white = (255, 255, 255)
    for name, col in CORDS.items():
        light, dark = mix(col, white, 0.45), mix(col, INK, 0.4)
        for on in (0, 1):  # a spool, held or not
            im, d = icon()
            d.rectangle((2, 2, 5, 13), fill=(*WOOD, 255))
            d.rectangle((2, 2, 5, 3), fill=(*mix(WOOD, white, 0.3), 255))
            d.rectangle((6, 4, 11, 11), fill=(*col, 255))
            for y in range(4, 12, 2):
                d.line((6, y, 11, y), fill=(*light, 255))
            d.line((6, 11, 11, 11), fill=(*dark, 255))
            d.rectangle((12, 6, 15, 9), fill=(*col, 255))
            d.line((12, 6, 15, 6), fill=(*light, 255))
            out[f"fil_{name}_{on}"] = rim(im, (255, 250, 210) if on else INK)
        im, d = icon()  # its hook, on the other side
        d.rectangle((6, 2, 13, 13), fill=(*mix(GOLD, INK, 0.25), 255))
        d.rectangle((7, 3, 12, 12), fill=(*GOLD, 255))
        d.ellipse((7, 5, 12, 10), fill=(*dark, 255))
        d.ellipse((8, 6, 11, 9), fill=(*col, 255))
        d.point((9, 6), fill=(*light, 255))
        d.rectangle((0, 6, 5, 9), fill=(*col, 255))
        d.line((0, 6, 5, 6), fill=(*light, 255))
        out[f"prise_{name}"] = rim(im)
    for n in range(1, 11):
        for ok in (0, 1):
            im, d = icon()
            d.rounded_rectangle(
                (1, 1, 14, 14), 3, fill=(*(mix(RED, INK, 0.1) if ok else (232, 214, 182)), 255)
            )
            d.rounded_rectangle(
                (2, 2, 13, 13), 2, outline=(*(mix(RED, white, 0.3) if ok else (186, 150, 118)), 255)
            )
            w = sum(len(GL[c][0]) + 1 for c in str(n)) - 1
            text(im, 8 - (w + 1) // 2, 5, str(n), (255, 236, 220) if ok else INK)
            out[f"sceau{'_ok' if ok else ''}_{n}"] = rim(im)
    for k, col in enumerate(((214, 74, 48), (238, 150, 52), (120, 176, 78)), 1):
        im, d = icon()
        for a in range(5):  # a maple leaf
            t = math.radians(-90 + 60 * (a - 2))
            d.line((8, 9, 8 + 6.4 * math.cos(t), 9 + 6.4 * math.sin(t)), fill=(*col, 255), width=3)
        d.ellipse((5, 6, 11, 11), fill=(*col, 255))
        d.line((8, 9, 9, 15), fill=(*mix(col, INK, 0.45), 255))
        for a in range(5):
            t = math.radians(-90 + 60 * (a - 2))
            d.line((8, 9, 8 + 4.5 * math.cos(t), 9 + 4.5 * math.sin(t)), fill=(*mix(col, white, 0.35), 255))
        out[f"feuille_{k}"] = rim(im, mix(col, INK, 0.75))
    for on in (0, 1):
        im, d = icon()
        d.rectangle((3, 0, 12, 15), fill=(*((250, 236, 206) if on else (112, 104, 120)), 255))
        d.rectangle((4, 1, 11, 14), outline=(*(RED if on else (82, 76, 92)), 255))
        ink = RED if on else (70, 64, 80)
        d.line((5, 4, 10, 4), fill=(*ink, 255))
        d.line((7, 3, 7, 12), fill=(*ink, 255))
        d.line((5, 7, 10, 7), fill=(*ink, 255))
        d.line((5, 11, 6, 9), fill=(*ink, 255))
        d.line((10, 11, 9, 9), fill=(*ink, 255))
        out[f"ofuda_{on}"] = im
        im, d = icon()  # a switch of the lanterns
        col = (255, 196, 92) if on else (86, 76, 104)
        d.rounded_rectangle((2, 0, 13, 15), 2, fill=(*BARK, 255), outline=(*INK, 255))
        d.rectangle((5, 2, 10, 13), fill=(*INK, 255))
        y = 2 if on else 8
        d.rectangle((5, y, 10, y + 5), fill=(*col, 255))
        d.line((5, y, 10, y), fill=(*mix(col, white, 0.5), 255))
        out[f"inter_{on}"] = im
    for name, col in (("vide", None), ("bleu", (96, 170, 240)), ("rouge", (236, 70, 74))):
        im, d = icon()
        d.rectangle((6, 0, 9, 2), fill=(*WOOD, 255))
        d.rectangle((6, 3, 9, 6), fill=(206, 226, 236, 255))
        d.ellipse((3, 5, 12, 15), fill=(206, 226, 236, 255))
        if col:
            d.chord((4, 6, 11, 14), 340, 200, fill=(*col, 255))
            d.line((5, 10, 10, 10), fill=(*mix(col, white, 0.5), 255))
        d.point([(5, 8), (5, 9)], fill=(255, 255, 255, 255))
        out[f"fiole_{name}"] = rim(im)
    im, d = icon()  # the ladle that starts the test
    d.ellipse((1, 7, 9, 14), fill=(*WOOD, 255))
    d.ellipse((2, 8, 8, 12), fill=(96, 170, 240, 255))
    d.line((8, 9, 14, 2), fill=(*mix(WOOD, white, 0.2), 255), width=2)
    out["louche"] = rim(im)
    for k, col in enumerate(((130, 134, 180), (255, 240, 170), (255, 206, 92))):  # a star: far, next, joined
        im, d = icon()
        r = (3, 7, 5)[k]
        for a in range(8):
            t, q = a * math.pi / 4, r if a % 2 == 0 else r * 0.5
            d.line((8, 8, 8 + q * math.cos(t), 8 + q * math.sin(t)), fill=(*col, 255))
        d.rectangle((7, 7, 9, 9), fill=(*mix(col, white, 0.7), 255))
        out[f"etoile_{k}"] = im
    for name, strokes in SIGNS.items():
        for k, points in enumerate(strokes):
            im, d = icon()
            d.rectangle((0, 0, 15, 15), fill=(*PAPER, 255), outline=(180, 150, 120, 255))
            stroke(d, points, 16, thick=6.5)
            d.rectangle((0, 0, 15, 15), outline=(180, 150, 120, 255))
            out[f"trait_{name}_{k}"] = im
    for k in range(10):
        im, d = icon()
        d.rounded_rectangle((0, 0, 15, 15), 3, fill=(46, 122, 116, 255), outline=(*INK, 255))
        d.line((3, 1, 12, 1), fill=(120, 214, 200, 255))
        w = len(GL[str(k)][0])
        text(im, 8 - w // 2, 5, str(k), (236, 255, 246))
        out[f"touche_{k}"] = im
    out |= sabotage_icons()
    im, d = icon()  # what is to do here
    d.polygon([(8, 0), (15, 8), (8, 15), (1, 8)], fill=(255, 206, 74, 255))
    d.polygon([(8, 1), (14, 8), (8, 14), (2, 8)], outline=(255, 244, 190, 255))
    d.rectangle((7, 4, 8, 8), fill=(*INK, 255))
    d.rectangle((7, 10, 8, 11), fill=(*INK, 255))
    out["lieu_1"] = rim(im)
    im, d = icon()  # the map one holds: a scroll
    d.rectangle((2, 3, 13, 12), fill=(*PAPER, 255))
    for x in (1, 13):
        d.rectangle((x, 1, x + 1, 14), fill=(*RED, 255))
        d.point([(x, 1), (x + 1, 14)], fill=(*GOLD, 255))
    d.line((4, 8, 6, 6, 8, 9, 11, 5), fill=(82, 130, 200, 255))
    d.rectangle((10, 9, 11, 10), fill=(*RED, 255))
    out["carte"] = rim(im)
    im, d = icon()  # nobody
    d.rounded_rectangle((1, 2, 14, 13), 2, fill=(*PAPER, 255))
    d.line((4, 5, 11, 10), fill=(150, 130, 120, 255), width=2)
    d.line((11, 5, 4, 10), fill=(150, 130, 120, 255), width=2)
    out["blanc"] = rim(im)
    im, d = icon()  # the fan of the council
    for a in range(-60, 61, 6):
        t = math.radians(a - 90)
        d.line(
            (8, 14, 8 + 11 * math.cos(t), 14 + 11 * math.sin(t)),
            fill=(*(RED if (a // 12) % 2 else (250, 236, 206)), 255),
            width=2,
        )
    d.rectangle((7, 12, 8, 15), fill=(*WOOD, 255))
    out["conseil"] = rim(im)
    return out


def sabotage_icons():
    out = {}
    for on in (0, 1):
        tone = lambda c: c if on else mix((sum(c) // 3,) * 3, INK, 0.35)
        im, d = icon()  # a lantern put out
        d.rectangle((6, 0, 9, 1), fill=(*tone(BARK), 255))
        d.ellipse((3, 2, 12, 13), fill=(*tone((120, 84, 160)), 255))
        d.rectangle((6, 13, 9, 14), fill=(*tone(BARK), 255))
        d.line((2, 14, 13, 1), fill=(*tone((250, 90, 90)), 255), width=2)
        out[f"sab_lumieres_{on}"] = rim(im)
        im, d = icon()  # a heart in flames
        d.ellipse((1, 3, 8, 10), fill=(*tone((230, 62, 62)), 255))
        d.ellipse((7, 3, 14, 10), fill=(*tone((230, 62, 62)), 255))
        d.polygon([(1, 8), (14, 8), (8, 15)], fill=(*tone((230, 62, 62)), 255))
        d.polygon([(4, 5), (6, 0), (8, 4), (10, 0), (11, 6)], fill=(*tone((255, 190, 70)), 255))
        d.point([(4, 6), (4, 7)], fill=(*tone((255, 210, 210)), 255))
        out[f"sab_coeur_{on}"] = rim(im)
        im, d = icon()  # a poisoned leaf
        d.ellipse((2, 1, 12, 13), fill=(*tone((96, 170, 80)), 255))
        d.line((3, 14, 11, 3), fill=(*tone((40, 90, 50)), 255))
        d.ellipse((7, 7, 14, 14), fill=(*tone((178, 100, 220)), 255))
        d.point([(9, 10), (12, 10)], fill=(*INK, 255))
        out[f"sab_serre_{on}"] = rim(im)
        im, d = icon()  # a torn letter
        d.rectangle((1, 3, 14, 12), fill=(*tone(PAPER), 255))
        d.line((1, 3, 8, 8, 14, 3), fill=(*tone((190, 140, 110)), 255))
        d.line((8, 2, 6, 6, 9, 8, 7, 13), fill=(*tone((230, 60, 60)), 255), width=2)
        out[f"sab_messages_{on}"] = rim(im)
        im, d = icon()  # a door
        d.rectangle((4, 4, 12, 12), fill=(*tone((190, 60, 56)), 255))
        for x in (5, 9):
            d.rectangle((x, 5, x + 2, 11), fill=(*tone((244, 226, 190)), 255))
            d.line((x, 8, x + 2, 8), fill=(*tone((150, 90, 60)), 255))
        out[f"porte_{on}"] = rim(im)
    return out


# ---------------------------------------------------------------------- the backgrounds
def board(s, x, y, w, h, col, dark=None):
    """A board of wood, with its grain."""
    dark = dark or mix(col, INK, 0.45)
    s.box(x, y, w, h, dark)
    s.box(x + 1, y + 1, w - 2, h - 2, col)
    r = random.Random(w * h)
    for k in range(h // 3):
        a = r.randrange(2, max(3, w - 22))
        s.box(x + a, y + 2 + k * 3, r.randrange(8, 20), 1, mix(col, INK, 0.16))
    s.box(x + 1, y + 1, w - 2, 1, mix(col, (255, 255, 255), 0.25))


def nails(s, x, y, w, h):
    for a in (x + 3, x + w - 5):
        for b in (y + 3, y + h - 5):
            s.box(a, b, 2, 2, GOLD)


def paper(s, x, y, w, h):
    s.box(x - 1, y - 1, w + 2, h + 2, mix(BARK, INK, 0.3))
    s.box(x, y, w, h, PAPER)
    r = random.Random(7)
    for _ in range(w * h // 40):
        s.dot(x + r.randrange(w), y + r.randrange(h), mix(PAPER, (170, 140, 100), 0.35))


def cords(title):
    s = Sheet(4, title, 21)
    board(s, LEFT - 2, TOP - 1, 166, 74, mix(WOOD, INK, 0.35))
    s.box(LEFT + 30, TOP + 2, 102, 68, (16, 11, 26))
    for k in range(0, 100, 11):
        s.box(LEFT + 31 + k, TOP + 3, 1, 66, (28, 20, 44))
    for y in (TOP + 2, TOP + 69):
        s.box(LEFT + 30, y, 102, 1, GOLD)
    nails(s, LEFT - 2, TOP - 1, 166, 74)
    s.wells([(r, c) for r in range(4) for c in (1, 7)], GOLD)
    return s.im


def seals(title):
    s = Sheet(4, title, 22)
    paper(s, LEFT + 24, TOP + 6, 114, 60)
    for x in (LEFT + 16, LEFT + 136):
        s.box(x, TOP + 2, 9, 68, RED)
        s.box(x + 2, TOP + 2, 2, 68, mix(RED, (255, 255, 255), 0.25))
        for y in (TOP, TOP + 69):
            s.box(x - 1, y, 11, 3, GOLD)
    s.lantern(LEFT + 7, TOP + 4)
    s.lantern(LEFT + 153, TOP + 4)
    s.wells(STAMPS, (196, 60, 60))
    return s.im


def kitchen(title):
    s = Sheet(5, title, 23)
    for x in range(4, 172, 14):  # tiles
        for y in range(TOP + 16, TOP + 88, 8):
            s.box(x + (7 if (y // 8) % 2 else 0), y, 13, 7, (44, 34, 62))
    s.plate(LEFT + 8, TOP - 1, 146, 20, (200, 90, 60))
    s.wells([(0, c) for c in (1, 3, 5, 7)], GOLD)
    for c in (2, 4, 6):  # then
        x, y = s.square(0, c)
        for k in range(4):
            s.box(x + 7 + k, y + 5 + k, 1, 8 - 2 * k, GOLD)
    board(s, LEFT - 2, TOP + 34, 76, 57, mix(WOOD, INK, 0.2))
    s.wells(SHELF, WOOD)
    x, y = LEFT + 88, TOP + 36  # the pot, on its fire
    for k in range(9):
        s.box(x + 6 + 7 * k, y + 46 - (k * 5) % 7, 5, 8 + (k * 5) % 7, (240, 120 + 12 * (k % 5), 50))
        s.box(x + 7 + 7 * k, y + 50, 3, 4, (255, 224, 130))
    s.d.ellipse((x + 2, y - 2, x + 69, y + 44), fill=(*(52, 54, 68), 255))
    s.d.ellipse((x + 4, y + 2, x + 67, y + 40), fill=(*(66, 70, 86), 255))
    s.d.ellipse((x, y - 6, x + 71, y + 14), fill=(*(40, 42, 54), 255))
    s.d.ellipse((x + 4, y - 4, x + 67, y + 11), fill=(*(22, 18, 30), 255))
    for a in (x - 2, x + 69):
        s.box(a, y + 6, 5, 8, (96, 100, 118))
    return s.im


def writing(title):
    s = Sheet(5, title, 24)
    for c in (0, 5):
        x, y = s.square(0, c)
        paper(s, x, y, 72, 72)
        for k in (18, 36, 54):
            for q in range(0, 72, 4):
                s.dot(x + q, y + k, (214, 170, 150))
                s.dot(x + k, y + q, (214, 170, 150))
    x, y = s.square(1, 4)
    for k in range(7):
        s.box(x + 4 + k, y + 11 + k, 1, 15 - 2 * k, fenetres.PETAL)
    s.wells(BRUSH, GOLD)
    return s.im


def keypad(title):
    s = Sheet(5, title, 25)
    board(s, LEFT + 48, TOP - 1, 66, 92, (40, 70, 78))
    s.box(LEFT + 51, TOP + 1, 60, 16, (12, 26, 28))
    s.box(LEFT + 51, TOP + 1, 60, 1, (70, 150, 140))
    paper(s, LEFT, TOP + 20, 46, 34)  # the code to type
    s.write(LEFT + 11, TOP + 21, "code", RED, PAPER)
    s.wells(KEYS, (90, 190, 180))
    for x in (LEFT + 126, LEFT + 150):
        s.lantern(x, TOP + 4, (120, 214, 130), 8)
        s.lantern(x, TOP + 44, (120, 214, 130), 8)
    return s.im


def shelf(title):
    s = Sheet(4, title, 26)
    for x in range(4, 172, 10):
        s.box(x, TOP, 5, 52, (30, 44, 74))
    s.box(3, TOP + 52, 170, 1, (110, 170, 200))
    for y in (TOP + 14, TOP + 37):
        board(s, LEFT + 26, y, 110, 5, WOOD)
    for x in (LEFT + 26, LEFT + 132):
        board(s, x, TOP + 6, 5, 48, WOOD)
    s.wells(VIALS, (150, 200, 230))
    s.wells([(3, 4)], GOLD)
    s.picture(LEFT + 8, TOP + 20, "goutte", 2)
    s.picture(LEFT + 138, TOP + 20, "goutte", 2)
    return s.im


def pond(title):
    s = Sheet(5, title, 27)
    x, y, w, h = LEFT - 3, TOP - 1, 168, 90
    s.box(x, y, w, h, (110, 108, 118))
    for k in range(0, w, 12):
        for b in (y, y + h - 5):
            s.box(x + k + 1, b + 1, 10, 4, (142, 140, 150))
    for k in range(0, h, 12):
        for a in (x, x + w - 5):
            s.box(a + 1, y + k + 1, 4, 10, (142, 140, 150))
    s.box(x + 5, y + 5, w - 10, h - 10, (40, 92, 140))
    r = random.Random(4)
    for _ in range(46):
        a, b = r.randrange(x + 7, x + w - 22), r.randrange(y + 7, y + h - 8)
        s.box(a, b, r.randrange(5, 14), 1, (74, 138, 186))
    for a, b, col in (
        (40, 30, (240, 120, 60)),
        (110, 62, (250, 240, 236)),
        (84, 20, (240, 90, 60)),
        (134, 40, (240, 150, 60)),
    ):
        s.box(x + a, y + b, 9, 3, col)  # carps
        s.box(x + a - 3, y + b - 1, 3, 2, col)
        s.box(x + a - 3, y + b + 2, 3, 2, col)
        s.box(x + a + 3, y + b, 3, 1, (250, 246, 240))
    return s.im


def shrine(title):
    s = Sheet(5, title, 28)
    s.moon(LEFT + 81, TOP + 45, 42, (72, 40, 76), (60, 34, 70))
    s.d.ellipse((LEFT + 38, TOP + 2, LEFT + 124, TOP + 88), outline=(*GOLD, 255))
    for x in (LEFT + 8, LEFT + 154):
        s.lantern(x, TOP + 4, rope=6)
        s.lantern(x, TOP + 34, rope=6)
    s.wells(SEALS, (214, 70, 70))
    return s.im


def sky(title, k):
    s = Sheet(5, title, 29)
    s.box(4, TOP - 1, 168, 92, (14, 14, 44))
    r = random.Random(40 + k)
    for _ in range(120):
        c = r.choice(((80, 84, 140), (130, 136, 190), (190, 196, 236)))
        s.dot(r.randrange(5, 171), r.randrange(TOP, TOP + 90), c)
    for _ in range(260):  # the river of heaven
        t = r.random()
        s.dot(
            int(5 + 165 * t),
            int(TOP + 82 - 74 * t + r.gauss(0, 9)) if TOP <= TOP + 82 - 74 * t < TOP + 90 else TOP,
            (46, 44, 96),
        )
    s.box(4, TOP - 1, 168, 1, GOLD)
    s.box(4, TOP + 90, 168, 1, GOLD)
    return s.im


def switches(title):
    s = Sheet(3, title, 30)
    board(s, LEFT + 28, TOP + 10, 106, 34, WOOD)
    nails(s, LEFT + 28, TOP + 10, 106, 34)
    s.wells(SWITCHES, GOLD)
    for x in (LEFT + 8, LEFT + 20, LEFT + 142, LEFT + 154):
        s.lantern(x, TOP + 4, (96, 80, 120), 5)
    return s.im


ON_MAP = lambda x, z: (MAP_X + x, MAP_Y + round(z * FLAT))


def chart(title):
    """The ship from above: a dot for each block."""
    s = Sheet(5, title, 31)
    s.box(3, TOP - 1, 170, 73, (22, 26, 62))
    r = random.Random(3)
    for _ in range(26):  # clouds
        x, y = r.randrange(4, 160), r.randrange(TOP, TOP + 70)
        s.box(x, y, r.randrange(6, 13), 1, (44, 50, 96))
    clip = lambda x, y, col: s.dot(x, y, col) if TOP - 1 <= y <= TOP + 71 and 4 <= x < 172 else None
    for x in range(-77, 86):
        for z in range(-43, 44):
            if abs(z) <= width(x):
                clip(*ON_MAP(x, z), (96, 62, 48) if abs(z) < width(x) - 1.5 else GOLD)
    for (x, z), room in FREE.items():
        col = mix(BOARDS[room][2], (255, 255, 255), 0.12) if room != "hall" else (206, 186, 158)
        edge = any((x + a, z + b) not in FREE for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        clip(*ON_MAP(x, z), mix(col, INK, 0.45) if edge else col)
    for k in range(3):  # the head of the dragon
        s.box(MAP_X + 85 + k, MAP_Y - 2 + k, 3, 5 - 2 * k, RED)
    return s


def council(title):
    s = Sheet(5, title, 32)
    s.d.ellipse(
        (LEFT + 6, TOP + 2, LEFT + 155, TOP + 88), fill=(*mix(RED, INK, 0.55), 255), outline=(*GOLD, 255)
    )
    s.d.ellipse((LEFT + 30, TOP + 18, LEFT + 131, TOP + 72), fill=(*mix(RED, INK, 0.72), 255))
    s.wells(VOTERS, GOLD)
    s.wells([(4, 4)], (200, 200, 210))
    return s.im


VOTERS = [(r, c) for r in (1, 2) for c in (0, 1, 3, 5, 7, 8)]
RACK = [(r, c) for r in (0, 2) for c in (0, 1, 3, 5, 7, 8)]


def rack(title):
    s = Sheet(3, title, 33)
    for y in (TOP + 18, TOP + 49):
        board(s, LEFT - 2, y, 166, 5, RED)
    s.wells(RACK, GOLD)
    return s.im


# ---------------------------------------------------------------------- the chains of squares
def suites():
    """game -> for each variant: the right squares in order, and what the window shows at each step."""
    right, views = {}, {}
    rnd = random.Random("navire")

    def add(game, squares, shown):
        assert len(shown) == len(squares)
        right.setdefault(game, []).append([CLICK + k for k in squares])
        views.setdefault(game, []).append(shown)

    args = lambda overlay, **more: " ".join([f"o:{overlay or STAY}", *(f"{k}:{v}" for k, v in more.items())])
    for _ in range(VARIANTS):
        spots = rnd.sample(range(10), 10)  # spots[n]: where the seal n + 1 is
        add(
            "sceaux", spots,
            [args("", **{f"s{at}": f"{'ok_' if n < p else ''}{n + 1}" for n, at in enumerate(spots)}) for p in range(10)],
        )  # fmt: skip
        order = rnd.sample(range(len(FOOD)), 4)
        add(
            "recette", order,
            [
                args(
                    lay(f"soupe_{p}", LEFT + 88) if p else "",
                    **{f"r{k}": "lime_dye" if k < p else FOOD[f][0] for k, f in enumerate(order)},
                )
                for p in range(4)
            ],
        )  # fmt: skip
        code = rnd.sample(range(10), DIGITS)
        paper_ = "".join(lay(f"chiffre_{n}", LEFT + 3 + 11 * k) for k, n in enumerate(code))
        add(
            "code", code,
            [args(paper_ + "".join(lay(f"tape_{n}", LEFT + 59 + 13 * k) for k, n in enumerate(code[:p]))) for p in range(DIGITS)],
        )  # fmt: skip
    for v, (name, strokes) in enumerate(SIGNS.items()):
        buttons = rnd.sample(range(4), 4)  # buttons[k]: the stroke on the button k
        add(
            "message", [buttons.index(k) for k in range(4)],
            [
                args(
                    lay(f"modele_{name}", LEFT + 4) + "".join(lay(f"trait_{name}_{k}", LEFT + 94) for k in range(p)),
                    **{f"t{k}": "vide" if q < p else f"trait_{name}_{q}" for k, q in enumerate(buttons)},
                )
                for p in range(len(strokes))
            ],
        )  # fmt: skip
    for v, squares in enumerate(STARS.values()):
        add(
            "etoiles", list(range(7)),
            [
                args(
                    "".join(lay(f"ligne_{v}_{k}", 0) for k in range(p - 1)),
                    **{f"e{k}": 2 if k < p else 1 if k == p else 0 for k in range(7)},
                )
                for p in range(7)
            ],
        )  # fmt: skip
    return right, views


# The cords: which hook each spool goes to
WIRES = [(2, 0, 3, 1), (1, 3, 0, 2), (3, 2, 1, 0), (1, 0, 3, 2)]
overlays()
SUITES, VIEWS = suites()
MENU = {"etoiles": VARIANTS}  # those with a window for each variant
CORD = {  # what a cord looks like once laid: variant, spool -> the letters
    (v, i): lay(f"cordon_{i}{j}", LEFT + 30 - 6, "#%02x%02x%02x" % list(CORDS.values())[i])
    for v, wires in enumerate(WIRES)
    for i, j in enumerate(wires)
}


# ---------------------------------------------------------------------- the windows
def windows(frame, hexa, picture):
    """name of the window -> its content."""
    out = {}
    word = lambda key: f"%zmenu_argument_{key}%"
    model = lambda name, says, lines=(): {
        "material": "PAPER",
        "item-model": IM + name,
        "name": f"<white><b>{says}</b>",
        "lore": [f"<gray>{line}" for line in lines],
    }
    send = lambda value: [{"type": "player_command", "commands": [f"trigger mj_im_choix set {value}"]}]
    shown = lambda key, how="DIFFERENT_STRING", value="-": {
        "requirements": [{"type": "placeholder", "placeholder": word(key), "value": value, "action": how}]
    }
    leave = [{"type": "close"}]

    def window(name, rows, draw, title, items, sheet=None, overlay=True, tone=hexa, drawn=None):
        """title: what to do. drawn: another text, as long, for which the picture was drawn: it stays as it is."""
        head = frame(sheet or f"im_{name}", lambda text: draw(drawn or text), title, tone)
        back, words = head.split("</font></white>", 1)
        moving = f"<font:{FONT}>{word('o')}</font>" if overlay else ""
        out[f"mj_im_{name}"] = {
            "size": 9 * rows,
            "name": f"{back}</font>{moving}</white>{words}",
            "items": items,
        }

    def squares(places, item, click=True, **more):
        """A button on each place; item(k): what it shows."""
        return {
            f"case_{k}": {
                "slot": 9 * r + c,
                "item": item(k),
                **({"actions": send(CLICK + k)} if click else {}),
                **more,
            }
            for k, (r, c) in enumerate(places)
        }

    names = list(CORDS)
    items = squares(
        [(r, 1) for r in range(4)],
        lambda k: model(
            f"fil_{names[k]}_{word(f'l{k}')}",
            f"Cordon {names[k]}",
            ["Clique ce cordon, puis le crochet", "de la même couleur, à droite"],
        ),
    )
    for k in range(4):
        items[f"droite_{k}"] = {
            "slot": 9 * k + 7,
            "item": model(
                f"prise_{word(f'p{k}')}",
                "Crochet",
                ["Clique d'abord le cordon", "de la même couleur, à gauche"],
            ),
            "actions": send(CLICK + 10 + k),
        }
    window("fils", 4, cords, "relie les couleurs", items, drawn="branche les cordons")
    window(
        "sceaux",
        4,
        seals,
        "presse de 1 à 10",
        squares(
            STAMPS,
            lambda k: model(
                f"sceau_{word(f's{k}')}",
                "Sceau",
                ["Clique du plus petit au plus grand", "Une erreur : on recommence"],
            ),
        ),
    )
    items = squares(
        SHELF,
        lambda k: {
            "material": FOOD[k][0].upper(),
            "name": f"<white><b>{FOOD[k][1]}</b>",
            "lore": ["<gray>Clique les quatre ingrédients", "<gray>dans l'ordre écrit en haut"],
        },
    )
    for k in range(4):
        items[f"recette_{k}"] = {
            "slot": 1 + 2 * k,
            "item": {
                "material": "PAPER",
                "item-model": f"minecraft:{word(f'r{k}')}",
                "name": f"<white><b>Ingrédient {k + 1}</b>",
            },
        }
    window("recette", 5, kitchen, "suis la recette", items)
    window(
        "message",
        5,
        writing,
        "copie le modèle",
        squares(
            BRUSH,
            lambda k: model(
                word(f"t{k}"),
                "Un trait",
                ["Clique les traits dans l'ordre", "des numéros du modèle, à gauche"],
            ),
        ),
        drawn="trace le signe",
    )
    window("code", 5, keypad, "tape le code", squares(KEYS, lambda k: model(f"touche_{k}", str(k))))
    for v, (name, places) in enumerate(STARS.items()):
        window(
            f"etoiles_{v}", 5, lambda t, v=v: sky(t, v), "relie les étoiles",
            squares(places, lambda k, name=name: model(f"etoile_{word(f'e{k}')}", "Étoile", ["Clique celle qui brille", f"pour dessiner {name}"])),
        )  # fmt: skip
    window(
        "feuilles",
        5,
        pond,
        "nettoie le bassin",
        squares(
            LEAVES,
            lambda k: model(f"feuille_{k % 3 + 1}", "Feuille morte", ["Clique pour la retirer"]),
            **{"view-requirement": None},
        ),
        overlay=False,
    )
    for k in range(len(LEAVES)):
        out["mj_im_feuilles"]["items"][f"case_{k}"]["view-requirement"] = shown(f"b{k}", "EQUALS_STRING", "0")
    window(
        "talismans",
        5,
        shrine,
        "allume les talismans",
        squares(
            SEALS,
            lambda k: model(
                f"ofuda_{word(f'b{k}')}",
                "Talisman",
                ["Gris, il est éteint : clique-le", "Les sept doivent être allumés"],
            ),
        ),
        overlay=False,
        drawn="ravive les talismans",
    )
    window(
        "lumieres",
        3,
        switches,
        "lève tous les leviers",
        squares(SWITCHES, lambda k: model(f"inter_{word(f'b{k}')}", "Levier", ["Tous doivent être en haut"])),
        overlay=False,
        drawn="rallume les lanternes",
    )
    items = squares(
        VIALS, lambda k: model(f"fiole_{word(f'f{k}')}", "Fiole", ["Celle qui devient rouge est la bonne"])
    )
    items["louche"] = {
        "slot": 31, "item": model("louche", "Verser l'eau de la source", ["L'eau réagit en 40 secondes :", "reviens la voir plus tard"]),
        "actions": send(CLICK + 20), "view-requirement": shown("m", "EQUALS_STRING", "0"),
    }  # fmt: skip
    window("fioles", 4, shelf, "analyse l'eau", items, overlay=False)

    # the map: for everybody what they have to do, for the impostor what they can break
    rooms = list(ROOMS)
    for kind, tone in (("carte", hexa), ("sabotage", "#ff7a7a")):
        items = {}
        for n, room in enumerate(rooms, 1):
            r, c = PLACES[room]
            says = {"name": f"<white><b>{BOARDS[room][0]}</b>"}
            if kind == "carte":
                items[f"salle_{n}"] = {
                    "slot": 9 * r + c,
                    "item": fenetres.unseen(says["name"], ["<gray>Rien à faire ici"]),
                }
                items[f"tache_{n}"] = {
                    "slot": 9 * r + c, "priority": 1, "view-requirement": shown(f"s{n}", "EQUALS_STRING", "1"),
                    "item": model("lieu_1", BOARDS[room][0], ["Tu as quelque chose à faire ici"]),
                }  # fmt: skip
            else:
                door = room != "pont"
                items[f"salle_{n}"] = {
                    "slot": 9 * r + c,
                    "item": model(
                        f"porte_{word('p')}",
                        f"Fermer : {BOARDS[room][0]}",
                        ["Ses portes restent closes dix secondes"],
                    )
                    if door
                    else fenetres.unseen(says["name"], ["<gray>Ce lieu n'a pas de porte"]),
                    **({"actions": leave + send(DOOR + n)} if door else {}),
                }
        if kind == "sabotage":
            for k, (value, key, name, does) in enumerate(SABOTAGES):
                items[f"sabotage_{k}"] = {
                    "slot": 37 + 2 * k,
                    "item": model(f"sab_{key}_{word('s')}", name, fenetres.lore(does))
                    | {"name": f"<#ff7a7a><b>{name}</b>"},
                    "actions": leave + send(value),
                }
        title = "carte du navire" if kind == "carte" else "saboter"

        def draw(text_, kind=kind):
            s = chart(text_)
            if kind == "carte":
                x, y = LEFT + 6, TOP + 4 * SLOT + 4
                s.d.ellipse((x, y, x + 8, y + 8), fill=(255, 255, 255, 255))
                s.d.ellipse((x + 1, y + 1, x + 7, y + 7), fill=(255, 70, 110, 255))
                x = s.write(x + 12, y + 1, "toi")
                im = icons()["lieu_1"].resize((10, 10), 0)
                s.im.alpha_composite(im, (x + 14, y - 1))
                s.write(x + 27, y + 1, "tes tâches")
            else:
                s.wells([(4, c) for c in (1, 3, 5, 7)], (214, 70, 70))
            return s.im

        window(kind, 5, draw, title, items, tone=tone)

    # the council, and the kimonos
    items = {}
    for k, (r, c) in enumerate(VOTERS, 1):
        name, _, col = COLOURS[k - 1]
        items[f"joueur_{k}"] = {
            "slot": 9 * r + c,
            "view-requirement": shown(f"j{k}"),
            "item": model(word(f"e{k}"), "")
            | {
                "name": f"<#{col:06x}><b>{word(f'j{k}')}</b>",
                "lore": [f"<gray>Kimono {name}", "", "<gray>Clique pour voter contre ce joueur"],
            },
            "sound": "UI_BUTTON_CLICK",
            "actions": leave + send(k),
        }
    items["rien"] = {
        "slot": 40, "item": model("blanc", "Voter blanc", ["Personne ne mérite l'exil"]),
        "sound": "UI_BUTTON_CLICK", "actions": leave + send(90),
    }  # fmt: skip
    window("vote", 5, council, "qui est l'imposteur ?", items, overlay=False)
    items = {}
    for k, (r, c) in enumerate(RACK, 1):
        name, _, col = COLOURS[k - 1]
        items[f"kimono_{k}"] = {
            "slot": 9 * r + c, "item": model(f"ninja_{k}", "") | {"name": f"<#{col:06x}><b>Kimono {name}</b>", "lore": ["<gray>Clique pour le porter"]},
            "sound": "UI_BUTTON_CLICK", "actions": leave + send(100 + k),
        }  # fmt: skip
    window("kimonos", 3, rack, "choisis ta couleur", items, overlay=False)
    return out


# ---------------------------------------------------------------------- the pictures shown over the whole screen
def files(light):
    """path -> picture or JSON, for the pack."""
    out, at = {}, "assets/minijeux"
    for name, im in icons().items():
        out[f"{at}/textures/item/im/{name}.png"] = im
        out[f"{at}/models/item/im/{name}.json"] = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"minijeux:item/im/{name}"},
        }
        out[f"{at}/items/im/{name}.json"] = {
            "model": {"type": "minecraft:model", "model": f"minijeux:item/im/{name}"}
        }
    out[f"{at}/items/im/vide.json"] = {"model": {"type": "minecraft:empty"}}
    providers = [{"type": "space", "advances": {c: n for n, c in STEP.items()}}]
    for k, (name, (im, up)) in enumerate(GLYPHS.items()):
        shared = "ici" if name.startswith("ici_") else name
        out[f"{at}/textures/font/im_{shared}.png"] = light(im)
        providers.append(
            {
                "type": "bitmap",
                "file": f"minijeux:font/im_{shared}.png",
                "height": im.height,
                "ascent": up,
                "chars": [chr(0xE200 + k)],
            }
        )
    out[f"{at}/font/epreuve.json"] = {"providers": providers}
    return out
