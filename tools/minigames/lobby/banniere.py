"""The picture at the top of the player list, sent with the pack as letters of a font.

The game draws the list ten pixels from the top of the screen, over the pills (hud.py), and nothing moves it.
So its header starts with an opaque picture that hides them, and empty lines push the names below it.
"""

from random import Random

from rendu.fenetres import INK, LINE, PALE, PETAL, PINK, SNOW, Sheet, light, mix
from rendu.hud import GL

WIDE, HIGH = 280, 45  # a header wider than the window minus 50 would be cut in two lines
TILE = WIDE // 2  # a letter is 256 pixels wide at most
FIRST = 10  # where the game puts the first line of the list
SHIFT = 7 + FIRST - 1  # « ascent » of a letter that starts one pixel under the top of the screen
LINES = -(-(HIGH + 1 - FIRST) // 9)
LETTERS, BACK = "\ue000\ue001", "\uf801"
TEXT = (
    f"<shadow:#00000000><white><font:minijeux:banniere>{LETTERS[0]}{BACK}{LETTERS[1]}</font></white></shadow>"
)
KANJI = """
..#....#... ########### ..#....#... ...#..#.... ..##..#..#. ..#...#.#.. .##...##... #.#...#.... ..#...#...# ..#...#...# ..#....###.
.#######... .#.....#... .#######... .#.....#... .#######... .#.....#... .#######... ...#.#..... ...#.#....# ..#..#....# ##....####.
"""


class Banner(Sheet):
    """A night garden, its village far away, and the name of the server between two gates."""

    def __init__(self, name):
        from PIL import Image, ImageDraw

        self.h, self.random = HIGH, Random(7)
        self.im = Image.new("RGBA", (WIDE, HIGH), (*INK, 255))
        self.d = ImageDraw.Draw(self.im)
        for y in range(1, HIGH - 1):  # the night, in flat bands
            self.box(1, y, WIDE - 2, 1, mix((20, 14, 40), (84, 44, 98), (y // 5) * 5 / HIGH))
        for _ in range(34):
            self.dot(self.random.randrange(3, WIDE - 3), self.random.randrange(2, 22), (150, 140, 190))
        self.moon(206, 14, 9)
        self.skyline(HIGH - 5, seed=11, col=(34, 20, 56), x0=1, x1=WIDE - 1)
        self.box(1, HIGH - 4, WIDE - 2, 3, (22, 13, 38))
        for x in (62, WIDE - 63):
            self.torii(x, HIGH - 3, 34, 28)
        self.petals(26, 6, 8, WIDE - 6, HIGH - 4)
        self.title(name)
        self.branch(WIDE - 2, 3, 70, seed=9)
        self.mirrored(66, seed=14)
        for x, rope in ((14, 14), (34, 10), (WIDE - 15, 14), (WIDE - 36, 11)):
            self.lantern(x, 6, rope=rope)
        self.d.rectangle((0, 0, WIDE - 1, HIGH - 1), outline=(*INK, 255))
        self.d.rectangle((1, 1, WIDE - 2, HIGH - 2), outline=(*LINE, 255))
        self.box(2, HIGH - 2, WIDE - 4, 1, PETAL)

    def dot(self, x, y, col):
        if 0 <= x < WIDE and 0 <= y < HIGH:
            self.im.putpixel((x, y), (*col, 255))

    def mirrored(self, long, seed):
        """A branch that comes in from the left."""
        from PIL import ImageDraw, ImageOps

        self.im = ImageOps.mirror(self.im)
        self.branch(WIDE - 2, 4, long, seed=seed)
        self.im = ImageOps.mirror(self.im)
        self.d = ImageDraw.Draw(self.im)

    def title(self, name):
        """In large letters, a shadow under them, and the two characters of hanami below."""
        big, text = 3, name.upper()
        wide = sum((len(GL[c][0]) + 1) * big for c in text) - big
        left, top = (WIDE - wide) // 2, 6
        for down, shade in ((2, INK), (0, None)):
            x = left
            for c in text:
                for j, row in enumerate(GL[c]):
                    for k, bit in enumerate(row):
                        if bit == "1":
                            col = shade or mix(SNOW, PINK, j / 6)
                            self.box(x + k * big + down // 2, top + j * big + down, big, big, col)
                x += (len(GL[c][0]) + 1) * big
        x = WIDE // 2 - 13
        for glyph in KANJI.strip().splitlines():
            for shade, col in ((1, INK), (0, PALE)):
                for j, row in enumerate(glyph.split()):
                    for k, bit in enumerate(row):
                        if bit == "#":
                            self.dot(x + k + shade, 30 + j + shade, col)
            x += 15
        for side in (-1, 1):
            self.box(WIDE // 2 + side * 30 - 10, 35, 20, 1, PETAL)
            self.bloom(WIDE // 2 + side * 44, 35)


def files(name):
    """path -> picture or JSON: the picture in two letters, and the font that names them."""
    im = Banner(name).im
    out, providers = {}, [{"type": "space", "advances": {BACK: -1}}]
    for k, letter in enumerate(LETTERS):
        file = f"font/banniere_{k}.png"
        out[f"assets/minijeux/textures/{file}"] = light(im.crop((k * TILE, 0, (k + 1) * TILE, HIGH)))
        providers.append(
            {
                "type": "bitmap",
                "file": f"minijeux:{file}",
                "height": HIGH,
                "ascent": SHIFT,
                "chars": [letter],
            }
        )
    out["assets/minijeux/font/banniere.json"] = {"providers": providers}
    return out
