"""What the windows need besides their drawing (pieces.py, cadre.py): the paper behind their texts, and the brush of two modules
that draw a picture dot by dot: the tasks of the impostor and the banner of the server.
"""

import re
from random import Random

from rendu.hud import GL as HUD
from rendu.hud import ICONS, PAL

GL = HUD | {"&": ["01000", "10100", "10100", "01000", "10101", "10010", "01101"]}  # « Hide & Seek »
W = 176  # of every window of the game, and where its squares are
SLOT, LEFT, TOP = 18, 7, 17
TOOLTIP = "minijeux:hanami"
INK, NIGHT, DUSK, PLUM = (10, 6, 18), (24, 16, 44), (34, 23, 60), (58, 36, 84)
LINE, PINK, PALE, PETAL = (112, 76, 140), (255, 158, 207), (255, 217, 234), (236, 128, 180)
BARK, BARK2, SNOW = (92, 58, 62), (62, 38, 48), (255, 246, 250)
WELL, WELL_IN, WELL_UP, WELL_DOWN = (18, 11, 33), (30, 20, 52), (8, 4, 16), (96, 66, 124)
soft = lambda text: text.replace(" ", "\u00a0")  # a plain space would end the argument of a window


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class Sheet:
    """One background. Places are pixels from the corner of the window; squares are (row, column)."""

    def __init__(self, rows, seed=1):
        from PIL import Image, ImageDraw

        self.rows, self.h, self.random = rows, TOP + SLOT * rows + 1, Random(seed)
        self.im = Image.new("RGBA", (W, self.h))
        self.d = ImageDraw.Draw(self.im)

    def dot(self, x, y, col):
        if 0 <= x < self.im.width and 0 <= y < self.im.height:
            self.im.putpixel((x, y), (*col, 255))

    def box(self, x, y, w, h, col):
        self.d.rectangle((x, y, x + w - 1, y + h - 1), fill=(*col, 255))

    def square(self, row, column):
        return LEFT + SLOT * column, TOP + SLOT * row

    def plate(self, x, y, w, h, col, night=0.72):
        """A board of dyed wood, with its colour on the left."""
        self.box(x, y, w, h, mix(col, INK, night))
        self.box(x, y, w, 1, mix(col, INK, 0.42))
        self.box(x, y + h - 1, w, 1, mix(col, INK, 0.86))
        self.box(x, y, 2, h, col)
        self.box(x + 2, y, 1, h, mix(col, INK, 0.55))

    def well(self, x, y):
        """The place of an item, as in the other windows."""
        from rendu.pieces import CELLS

        edge, inside = CELLS["calme"]
        self.box(x + 1, y, SLOT - 2, SLOT, edge)
        self.box(x, y + 1, SLOT, SLOT - 2, edge)
        self.box(x + 1, y + 1, SLOT - 2, SLOT - 2, inside)
        self.box(x + 1, y + 1, SLOT - 2, 1, mix(inside, INK, 0.5))

    def wells(self, squares):
        for row, column in squares:
            self.well(*self.square(row, column))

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


# ---------------------------------------------------------------------- the windows
# ---------------------------------------------------------------------- how the menu plugin writes them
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


def files():
    """path -> picture or JSON: the paper behind the texts, and the star of the favourites of a chest without our windows."""
    out = {"assets/minijeux/items/vide.json": {"model": {"type": "minecraft:empty"}}}
    back, over, scaling = paper()
    for name, im in (("background", back), ("frame", over)):
        path = f"assets/minijeux/textures/gui/sprites/tooltip/hanami_{name}.png"
        out[path], out[path + ".mcmeta"] = im, scaling
    return out
