"""A small picture of each map, for the cards of the windows (rendu/menus.py): 50 pixels by 22, until an illustration replaces it."""

from random import Random

W, H = 50, 22
BLACK, WHITE, GOLD = (12, 8, 18), (246, 242, 250), (255, 206, 104)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class View:
    """Places are pixels from the corner of the picture; what is outside is not drawn."""

    def __init__(self, dot, x, y, seed):
        self.put, self.x, self.y, self.random = dot, x, y, Random(seed)

    def dot(self, x, y, col):
        if 0 <= x < W and 0 <= y < H:
            self.put(self.x + x, self.y + y, col)

    def box(self, x, y, w, h, col):
        for a in range(x, x + w):
            for b in range(y, y + h):
                self.dot(a, b, col)

    def sky(self, top, low, bands=6):
        for y in range(H):
            self.box(0, y, W, 1, mix(top, low, (y * bands // H) / (bands - 1)))

    def disc(self, x, y, r, col, shade=None):
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if a * a + b * b <= r * r + r * 0.6:
                    dark = shade and (a + r // 3) ** 2 + (b + r // 3) ** 2 > r * r * 0.75
                    self.dot(x + a, y + b, shade if dark else col)

    def hill(self, x, y, half, col, snow=None, deep=4):
        """A mountain: its top at (x, y), as steep as it is high."""
        for b in range(y, H):
            wide = round((b - y) * half / max(1, H - y))
            self.box(x - wide, b, 2 * wide + 1, 1, col)
            if snow and b - y < deep + (b % 2):
                self.box(x - wide, b, 2 * wide + 1, 1, snow)

    def stars(self, count, high=H, col=WHITE):
        for _ in range(count):
            self.dot(self.random.randrange(W), self.random.randrange(high), col)

    def roof(self, x, y, wide, col, wall, light=None, high=5):
        """A house: the middle of its roof at (x, y), the corners turned up."""
        half = wide // 2
        self.box(x - half + 2, y + 3, wide - 3, high, wall)
        for k in range(3):
            self.box(x - half + 2 - k, y + k, 2 * (half - 2 + k) + 1, 1, col)
        self.dot(x - half - 1, y + 1, col)
        self.dot(x + half + 1, y + 1, col)
        if light:
            for a in range(x - half + 4, x + half - 3, 4):
                self.box(a, y + 5, 2, 2, light)

    def torii(self, x, y, col=(206, 62, 58)):
        self.box(x - 5, y, 11, 1, BLACK)
        self.box(x - 4, y + 1, 9, 1, col)
        self.box(x - 3, y + 3, 7, 1, col)
        for a in (-3, 3):
            self.box(x + a, y + 1, 1, H - y, col)

    def blossom(self, x, y, r, col=(246, 158, 202), light=(255, 214, 232)):
        self.disc(x, y, r, col)
        for _ in range(r * 3):
            a, b = self.random.randint(-r, r), self.random.randint(-r, r)
            if a * a + b * b < r * r:
                self.dot(x + a, y + b, light)

    def rope(self, x, y, col=(255, 156, 72), long=3):
        """A lantern at the end of its rope."""
        self.box(x, 0, 1, y, (70, 50, 60))
        self.box(x - 1, y, 3, long, col)
        self.dot(x, y + 1, (255, 236, 190))


# ---------------------------------------------------------------------- Dropper


# ---------------------------------------------------------------------- Jump


# ---------------------------------------------------------------------- Hide and Seek


# ---------------------------------------------------------------------- Course en élytres


# ---------------------------------------------------------------------- Course de bateaux


def scene(draw, number, dot, x, y):
    """Draws the picture of a map with its corner at (x, y); number: of this map in its game, from 1."""
    draw(View(dot, x, y, 10 * number))


def picture(draw, number):
    """The same, twice as large and its slopes kept smooth, as the windows need it."""
    from rendu.pieces import blank, doubled

    grid = [[None] * W for _ in range(H)]

    def dot(x, y, col):
        grid[y][x] = tuple(col)

    scene(draw, number, dot, 0, 0)
    im = blank(2 * W, 2 * H)
    im.putdata([(*(col or BLACK), 255) for line in doubled(grid) for col in line])
    return im
