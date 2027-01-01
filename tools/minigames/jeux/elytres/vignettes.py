"""Small pictures of the six maps of the race with wings, for the window that chooses one (rendu/vignettes.py)."""

import math

from rendu.vignettes import BLACK, GOLD, WHITE, H, W, mix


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


SCENES = (envol, tempete, canyon, neons, bonsai, enfers)  # in the order of the maps
