"""The sheets of the catalogue: the home of the compass, the page of a family of games, a game drawn by chance (ADR 0107).

All of them have the same skeleton: the first column holds the tabs, the last row turns the pages and leads back. The home
changes from one player to the next and a background is a picture: each of its sections is a strip of its own, a letter of
the same font laid over the night, on the row where the data pack wants it.
"""

import math
import re

from rendu import fenetres
from rendu.fenetres import INK, LEFT, NIGHT, PALE, PINK, SLOT, SNOW, TOP, W, Sheet, mix

ROWS = 6
TABS = 1  # columns
ACROSS, DOWN = 2, 4  # the cards of a page
PER_PAGE = ACROSS * DOWN
WIDE = 4  # columns of a card: its item, then its name
SECTIONS, CELLS, LABEL = 5, 5, 3  # rows of the home that hold a section, its squares, the columns of its name
BACK, BEFORE, AFTER, CHANCE = ((5, 1), 3), ((5, 4), 1), ((5, 5), 1), ((5, 6), 3)
PURPLE, GREEN, YELLOW = (190, 134, 255), (110, 206, 122), (255, 214, 92)
HOME = (255, 158, 207)
NAME = SLOT * (WIDE - 1) - 3  # pixels for the name of a game
# The sections of the home: (what is written, picture, colour)
STRIPS = {
    "moment": (("En ce", "moment"), (143, 224, 143)),
    "joueurs": (("Joueurs", "connectés"), (126, 184, 255)),
    "favoris": (("Favoris",), (255, 214, 92)),
    "recents": (("Récents",), (190, 134, 255)),
    "decouvre": (("Découvrir",), (255, 158, 207)),
}
MORE = ("moment", "favoris")  # those that may go on over a second row
BANDS = [*STRIPS, *(f"{name}_suite" for name in MORE)]
FIRST = 0xF000  # the letters of the strips, far from those of the backgrounds
NONE, OVER = "\uf813", "\uf814"  # nothing; back from the end of a strip to its start
CORNER, TEXT = "\uf815", "\uf816"  # from the end of a background back to its corner, then to where the title is written


def card(k):
    """Where the k-th game of a page stands: its first square."""
    return 1 + k // ACROSS, TABS + WIDE * (k % ACROSS)


def cell(row, k):
    """The k-th square of a section."""
    return row, TABS + LABEL + k


def lines(sheet, name):
    """The name of a game on one line, or on two when it is too long for its card: cut at a space, a hyphen, an apostrophe."""
    if sheet.wide(name) <= NAME:
        return [name]
    cuts = [(name[: m.end()].strip(), name[m.end() :]) for m in re.finditer("[ '-]", name)]
    fits = [cut for cut in cuts if max(map(sheet.wide, cut)) <= NAME]
    assert fits, f"« {name} » is too long for its card: give its sheet a « short » name"
    return list(min(fits, key=lambda cut: max(map(sheet.wide, cut))))


def tabs(s, families, active):
    """The home, then a tab for each family. families: (icon, colour); active: the one that is open, 0 for the home."""
    for k, (icon, col) in enumerate([("pagode", HOME), *families]):
        x, y = s.square(k, 0)
        x, here = x - 4, k == active
        w = SLOT + 3 + (2 if here else 0)
        s.box(x, y + 1, w, SLOT - 2, mix(col, INK, 0.34 if here else 0.74))
        s.box(x, y + 1, w, 1, mix(col, INK, 0.05 if here else 0.5))
        s.box(x, y + SLOT - 2, w, 1, mix(col, INK, 0.6 if here else 0.86))
        s.box(x, y + 1, 2, SLOT - 2, col if here else mix(col, INK, 0.3))
        if not here:
            s.box(x + w - 1, y + 2, 1, SLOT - 4, mix(col, INK, 0.5))
        s.picture(x + 6, y + 5, icon)


def foot(s, back=True, before=False, after=False):
    """The last row."""
    if back:
        s.button(*BACK, 1, PURPLE, "torii", "Retour")
    for there, (at, columns), right in ((before, BEFORE, False), (after, AFTER, True)):
        if there:
            s.arrow(at, columns, right)
    s.button(*CHANCE, 1, GREEN, "de", "Hasard")


def page(title, families, active, games, icon, col, number=1, count=1):
    """The games of a family: a card for each, with its item and its name. games: (name, colour)."""
    s = Sheet(ROWS, title, seed=20 + active)
    middle = (s.square(0, TABS)[0] + W - 8) // 2
    s.moon(middle, TOP + 8, 8, mix(col, NIGHT, 0.5), mix(col, NIGHT, 0.6))
    left = s.square(0, TABS)[0] + 1
    s.skyline(TOP + SLOT - 3, 5 + active, x0=left, x1=middle - 15)
    s.skyline(TOP + SLOT - 3, 8 + active, x0=middle + 15, x1=W - 8)
    s.box(left, TOP + SLOT - 2, W - 8 - left, 1, (20, 12, 36))
    s.picture(middle - 4, TOP + 4, icon)
    for x in (left + 8, W - 17):
        s.lantern(x, TOP - 1, rope=2)
    if count > 1:
        text = f"{number}/{count}"
        s.write(middle - 14 - s.wide(text), TOP + 5, text, PALE)
    for k, (name, own) in enumerate(games):
        at = card(k)
        x, y = s.square(*at)
        s.plate(x + SLOT, y + 1, SLOT * (WIDE - 1) - 1, SLOT - 2, own)
        s.well(x, y, own)
        words = lines(s, name)
        top = y + 6 if len(words) == 1 else y + 2
        for j, text in enumerate(words):
            s.write(x + SLOT + (4 if s.wide(text) < NAME - 2 else 2), top + 8 * j, text, SNOW)
    for k in range(len(games), PER_PAGE):  # a garden in what is left
        x, y = s.square(*card(k))
        s.petals(5, x + 4, y + 3, x + SLOT * WIDE - 6, y + SLOT - 3)
    tabs(s, families, active)
    foot(s, True, number > 1, number < count)
    return s.im


def home(title, families):
    """Behind the sections: the garden at night, seen whole when there is little to say."""
    s = Sheet(ROWS, title, seed=1)
    left, right = s.square(0, TABS)[0] + 1, W - 8
    middle, ground = (left + right) // 2, TOP + 5 * SLOT - 6
    s.moon(middle, ground - 34, 20, mix(PINK, NIGHT, 0.5), mix(PINK, NIGHT, 0.58))
    s.skyline(ground, 5, x0=left, x1=middle - 36)
    s.skyline(ground, 6, x0=middle + 36, x1=right)
    s.box(left, ground + 1, right - left, 1, (20, 12, 36))
    s.torii(middle, ground + 1, 62, 33)
    s.branch(right, TOP + 24, 58, seed=5)
    s.petals(26, left + 2, TOP + 30, right - 4, ground - 2)
    for x, rope in ((left + 12, 5), (left + 30, 2)):
        s.lantern(x, ground - 30, rope=rope)
    tabs(s, families, 0)
    foot(s, back=False)
    return s.im


def strip(name):
    """A section of the home, as it looks on the first row."""
    s = Sheet(ROWS, "", seed=31)
    s.im.paste((0, 0, 0, 0), (0, 0, W, s.h))
    base = name.removesuffix("_suite")
    words, col = STRIPS[base]
    x, y = s.square(0, TABS)
    if base == name:
        s.plate(x, y + 1, SLOT * LABEL - 1, SLOT - 2, col)
        for j, text in enumerate(words):
            top = y + 6 if len(words) == 1 else y + 2 + 8 * j
            s.write(x + (4 if s.wide(text) < NAME - 2 else 2), top, text, SNOW)
    else:  # the same wood, without its name
        s.box(x + 1, y + 8, SLOT * LABEL - 4, 1, mix(col, INK, 0.5))
        s.box(x + 1, y, 1, 9, mix(col, INK, 0.5))
    s.wells([cell(0, k) for k in range(CELLS)], col)
    return s.im.crop((0, TOP, W, TOP + SLOT))


def back_button():
    """Its button alone: the home only has one when there is somewhere to go back to."""
    s = Sheet(ROWS, "", seed=31)
    s.im.paste((0, 0, 0, 0), (0, 0, W, s.h))
    s.button(*BACK, 1, PURPLE, "torii", "Retour")
    _, y = s.square(*BACK[0])
    s.im.putpixel((LEFT + SLOT * 9 - 1, y), (*NIGHT, 255))  # as wide as the other strips, for the way back
    return s.im.crop((0, y, W, y + SLOT))


def letter(name, row):
    """A strip on a row of the home, with the way back to the corner: what the data pack puts in the title."""
    return chr(FIRST + len(BANDS) * row + BANDS.index(name)) + OVER


BACK_LETTER = chr(FIRST + len(BANDS) * SECTIONS) + OVER


def laid(title, over):
    """The title of a window whose background receives strips. over: their letters, between the two."""
    assert title.count(fenetres.END) == 1
    return title.replace(fenetres.END, CORNER + over + TEXT)


def players(title, squares):
    """Everybody who is connected."""
    s = Sheet(5, title, seed=9)
    col, middle = STRIPS["joueurs"][1], W // 2
    s.moon(middle, TOP + 8, 8, mix(col, NIGHT, 0.55), mix(col, NIGHT, 0.64))
    s.village(TOP + SLOT - 3, middle, 15, seed=11)
    s.picture(middle - 4, TOP + 4, "gens")
    s.wells(squares, col)
    for x in (LEFT + 9, W - 17):
        s.lantern(x, TOP + SLOT + 6, rope=3)
    fenetres.foot(s, 4, star=False)
    return s.im


def star(kind):
    """The picture of a favourite game: whole, its outline when it is not one, or small in a corner."""
    from PIL import Image, ImageDraw

    im = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(im)
    small = kind == "coin"
    x, y, r = (11, 5, 4) if small else (8, 8, 7)
    gold, dark, light = (255, 214, 92, 255), (150, 92, 30, 255), (255, 244, 190, 255)
    points = []
    for k in range(10):
        a, far = math.pi * (k / 5 - 0.5), r if k % 2 == 0 else r * 0.45
        points.append((round(x + far * math.cos(a)), round(y + far * math.sin(a))))
    if kind == "non":
        d.polygon(points, outline=(150, 130, 170, 255))
        return im
    d.polygon(points, fill=gold, outline=dark)
    d.point([(x, y - 1), (x - 1, y)], fill=light)
    return im


def chance(title):
    """A game drawn by chance: under the torii, its item; then play, or draw again."""
    s = Sheet(5, title, seed=2)
    middle, y = W // 2, TOP + 2 * SLOT - 2
    s.village(y, middle, 36, seed=5)
    s.moon(middle, y - 14, 13, mix(GREEN, NIGHT, 0.62), mix(GREEN, NIGHT, 0.7))
    s.torii(middle, y + 1, 66, 33)
    s.wells([(1, 4)], YELLOW)
    for x, rope in ((20, 4), (38, 2), (W - 39, 2), (W - 21, 4)):
        s.lantern(x, TOP - 1, rope=rope)
    s.button((2, 0), 4, 2, GREEN, "jouer", "Jouer")
    s.button((2, 5), 4, 2, YELLOW, "de", "Un autre")
    fenetres.foot(s, 4, star=False)
    return s.im


def files():
    """path -> picture, and what the font of the windows needs for them."""
    out, providers = {}, [{"type": "space", "advances": {NONE: 0, OVER: -(LEFT + SLOT * 9 + 1), CORNER: -(W + 1), TEXT: 8}}]
    for name in BANDS:
        path = f"font/bande_{name}.png"
        out[f"assets/minijeux/textures/{path}"] = fenetres.light(strip(name))
        for row in range(SECTIONS):
            providers.append(
                {
                    "type": "bitmap",
                    "file": f"minijeux:{path}",
                    "height": SLOT,
                    "ascent": 13 - TOP - SLOT * row,
                    "chars": [letter(name, row)[0]],
                }
            )
    out["assets/minijeux/textures/font/bande_retour.png"] = fenetres.light(back_button())
    providers.append(
        {
            "type": "bitmap",
            "file": "minijeux:font/bande_retour.png",
            "height": SLOT,
            "ascent": 13 - TOP - SLOT * BACK[0][0],
            "chars": [BACK_LETTER[0]],
        }
    )
    for name, kind in (("favori", "oui"), ("favori_non", "non"), ("favori_coin", "coin")):
        out[f"assets/minijeux/textures/item/{name}.png"] = star(kind)
        out[f"assets/minijeux/models/item/{name}.json"] = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"minijeux:item/{name}"},
        }
        out[f"assets/minijeux/items/{name}.json"] = {
            "model": {"type": "minecraft:model", "model": f"minijeux:item/{name}"}
        }
    return out, providers
