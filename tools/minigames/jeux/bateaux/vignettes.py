"""Small pictures of the six tracks, for the window that chooses one (rendu/vignettes.py)."""

import math

from rendu.vignettes import BLACK, GOLD, WHITE, H, W, mix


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


SCENES = (jardin, fuji, fete, cratere, recif, arc)  # in the order of the maps
