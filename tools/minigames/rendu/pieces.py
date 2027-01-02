"""The windows as an assembly of pieces: a ground, a banner, boards, icons, letters (ADR 0108).

The title of a window may hold as many letters of our font as we like, and a letter may be a picture as large as 256 pixels. Here
each window is a list of such letters, each one put where it belongs by spaces that go forwards and backwards. A new game only
brings its banner: all the rest is shared, and weighs the same for a hundred games.

Pictures have twice the pixels of the window (« texels »), which the scales 2, 4 and 6 of the game show as they are. Places are
pixels of the window, from its corner; the ground starts OVER above it, which every screen has: the game never makes a
window taller than the screen less 18 pixels.

Nothing of this is in the title itself, but keys of the language file of the pack: without the pack, each of them says nothing
and the plain title is read. What changes from one player to the next is a part of a key, given by the data pack.
"""

import json
import re
from copy import copy
from pathlib import Path

from rendu.alphabet import FINE
from rendu.hud import GL, ICONS, PAL

W, OVER, SLOT, TOP = 176, 9, 18, 17
FONT = "minijeux:hanami"
START = 8, 13  # of the title in every window: where its first letter starts, and the line it stands on
IMAGES = Path(__file__).resolve().parents[1] / "images"
MODELS = json.loads((Path(__file__).parent / "objets.json").read_text("utf-8"))
MARK = 7001  # the number that says to an ordinary item that it is one of ours
HIDDEN = 7002  # the same, for an item that the pack does not draw: the button under it is drawn already
# what stands on a drawn button for who has no pack: the name of its place, or how this name begins -> an ordinary item
SIGNS = {
    **{"retour": "arrow", "precedent": "arrow", "avant": "arrow", "suivant": "spectral_arrow", "apres": "spectral_arrow"},
    **{"accueil": "cherry_door", "onglet_accueil": "cherry_door", "quartier": "map", "carte": "map", "salle": "map"},
    **{"jouer": "emerald", "voir": "ender_eye", "regarder": "ender_eye", "hasard": "rabbit_foot", "autre": "rabbit_foot"},
    **{"mode": "lantern", "favori": "nether_star", "favoris": "nether_star", "recents": "writable_book", "joueurs": "name_tag"},
    **{"infos": "book", "regles": "book", "jeu": "book", "oui": "lime_dye", "non": "barrier", "tous": "book", "onglet": "gold_ingot"},
    **{f"{head}{family}": item for head in ("", "onglet_") for family, item in
       {"duel": "crossbow", "last": "tnt", "course": "feather", "secret": "soul_lantern", "craft": "brush"}.items()},
    **{"rouge": "red_dye", "bleu": "blue_dye", "vert": "lime_dye", "jaune": "yellow_dye", "succes": "gold_ingot", "recompenses": "cake"},
    **{"envoyer": "ender_pearl", "rappeler": "lead", "lancer": "blaze_powder", "arreter": "barrier", "annonce": "bell", "aller": "ender_eye", "expulser": "barrier"},
}
WEARS = ("gray_dye", "lime_dye", "nether_star")  # what is locked, unlocked, worn

NIGHT, DEEP, EDGE, LINE = (38, 27, 58), (30, 21, 47), (14, 9, 24), (150, 92, 176)
CARD_UP, CARD_LOW = (62, 44, 88), (48, 34, 70)
UP, SIDE, LOW = (232, 160, 226), (150, 90, 172), (170, 106, 182)
GLOW_UP, GLOW_LOW, GLOW = (116, 58, 134), (86, 44, 106), (255, 176, 234)
ROSE_UP, ROSE_LOW, ROSE_EDGE = (212, 92, 168), (160, 60, 128), (250, 186, 218)
GOLD, GOLD_DARK = (246, 190, 96), (150, 96, 74)
INK = (24, 14, 34)  # around what stands out
CELL, GRID, QUIET = (34, 24, 54), (74, 48, 104), (46, 33, 68)
WHITE, PINK = None, "#f08cc4"  # of a text; None leaves the pictures as they are
INVENTORY = "\u00a7dInventaire"  # the game writes it in dark grey, which a colour of the text itself replaces

mix = lambda a, b, t: tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def blank(w, h):
    from PIL import Image

    return Image.new("RGBA", (w, h))


def box(im, x, y, w, h, col):
    im.paste((*col, 255), (x, y, x + w, y + h))


# ---------------------------------------------------------------------- the pictures, in texels
def board(w, h, up=CARD_UP, low=CARD_LOW, top=UP, side=SIDE, bottom=LOW, glow=None):
    """A button: w and h in pixels of the window. Its corners are cut, with a small square of light in each."""
    w, h, out = 2 * w, 2 * h, 4 if glow else 0
    im = blank(w + 2 * out, h + 2 * out)
    px = lambda x, y, col, a=255: im.putpixel((x + out, y + out), (*col, a))
    cut = 6
    inside = lambda x, y: min(x, w - 1 - x) + min(y, h - 1 - y) >= cut or (min(x, w - 1 - x) >= 2 and min(y, h - 1 - y) >= 2)
    for y in range(h):
        for x in range(w):
            if not inside(x, y):
                continue
            a, b = min(x, w - 1 - x), min(y, h - 1 - y)
            col = mix(up, low, y / (h - 1))
            if b < 2:
                col = top if y < 2 else bottom
            elif a < 2:
                col = mix(side, bottom, y / h * 0.5)
            elif a < 4 and b < 4 or (a < 4 and b < cut) or (b < 4 and a < cut):
                col = top if y < h / 2 else bottom
            elif b == 2 or a == 2:
                col = mix(col, EDGE, 0.3)
            px(x, y, col)
    if glow:  # a halo that fades
        solid = im.getchannel("A").copy()
        for ring, alpha in ((1, 150), (2, 90), (3, 50), (4, 22)):
            from PIL import ImageFilter

            near = solid.filter(ImageFilter.MaxFilter(2 * ring + 1))
            for y in range(im.height):
                for x in range(im.width):
                    if near.getpixel((x, y)) and not im.getpixel((x, y))[3]:
                        im.putpixel((x, y), (*glow, alpha))
    return im


def rose(w, h):
    """The large pink button: between two branches of cherry, if it has room for them, or only with its corners of gold."""
    w, h = 2 * w, 2 * h
    im = blank(w, h)
    for y in range(h):
        box(im, 4, y, w - 8, 1, mix(ROSE_UP, ROSE_LOW, y / (h - 1)))
    box(im, 8, 0, w - 16, 2, ROSE_EDGE)
    box(im, 8, h - 2, w - 16, 2, mix(ROSE_EDGE, ROSE_UP, 0.45))
    long, fade = (52, 14) if w > 240 else (20, 8)  # what is seen of a branch, and where it melts into the middle
    for name, mirrored in (("rose_gauche", False), ("rose_droite", True)):
        art = image(f"icones/{name}")
        if h > art.height + 8:  # a high button has them below too
            both = blank(art.width, h)
            both.paste(art.transpose(1), (0, h - art.height))
            both.paste(art.crop((0, 0, art.width, h // 2)), (0, 0))
            art = both
        for y in range(min(art.height, h)):
            for k in range(long):  # from the end of the button inwards
                x = w - 1 - k if mirrored else k
                if k + min(y, h - 1 - y) < 4:
                    im.putpixel((x, y), (0, 0, 0, 0))
                    continue
                col, under = art.getpixel((art.width - 1 - k if mirrored else k, y))[:3], im.getpixel((x, y))
                im.putpixel((x, y), (*(mix(under[:3], col, min(1, (long - k) / fade)) if under[3] else col), 255))
    return im


def image(name):
    """A picture of the folder images/, or the file that a path names."""
    from PIL import Image

    with Image.open(name if isinstance(name, Path) else IMAGES / f"{name}.png") as im:
        return im.convert("RGBA")


def doubled(grid):
    """Twice as large, its slopes kept smooth: what most old games do to their pictures (EPX)."""
    h, w = len(grid), len(grid[0])
    at = lambda x, y: grid[y][x] if 0 <= x < w and 0 <= y < h else None
    out = [[None] * (2 * w) for _ in range(2 * h)]
    for y in range(h):
        for x in range(w):
            p, a, b, c, d = at(x, y), at(x, y - 1), at(x + 1, y), at(x - 1, y), at(x, y + 1)
            out[2 * y][2 * x] = a if c == a and c != d and a != b else p
            out[2 * y][2 * x + 1] = b if a == b and a != c and b != d else p
            out[2 * y + 1][2 * x] = c if d == c and d != b and c != a else p
            out[2 * y + 1][2 * x + 1] = d if b == d and b != a and d != c else p
    return out


def relief(name, times=2):
    """A picture of the pills (hud.py), twice as large or four times, lit from above and with an edge around it: what a game
    has for an icon until it brings its own."""
    grid = [[None if c == "." else PAL[c] for c in line] for line in ICONS[name].split(" ")]
    for _ in range(times):
        grid = doubled(grid)
    h, w = len(grid), len(grid[0])
    at = lambda x, y: grid[y][x] if 0 <= x < w and 0 <= y < h else None
    im = blank(w + 4, h + 4)
    for y in range(-2, h + 2):
        for x in range(-2, w + 2):
            col = at(x, y)
            if col is None:
                if any(at(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                    im.putpixel((x + 2, y + 2), (*INK, 255))
                continue
            if at(x, y - 1) != col or at(x - 1, y) != col:
                col = mix(col, (255, 255, 255), 0.38)
            elif at(x, y + 1) != col or at(x + 1, y) != col:
                col = mix(col, (40, 16, 60), 0.38)
            else:
                col = mix(mix(col, (255, 255, 255), 0.12), (40, 16, 60), 0.16 * y / h)
            im.putpixel((x + 2, y + 2), (*col, 255))
    return im


def dyed(art, col):
    """The same picture in another colour: its lights and its shadows stay."""
    im = art.copy()
    for y in range(im.height):
        for x in range(im.width):
            *was, alpha = im.getpixel((x, y))
            if alpha and tuple(was) != INK:
                light = (was[0] * 3 + was[1] * 6 + was[2]) / 2550
                shade = mix(INK, col, light / 0.72) if light < 0.72 else mix(col, (255, 255, 255), (light - 0.72) / 0.4)
                im.putpixel((x, y), (*shade, alpha))
    return im


def pale(art):
    """The same picture, put out: what one does not have yet."""
    return tinted(art.convert("L").point(lambda v: 40 + v // 3), art.getchannel("A"))


def edged(art, col=LINE):
    """A dark picture with a thin edge around it, to stand on a dark board."""
    im = blank(art.width + 2, art.height + 2)
    im.paste(art, (1, 1))
    solid = {(x, y) for y in range(art.height) for x in range(art.width) if art.getpixel((x, y))[3] > 127}
    for x, y in solid:
        for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (x + a, y + b) not in solid:
                im.putpixel((x + a + 1, y + b + 1), (*col, 255))
    return im


def tinted(grey, alpha):
    """A picture in shades of our mauve."""
    from PIL import Image

    return Image.merge("RGBA", [grey.point(lambda v, k=k: min(255, round(v * k))) for k in (1.1, 0.85, 1.3)] + [alpha])


def veil(w, h):
    """A shade that melts to the right, between a picture and the words over it."""
    im = blank(2 * w, 2 * h)
    for x in range(2 * w):
        alpha = round(170 * min(1, (2 * w - x) / 40) * min(1, (x + 1) / 24))
        for y in range(2 * h):
            im.putpixel((x, y), (*DEEP, round(alpha * min(1, (min(y, 2 * h - 1 - y) + 1) / 6))))
    return im


def rule(w):
    """A thread of gold with a diamond in its middle, that fades at both ends."""
    w *= 2
    im, middle = blank(w, 10), w // 2
    for x in range(w):
        alpha = round(255 * min(1, min(x + 1, w - x) / (w * 0.3)))
        im.putpixel((x, 4), (*GOLD, alpha))
        im.putpixel((x, 5), (*GOLD_DARK, alpha))
    _diamond(im, middle, 5)
    return im


def _diamond(im, x, y):
    for j in range(-5, 5):
        for k in range(-5, 5):
            far = abs(j + 0.5) + abs(k + 0.5)
            if far <= 5:
                im.putpixel((x + k, y + j), (*(GOLD if 2 < far else DEEP), 255))


def rail(h):
    """The same, upright: between the tabs and what they open."""
    h *= 2
    im = blank(10, h)
    for y in range(4, h - 4):
        col = mix(GOLD, GOLD_DARK, abs(y - h / 2) / h * 1.2)
        im.putpixel((4, y), (*col, 255))
        im.putpixel((5, y), (*mix(col, EDGE, 0.35), 255))
    _diamond(im, 5, 5)
    _diamond(im, 5, h - 5)
    return im


def arrow(right):
    """To the page before, or after."""
    im = board(16, 16)
    for k in range(5):
        x = 18 - 2 * k if right else 10 + 2 * k
        for y in (14 - 2 * k, 16 + 2 * k):
            box(im, x, y, 4, 2, (255, 214, 236))
    return im


def panel(w, h):
    """What only tells something: flat, with a thin edge, so that nobody takes it for a button."""
    w, h = 2 * w, 2 * h
    im = blank(w, h)
    box(im, 2, 0, w - 4, h, mix(GRID, LINE, 0.25))
    box(im, 0, 2, w, h - 4, mix(GRID, LINE, 0.25))
    box(im, 2, 2, w - 4, h - 4, mix(DEEP, CELL, 0.4))
    for x in (4, w - 8):
        for y in (4, h - 8):
            for a, b in ((1, 0), (0, 1), (2, 1), (1, 2), (1, 1)):
                im.putpixel((x + a, y + b), (*(GOLD if a == b == 1 else GOLD_DARK), 255))
    return im


# the edge of a place for an item, the light inside it
CELLS = {
    "calme": (mix(GRID, LINE, 0.35), CELL),
    "ferme": (mix(GRID, EDGE, 0.2), mix(CELL, EDGE, 0.35)),
    "libre": ((206, 122, 184), (58, 36, 78)),
    "porte": (GOLD, (84, 52, 74)),
}


def cell(look="calme"):
    """The place of an item, over its whole slot."""
    edge, inside = CELLS[look]
    im = blank(36, 36)
    box(im, 2, 0, 32, 36, edge)
    box(im, 0, 2, 36, 32, edge)
    for y in range(2, 34):
        box(im, 2, y, 32, 1, mix(mix(inside, EDGE, 0.35), inside, min(1, (y - 2) / 10)))
    box(im, 2, 32, 32, 2, mix(edge, inside, 0.45))
    return im


def segment(w, lit):
    """A piece of the bar of a progress, 7 pixels high: they touch each other."""
    im = blank(2 * w, 14)
    box(im, 0, 0, 2 * w, 14, mix(GRID, LINE, 0.6))
    for y in range(2, 12):
        box(im, 0, y, 2 * w, 1, mix(GOLD, (206, 110, 120), (y - 2) / 9) if lit else mix(EDGE, CELL, y / 14))
    return im


def thread(lit):
    """A pixel of the thin bar at the foot of a pink button."""
    im = blank(2, 6)
    for y in range(6):
        box(im, 0, y, 2, 1, mix((255, 226, 150), GOLD, y / 5) if lit else mix(ROSE_LOW, EDGE, 0.55))
    return im


def door(art):
    """A small button with only a picture, no larger than it."""
    im = board(16, 16, CARD_UP, CARD_LOW)
    if max(art.size) > 28:
        art = art.resize([round(28 * side / max(art.size)) for side in art.size], 0)
    im.alpha_composite(art, ((im.width - art.width) // 2, (im.height - art.height) // 2))
    return im


def highlight():
    """Around the slot under the mouse, 24 pixels wide: thin corners of light, where the game puts a white square that
    hides the words."""
    back, front = blank(48, 48), blank(48, 48)
    box(back, 7, 7, 34, 34, (255, 190, 226))
    back.putalpha(back.getchannel("A").point(lambda v: 26 if v else 0))
    for k in range(9):
        for near in (6, 7):
            for a, b in ((6 + k, near), (near, 6 + k)):
                for x in (a, 47 - a):
                    for y in (b, 47 - b):
                        front.putpixel((x, y), (255, 214, 236, 235 if near == 6 else 120))
    return back, front


def tab(art, active=False):
    """A tab of the column on the left."""
    im = (
        board(16, 16, (236, 130, 196), (190, 84, 156), (255, 214, 232), (255, 190, 214), (255, 196, 196), glow=GLOW)
        if active
        else board(16, 16, QUIET, DEEP, GRID, GRID, mix(GRID, DEEP, 0.3))
    )
    im.alpha_composite(art, ((im.width - art.width) // 2, (im.height - art.height) // 2))
    return im


tall = lambda rows: 114 + SLOT * rows


def ground(rows):
    """What every window stands on: the night, its frame, a quiet inventory. rows: of slots, over the inventory."""
    high = tall(rows)
    h = 2 * (high + OVER)
    im = blank(2 * W, h + 2)
    at = lambda y: 2 * (y + OVER)
    for y in range(h):
        box(im, 0, y, 2 * W, 1, mix(NIGHT, DEEP, min(1, y / (h * 0.6))))
    for k, col in enumerate((EDGE, EDGE, LINE, mix(LINE, UP, 0.5), mix(EDGE, LINE, 0.25))):
        for x0, y0, x1, y1 in ((k, k, 2 * W - k, k + 1), (k, h - 1 - k, 2 * W - k, h - k), (k, k, k + 1, h - k), (2 * W - 1 - k, k, 2 * W - k, h - k)):
            im.paste((*col, 255), (x0, y0, x1, y1))
    for a in range(6):  # its corners are cut too
        for b in range(6):
            far = a + b
            col = (0, 0, 0, 0) if far < 4 else (*EDGE, 255) if far < 6 else (*LINE, 255) if far < 8 else None
            if col:
                for x in (a, 2 * W - 1 - a):
                    for y in (b, h - 1 - b):
                        im.putpixel((x, y), col)
    floor = at(TOP + SLOT * rows) + 2
    for x in range(6, 2 * W - 6):
        im.putpixel((x, floor), (*LINE, 255))
        im.putpixel((x, floor + 1), (*mix(LINE, EDGE, 0.6), 255))
    for row in range(4):
        y = at(high - 83 + SLOT * row + (4 if row == 3 else 0))
        for column in range(9):
            x = 2 * (7 + SLOT * column)
            box(im, x, y, 36, 36, GRID)
            box(im, x + 2, y + 2, 32, 32, CELL)
            box(im, x + 2, y + 2, 32, 1, mix(CELL, EDGE, 0.5))
    return im


def banner(art):
    """The picture over a window, in its frame: it stops where the first row starts."""
    assert art.size == (344, 46), f"{art.size}: a banner is 344 by 46"
    im = blank(344, 50)
    im.paste(art, (0, 0))
    box(im, 0, 46, 344, 2, LINE)
    box(im, 0, 48, 344, 2, mix(LINE, EDGE, 0.65))
    for x in (0, 343):  # the corners of the window go first
        for y in range(2):
            for k in range(2 - y):
                im.putpixel((abs(x - k), y), (0, 0, 0, 0))
    return im


# ---------------------------------------------------------------------- the letters
CAPITALS = {c: [line.replace("1", "#") for line in GL[c]] for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZÉ0123456789'-!"}
TITLES = {c: ["." * len(rows[0])] * 2 + list(rows) for c, rows in FINE.items()}
TITLES |= {c: [*FINE[c][:2], *FINE[under]] for c, under in zip("ÉÈÊÀÂÔÛÙÎ", "EEEAAOUUI")}
# an accent stands over the letter, where the others have nothing
CAPITALS = {c: ["." * len(rows[0])] * 2 + rows for c, rows in CAPITALS.items()}
CAPITALS |= {c: [*above, *CAPITALS[under][2:]] for c, under, above in (("É", "E", ("...#.", "..#..")), ("È", "E", (".#...", "..#..")), ("Ê", "E", ("..#..", ".#.#.")), ("À", "A", (".#...", "..#..")), ("Â", "A", ("..#..", ".#.#.")))}


def _plain(rows):
    """A letter as it is, its shadow under it: white, for the colour of the text."""
    im = blank(2 * len(rows[0]), 2 * len(rows) + 2)
    for down, col in ((2, (64, 64, 70)), (0, (255, 255, 255))):
        for y, line in enumerate(rows):
            for x, bit in enumerate(line):
                if bit == "#":
                    box(im, 2 * x, 2 * y + down, 2, 2, col)
    return im


def _cast(rows, size, bold):
    """A letter of light wood: from cream to gold, with a dark edge."""
    w, h = size * len(rows[0]) + bold, size * len(rows)
    solid = {
        (size * x + a, size * y + b)
        for y, line in enumerate(rows)
        for x, bit in enumerate(line)
        if bit == "#"
        for a in range(size + bold)
        for b in range(size)
    }
    im = blank(w + 2, h + 3)
    for x, y in solid:
        for a, b in ((0, 1), (1, 0), (1, 1), (1, 2), (2, 1), (1, 3), (2, 2), (0, 2), (2, 3)):
            if (x + a - 1, y + b - 1) not in solid:
                im.putpixel((x + a, y + b), (52, 30, 46, 255))
    for x, y in solid:
        col = mix((255, 250, 232), (244, 206, 156), (y / h) ** 1.5)
        if (x, y + 1) not in solid:
            col = (206, 148, 108)
        im.putpixel((x + 1, y + 1), (*col, 255))
    return im


# name -> its letters, how one is drawn, how much closer the next one comes, how wide a space is, what is left over it for an
# accent (pixels)
ALPHABETS = {
    "texte": (TITLES, _plain, 0, 3, 2),
    "titre": (TITLES, lambda rows: _cast(rows, 2, 1), 1, 4, 2),
    "grand": (CAPITALS, lambda rows: _cast(rows, 3, 1), 1, 5, 3),
}


def sheet_of(alphabet):
    """All its letters in one picture: (picture, width and height of a cell in texels, letters in a row)."""
    shapes, draw, *_ = ALPHABETS[alphabet]
    drawn = [draw(rows) for rows in shapes.values()]
    w, h = (max(getattr(im, side) for im in drawn) for side in ("width", "height"))
    w, h = w + w % 2, max(h + h % 2, 2 * (START[1] + OVER))  # high enough to stand anywhere: see « _add »
    across = 256 // w
    im = blank(w * across, h * -(-len(drawn) // across))
    for k, one in enumerate(drawn):
        im.paste(one, (w * (k % across), h * (k // across)))
    return im, w, h, across


def _wide(im):
    """What the game adds to the place of a letter: as far as its last column that shows, half a texel rounded up, and one."""
    return int(0.5 + im.getbbox()[2] / 2) + 1


class Font:
    """Every piece that is used, its letter and the keys that say it."""

    def __init__(self):
        self.pictures, self.providers, self.lang, self.next = {}, [], {}, 0xE000
        self.lines = {}  # the height of a line for what players type -> its font (« typed »)
        self.letters, self.sheets, self.widths = {}, {}, {}
        self.spaces = {}
        self.faults = []  # the texts that do not hold on their board: the build tells them all, then stops
        for k in range(9):
            for sign in (1, -1):
                self.spaces[sign * 2**k] = self._new()

    def _new(self, many=1):
        if self.next <= 0xF8FF < self.next + many:
            self.next = 0x4E00  # the private letters are all taken: those of Chinese, which nobody types in this font
        first = self.next
        self.next += many
        assert not 0x9FFF < self.next < 0xE000, "no letter is left in this font"
        return chr(first)

    def move(self, by):
        """Spaces that go so many pixels further, or back."""
        out, sign = "", 1 if by > 0 else -1
        for k in reversed(range(9)):
            while abs(by) >= 2**k:
                out += self.spaces[sign * 2**k]
                by -= sign * 2**k
        return out

    def _add(self, file, height, y, chars):
        ascent = START[1] - y
        assert ascent <= height, f"{file} at {y}: the game refuses what is wholly above its line"
        one = {"type": "bitmap", "file": f"minijeux:font/h/{file}.png", "height": height, "ascent": ascent, "chars": chars}
        self.providers.append(one)
        return one

    def picture(self, name, draw, y):
        """(letters, how far they go) of a picture whose top is at y. Larger than 256 texels, it is cut."""
        if name not in self.pictures:
            im = draw()
            full = blank(im.width + im.width % 2, im.height + im.height % 2)
            full.paste(im, (0, 0))
            self.pictures[name] = full
        if (name, y) not in self.letters:
            im, out, gone = self.pictures[name], "", 0
            columns, rows = (-(-side // 256) for side in im.size)
            w, h = (2 * -(-side // (2 * n)) for side, n in zip(im.size, (columns, rows)))
            for r in range(rows):
                for c in range(columns):
                    part = im.crop((c * w, r * h, min(im.width, (c + 1) * w), min(im.height, (r + 1) * h)))
                    file = name if rows * columns == 1 else f"{name}_{r}{c}"
                    char = self._new()
                    self._add(file, part.height // 2, y + r * h // 2, [char])
                    self.sheets[file] = part
                    out += self.move(c * w // 2 - gone) + char
                    gone = c * w // 2 + _wide(part)
            self.letters[name, y] = out, gone
        return self.letters[name, y]

    def typed(self, y):
        """The font of a line whose top is at y, for a text that is only known when the window opens: its letters are the
        ordinary ones. Nothing can follow it, for nobody knows where it ends."""
        if y not in self.lines:
            self.written("", y)
            h, across = self.widths["texte", "cell"]
            chars = "".join(ALPHABETS["texte"][0])
            line = chars.ljust(across * -(-len(chars) // across), "\0")
            sheet = {"type": "bitmap", "file": "minijeux:font/h/texte.png", "height": h // 2, "ascent": START[1] - y + ALPHABETS["texte"][4]}
            space = {"type": "space", "advances": {" ": ALPHABETS["texte"][3], "\u00a0": ALPHABETS["texte"][3]}}
            self.lines[y] = [space, sheet | {"chars": [line[k : k + across] for k in range(0, len(line), across)]}]
        return f"minijeux:ligne_{y + OVER}"

    def wide(self, text, alphabet="texte"):
        if alphabet not in self.widths:
            shapes, draw, closer, space, _ = ALPHABETS[alphabet]
            self.widths[alphabet] = {c: _wide(draw(rows)) - closer for c, rows in shapes.items()} | {" ": space}
        unknown = set(text) - set(self.widths[alphabet])
        assert not unknown, f"« {text} »: the letters « {alphabet} » have no {unknown}"
        return sum(self.widths[alphabet][c] for c in text) - 1

    def written(self, text, y, alphabet="texte"):
        """(letters, how far they go) of a text whose top is at y."""
        if (alphabet, y) not in self.letters:
            if alphabet not in self.sheets:
                im, w, h, across = sheet_of(alphabet)
                self.sheets[alphabet] = im
                self.widths[alphabet, "cell"] = h, across
            h, across = self.widths[alphabet, "cell"]
            chars = ALPHABETS[alphabet][0]
            first = ord(self._new(len(chars)))
            line = "".join(chr(first + k) for k in range(len(chars))).ljust(across * -(-len(chars) // across), "\0")
            self._add(alphabet, h // 2, y - ALPHABETS[alphabet][4], [line[k : k + across] for k in range(0, len(line), across)])
            self.letters[alphabet, y] = {c: chr(first + k) for k, c in enumerate(chars)}
        letters, (_, _, closer, space, _) = self.letters[alphabet, y], ALPHABETS[alphabet]
        out = "".join(self.move(space) if c == " " else letters[c] + self.move(-closer) for c in text)
        return out, self.wide(text, alphabet) + 1

    def key(self, name, text):
        """A key of the language file."""
        assert self.lang.setdefault(name, text) == text, name
        return name

    def files(self, light):
        """path -> picture or JSON."""
        out = {f"assets/minijeux/textures/font/h/{name}.png": light(im) for name, im in self.sheets.items()}
        space = {"type": "space", "advances": {char: by for by, char in self.spaces.items()}}
        out["assets/minijeux/font/hanami.json"] = {"providers": [space, *self.providers]}
        out["assets/minijeux/lang/en_us.json"] = dict(self.lang)  # the game reads it for every language
        for lang in ("en_us", "fr_fr", "fr_ca"):
            out[f"assets/minecraft/lang/{lang}.json"] = {"container.inventory": INVENTORY}
        for y, providers in self.lines.items():
            out[f"assets/minijeux/font/ligne_{y + OVER}.json"] = {"providers": providers}
        for name, im in zip(("back", "front"), highlight()):
            path = f"assets/minecraft/textures/gui/sprites/container/slot_highlight_{name}.png"
            out[path], out[path + ".mcmeta"] = light(im), {"gui": {"scaling": {"type": "stretch"}}}
        return out | models()


class Title:
    """The title of a window, piece after piece. plain: what is read without the pack."""

    def __init__(self, font, name, plain):
        self.font, self.name, self.x, self.runs, self.plain = font, name, START[0], [], plain

    def _say(self, text, colour):
        if self.runs and self.runs[-1][0] == colour and isinstance(self.runs[-1][1], list):
            self.runs[-1][1].append(text)
        else:
            self.runs.append((colour, [text]))

    def put(self, name, draw, x, y):
        letters, far = self.font.picture(name, draw, y)
        self._say(self.font.move(x - self.x) + letters, None)
        self.x = x + far

    def text(self, text, x, y, colour=WHITE, alphabet="texte"):
        letters, far = self.font.written(text, y, alphabet)
        self._say(self.font.move(x - self.x) + letters, colour if alphabet == "texte" else None)
        self.x = x + far
        return self.x

    def centred(self, text, x, wide, y, colour=WHITE, alphabet="texte"):
        """In the middle of so many pixels from x."""
        return self.text(text, x + (wide - self.font.wide(text, alphabet)) // 2, y, colour, alphabet)

    def part(self, x, draw):
        """(letters, how far) of what draw(title) puts from x on, in one colour: an option of a choice."""
        other = copy(self)
        other.runs, other.x = [], x
        draw(other)
        assert len(other.runs) <= 1, "what changes has one colour"
        return ("".join(other.runs[0][1]), other.x - x) if other.runs else ("", 0)

    def choice(self, key, x, options, colour=None):
        """A place whose content changes: « @x » in its key is the argument x of the window; options: its value -> (letters, how far),
        or its values if the key has several. Each of them comes back to where it started, so that what follows never moves."""
        self._say(self.font.move(x - self.x), colour)
        self.x = x
        for value, (letters, far) in options.items():
            values = iter(value if isinstance(value, tuple) else (value,))
            self.font.key(re.sub(r"@\w+", lambda _: str(next(values)), key), letters + (self.font.move(-far) if far else "") if letters else "")
        self.runs.append((colour, key))

    def typed(self, value, x, y, colour=WHITE):
        """A text given when the window opens (value: a %placeholder%), the last thing of a window."""
        lead = self.font.move(x - self.x)
        self.runs.append((colour, (lead, f"<font:{self.font.typed(y)}>{value}</font>")))

    def raw(self, value, font):
        """Letters of another font, given when the window opens, that come back by themselves to where the title starts."""
        self.runs.append((WHITE, (self.font.move(START[0] - self.x), f"<font:{font}>{value}</font>")))
        self.x = START[0]

    def number(self, value, size, end, y, colour=WHITE):
        """A number given when the window opens, whose last digit stands before « end ». size: the argument that says how many
        digits it has, which are all as wide."""
        self.choice(f"h.recul.@{size}", end, {n: (self.font.move(-5 * n), 0) for n in range(1, 6)})
        self.typed(value, end, y, colour)

    def written(self):
        """How zMenu reads it."""
        out = ""
        for k, (colour, run) in enumerate(self.runs):
            if isinstance(run, tuple):  # what is typed is given to the key: without the pack, neither is seen
                key = self.font.key(f"h.{self.name}.{k}", f"{run[0]}%1$s")
                out += f"<{colour or 'white'}><lang_or:{key}:'':'{run[1]}'/></{colour or 'white'}>"
                continue
            if isinstance(run, list):
                key = self.font.key(f"h.{self.name}.{k}", "".join(run))
            else:
                key = re.sub(r"@(\w+)", r"%zmenu_argument_\1%", run)
            out += f"<{colour or 'white'}><lang_or:{key}:''/></{colour or 'white'}>"  # closed: else each holds the next ones
        plain, words = self.font.key("h.titre", ""), self.plain.replace("'", "’")  # an apostrophe would end it
        return f"<font:{FONT}>{out}</font><#5a2f6b><lang_or:{plain}:'{words}'/>"


# ---------------------------------------------------------------------- the items that stand on the boards
def unseen(name, lines, **more):
    """Over a drawn button: only its text shows; without the pack, a pane of glass."""
    return {"material": "GRAY_STAINED_GLASS_PANE", "model-id": MARK, "name": name, "lore": lines, **more}


def signed(item, sign):
    """The same, for who has no pack: an ordinary item says what the button does."""
    return {**item, "material": sign.upper(), "model-id": HIDDEN} if sign and item.get("material") == "GRAY_STAINED_GLASS_PANE" else item


def _ours(usual, small=None):
    """An ordinary item: smaller with our first number, if it is an icon; nothing with the second one; else as the game has it:
    the client takes the last threshold that a number reaches, so a third one gives the numbers after ours back to whoever uses them."""
    nothing = {"type": "minecraft:empty"}
    entries = [*([{"threshold": MARK, "model": small}] if small else []), {"threshold": HIDDEN, "model": nothing}, {"threshold": HIDDEN + 1, "model": usual}]
    return {"model": {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "entries": entries, "fallback": usual}}


def models(scale=0.8125, right=1.5):
    """The ordinary items, which our number makes smaller, or makes vanish."""
    flat = lambda item: {"type": "minecraft:model", "model": f"minecraft:item/{item}"}
    pane = "gray_stained_glass_pane"
    out = {f"assets/minecraft/items/{pane}.json": _ours(flat(pane), {"type": "minecraft:empty"})}
    for item in sorted({*SIGNS.values(), *WEARS} - set(MODELS)):  # all of them are flat in the game too
        out[f"assets/minecraft/items/{item}.json"] = _ours(flat(item))

    def small(what):
        if isinstance(what, dict):
            return {k: f"minijeux:carte/{v.rsplit('/', 1)[1]}" if k in ("model", "base") and isinstance(v, str) else small(v) for k, v in what.items()}
        return [small(one) for one in what] if isinstance(what, list) else what

    for item, told in MODELS.items():
        for name, gui in told["gui"].items():
            x, y, z = gui["translation"]
            out[f"assets/minijeux/models/carte/{name.rsplit('/', 1)[1]}.json"] = {
                "parent": name,
                "display": {"gui": {"rotation": gui["rotation"], "translation": [round(x * scale + right, 3), round(y * scale, 3), z], "scale": [round(s * scale, 4) for s in gui["scale"]]}},
            }
        out[f"assets/minecraft/items/{item}.json"] = _ours(told["model"], small(told["model"]))
    return out
