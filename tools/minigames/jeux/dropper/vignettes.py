"""Small pictures of the six levels of the Dropper, for the window that chooses one (rendu/vignettes.py)."""

import math

from rendu.vignettes import BLACK, GOLD, WHITE, H, W, mix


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


SCENES = (puits, abysses, festin, forge, cosmos, manoir)  # in the order of the maps
