"""The windows players click in: our own backgrounds, drawn here and sent with the pack as letters of a font.

The title of a window starts with one of these letters, as large as the window: it covers the grey of the game,
then comes the text. What stands on it (goods, games) are ordinary items, so nothing else changes for the menu
plugin. A drawn button is a few squares holding an item nobody sees: it still has its text and its click.
"""

import math
import re
import textwrap
from random import Random

from rendu import vignettes
from rendu.hud import GL, ICONS, PAL

W = 176  # of every window of the game, and where its squares are
SLOT, LEFT, TOP = 18, 7, 17
FONT, TOOLTIP, UNSEEN = "minijeux:fenetre", "minijeux:hanami", "minijeux:vide"
START, END = "\uf811", "\uf812"  # from the title to the corner of the window, and back
INK, NIGHT, DUSK, PLUM = (10, 6, 18), (24, 16, 44), (34, 23, 60), (58, 36, 84)
LINE, PINK, PALE, PETAL = (112, 76, 140), (255, 158, 207), (255, 217, 234), (236, 128, 180)
BARK, BARK2, SNOW = (92, 58, 62), (62, 38, 48), (255, 246, 250)
WELL, WELL_IN, WELL_UP, WELL_DOWN = (18, 11, 33), (30, 20, 52), (8, 4, 16), (96, 66, 124)
soft = lambda text: text.replace(" ", "\u00a0")  # a plain space would end the argument of a window


def tall(rows):
    """The height of a window with that many rows above the inventory of the player."""
    return 114 + SLOT * rows


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


rgb = lambda text: tuple(int(text[k : k + 2], 16) for k in (1, 3, 5))


class Sheet:
    """One background. Places are pixels from the corner of the window; squares are (row, column)."""

    def __init__(self, rows, title="", seed=1):
        from PIL import Image, ImageDraw

        self.rows, self.h, self.random = rows, tall(rows), Random(seed)
        self.im = Image.new("RGBA", (W, self.h))
        self.d = ImageDraw.Draw(self.im)
        self.frame()
        # a branch over the title, as long as the text leaves room for: small capitals, in bold
        free = W - 3 - (8 + sum(5 if c == " " else 7 for c in title) + 6)
        if free >= 26:
            self.branch(W - 3, 4, min(74, free), seed=seed + 4)

    def dot(self, x, y, col):
        if 0 <= x < W and 0 <= y < self.h and self.im.getpixel((x, y))[3]:  # never past the corners
            self.im.putpixel((x, y), (*col, 255))

    def box(self, x, y, w, h, col):
        self.d.rectangle((x, y, x + w - 1, y + h - 1), fill=(*col, 255))

    def square(self, row, column):
        return LEFT + SLOT * column, TOP + SLOT * row

    # ------------------------------------------------------------------ what every window has
    def frame(self):
        h, floor = self.h, TOP + SLOT * self.rows  # where the part of the player starts
        self.box(0, 0, W, h, INK)
        for y in range(2, h - 2):  # the night, in flat bands
            t = (y // 6) * 6 / floor
            self.box(2, y, W - 4, 1, mix(NIGHT, PLUM, min(1, t) * 0.75) if y < floor else NIGHT)
        self.d.rectangle((1, 1, W - 2, h - 2), outline=(*LINE, 255))
        for a, b in ((0, 0), (1, 0), (0, 1)):  # round corners
            for x in (a, W - 1 - a):
                for y in (b, h - 1 - b):
                    self.im.putpixel((x, y), (0, 0, 0, 0))
        for x in (2, W - 3):
            for y in (2, h - 3):
                self.dot(x, y, LINE)
        for x in (1, W - 2):
            for y in (1, h - 2):
                self.im.putpixel((x, y), (*INK, 255))
        self.box(2, 2, W - 4, 13, DUSK)  # behind the title
        self.box(2, 15, W - 4, 1, INK)
        self.box(3, 14, W - 6, 1, PETAL)
        # the name the game writes over the inventory is dark: a strip of paper under it
        y = floor + 2
        self.box(4, y, W - 8, 10, (226, 200, 218))
        self.box(4, y, W - 8, 1, (248, 232, 242))
        self.box(4, y + 9, W - 8, 1, (176, 138, 168))
        self.bloom(W - 13, y + 5)
        self.bloom(W - 22, y + 4, small=True)
        for row in range(4):
            for column in range(9):
                self.well(LEFT + SLOT * column, h - 83 + SLOT * row + (4 if row == 3 else 0), quiet=True)

    def well(self, x, y, col=None, quiet=False):
        """The place of an item; col: the colour of its edge."""
        inside, up, down = WELL_IN if quiet else WELL, WELL_UP, WELL_DOWN
        if quiet:
            down = mix(WELL_DOWN, NIGHT, 0.45)
        if col:
            up, down = mix(col, INK, 0.62), mix(col, INK, 0.12)
        self.box(x, y, SLOT, SLOT, inside)
        self.box(x, y, SLOT, 1, up)
        self.box(x, y, 1, SLOT, up)
        self.box(x + 1, y + SLOT - 1, SLOT - 1, 1, down)
        self.box(x + SLOT - 1, y + 1, 1, SLOT - 1, down)
        self.dot(x + SLOT - 1, y, mix(up, down, 0.5))
        self.dot(x, y + SLOT - 1, mix(up, down, 0.5))

    def wells(self, squares, col=None):
        for row, column in squares:
            self.well(*self.square(row, column), col)

    # ------------------------------------------------------------------ letters and pictures
    def wide(self, text):
        return sum(3 if c == " " else len(GL[c][0]) + 1 for c in text) - 1

    def write(self, x, y, text, col=SNOW, shade=INK):
        for c in text:
            if c == " ":
                x += 3
                continue
            for down, color in ((1, shade), (0, col)):
                for j, line in enumerate(GL[c]):
                    for k, bit in enumerate(line):
                        if bit == "1":
                            self.dot(x + k + down, y + j + down, color)
            x += len(GL[c][0]) + 1
        return x

    def picture(self, x, y, name, size=1, ink=None):
        """One of the pictures of the pills; ink: other colours for some of its letters."""
        for j, line in enumerate(ICONS[name].split(" ")):
            for k, c in enumerate(line):
                if c != ".":
                    self.box(x + k * size, y + j * size, size, size, (ink or {}).get(c, PAL[c]))

    # ------------------------------------------------------------------ the garden
    def bloom(self, x, y, small=False):
        """A cherry blossom, seen from the front."""
        for a, b, col in blossom(small):
            self.dot(x + a, y + b, col)

    def branch(self, x, y, long, drop=0.32, seed=5):
        """A branch of cherry that comes in from the right, over the title."""
        r = Random(seed)
        at = lambda k: round(y + drop * k * k / long + (1 if k % 13 > 8 else 0))
        for k in range(long):
            thick = 3 if k < long * 0.35 else 2 if k < long * 0.75 else 1
            for t in range(thick):
                self.dot(x - k, at(k) + t, BARK if t == 0 else BARK2)
        for k in range(6, long, 9):  # twigs, then their blossoms
            up, size = r.choice((-1, 1, 1)), r.randrange(3, 7)
            for s in range(size):
                self.dot(x - k - s, at(k) + up * s + (1 if up > 0 else 0), BARK)
            self.bloom(x - k - size, at(k) + up * size + (2 if up > 0 else -1), small=r.random() < 0.35)
        for k in range(4, long, 6):
            self.bloom(x - k, at(k) + r.choice((-2, 3)), small=r.random() < 0.6)

    def petals(self, count, x0, y0, x1, y1):
        """Some that fall."""
        for _ in range(count):
            x, y = self.random.randrange(x0, x1), self.random.randrange(y0, y1)
            col = self.random.choice((PINK, PETAL, PALE))
            self.dot(x, y, col)
            self.dot(x + 1, y + self.random.choice((0, 1)), mix(col, PLUM, 0.3))

    def moon(self, x, y, r, light=(255, 238, 200), shade=(240, 212, 178)):
        for j in range(-r, r + 1):
            for k in range(-r, r + 1):
                if j * j + k * k <= r * r + r * 0.6:
                    lit = (k + r // 3) ** 2 + (j + r // 3) ** 2 < r * r * 0.7
                    self.dot(x + k, y + j, light if lit else shade)

    def skyline(self, y, seed=3, col=(20, 12, 36), x0=3, x1=W - 3):
        """Roofs with turned up corners along a line, far away."""
        r, x = Random(seed), x0 - 4
        while x < x1:
            wide, floors = r.choice((13, 17, 21)), r.choice((1, 1, 2, 3))
            base = y
            for f in range(floors):
                w = wide - 4 * f
                left = x + (wide - w) // 2
                for a in range(w + 4):  # the roof
                    edge = min(a, w + 3 - a)
                    for b in range(3):
                        if b < 3 - (edge < 1) and (b > 0 or edge > 2):
                            self.inside(left - 2 + a, base - 5 + b - (edge == 0), col, x0, x1)
                for a in range(2, w - 2):
                    for b in range(3):
                        self.inside(left + a, base - 2 + b, col, x0, x1)
                if r.random() < 0.8:
                    self.inside(left + w // 2, base - 1, (232, 170, 92), x0, x1)
                base -= 5
            for b in range(3 if floors > 1 else 1):
                self.inside(x + wide // 2, base - 1 - b, col, x0, x1)
            x += wide + r.choice((1, 2, 5))
        self.box(x0, y + 1, x1 - x0, 1, col)

    def inside(self, x, y, col, x0, x1):
        if x0 <= x < x1:
            self.dot(x, y, col)

    def village(self, y, middle, gap, seed):
        """Roofs on both sides, and an open place around the middle."""
        self.skyline(y, seed, x1=middle - gap)
        self.skyline(y, seed + 1, x0=middle + gap)
        self.box(3, y + 1, W - 6, 1, (20, 12, 36))

    def lantern(self, x, y, col=(255, 176, 92), rope=2):
        """A paper lantern that hangs from (x, y)."""
        self.box(x, y, 1, rope, BARK2)
        y += rope
        self.box(x - 1, y, 3, 1, INK)
        self.box(x - 2, y + 1, 5, 4, col)
        self.box(x - 1, y + 2, 3, 2, mix(col, (255, 255, 255), 0.55))
        self.box(x - 1, y + 5, 3, 1, INK)

    def torii(self, x, y, w, h):
        """A red gate: its middle at x, its feet on the line y."""
        red, dark, roof, half = (206, 62, 58), (142, 36, 46), (52, 32, 62), w // 2
        for side in (-1, 1):
            post = x + side * (half - 7) - 1
            self.box(post, y - h + 4, 3, h - 4, red)
            self.box(post + 2, y - h + 4, 1, h - 4, dark)
            self.box(post - 1, y - 2, 5, 2, (40, 28, 52))
        self.box(x - half + 3, y - h + 9, 2 * half - 5, 2, red)
        self.box(x - half + 3, y - h + 11, 2 * half - 5, 1, dark)
        self.box(x - 1, y - h + 5, 3, 4, (255, 214, 92))
        for a in range(-half, half + 1):  # the beam, turned up at both ends
            up = (abs(a) > half - 9) + (abs(a) > half - 4)
            self.box(x + a, y - h + 2 - up, 1, 1, roof)
            self.box(x + a, y - h + 3 - up, 1, 2, red)
            self.box(x + a, y - h + 5 - up, 1, 1, dark)

    # ------------------------------------------------------------------ boards
    def plate(self, x, y, w, h, col, night=0.72):
        """A board of dyed wood, with its colour on the left."""
        self.box(x, y, w, h, mix(col, INK, night))
        self.box(x, y, w, 1, mix(col, INK, 0.42))
        self.box(x, y + h - 1, w, 1, mix(col, INK, 0.86))
        self.box(x, y, 2, h, col)
        self.box(x + 2, y, 1, h, mix(col, INK, 0.55))
        for a, b in ((0, 0), (0, h - 1), (w - 1, 0), (w - 1, h - 1)):
            self.dot(x + a, y + b, NIGHT)

    def button(self, at, columns, rows, col, icon, text, size=2, ink=None):
        """A place to click, over several squares: a picture and its name, one above the other if there is room."""
        (x, y), w, h = self.square(*at), SLOT * columns - 2, SLOT * rows - 2
        x, y = x + 1, y + 1
        self.box(x, y, w, h, mix(col, INK, 0.6))
        self.box(x, y, w, h // 2, mix(col, INK, 0.52))
        self.d.rectangle((x, y, x + w - 1, y + h - 1), outline=(*mix(col, INK, 0.12), 255))
        self.box(x + 1, y + h - 2, w - 2, 1, mix(col, INK, 0.78))
        self.box(x + 1, y + 1, w - 2, 1, mix(col, INK, 0.36))
        for a, b in ((0, 0), (0, h - 1), (w - 1, 0), (w - 1, h - 1)):
            self.dot(x + a, y + b, NIGHT)
        long, big = self.wide(text), 9 * size
        if rows > 1:
            self.picture(x + (w - big) // 2, y + (h - big - 10) // 2, icon, size, ink)
            self.write(x + (w - long) // 2, y + (h + big - 10) // 2 + 3, text)
        else:
            left = x + (w - long - 12) // 2
            self.picture(left, y + (h - 9) // 2, icon, 1, ink)
            self.write(left + 12, y + (h - 7) // 2, text)

    def choice(self, at, columns, col, icon, text):
        """A button with a square at its end, for an item that tells something."""
        self.button(at, columns, 1, col, icon, "")
        (x, y), w = self.square(*at), SLOT * columns
        self.box(x + 2, y + 3, w - 4, 11, mix(col, INK, 0.56))  # over the picture it put in the middle
        self.well(x + w - SLOT, y, col)
        room = w - SLOT - 4
        beside = 12 if self.wide(text) + 16 <= room else 0  # the picture, if there is room for it
        left = x + 2 + (room - self.wide(text) - beside) // 2
        if beside:
            self.picture(left, y + 5, icon)
        self.write(left + beside, y + 6, text)

    def signs(self, y, *parts):
        """A line of small pictures with their words, in the middle: (picture, words)."""
        x = (W - sum(12 + self.wide(text) for _, text in parts) - 12 * (len(parts) - 1)) // 2
        for icon, text in parts:
            self.picture(x, y - 1, icon)
            x = self.write(x + 12, y, text) + 11


def blossom(small=False):
    """(x, y, colour) around its heart."""
    if small:
        return [(0, -1, PINK), (-1, 0, PINK), (1, 0, PINK), (0, 1, PINK), (0, 0, PALE)]
    around = (
        (0, -2),
        (-1, -2),
        (1, -2),
        (-2, -1),
        (2, -1),
        (-2, 0),
        (2, 0),
        (-1, 2),
        (1, 2),
        (-2, 1),
        (2, 1),
    )
    heart = [(a, b, PALE) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    return [(a, b, PETAL if b > 0 else PINK) for a, b in around] + heart + [(0, 0, (255, 214, 92))]


def mouse(s, x, y, right):
    """A mouse and the button to press."""
    s.box(x + 1, y, 7, 11, (236, 230, 244))
    s.box(x, y + 1, 9, 9, (236, 230, 244))
    s.box(x + 4, y, 1, 5, INK)
    s.box(x + 1, y + 5, 7, 1, INK)
    s.box(x + (5 if right else 1), y + 1, 3, 4, PINK)
    s.box(x + (5 if right else 1), y, 3, 1, PINK)


# ---------------------------------------------------------------------- the windows
def compass(counts):
    """For each family: its first row, how many it takes, and the squares of its games. All of them start in the same
    column, after the name; more than six share two rows."""
    out, row = [], 0
    for count in counts:
        high = math.ceil(count / 6)
        along = math.ceil(count / high)
        out.append((row, high, [(row + k // along, NAMED + k % along) for k in range(count)]))
        row += high
    assert row <= 6, "too many games for the compass"
    aside = [at for *_, squares in out for at in squares if at[0] < CLICKS and at[1] > 6]
    assert not aside, "no room left to tell what the clicks do"
    return out


NAMED, CLICKS = 3, 4  # squares of the name of a family; rows beside which a board tells the two clicks


def games(title, rows):
    """The compass: a row for each family of games. rows: (name, icon, colour, how many games)."""
    s = Sheet(6, title, seed=1)
    for (k, high, squares), (name, icon, col, count) in zip(compass([r[-1] for r in rows]), rows):
        x, y = s.square(k, 0)
        x, w, h = x - 3, SLOT * NAMED + 2, SLOT * high - 2
        s.plate(x, y + 1, w, h, col)
        left = x + 3 + (w - 3 - s.wide(name)) // 2
        if high > 1:
            s.picture(x + 3 + (w - 3 - 18) // 2, y + 3, icon, 2)
            s.write(left, y + h - 9, name)
        else:
            s.write(left, y + 5, name)
        s.wells(squares, col)
        if k >= CLICKS and count < 6:
            s.petals(2 * (6 - count), LEFT + SLOT * (NAMED + count) + 3, y + 3, W - 9, y + 15)
    # a wooden board on two ropes: what the two clicks do
    x, y = s.square(0, 7)
    w, h = 2 * SLOT - 2, CLICKS * SLOT - 9
    x += 3
    for rope in (5, w - 6):
        s.box(x + rope, y - 1, 1, 8, BARK2)
    s.box(x, y + 6, w, h, BARK2)
    s.box(x + 1, y + 7, w - 2, h - 2, BARK)
    s.box(x + 2, y + 8, w - 4, h - 4, mix(BARK2, INK, 0.45))
    for k, word in enumerate(("Jouer", "Voir")):
        top = y + 12 + k * 28
        mouse(s, x + (w - 9) // 2, top, k == 1)
        s.write(x + (w - s.wide(word)) // 2, top + 14, word, PALE)
    return s.im


GATE = {"jouer": (2, 0), "voir": (2, 3), "autres": (2, 6)}  # each button: three columns, two rows


def gate(title, icon, col, players, place):
    """One game, at its gate: a torii, three buttons under it, then who and where."""
    s = Sheet(5, title, seed=2)
    middle, y = W // 2, TOP + 2 * SLOT - 2
    s.village(y, middle, 36, seed=5)
    s.moon(middle, y - 14, 13, mix(col, NIGHT, 0.62), mix(col, NIGHT, 0.7))
    s.torii(middle, y + 1, 66, 33)
    s.picture(middle - 9, y - 19, icon, 2)
    for x, rope in ((20, 4), (38, 2), (W - 39, 2), (W - 21, 4)):
        s.lantern(x, TOP - 1, rope=rope)
    s.button(GATE["jouer"], 3, 2, (110, 206, 122), "jouer", "Jouer")
    s.button(GATE["voir"], 3, 2, (255, 214, 92), "oeil", "Regarder")
    s.button(GATE["autres"], 3, 2, (190, 134, 255), "boussole", "Les jeux")
    s.signs(TOP + 4 * SLOT + 6, ("gens", players), ("carte", place))
    return s.im


def modes_at(count):
    """Where the sizes of team stand: (its first square, how many). Two by two; the third one alone, in the middle."""
    places = [((2 + k // 2, 5 * (k % 2)), 4) for k in range(count)]
    if count % 2:
        places[-1] = ((2 + count // 2, 2), 5)
    return places


WATCHED, OTHERS = ((4, 0), 4), ((4, 5), 4)  # under them


def modes(title, icon, col, names):
    """A duel, at its gate: how many a side. The last square of each button is for the lantern of who waits."""
    s = Sheet(5, title, seed=2)
    middle, y = W // 2, TOP + 2 * SLOT - 2
    s.village(y, middle, 36, seed=5)
    s.moon(middle, y - 14, 13, mix(col, NIGHT, 0.62), mix(col, NIGHT, 0.7))
    s.torii(middle, y + 1, 66, 33)
    s.picture(middle - 9, y - 19, icon, 2)
    for x, rope in ((20, 4), (38, 2), (W - 39, 2), (W - 21, 4)):
        s.lantern(x, TOP - 1, rope=rope)
    for name, (at, columns) in zip(names, modes_at(len(names))):
        s.choice(at, columns, col, "epees", name)
    (at, columns), (other, wide) = WATCHED, OTHERS
    s.button(at, columns, 1, (255, 214, 92), "oeil", "Regarder")
    s.button(other, wide, 1, (190, 134, 255), "boussole", "Les jeux")
    return s.im


def cards(count):
    """Where the cards of the maps stand, three columns by two rows each: under a gate, or under the moon only."""
    assert count <= 6, "too many maps for the window of a game"
    top = 2 if count < 4 else 1
    return [(top + 2 * (k // 3), 3 * (k % 3)) for k in range(count)]


def maps(title, icon, col, scenes, names):
    """The maps of a game: a picture for each. Its upper right square is for the lantern of who is there."""
    places = cards(len(names))
    top, rows = places[0][0], places[-1][0] + 3
    s = Sheet(rows, title, seed=2)
    middle, y = W // 2, TOP + top * SLOT - 2
    if top > 1:
        s.village(y, middle, 36, seed=5)
        s.moon(middle, y - 14, 13, mix(col, NIGHT, 0.62), mix(col, NIGHT, 0.7))
        s.torii(middle, y + 1, 66, 33)
        s.picture(middle - 9, y - 19, icon, 2)
        for x, rope in ((20, 4), (38, 2), (W - 39, 2), (W - 21, 4)):
            s.lantern(x, TOP - 1, rope=rope)
    else:
        s.moon(middle, TOP + 8, 8, mix(col, NIGHT, 0.55), mix(col, NIGHT, 0.64))
        s.village(y - 1, middle, 15, seed=11)
        s.picture(middle - 4, TOP + 4, icon)
    for k, (name, at) in enumerate(zip(names, places), 1):
        x, y = s.square(*at)
        w, h = 3 * SLOT - 2, 2 * SLOT - 2
        s.box(x + 1, y + 1, w, h, mix(col, INK, 0.62))
        vignettes.scene(scenes[k - 1], k, s.dot, x + 2, y + 2)
        s.d.rectangle((x + 1, y + 1, x + w, y + h), outline=(*mix(col, INK, 0.12), 255))
        s.box(x + 2, y + 2 + vignettes.H, w - 2, 1, mix(col, INK, 0.36))
        for a, b in ((1, 1), (1, h), (w, 1), (w, h)):
            s.dot(x + a, y + b, NIGHT)
        s.write(x + 1 + (w - s.wide(name)) // 2, y + h - 8, name)
    s.button((rows - 1, 0), 4, 1, (110, 206, 122), "de", "Au hasard")
    s.button((rows - 1, 5), 4, 1, (190, 134, 255), "boussole", "Les jeux")
    return s.im


def banners(count):
    """Where the banner of each team stands: (its columns)."""
    return ((0, 1, 2, 3), (5, 6, 7, 8)) if count == 2 else ((0, 1), (2, 3), (5, 6), (7, 8))


CHANCE = (2, range(2, 7))  # the button under the banners


def teams(title, sides):
    """The choice of a team. sides: (name, colour)."""
    s = Sheet(3, title, seed=3)
    for (name, col), columns in zip(sides, banners(len(sides))):
        flower = {"p": mix(col, SNOW, 0.86), "P": mix(col, SNOW, 0.6), "y": mix(col, INK, 0.35)}
        s.button((0, columns[0]), len(columns), 2, mix(col, INK, 0.12), "fleur", name, ink=flower)
    x, y = s.square(0, 4)
    s.picture(x + 5, y + 14, "epees")
    s.lantern(x + 9, y - 1, rope=2)
    s.button((CHANCE[0], CHANCE[1][0]), len(CHANCE[1]), 1, (214, 219, 228), "de", "Au hasard")
    for a, b in ((LEFT, LEFT + 34), (W - 42, W - 9)):
        s.petals(5, a, TOP + 2 * SLOT + 2, b, TOP + 3 * SLOT - 2)
    return s.im


def goods(title, squares, rows, tabs=(), high=6):
    """A shop: a picture at the head of each row, a square for each thing. rows: row -> (icon, colour)."""
    s = Sheet(high, title, seed=7)
    s.moon(W // 2, TOP + 9, 6)
    s.village(TOP + SLOT - 3, W // 2, 13, seed=6)
    for row, (icon, col) in rows.items():
        x, y = s.square(row, 0)
        s.plate(x, y + 1, 17, 16, col)
        s.picture(x + 5, y + 4, icon)
        s.wells([q for q in squares if q[0] == row], col)
    s.wells(tabs, (255, 214, 92))
    around = [(LEFT, W - 9)] if not tabs else [(LEFT, LEFT + 50), (W - 58, W - 9)]
    for a, b in around:
        s.petals(14 // len(around), a, TOP + SLOT * (high - 1) + 2, b, TOP + SLOT * high - 2)
    return s.im


def grid(title, rows, squares, col, icon):
    """Any other choice: a picture under the moon, then the squares."""
    s = Sheet(rows, title, seed=9)
    middle, y = W // 2, TOP + SLOT - 3
    s.moon(middle, TOP + 8, 8, mix(col, NIGHT, 0.55), mix(col, NIGHT, 0.64))
    s.village(y, middle, 15, seed=11)
    s.picture(middle - 4, TOP + 4, icon)
    s.wells(squares, col)
    free = TOP + SLOT * (rows - 1)
    if not any(row == rows - 1 for row, _ in squares):
        s.petals(12, LEFT, free + 2, W - 9, free + SLOT - 2)
    return s.im


# The founder's menu (fondateur.py): six buttons, then a list and a question that several windows share
SIX = [(row, column) for row in (1, 3) for column in (0, 3, 6)]  # three columns, two rows each
BACK = ((4, 2), 5)
YES_NO = (1, 0), (1, 5)  # four columns, two rows each


def founder(title, buttons):
    """buttons: (its first square, name, icon, colour)."""
    s = Sheet(5, title, seed=4)
    middle = W // 2
    s.moon(middle, TOP + 8, 8)
    s.village(TOP + SLOT - 3, middle, 15, seed=8)
    s.picture(middle - 4, TOP + 4, "fleur")
    for at, name, icon, col in buttons:
        s.button(at, 3, 2, col, icon, name)
    return s.im


def founder_list(title, squares):
    s = Sheet(5, title, seed=9)
    middle = W // 2
    s.moon(middle, TOP + 8, 8, (112, 88, 120), (92, 72, 108))
    s.village(TOP + SLOT - 3, middle, 15, seed=11)
    s.picture(middle - 4, TOP + 4, "fleur")
    s.wells(squares, PINK)
    s.button(BACK[0], BACK[1], 1, (190, 134, 255), "boussole", "Retour")
    return s.im


def sure(title):
    s = Sheet(3, title, seed=6)
    s.village(TOP + SLOT - 3, W // 2, 13, seed=6)
    s.wells([(0, 4)], (255, 214, 92))
    s.button(YES_NO[0], 4, 2, (255, 122, 122), "cloche", "Oui")
    s.button(YES_NO[1], 4, 2, (214, 219, 228), "torii", "Non")
    return s.im


# The profile of a player (profil.py)
def profile(title, squares):
    s = Sheet(5, title, seed=12)
    middle = W // 2
    s.village(TOP + SLOT - 3, middle, 17, seed=8)
    s.wells([(0, 4)], (255, 214, 92))
    for x in (middle - 15, middle + 14):
        s.lantern(x, TOP - 1, rope=3)
    s.wells(squares, PINK)
    free = [q for q in ((r, c) for r in (1, 2, 3) for c in range(9)) if q not in squares]
    for x, y in (s.square(*q) for q in free):
        s.petals(4, x + 2, y + 2, x + 15, y + 15)
    s.button((4, 0), 4, 1, (255, 214, 92), "coupe", "Succès")
    s.button((4, 4), 5, 1, (255, 158, 207), "fleur", "Récompenses")
    return s.im


def achievements(title, squares):
    s = Sheet(6, title, seed=13)
    middle = W // 2
    s.moon(middle, TOP + 8, 8)
    s.village(TOP + SLOT - 3, middle, 15, seed=6)
    s.picture(middle - 4, TOP + 4, "coupe")
    s.wells(squares, (255, 214, 92))
    s.button((5, 2), 5, 1, (190, 134, 255), "boussole", "Retour")
    return s.im


def rewards(title, trails, effects, founder=()):
    """founder: the squares of what only they can wear, next to a crown."""
    s = Sheet(6, title, seed=14)
    middle = W // 2
    s.moon(middle, TOP + 8, 8)
    s.village(TOP + SLOT - 3, middle, 15, seed=11)
    s.picture(middle - 4, TOP + 4, "fleur")
    for row, icon, text, squares, col in (
        (1, "fleur", "Traînées", trails, (255, 158, 207)),
        (3, "etoile", "Effets de victoire", effects, (255, 214, 92)),
    ):
        x, y = s.square(row, 1)
        s.picture(x + 2, y + 5, icon)
        s.write(x + 15, y + 6, text)
        s.wells(squares, col)
    if founder:
        from lobby import couronne

        crown = couronne.draw()
        x, y = s.square(5, 4)
        s.im.alpha_composite(crown, (x - 9 + (SLOT - crown.width) // 2, y))
        s.wells(founder, (232, 58, 84))
        s.button((5, 0), 3, 1, (190, 134, 255), "boussole", "Retour")
    else:
        s.button((5, 2), 5, 1, (190, 134, 255), "boussole", "Retour")
    return s.im


# ---------------------------------------------------------------------- how the menu plugin writes them
def title(number, text):
    """The start of a title: the background with that number, then the text over it."""
    return f"<white><font:{FONT}>{START}{chr(0xE100 + number)}{END}</font></white>{text}"


def lore(text, wide=44):
    """A sentence on several lines: a text as wide as the screen cannot be read."""
    return textwrap.wrap(text, wide)


def dress(window):
    """The look of what shows the texts of a window: every item gets it."""
    for button in window["items"].values():
        button["item"].setdefault("components", {})["tooltip-style"] = TOOLTIP
        alive(button["item"])
    return window


def alive(item):
    """zMenu makes an item once, for nobody, when only its picture changes: the picture is then lost.

    The value it looks for goes in the name, where nobody sees it: what a click with shift would write.
    """
    values = re.findall(r"%[^%]+%", item.get("item-model", ""))
    told = [item.get(key, "") for key in ("name", "lore", "material", "amount")]
    if values and "%" not in str(told):
        item["name"] += f"<insert:{values[0]}></insert>"


def unseen(name, lines, **more):
    """An item over a drawn button: only its text shows."""
    return {"material": "PAPER", "item-model": UNSEEN, "name": name, "lore": lines, **more}


def spread(at, columns, rows):
    """The slots under a drawn button."""
    return [9 * (at[0] + r) + at[1] + c for r in range(rows) for c in range(columns)]


# ---------------------------------------------------------------------- the files of the pack
def paper():
    """Behind the texts that follow the mouse: the night, a line around it, a flower at two corners."""
    from PIL import Image, ImageDraw

    size, edge = 40, 8  # the game leaves this much around the text for what sticks out
    back, over = (Image.new("RGBA", (size, size)) for _ in range(2))
    a, b = edge, size - edge - 1
    d = ImageDraw.Draw(back)
    d.rectangle((a + 1, a, b - 1, b), fill=(*mix(NIGHT, INK, 0.3), 246))
    d.rectangle((a, a + 1, b, b - 1), fill=(*mix(NIGHT, INK, 0.3), 246))
    ImageDraw.Draw(over).rectangle((a + 1, a + 1, b - 1, b - 1), outline=(*LINE, 255))
    for x, y in ((a + 1, a + 1), (b - 1, b - 1)):
        for p, q, col in blossom():
            over.putpixel((x + p, y + q), (*col, 255))
    for x, y in ((a + 7, a + 1), (b - 7, b - 1)):
        for p, q, col in blossom(small=True):
            over.putpixel((x + p, y + q), (*col, 255))
    scaling = {"type": "nine_slice", "width": size, "height": size, "border": 17, "stretch_inner": True}
    return back, over, {"gui": {"scaling": scaling}}


def light(im):
    """The same picture, with its few colours in a palette: three times smaller."""
    from PIL import Image

    colours = sorted(col for _, col in im.getcolors(1 << 16))
    if len(colours) > 256:
        return im
    number = {col: k for k, col in enumerate(colours)}
    out = Image.new("P", im.size)
    out.putdata([number[col] for col in im.getdata()])
    out.putpalette([part for col in colours for part in col[:3]])
    out.info["transparency"] = bytes(col[3] for col in colours)
    return out


def files(sheets):
    """path -> picture or JSON: a texture for each window, the font that names them, and the paper of the texts."""
    out = {}
    providers = [{"type": "space", "advances": {START: -8, END: -(W + 1 - 8)}}]
    for k, (name, im) in enumerate(sheets.items()):
        out[f"assets/minijeux/textures/font/fenetre_{name}.png"] = light(im)
        providers.append(
            {
                "type": "bitmap",
                "file": f"minijeux:font/fenetre_{name}.png",
                "height": im.height,
                "ascent": 13,  # the title starts six pixels below the top
                "chars": [chr(0xE100 + k)],
            }
        )
    out["assets/minijeux/font/fenetre.json"] = {"providers": providers}
    out["assets/minijeux/items/vide.json"] = {"model": {"type": "minecraft:empty"}}
    back, over, scaling = paper()
    for name, im in (("background", back), ("frame", over)):
        path = f"assets/minijeux/textures/gui/sprites/tooltip/hanami_{name}.png"
        out[path], out[path + ".mcmeta"] = im, scaling
    return out
