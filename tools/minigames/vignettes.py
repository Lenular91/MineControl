"""A small picture of each map, for the cards of the windows (fenetres.py): 50 pixels by 22."""

import math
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
def puits(v):
    v.sky((26, 40, 58), (16, 24, 40))
    for k in range(5):  # down a well: rings of stone, water at the bottom
        half, col = 24 - 4 * k, mix((96, 104, 118), (30, 38, 56), k / 4)
        v.box(25 - half, 2 * k, 2 * half, H - 3 * k, col)
        v.box(25 - half + 2, 2 * k + 1, 2 * half - 4, H - 3 * k - 2, mix(col, BLACK, 0.45))
    v.box(16, 9, 18, 7, (72, 160, 236))
    v.box(18, 11, 8, 1, (170, 220, 255))
    v.box(24, 13, 7, 1, (170, 220, 255))
    v.rope(9, 5)
    v.rope(41, 8)


def abysses(v):
    v.sky((34, 108, 176), (6, 18, 58))
    for k in range(4):  # rays of light
        v.box(6 + 11 * k, 0, 3, 7 - k, (70, 150, 206))
    for x, y, col in ((14, 6, (244, 150, 214)), (33, 9, (150, 190, 255))):  # jellyfish
        v.box(x - 2, y - 1, 5, 1, col)
        v.box(x - 3, y, 7, 2, col)
        v.dot(x - 1, y, WHITE)
        for a in (-3, -1, 1, 3):
            v.box(x + a, y + 2, 1, 4 + abs(a) % 2, mix(col, (10, 24, 66), 0.35))
    for x, col in ((3, (228, 92, 122)), (22, (240, 150, 70)), (44, (178, 96, 220))):  # coral
        v.box(x, 16, 2, 6, col)
        v.box(x - 2, 17, 1, 3, col)
        v.box(x + 3, 15, 1, 4, col)
        v.box(x - 2, 19, 6, 1, col)
    v.stars(8, col=(170, 220, 255))


def festin(v):
    v.sky((126, 62, 48), (70, 32, 34))
    v.box(0, 18, W, 4, (112, 68, 44))
    v.box(0, 18, W, 1, (150, 96, 62))
    for x in range(9, 41):  # a bowl of noodles
        deep = round(9 * math.sqrt(max(0, 1 - ((x - 24.5) / 16) ** 2)))
        v.box(x, 10, 1, deep, (206, 58, 54))
    v.box(9, 9, 32, 2, (238, 224, 214))
    for x in range(11, 39):
        v.dot(x, 8 + (x // 2) % 2, (255, 222, 140))
    v.disc(18, 7, 2, WHITE, (255, 176, 190))
    v.dot(18, 7, (240, 96, 130))
    v.box(27, 6, 5, 3, (92, 160, 82))
    for k in range(13):  # chopsticks
        v.dot(33 + k, 8 - k // 2 - 1, (226, 178, 112))
        v.dot(35 + k, 9 - k // 2 - 1, (190, 138, 84))
    for x in (5, 45):
        v.box(x, 12, 1, 7, (226, 178, 112))
        for k, col in enumerate(((246, 158, 202), WHITE, (150, 200, 110))):
            v.box(x - 1, 9 + 3 * k, 3, 2, col)


def forge(v):
    v.sky((30, 16, 22), (112, 34, 20))
    v.box(0, 19, W, 3, (255, 128, 32))
    for x in range(0, W, 7):
        v.box(x, 18 + x % 2, 4, 1, (255, 206, 92))
    red, dark = (198, 44, 44), (128, 24, 34)
    v.box(17, 5, 17, 12, red)  # the mask of an oni
    v.box(18, 17, 15, 1, dark)
    v.box(16, 7, 1, 8, dark)
    v.box(34, 7, 1, 8, dark)
    for s in (-1, 1):
        for k in range(5):
            v.box(25 + s * (5 + k // 2), 4 - k, 2, 1, (240, 226, 196))
        v.box(25 + s * 5 - 1, 8, 3, 2, GOLD)
        v.dot(25 + s * 5, 9, BLACK)
        v.box(25 + s * 4 - 1, 6, 4, 1, BLACK)
        v.box(25 + s * 3, 12, 1, 4, WHITE)
    v.box(21, 13, 9, 2, BLACK)
    for a in range(21, 30, 2):
        v.dot(a, 13, WHITE)
    v.box(24, 10, 3, 2, dark)
    for x in (6, 43):  # chains
        for y in range(0, 13, 3):
            v.box(x, y, 2, 2, (118, 112, 128))


def cosmos(v):
    v.sky((14, 10, 48), (84, 50, 128))
    v.stars(34, col=(214, 214, 255))
    for k in range(60):  # the milky way
        x = v.random.randrange(W)
        v.dot(x, 17 - x // 4 + v.random.randint(-2, 2), mix((150, 120, 220), WHITE, v.random.random()))
    v.disc(40, 6, 4, (255, 240, 206), (232, 206, 180))
    for x, y, col in ((9, 6, WHITE), (24, 13, (255, 158, 178))):  # paper cranes
        for a in range(5):
            v.box(x - 1 - a, y - a // 2 - 1, 1, 2, col)
            v.box(x + 1 + a, y - a // 2 - 1, 1, 2, mix(col, (90, 80, 140), 0.3))
        v.box(x - 1, y, 3, 2, col)
        v.dot(x + 3, y + 1, col)
    for x in (4, 38):
        v.box(x, 19, 11, 3, (206, 204, 240))
        v.box(x + 2, 18, 6, 1, WHITE)


def manoir(v):
    v.sky((34, 26, 54), (74, 60, 88))
    v.disc(9, 6, 4, (226, 232, 214), (182, 190, 178))
    wall, roof = (52, 40, 48), (20, 14, 26)
    v.roof(27, 9, 29, roof, wall, (255, 190, 86), 11)
    v.roof(27, 2, 17, roof, wall, (255, 190, 86), 5)
    v.box(25, 17, 5, 5, BLACK)
    for x in (3, 46):  # dead trees
        v.box(x, 8, 1, 14, BLACK)
        for k in range(4):
            v.dot(x - 1 - k // 2, 11 - k, BLACK)
            v.dot(x + 1 + k // 2, 13 - k, BLACK)
    v.box(0, 20, W, 2, (32, 26, 38))
    for x, y in ((12, 14), (43, 5)):  # souls
        v.box(x - 1, y, 3, 3, (150, 236, 236))
        v.dot(x, y + 3, (150, 236, 236))
        v.dot(x, y + 1, WHITE)


# ---------------------------------------------------------------------- Jump
def ascension(v):
    v.sky((72, 92, 168), (250, 170, 178))
    v.hill(25, 6, 26, (98, 108, 128))
    for k, (x, y) in enumerate(((10, 18), (17, 16), (33, 15), (37, 18), (27, 11), (20, 12))):
        v.box(x, y, 4, 1, (206, 184, 150) if k % 2 else (150, 196, 110))
    v.roof(25, 0, 9, (178, 48, 58), (246, 230, 214), None, 4)
    v.blossom(6, 15, 4)
    v.blossom(44, 13, 5)
    v.box(6, 19, 1, 3, (92, 58, 62))
    v.box(44, 18, 1, 4, (92, 58, 62))


def falaise(v):
    v.sky((126, 164, 214), (222, 236, 248))
    v.hill(38, 2, 20, (120, 140, 168), WHITE, 6)
    for x in range(26):  # the wall, and its ledges to and fro
        v.box(x, 3 + x // 5 + (x * 7 % 3 == 0), 1, H, (150, 186, 220))
        v.box(x, 3 + x // 5 + (x * 7 % 3 == 0), 1, 2, WHITE)
    for k, y in enumerate((9, 13, 17)):
        v.box(3 + 3 * (k % 2), y, 17, 1, (74, 104, 146))
        v.box(3 + 3 * (k % 2), y - 1, 17, 1, WHITE)
    for x, y in ((31, 11), (42, 13), (36, 15)):  # firs
        for k in range(6):
            v.box(x - k // 2, y + k, 2 * (k // 2) + 1, 1, (44, 88, 84) if k % 2 else (232, 242, 250))
    v.box(0, 20, W, 2, (170, 214, 240))
    v.stars(16)


def squelette(v):
    v.sky((26, 6, 14), (92, 18, 26))
    v.disc(39, 7, 5, (222, 48, 48), (164, 26, 38))
    bone, shade = (232, 224, 204), (170, 158, 144)
    v.box(13, 3, 13, 9, bone)  # the skull
    v.box(14, 2, 11, 1, bone)
    v.box(15, 12, 9, 4, bone)
    v.box(12, 5, 1, 5, shade)
    for x in (15, 21):
        v.box(x, 6, 4, 4, BLACK)
        v.dot(x + 1, 8, (255, 70, 60))
    v.box(19, 10, 1, 2, BLACK)
    for a in range(15, 24, 2):
        v.box(a, 13, 1, 3, shade)
    for k in range(3):  # its ribs, out of the water
        v.box(12 - 3 * k, 17 + k, 15 + 6 * k, 1, bone if k % 2 == 0 else shade)
    for a in range(4):  # a hand
        v.box(32 + 3 * a, 14 - (a in (1, 2)) * 2, 2, 6, bone)
    v.box(32, 18, 11, 3, bone)
    v.box(0, 20, W, 2, (12, 10, 22))


# ---------------------------------------------------------------------- Hide and Seek
def village(v):
    v.sky((40, 44, 92), (120, 84, 140))
    v.disc(41, 5, 3, (255, 238, 200), (240, 212, 178))
    v.stars(9, 9)
    v.roof(12, 9, 17, (54, 40, 68), (150, 104, 84), (255, 206, 110), 8)
    v.roof(35, 12, 15, (54, 40, 68), (150, 104, 84), (255, 206, 110), 6)
    v.blossom(24, 9, 4)
    v.box(24, 13, 1, 8, (92, 58, 62))
    v.box(0, 20, W, 2, (74, 110, 74))
    v.rope(3, 7)


def port(v):
    v.sky((96, 78, 160), (255, 164, 108))
    v.disc(16, 12, 5, (255, 226, 150), (255, 202, 116))
    v.box(0, 14, W, 8, (70, 84, 150))
    for y in range(14, 21, 2):
        v.box(12 + y % 4, y, 8, 1, (255, 196, 130))
    v.box(24, 15, 17, 3, (88, 52, 48))  # a boat and its sail
    v.box(26, 18, 13, 1, (62, 36, 40))
    v.box(32, 3, 1, 12, (62, 36, 40))
    for k in range(5):
        v.box(27, 4 + 2 * k, 11, 2, (246, 232, 214) if k % 2 == 0 else (222, 196, 184))
    v.box(44, 5, 4, 12, (240, 232, 226))  # the lighthouse
    v.box(44, 9, 4, 2, (206, 62, 58))
    v.box(43, 3, 6, 2, (255, 224, 130))
    v.box(44, 2, 4, 1, (120, 36, 46))
    v.box(41, 17, 9, 5, (72, 66, 88))
    v.box(0, 18, 9, 1, (120, 78, 58))
    for x in (2, 7):
        v.box(x, 18, 1, 4, (84, 54, 48))


def maudit(v):
    v.sky((20, 8, 20), (72, 18, 34))
    v.disc(25, 7, 5, (206, 40, 44), (150, 22, 34))
    v.torii(25, 6, (122, 30, 36))
    v.roof(8, 11, 13, (14, 10, 18), (42, 30, 36), (255, 84, 60), 8)
    for x, k in ((38, 0), (46, 1)):  # dead trees
        v.box(x, 6 + 2 * k, 1, 16, BLACK)
        for a in range(4):
            v.dot(x - 1 - a, 10 + 2 * k - a, BLACK)
            v.dot(x + 1 + a // 2, 9 + 2 * k - a, BLACK)
    for x in (15, 33, 42):  # graves and their flames
        v.box(x, 16, 3, 5, (96, 92, 106))
        v.dot(x + 1, 14, (112, 226, 236))
    v.box(0, 20, W, 2, (18, 12, 22))


# ---------------------------------------------------------------------- Course en élytres
def wing(v, x, y, col, edge):
    """Somebody who glides, seen from behind."""
    for k in range(6):
        for s in (-1, 1):
            v.box(x + s * k, y - k // 2, 1, 4 - k // 2, edge if k == 5 else col)
    v.box(x, y - 1, 1, 5, (60, 44, 60))


def envol(v):
    v.sky((112, 98, 190), (255, 168, 134))
    v.disc(38, 9, 4, (255, 236, 190))
    v.hill(17, 2, 19, (104, 96, 132), snow=(246, 242, 250), deep=7)
    for x in range(1, 50, 6):  # the cherry forest
        v.blossom(x, 20, 3)
    v.box(26, 17, 24, 5, (70, 130, 214))
    v.torii(38, 11)
    for a in range(24):  # a golden ring
        t = a * math.tau / 24
        v.dot(round(16 + 7 * math.cos(t)), round(10 + 7 * math.sin(t)), GOLD)
    wing(v, 16, 10, (255, 183, 213), WHITE)


def tempete(v):
    v.sky((18, 22, 50), (56, 70, 120))
    v.disc(41, 5, 4, (226, 232, 250), (170, 180, 216))
    v.box(0, 18, W, 4, (30, 62, 124))
    for x in range(0, W, 5):
        v.box(x, 18, 2, 1, (130, 170, 226))
    for x, y in ((6, 0), (7, 3), (5, 6), (6, 9), (4, 12)):  # lightning
        v.box(x, y, 1, 3, (214, 240, 255))
    green, gold = (52, 150, 140), (236, 196, 92)
    for a in range(60):  # the dragon rises in coils
        t = a / 59
        x, y = round(26 + (9 - 3 * t) * math.cos(t * 10)), round(19 - 13 * t)
        v.box(x - 1, y, 3, 2, green if a % 5 else (220, 84, 60))
    v.box(18, 3, 7, 4, green)
    v.box(14, 4, 5, 2, green)
    v.dot(20, 4, gold)
    v.box(23, 0, 1, 3, gold)
    v.box(25, 1, 1, 2, gold)
    wing(v, 41, 13, (143, 224, 255), WHITE)


def hoop(v, x, y, r=6, col=GOLD):
    for a in range(24):
        t = a * math.tau / 24
        v.dot(round(x + r * math.cos(t)), round(y + r * math.sin(t)), col)


def canyon(v):
    v.sky((110, 160, 226), (255, 214, 160))
    bands = ((214, 116, 66), (236, 196, 160), (190, 84, 52), (226, 164, 70), (150, 70, 52))
    for y in range(3, H):  # two walls, in beds of rock, and the river between them
        gap = max(3, 15 - (y - 3) // 2)
        for x in range(W):
            if abs(x - 25) > gap + (y // 3 % 2):
                v.dot(x, y, bands[(y + x // 17) // 2 % 5])
    v.box(21, 18, 9, 4, (70, 140, 224))
    for x in (8, 41):  # falls
        v.box(x, 5, 2, 15, (190, 226, 255))
        v.box(x, 19, 3, 2, WHITE)
    for x, col in ((2, (214, 62, 40)), (12, (240, 150, 44)), (37, (240, 180, 50)), (47, (214, 62, 40))):
        v.disc(x, 3, 3, col, mix(col, BLACK, 0.25))
    hoop(v, 25, 9)
    wing(v, 25, 9, (255, 150, 90), WHITE)


def neons(v):
    v.sky((22, 12, 52), (110, 40, 130))
    lit = ((255, 226, 150), (143, 224, 255), (255, 143, 224), (40, 30, 66))
    for x, y, wide in ((0, 5, 9), (10, 9, 6), (17, 12, 6), (28, 11, 6), (35, 7, 6), (42, 2, 8)):
        v.box(x, y, wide, H - y, (18, 14, 32))
        for a in range(x + 1, x + wide - 1, 2):
            for b in range(y + 2, H, 2):
                v.dot(a, b, v.random.choice(lit))
    for x, y, col in ((8, 6, (255, 90, 190)), (40, 5, (90, 220, 255)), (33, 12, (150, 240, 90))):  # signs
        v.box(x, y, 3, 10, col)
        for b in range(y + 1, y + 9, 2):
            v.dot(x + 1, b, BLACK)
    for x, y, col in ((14, 3, (255, 90, 80)), (31, 5, (255, 206, 104))):  # flying cars
        v.box(x, y, 4, 1, col)
        v.dot(x + 4, y, WHITE)
    hoop(v, 24, 8, 6, (255, 143, 224))
    wing(v, 24, 8, (143, 224, 255), WHITE)


def bonsai(v):
    v.sky((96, 176, 250), (220, 242, 255))
    v.box(17, 18, 17, 4, (52, 84, 190))
    v.box(16, 17, 19, 1, GOLD)
    for x, y in ((25, 16), (25, 14), (24, 12), (25, 10), (27, 9), (22, 11), (20, 10)):
        v.box(x, y, 2, 2, (104, 70, 54))
    v.blossom(18, 8, 4)
    v.blossom(25, 5, 5)
    v.blossom(33, 8, 4)
    for x in (*range(0, 14, 2), *range(37, 50, 2)):  # grass, higher than the riders
        high = v.random.randrange(6, 16)
        v.box(x, H - high, 1, high, (70, 160, 60) if x % 4 else (120, 200, 76))
        v.dot(x + 1, H - high - 1, (150, 220, 96))
    for s in (-1, 1):  # a butterfly
        v.box(43 + 2 * s, 3, 2, 3, (255, 150, 50))
        v.box(43 + 2 * s, 6, 1, 2, (255, 206, 104))
    v.box(43, 3, 1, 5, BLACK)
    wing(v, 8, 6, (255, 183, 213), WHITE)


def enfers(v):
    v.sky((52, 8, 14), (164, 36, 28))
    v.disc(41, 5, 4, (232, 66, 46), (150, 26, 26))
    v.hill(4, 6, 10, (34, 24, 34))
    v.hill(47, 11, 8, (34, 24, 34))
    bone, dark = (236, 226, 204), (120, 104, 96)
    v.disc(25, 6, 6, bone, (206, 192, 168))
    v.box(21, 10, 9, 4, bone)
    for x in (21, 26):
        v.box(x, 5, 3, 3, BLACK)
        v.dot(x + 1, 6, (120, 236, 246))
    v.box(24, 9, 2, 2, dark)
    for x in range(21, 30, 2):
        v.box(x, 12, 1, 2, dark)
    for y in (15, 18, 21):  # ribs
        v.box(14, y, 22, 1, bone)
        v.dot(13, y - 1, bone)
        v.dot(36, y - 1, bone)
    v.box(24, 14, 2, 8, bone)
    for x, y in ((9, 9), (16, 4), (35, 12), (44, 14)):  # souls
        v.box(x, y, 1, 2, (120, 220, 250))
        v.dot(x, y - 1, WHITE)
    wing(v, 9, 16, (143, 224, 255), WHITE)


# ---------------------------------------------------------------------- Course de bateaux
def way(v, col, edge, middle=25, bend=9):
    """The ice, from below the eye to the horizon."""
    for y in range(11, H):
        t = (y - 11) / 10
        x, wide = round(middle + bend * (1 - t) ** 2), round(2 + 11 * t)
        v.box(x - wide, y, 2 * wide + 1, 1, col[y % 2] if isinstance(col, list) else col)
        for a in (-wide - 1, wide + 1):
            v.box(x + a, y, 1, 1, edge[(y // 2) % len(edge)])


def boat(v, x=25, y=16, col=(196, 128, 84)):
    """A racer in a boat, from behind."""
    v.box(x - 4, y, 9, 3, col)
    v.box(x - 3, y + 3, 7, 1, mix(col, BLACK, 0.4))
    v.box(x - 2, y - 2, 5, 3, (255, 143, 190))
    v.box(x - 1, y - 5, 3, 3, (96, 62, 48))
    for s in (-1, 1):
        for k in range(3):
            v.dot(x + s * (5 + k), y + k, (232, 196, 150))


def jardin(v):
    v.sky((30, 26, 74), (92, 80, 150))
    v.disc(9, 5, 3, (240, 240, 255))
    v.box(0, 12, W, 10, (66, 104, 70))
    v.torii(34, 5)
    for x in (4, 13, 45):
        v.blossom(x, 11, 4)
    way(v, (150, 196, 250), (WHITE, (206, 62, 58)))
    boat(v)


def fuji(v):
    v.sky((112, 162, 230), (222, 234, 248))
    v.hill(14, 1, 24, (110, 122, 156), snow=WHITE, deep=8)
    v.box(0, 13, W, 9, (236, 242, 250))
    for x in (3, 42, 47):
        for k in range(4):
            v.box(x - k, 6 + 2 * k, 2 * k + 1, 2, (52, 92, 82) if k % 2 else WHITE)
    way(v, (142, 190, 250), (WHITE, (206, 62, 58)))
    boat(v)
    v.stars(16)


def fete(v):
    v.sky((22, 16, 48), (96, 50, 104))
    for x, y, col in ((10, 4, (255, 143, 224)), (40, 5, (143, 224, 255)), (26, 3, GOLD)):  # fireworks
        for a in range(8):
            for r in (2, 4):
                v.dot(
                    round(x + r * math.cos(a * math.pi / 4)),
                    round(y + r * 0.8 * math.sin(a * math.pi / 4)),
                    col,
                )
    for x in (5, 45):
        v.roof(x, 8, 15, (60, 44, 70), (120, 60, 50), light=(255, 214, 130), high=10)
    way(v, (134, 170, 236), (GOLD, (206, 62, 58)))
    for x in range(1, W, 6):
        v.box(x, 9 + (x % 4 == 0), 2, 2, (255, 120, 60) if x % 4 else (255, 214, 130))
    boat(v)


def cratere(v):
    v.sky((58, 14, 10), (190, 70, 30))
    v.box(0, 14, W, 8, (255, 128, 32))
    for _ in range(20):
        v.box(v.random.randrange(W), v.random.randrange(14, 22), 3, 1, (70, 36, 34))
    red = (196, 40, 40)
    v.disc(31, 7, 7, red, (140, 24, 30))
    for x in (25, 37):  # horns
        v.box(x, 0, 2, 4, (240, 224, 190))
    for x in (27, 33):
        v.box(x, 5, 3, 2, GOLD)
    v.box(26, 10, 11, 4, BLACK)
    for x in range(26, 37, 3):
        v.box(x, 10, 1, 2, WHITE)
    way(v, (150, 190, 236), ((60, 44, 52), GOLD), bend=6)
    boat(v)


def recif(v):
    v.sky((10, 50, 100), (40, 136, 180))
    v.box(0, 15, W, 7, (214, 196, 146))
    v.disc(13, 5, 4, (66, 92, 132), (48, 68, 104))  # a whale
    v.box(8, 4, 16, 4, (66, 92, 132))
    v.box(9, 8, 12, 1, (200, 214, 226))
    v.box(24, 3, 2, 2, (66, 92, 132))
    v.box(26, 1, 2, 4, (66, 92, 132))
    v.dot(11, 6, WHITE)
    for x, y, col in ((41, 4, (240, 150, 210)), (33, 2, (180, 150, 250))):  # jellyfish
        v.disc(x, y, 2, col)
        for a in (-2, 0, 2):
            v.box(x + a, y + 2, 1, 4, mix(col, WHITE, 0.4))
    for x, col in ((3, (240, 110, 90)), (9, (255, 206, 104)), (40, (250, 130, 190)), (47, (240, 110, 90))):
        for a, h in ((-2, 4), (0, 7), (2, 5)):
            v.box(x + a, 19 - h, 1, h, col)
        v.box(x - 2, 17, 5, 1, col)
    way(v, (140, 200, 250), ((90, 190, 170), GOLD))
    boat(v)


def arc(v):
    v.sky((8, 6, 28), (44, 28, 92))
    v.stars(46)
    v.disc(9, 6, 5, (255, 240, 190), (230, 206, 150))
    v.disc(42, 6, 3, (226, 150, 84), (170, 96, 60))
    for a in range(-6, 7):
        v.dot(42 + a, 6 - a // 3, (255, 226, 170))
    bands = (
        (240, 80, 90),
        (255, 160, 70),
        (255, 226, 96),
        (120, 220, 110),
        (96, 190, 255),
        (110, 110, 240),
        (190, 100, 230),
    )
    for y in range(11, H):  # the road of rainbow
        t = (y - 11) / 10
        x, wide = round(25 + 9 * (1 - t) ** 2), round(2 + 11 * t)
        for a in range(-wide, wide + 1):
            v.dot(x + a, y, bands[min(6, (a + wide) * 7 // (2 * wide + 1))])
    boat(v)


SCENES = {
    "bateaux": (jardin, fuji, fete, cratere, recif, arc),
    "elytres": (envol, tempete, canyon, neons, bonsai, enfers),
    "dropper": (puits, abysses, festin, forge, cosmos, manoir),
    "jump": (ascension, falaise, squelette),
    "hide_seek": (village, port, maudit),
}


def scene(game, number, dot, x, y):
    """Draws the picture of a map with its corner at (x, y); number: from 1."""
    SCENES[game][number - 1](View(dot, x, y, 10 * number))
