"""Small pictures of the three maps of the Jump, for the window that chooses one (rendu/vignettes.py)."""

from rendu.vignettes import BLACK, WHITE, H, W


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


SCENES = (ascension, falaise, squelette)  # in the order of the maps
