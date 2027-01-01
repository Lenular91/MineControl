"""Small pictures of the three maps of Hide and Seek, for the window that chooses one (rendu/vignettes.py)."""

from rendu.vignettes import BLACK, W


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


SCENES = (village, port, maudit)  # in the order of the maps
