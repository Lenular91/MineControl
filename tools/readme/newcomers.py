"""The cards of the latest minigames: smiths, painters, banners and a palace (games.py)."""

import numpy as np

from art import NIGHT, Art, canopy, mix, petals
from scene import H, W, clouds, night, player


def _lantern(art: Art, x: int, y: int, color: str = "ff9a4c") -> None:
    art.light(x, y, [(16, 0.10), (10, 0.16), (6, 0.22)], color)
    art.rect(x - 3, y - 4, x + 3, y + 4, color)
    art.rect(x - 1, y - 3, x + 1, y + 3, mix(color, "fff6da", 0.6))
    art.rect(x - 2, y - 5, x + 2, y - 5, "3a1d1a")
    art.rect(x - 2, y + 5, x + 2, y + 5, "3a1d1a")


def _splash(art: Art, x: float, y: float, size: float, color: str, seed: int) -> None:
    """A stain of paint with uneven sides, wider than high."""
    r = np.random.default_rng(seed)
    angle = np.arctan2((art.y - y) * 2, art.x - x)
    edge = size * (1 + sum(r.uniform(0.05, 0.16) * np.sin(k * angle + r.uniform(0, 6)) for k in (2, 3, 5, 7)))
    far = np.hypot(art.x - x, (art.y - y) * 2)
    art.paint(far < edge, color)
    art.tint((far < edge) & (far > edge - 3) & (art.y > y), "2b1d3a", 0.25)
    for _ in range(7):
        a, d = r.uniform(0, 6.28), size * r.uniform(1.15, 1.6)
        art.rect(x + d * np.cos(a), y + d * np.sin(a) / 2, x + d * np.cos(a) + r.integers(0, 3), y + d * np.sin(a) / 2, color)


def gun_game() -> Art:
    """Forges at night: one fires an arquebus, the other only has a fan left."""
    art = Art(W, H)
    art.ramp(art.y / H, ["140b1f", "24112b", "431a30", "722a2d", "a8452b"], between=3)
    for x, wide, tall in ((0, 44, 50), (50, 34, 38), (90, 30, 46), (126, 32, 36), (162, 42, 54)):
        art.rect(x, 78 - tall, x + wide, 78, "1d1220")
        art.rect(x - 3, 74 - tall, x + wide + 3, 78 - tall, "2c1a2e")
        art.rect(x - 5, 77 - tall, x + wide + 5, 78 - tall, "120a16")
        for k in range(x + 6, x + wide - 6, 11):
            art.rect(k, 86 - tall, k + 5, 93 - tall, "ffb347" if (k + x) % 3 else "7a3a2a")
    for x in (22, 142):  # chimneys, and their smoke
        art.rect(x, 12, x + 5, 40, "1d1220")
        for k in range(5):
            art.light(x + 3 + 4 * k, 10 - 2 * k, [(7 + k, 0.13)], "c98a7a")
    art.rect(0, 78, W, H, "2a1a26")
    art.rect(0, 78, W, 79, "5a3340")
    for x in range(0, W, 14):
        art.rect(x, 85, x + 6, 85, "3a2433")
    # the hearth in the middle
    art.light(102, 70, [(40, 0.10), (26, 0.16), (14, 0.26)], "ff7a2c")
    art.rect(90, 66, 114, 80, "3a3040")
    art.rect(94, 69, 110, 77, "ff8a2c")
    art.rect(98, 71, 106, 77, "ffe08a")
    art.rect(88, 62, 116, 66, "4d4155")
    player(art, "run", 44, 86, "e0b04a", "1d1038")
    art.rect(49, 74, 68, 75, "8a5a34")  # the arquebus
    art.rect(60, 73, 72, 73, "b9bfcc")
    art.light(76, 73, [(12, 0.25), (7, 0.4)], "fff0b0")
    art.rect(74, 72, 78, 74, "fffbe6")
    for x in range(84, 150, 9):  # the shot, over the hearth
        art.rect(x, 60 + (x - 84) // 40, x + 4, 60 + (x - 84) // 40, "ffe9a8")
    player(art, "jump", 160, 80, "c8425a", "5a3020", left=True)
    fan = (np.hypot(art.x - 149, art.y - 72) < 12) & (np.abs(art.y - 72) < (149 - art.x) * 1.1)
    art.paint(fan, "ffd9e6")
    art.paint(fan & ((art.x + art.y) % 4 == 0), "e274a1")
    r = np.random.default_rng(5)
    for _ in range(60):
        x, y = r.integers(60, 150), r.integers(8, 74)
        art.dot(x, y, "ffb347" if y > 34 else "c9583a")
    return art


def peinture() -> Art:
    """A sheet of paper as large as a field, half pink and half blue."""
    art = Art(W, H)
    art.ramp(art.y / 40, ["3a2230", "54303a", "7a4a48"], between=3)
    for x in range(0, W, 26):  # the paper wall behind the desk
        art.rect(x, 0, x + 23, 24, "e9d3ae")
        art.rect(x + 11, 0, x + 12, 24, "9a6a4a")
        art.rect(x, 11, x + 23, 12, "9a6a4a")
    art.rect(0, 25, W, 30, "5a3328")
    sheet = art.y > 30
    art.paint(sheet, "f6efe2")
    art.tint(sheet & ((art.x + art.y * 3) % 17 == 0), "d9cdb8", 0.6)
    pink, blue = "ff8fc4", "6fc4f2"
    for k, (x, y, size) in enumerate(((18, 46, 26), (52, 72, 30), (20, 84, 24), (70, 44, 16), (88, 84, 15))):
        _splash(art, x, y, size, pink, k)
    for k, (x, y, size) in enumerate(((186, 48, 27), (152, 70, 28), (190, 84, 26), (134, 45, 15), (118, 62, 13))):
        _splash(art, x, y, size, blue, 20 + k)
    for x, coat, hair, left, paint in ((46, "d8527f", "3a2418", False, pink), (160, "2f7fc4", "1d1038", True, blue)):
        player(art, "run", x, 78, coat, hair, left)
        s = -1 if left else 1
        for k in range(16):  # a brush taller than they are
            art.rect(x + s * (4 + k), 74 - k, x + s * (5 + k), 74 - k, "b98a4c")
        art.rect(x + s * 20 - 5, 46, x + s * 20 + 5, 59, "4a3040")
        art.rect(x + s * 20 - 4, 54, x + s * 20 + 4, 58, "f4ead2")
        art.rect(x + s * 20 - 4, 47, x + s * 20 + 4, 53, mix(paint, "ffffff", 0.25))
        for j in range(3):  # what flies off it
            art.rect(x + s * (28 + 8 * j), 50 + 2 * j * j, x + s * (28 + 8 * j) + 2, 52 + 2 * j * j, paint)
    # the ink stone, at the edge of the sheet
    art.rect(92, 31, 114, 38, "2b2433")
    art.rect(95, 32, 111, 35, "0f0b16")
    return art


def banniere() -> Art:
    """The thief on the bridge, between a fort in autumn and a fort under the snow."""
    art = Art(W, H)
    warm = np.clip(1 - art.x / W, 0, 1)
    art.ramp(art.y / 74, ["3a3f7a", "6a6aa4", "b08fb0", "f0b89a"], between=3)
    art.tint(art.y < 74, "9fc4ea", 0.45 * (1 - warm))
    art.ramp((art.y - 74) / 18, ["3f7f9c", "2c5f80", "1f4766"], art.y >= 74)

    def fort(x: int, roof: str, snow: bool) -> None:
        art.rect(x, 40, x + 44, 74, "8d8794" if snow else "8a7468")
        for k in range(0, 45, 8):
            art.rect(x + k, 36, x + k + 4, 40, "a49eac" if snow else "a08878")
        art.rect(x + 14, 20, x + 30, 40, "f1e6d2")
        art.rect(x + 18, 26, x + 21, 31, "3a2433")
        art.rect(x + 25, 26, x + 28, 31, "3a2433")
        for k in range(7):
            art.rect(x + 8 + k, 20 - k, x + 36 - k, 20 - k, roof if not (snow and k > 1) else "f4f8ff")
        art.rect(x + 17, 56, x + 27, 74, "3a2433")
        if snow:
            art.rect(x, 34, x + 44, 36, "f4f8ff")

    fort(4, "b5402f", False)
    fort(156, "4a5f8a", True)
    autumn = ["7a2a1e", "a83c24", "d0592a", "ec8038", "f8ab54", "ffd088"]
    canopy(art, 8, 34, 14, 9, 3, 30, autumn)
    canopy(art, 58, 60, 9, 7, 8, 18, autumn)
    canopy(art, 148, 60, 8, 6, 9, 16, ["8fa3c4", "a9bbd8", "c3d2e8", "dbe6f6", "eef4ff", "ffffff"])
    r = np.random.default_rng(3)
    for _ in range(60):
        art.dot(r.integers(116, W), r.integers(0, 74), "ffffff")
    for x in range(44, 161):  # the bridge
        y = 73 - round(9 * np.sin((x - 44) / 116 * np.pi))
        art.rect(x, y, x, y + 4, "a8322c")
        art.dot(x, y, "e8604c")
        if x % 12 == 0:
            art.rect(x, y - 8, x + 1, y, "a8322c")
    x, y = 108, 63
    art.light(x, y - 8, [(26, 0.10), (17, 0.16), (11, 0.22)], "ffe07a")
    player(art, "run", x, y, "d0592a", "5a3020", left=True)
    art.rect(x + 5, y - 32, x + 6, y - 8, "6b4a2e")
    for k in range(18):  # a blue banner, stolen from the snow
        d = round(1.6 * np.sin(k / 3))
        art.rect(x + 7 + k, y - 32 + d, x + 7 + k, y - 20 + d, "3f7fd0" if 3 < k < 15 else "2c5fa8")
        if 6 < k < 12:
            art.rect(x + 7 + k, y - 28 + d, x + 7 + k, y - 24 + d, "eaf2ff")
    player(art, "run", 142, 67, "3f7fc4", "1d1038", left=True)
    return art


def pictionary() -> Art:
    """The paper theatre: somebody paints a large cat, the others put their hands up."""
    art = Art(W, H)
    night(art, ["1a1242", "34205e", "6b3a78", "b0648a"], None, 4)
    art.rect(38, 4, 166, 66, "7a2a34")
    art.rect(38, 4, 166, 7, "c8494a")
    art.rect(44, 10, 160, 62, "fdf6e6")
    ink = "2b2347"
    # the cat
    cat = np.hypot((art.x - 96) / 1.15, art.y - 38) < 17
    art.paint(cat, "f2a65a")
    for side in (-1, 1):
        for k in range(9):
            art.rect(96 + side * (15 - k // 2) - 2, 27 - k, 96 + side * (12 - k // 3) + 2, 27 - k, "f2a65a")
        art.rect(96 + side * 8 - 1, 33, 96 + side * 8 + 1, 37, ink)
        for j in (40, 44):
            art.rect(min(96 + side * 12, 96 + side * 26), j, max(96 + side * 12, 96 + side * 26), j, ink)
    art.paint(np.abs(np.hypot((art.x - 96) / 1.15, art.y - 38) - 17) < 1.1, ink)
    art.rect(94, 40, 98, 42, "e2607a")
    art.rect(90, 45, 102, 45, ink)
    for x in range(118, 139):  # the line that is being painted
        y = 46 + round(6 * np.sin(x / 5))
        art.rect(x, y, x + 1, y + 1, "4aa3f0")
    for k, c in enumerate(("e8455c", "f7c948", "5fbf6a", "4aa3f0", "a86fd8")):  # pots
        art.rect(149, 13 + 9 * k, 156, 19 + 9 * k, c)
        art.rect(149, 13 + 9 * k, 156, 14 + 9 * k, mix(c, "ffffff", 0.4))
    art.rect(0, 74, W, H, "3a1f3f")
    art.rect(0, 74, W, 75, "7f4a68")
    player(art, "jump", 140, 74, "5fbf6a", "3a2418", left=True)
    for k in range(9):
        art.rect(136 - k // 2, 60 - k, 137 - k // 2, 60 - k, "b98a4c")
    for x, coat, hair in ((26, "d43a35", "5a3020"), (58, "3f7fc4", "1d1038"), (90, "e0a03c", "3a2418"), (182, "8a4a9e", "5a3020")):
        art.rect(x - 7, 84, x + 7, H, coat)  # from behind
        art.rect(x - 5, 73, x + 5, 83, hair)
        if x != 58:
            art.rect(x + 8, 70, x + 10, 88, coat)
            art.rect(x + 8, 66, x + 10, 70, "f2c6a4")
    for x, y in ((14, 18), (190, 18)):
        _lantern(art, x, y)
    art.rect(52, 60, 64, 70, "fff1cf")  # « ? »
    art.rect(56, 62, 60, 62, ink)
    art.rect(60, 62, 60, 64, ink)
    art.rect(58, 65, 59, 66, ink)
    art.rect(58, 68, 59, 68, ink)
    return art


def telephone() -> Art:
    """One story in four sheets: a sentence, a drawing, a sentence, another drawing."""
    art = Art(W, H)
    night(art, ["111038", "231a52", "3f2a6a", "6a4482"], (176, 18, 10), 9)
    ink = "2b2347"

    def sheet(x: int, y: int) -> None:
        art.rect(x + 2, y + 2, x + 40, y + 48, "0d0a24")
        art.rect(x, y, x + 38, y + 46, "fdf6e6")
        art.rect(x, y, x + 38, y + 2, "f0b89a")

    def words(x: int, y: int, lines: tuple[int, ...]) -> None:
        r = np.random.default_rng(x)
        for k, wide in enumerate(lines):
            at = x + 5
            while at < x + 5 + wide:
                step = int(r.integers(3, 8))
                art.rect(at, y + 12 + 8 * k, min(at + step, x + 33), y + 13 + 8 * k, ink)
                at += step + 3

    for k, y in enumerate((20, 10, 18, 9)):
        sheet(8 + 49 * k, y)
        if k < 3:
            for j in range(4):
                art.rect(48 + 49 * k + 2 * j, 40 + (j % 2), 49 + 49 * k + 2 * j, 41 + (j % 2), "ffd65c")
    words(8, 20, (26, 20, 25, 12))
    # a fish on a bicycle...
    x, y = 57, 10
    fish = np.hypot((art.x - x - 18) / 1.7, art.y - y - 17) < 6
    art.paint(fish, "f28a4c")
    for j in range(6):
        art.rect(x + 28 + j, y + 17 - j, x + 28 + j, y + 17 + j, "f28a4c")
    art.rect(x + 12, y + 15, x + 13, y + 16, ink)
    for c in (x + 11, x + 27):
        art.paint(np.abs(np.hypot(art.x - c, art.y - y - 35) - 6) < 0.9, ink)
    art.rect(x + 11, y + 34, x + 27, y + 34, ink)
    art.rect(x + 18, y + 24, x + 19, y + 34, ink)
    words(106, 18, (22, 27, 16))
    # ...which became a train
    x, y = 155, 9
    art.rect(x + 5, y + 18, x + 32, y + 32, "e2607a")
    art.rect(x + 5, y + 10, x + 16, y + 18, "e2607a")
    art.rect(x + 8, y + 13, x + 13, y + 17, "bfe6ff")
    art.rect(x + 25, y + 10, x + 28, y + 18, ink)
    art.rect(x + 23, y + 8, x + 30, y + 10, "b9bfcc")
    for c in (x + 11, x + 26):
        art.paint(np.hypot(art.x - c, art.y - y - 35) < 4.5, ink)
        art.dot(c, y + 35, "f7c948")
    art.rect(0, 78, W, H, "3a1f3f")
    art.rect(0, 78, W, 79, "7f4a68")
    for x, coat, hair, pose, left in (
        (26, "d8527f", "3a2418", "run", False),
        (78, "4f9a5b", "1d1038", "jump", False),
        (126, "e0a03c", "5a3020", "run", True),
        (176, "3f7fc4", "3a2418", "jump", True),
    ):
        player(art, pose, x, 89, coat, hair, left)
    return art


def imposteur() -> Art:
    """The hall of a palace: kimonos of every colour, and one shadow that is not like its owner."""
    art = Art(W, H)
    art.ramp(art.y / 60, ["241226", "3a1a2c", "5a2630"], between=3)
    for x in range(0, W, 34):  # red pillars, gold screens
        art.rect(x + 7, 12, x + 33, 58, "d8a63c")
        art.rect(x + 8, 13, x + 32, 57, "f0c860")
        art.rect(x + 20, 13, x + 20, 57, "b98426")
        art.rect(x, 0, x + 5, 62, "a8322c")
        art.rect(x, 0, x + 1, 62, "d4503c")
        r = np.random.default_rng(x)
        canopy(art, x + 14, 26 + int(r.integers(0, 8)), 5, 4, x, 7)
        for k in range(18):
            art.dot(x + 26 - k // 3, 56 - k, "6b4a2e")
    art.rect(0, 0, W, 6, "2b1420")
    art.rect(0, 7, W, 8, "d8a63c")
    art.ramp((art.y - 59) / 33, ["7a3a34", "5a2a30", "3a1c28"], art.y >= 59)
    for x in range(-60, W + 60, 22):
        art.tint((art.y >= 59) & (np.abs(art.x - x - (art.y - 59) * (x - 102) / 60) < 0.6), NIGHT, 0.5)
    for x in (60, 146):
        _lantern(art, x, 18, "ffb45c")
    for x, coat, hair, left in (
        (24, "3a55c8", "1d1038", False),
        (56, "f2ce3e", "3a2418", False),
        (150, "3f8f3a", "5a3020", True),
        (184, "8a3fc0", "1d1038", True),
    ):
        player(art, "run", x, 84, coat, hair, left)
    # the one in red: behind them, a shadow with horns
    shade = np.hypot((art.x - 104) / 0.8, (art.y - 34) / 1.1) < 17
    shade |= (np.abs(art.x - 104) < 13 + (art.y - 46) * 0.4) & (art.y > 40) & (art.y < 70)
    for side in (-1, 1):
        for k in range(12):
            art.tint((art.y == 20 - k) & (np.abs(art.x - 104 - side * (9 + k // 2)) < 3 - k / 5), "12060f", 0.86)
    art.tint(shade, "12060f", 0.86)
    for side in (-1, 1):
        for k in range(5):
            art.rect(104 + side * (4 + k), 34 - k // 2, 104 + side * (4 + k), 36 - k // 2, "ff4a3c")
    art.rect(97, 43, 111, 43, "ff4a3c")
    for k in range(97, 112, 3):
        art.dot(k, 44, "ffe0a8")
    player(art, "run", 104, 86, "c8323c", "3a2418")
    for k in range(9):  # the blade behind the back
        art.dot(96 - k, 80 - k, "e6ecf8")
        art.dot(97 - k, 80 - k, "9aa3b8")
    petals(art, 14, 6, 60)
    return art
