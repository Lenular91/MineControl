"""The sheets of the catalogue: the page of a family of games, a game drawn by chance (ADR 0107).

All of them have the same skeleton: the first column holds the tabs, the last row turns the pages and leads back. The home is
made of pieces (tableaux.py, ADR 0108); these windows still are whole pictures.
"""

import math
import re

from rendu import fenetres
from rendu.fenetres import INK, LEFT, NIGHT, PALE, SLOT, SNOW, TOP, W, Sheet, mix

ROWS = 6
TABS = 1  # columns
ACROSS, DOWN = 2, 4  # the cards of a page
PER_PAGE = ACROSS * DOWN
WIDE = 4  # columns of a card: its item, then its name
BACK, BEFORE, AFTER, CHANCE = ((5, 1), 3), ((5, 4), 1), ((5, 5), 1), ((5, 6), 3)
PURPLE, GREEN, YELLOW = (190, 134, 255), (110, 206, 122), (255, 214, 92)
HOME = (255, 158, 207)
NAME = SLOT * (WIDE - 1) - 3  # pixels for the name of a game
PEOPLE = (126, 184, 255)  # the colour of who is connected


def card(k):
    """Where the k-th game of a page stands: its first square."""
    return 1 + k // ACROSS, TABS + WIDE * (k % ACROSS)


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


def players(title, squares):
    """Everybody who is connected."""
    s = Sheet(5, title, seed=9)
    col, middle = PEOPLE, W // 2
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
    """path -> picture: the stars."""
    out = {}
    for name, kind in (("favori", "oui"), ("favori_non", "non"), ("favori_coin", "coin")):
        out[f"assets/minijeux/textures/item/{name}.png"] = star(kind)
        out[f"assets/minijeux/models/item/{name}.json"] = {
            "parent": "minecraft:item/generated",
            "textures": {"layer0": f"minijeux:item/{name}"},
        }
        out[f"assets/minijeux/items/{name}.json"] = {
            "model": {"type": "minecraft:model", "model": f"minijeux:item/{name}"}
        }
    return out
