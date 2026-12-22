"""The features, as the stalls of a night festival: a cloth with the name, goods on the counter."""

import numpy as np

from art import NIGHT, Art, canopy, mix
from lantern import halo, lantern
from lettering import TEXT, Lettering, width
from texts import STALLS

W, H = 204, 108
COUNTER = 84
SPOT = 41  # middle of the goods


# --- goods: (x, y) is the middle of their base ------------------------------
# One mark per server software, drawn for this page (they are not the official logos).
MARKS = {
    "4f9a5b": "..X..X./.XX.XX./.XXXXX./..XXX../...X.../...X...",  # a sprout
    "d8527f": "......X/....XXX/..XXXX./XXXXXX./..XXX../..X....",  # a paper plane
    "8a5a3a": "X.X.X.X/.XXX.X./X.X.X.X/.X.XXX./X.X.X.X/.......",  # a weave
    "e08a3c": "...X.../..XX.../..XXX../.XXXXX./.XX.XX./..XXX..",  # a flame
    "3f6fb0": "XXXXXXX/.XXXXXX/...XX../...XX../..XXXX./.XXXXXX",  # an anvil
}


def barrels(art: Art, x: int, y: int) -> None:
    places = [(-17, 0), (0, 0), (17, 0), (-8, -17), (9, -17)]
    for (dx, dy), (color, mark) in zip(places, MARKS.items(), strict=True):
        a, b = x + dx, y + dy
        art.rect(a - 7, b - 15, a + 7, b, "e9d3a6")
        art.rect(a - 8, b - 13, a + 8, b - 2, "e9d3a6")
        art.rect(a - 8, b - 13, a - 7, b - 2, "c9a873")
        art.rect(a + 7, b - 13, a + 8, b - 2, "b08d5c")
        art.rect(a - 6, b - 16, a + 6, b - 15, "f6e7c4")
        for row in (b - 14, b - 1):  # the ropes
            art.rect(a - 7, row, a + 7, row, "8a6238")
            for k in range(-6, 8, 3):
                art.dot(a + k, row, "caa364")
        art.rect(a - 5, b - 12, a + 5, b - 3, "fff8ea")
        for j, row in enumerate(mark.split("/")):
            for i, cell in enumerate(row):
                if cell == "X":
                    art.dot(a - 3 + i, b - 10 + j, color)


def screen(art: Art, x: int, y: int) -> None:
    """A folding screen: the painted mountains are the curve of the last hour."""
    curve = [6, 8, 7, 10, 13, 11, 14, 18, 22, 19, 15, 17, 13, 10, 12, 15, 20, 24]
    curve += [21, 16, 12, 9, 11, 8, 6, 9, 13, 16, 14, 10, 8, 7, 9, 12, 10, 8]
    for k in range(3):
        a = x - 26 + k * 18
        for i in range(17):
            lift = (16 - i if k == 1 else i) // 5
            top, low = y - 35 - lift, y - lift
            art.rect(a + i, top, a + i, low, "5a2f3e" if i in (0, 16) else "f3dfae")
            art.rect(a + i, top, a + i, top + 1, "7d4354")
            art.rect(a + i, low - 1, a + i, low, "7d4354")
            if 0 < i < 16:
                tall = curve[k * 12 + round((i - 1) * 11 / 14)]
                art.rect(a + i, low - 3 - tall, a + i, low - 2, "ee9db6" if k == 1 else "e58cab")
                art.dot(a + i, low - 3 - tall, "b52f5f")
                art.dot(a + i, low - 4 - tall, "d8527f")
    art.rect(x + 14, y - 33, x + 17, y - 30, "d43a35")
    art.rect(x + 13, y - 32, x + 18, y - 31, "d43a35")


def world(art: Art, x: int, y: int) -> None:
    """A small world kept in an open lacquer box."""
    for i in range(-21, 22):
        deep = round(10 * (1 - (abs(i) / 22) ** 1.6))
        art.rect(x + i, y - 20, x + i, y - 20 + deep, "8a5a78" if i % 5 else "6b4366")
        art.rect(x + i, y - 22, x + i, y - 20, "5f8a4a")
        art.dot(x + i, y - 22, "9acb6b" if i % 3 else "7fb259")
    art.rect(x - 22, y - 14, x + 22, y, "8a2b3d")
    art.rect(x - 22, y - 14, x - 21, y, "b94452")
    art.rect(x + 21, y - 14, x + 22, y, "5f1b2c")
    art.rect(x - 23, y - 15, x + 23, y - 13, "d9a441")
    art.rect(x - 23, y - 15, x + 23, y - 15, "f7d98a")
    art.rect(x - 22, y - 2, x + 22, y - 1, "d9a441")
    art.rect(x - 4, y - 13, x + 4, y - 5, "d9a441")
    art.rect(x - 3, y - 12, x + 3, y - 6, "f7d98a")
    art.rect(x - 1, y - 10, x + 1, y - 7, "5f1b2c")
    art.rect(x + 12, y - 22, x + 18, y - 21, "8fd0e6")
    art.rect(x + 17, y - 21, x + 18, y - 16, "8fd0e6")
    art.dot(x + 17, y - 19, "e2f6fa")
    art.rect(x - 11, y - 31, x - 9, y - 23, "5b3047")
    canopy(art, x - 9, y - 33, 9, 3, 41, 13, toward=(0.3, -0.7), size=(3.0, 4.4))
    art.rect(x + 3, y - 28, x + 9, y - 23, "f0dfc0")
    art.rect(x + 5, y - 26, x + 6, y - 23, "8a4a3a")
    for k in range(4):
        art.rect(x + 1 + k, y - 29 - k, x + 11 - k, y - 29 - k, "c8443e" if k else "9c2f35")


def masks(art: Art, x: int, y: int) -> None:
    """Festival masks: another mask, another game."""
    rx, ry = x + 15, y - 16
    face = ((art.x - rx) / 10.5) ** 2 + ((art.y - ry) / 11.5) ** 2 <= 1
    shade = 0.75 - (art.x - rx) / 34 - (art.y - ry) / 46
    art.ramp(shade, ["7c1f2f", "a92a34", "d43a35", "ef5a45"], face, between=2)
    for side in (-1, 1):
        art.rect(rx + side * 5 - 1, ry - 14, rx + side * 5 + 1, ry - 10, "f3d9a0")
        art.rect(rx + side * 4 - 2, ry - 3, rx + side * 4 + 2, ry - 2, "fff1cf")
        art.dot(rx + side * 4, ry - 2, NIGHT)
        art.rect(rx + side * 4 - 2, ry - 6, rx + side * 4 + 2, ry - 5, "3a1526")
    art.rect(rx - 4, ry + 4, rx + 4, ry + 6, "3a1526")
    for k in (-3, 0, 3):
        art.dot(rx + k, ry + 4, "fff1cf")
    fx, fy = x - 8, y - 14  # the white fox in front
    for side in (-1, 1):
        for k in range(11):
            art.rect(fx + side * 9 - k // 2, fy - 20 + k, fx + side * 9 + k // 2, fy - 20 + k, "f4ece2")
            if 3 <= k < 10:
                inner = (k - 2) // 3
                art.rect(fx + side * 9 - inner, fy - 20 + k, fx + side * 9 + inner, fy - 20 + k, "d43a35")
    half = np.round(15 - np.clip(art.y - fy + 2, 0, 30) ** 1.35 * 0.42)
    head = (np.abs(art.x - fx) <= half) & (art.y >= fy - 11) & (art.y <= fy + 14)
    head &= ~((np.abs(art.x - fx) > 13) & (art.y < fy - 9))
    shade = 0.86 - (art.x - fx) / 70 - (art.y - fy) / 60
    art.ramp(shade, ["b9a4b8", "d9c8cf", "f4ece2", "fffaf2"], head, between=2)
    for side in (-1, 1):
        for k in range(6):  # slanted eyes
            art.dot(fx + side * (4 + k), fy - 1 - k // 2, NIGHT)
            art.dot(fx + side * (4 + k), fy - 2 - k // 2, "d43a35")
        for k in range(3):  # painted whiskers
            art.rect(fx + side * 8, fy + 3 + k * 2, fx + side * (11 - k), fy + 3 + k * 2, "d43a35")
    art.rect(fx - 1, fy - 9, fx + 1, fy - 5, "d43a35")
    art.dot(fx, fy - 10, "d43a35")
    art.dot(fx, fy - 4, "e8b84f")
    art.rect(fx - 2, fy + 8, fx + 2, fy + 9, NIGHT)
    art.rect(fx - 1, fy + 10, fx + 1, fy + 10, NIGHT)


def dumplings(art: Art, x: int, y: int) -> None:
    """Three-colored dumplings to share, and two cups of tea."""
    art.rect(x - 24, y - 3, x + 6, y - 2, "e9dcef")
    art.rect(x - 22, y - 1, x + 4, y, "a88bb5")
    balls = [("ffd0de", "f78fb2", "c75f8c"), ("ffffff", "f2e8ee", "b9a4b8"), ("d5ecb0", "a4cc77", "6f9a55")]
    for dx in (-18, -9, 0):
        a = x + dx
        art.rect(a, y - 37, a, y - 3, "c9a873")
        for j, (light, middle, dark) in enumerate(balls):
            cy = y - 29 + j * 9
            ball = np.hypot(art.x - a, art.y - cy) <= 4.6
            shade = 0.80 - (art.x - a) / 14 - (art.y - cy) / 11
            art.ramp(shade, [dark, middle, middle, light], ball)
    for dx, color in ((12, "5f86c9"), (21, "4f9a7b")):
        a = x + dx
        art.rect(a - 4, y - 9, a + 4, y - 1, color)
        art.rect(a - 4, y - 9, a - 3, y - 1, mix(color, "ffffff", 0.35))
        art.rect(a + 3, y - 9, a + 4, y - 1, mix(color, "000000", 0.3))
        art.rect(a - 3, y, a + 3, y, mix(color, "000000", 0.45))
        art.rect(a - 3, y - 9, a + 3, y - 9, "b7c46a")
        art.rect(a - 4, y - 6, a + 4, y - 6, "f2e8ee")
        for k, up in enumerate((12, 14, 16, 18)):  # steam
            art.dot(a - 1 + (k % 2) * 2, y - up, "cdb8d8")


def castle(art: Art, x: int, y: int) -> None:
    """A castle and the banners of two teams."""
    for i in range(-20, 21):
        top = y - 10 + max(0, abs(i) - 16)
        art.rect(x + i, top, x + i, y, "6d5a78" if (i // 4) % 2 else "5a4868")
    for row in (y - 7, y - 4, y - 1):
        art.rect(x - 20, row, x + 20, row, "44305f")
    roof = ["1d2f5c", "2b4580", "35559b", "2b4580"]
    for level, (half, reach, base) in enumerate([(14, 19, 10), (10, 15, 21), (6, 11, 31)]):
        b = y - base
        art.rect(x - half, b - 6, x + half, b, "f3ead9")
        art.rect(x + half - 2, b - 6, x + half, b, "cdbccb")
        art.rect(x - half, b - 1, x + half, b, "8d789a")
        for k in range(-half + 3, half - 2, 5):
            art.rect(x + k, b - 5, x + k + 1, b - 3, "3d2358" if level == 1 else "ffb964")
        for k in range(4):
            art.rect(x - reach + k * 2, b - 7 - k, x + reach - k * 2, b - 7 - k, roof[k])
        for side in (-1, 1):
            art.rect(x + side * reach, b - 8, x + side * (reach + 1), b - 8, roof[0])
            art.dot(x + side * (reach + 1), b - 8, roof[0])
    for side, color in ((-1, "d43a35"), (1, "4b78d0")):
        pole = x + side * 25
        art.rect(pole, y - 36, pole, y, "c9a873")
        a, b = sorted((pole - side, pole - side * 5))
        art.rect(a, y - 36, b, y - 16, color)
        art.rect(a, y - 36, a, y - 16, mix(color, "ffffff", 0.3))
        art.rect(a + 1, y - 30, b - 1, y - 28, "fff1cf")
        art.rect(a + 2, y - 31, b - 2, y - 27, "fff1cf")


GOODS = {
    "servers": ("4a4f9e", barrels),
    "live": ("b8437c", screen),
    "worlds": ("3d7a6a", world),
    "mods": ("8a4a9e", masks),
    "friends": ("b3642f", dumplings),
    "evenings": ("a83a4c", castle),
}


def _stall(cloth: str) -> Art:
    art = Art(W, H)
    # the back, lit from under the roof
    inside = (art.x >= 9) & (art.x <= W - 10) & (art.y >= 30) & (art.y <= COUNTER)
    far = np.hypot((art.x - W / 2) / 1.7, art.y - 34)
    art.ramp(1.02 - far / 72, ["190f28", "21142f", "2b1a3b", "382147", "472a52"], inside, between=2)
    for x in range(26, W - 20, 26):
        art.rect(x, 38, x, COUNTER, "1b102a")
    for x in (6, W - 10):
        art.rect(x, 10, x + 3, H - 3, "5b3344")
        art.rect(x, 10, x, H - 3, "84505a")
        art.rect(x + 3, 10, x + 3, H - 3, "3a1d2e")
    # the counter, with the waves of a traditional pattern
    art.rect(2, COUNTER, W - 3, COUNTER + 3, "a8705c")
    art.rect(2, COUNTER, W - 3, COUNTER, "d9a077")
    art.rect(2, COUNTER + 3, W - 3, COUNTER + 3, "6a3f42")
    art.rect(5, COUNTER + 4, W - 6, H - 4, "2c1628")
    band = (art.x >= 5) & (art.x <= W - 6) & (art.y >= COUNTER + 7) & (art.y <= H - 6)
    for row in range(6):  # each row of scales covers the one above
        far = np.hypot((art.x - 6 + row % 2 * 7) % 14 - 6.5, art.y - COUNTER - 9 - row * 4)
        scale = band & (far <= 7.1)
        art.paint(scale, mix(cloth, NIGHT, 0.64))
        art.paint(scale & ((far > 6.0) | ((far > 2.9) & (far <= 4.0))), mix(cloth, NIGHT, 0.26))
    for x in (8, W - 14):
        art.rect(x, H - 3, x + 5, H - 1, "2c1628")
    # the roof
    tiles = [NIGHT, "2a1636", "35203f", "2a1636", "35203f", "432a4d", "35203f", "5a3a62", "7a5386"]
    for k, color in enumerate(tiles):
        reach = 1 + max(0, 6 - k * 2)
        art.rect(reach, 9 - k, W - 1 - reach, 9 - k, color)
    for x in range(10, W - 8, 9):
        art.rect(x, 2, x, 7, NIGHT)
    for x in (0, W - 4):
        art.rect(x, 7, x + 3, 9, NIGHT)
    # the cloth: slits, folds and a scalloped edge
    fold = 24
    for x in range(8, W - 8):
        k = (x - 8) % fold
        shade = cloth
        if k in (0, fold - 1):
            shade = mix(cloth, "140a22", 0.42)
        elif k in (1, 2):
            shade = mix(cloth, "140a22", 0.18)
        elif k in (8, 9, 10):
            shade = mix(cloth, "ffffff", 0.13)
        low = 37 + round(3.4 * (1 - ((k - (fold - 1) / 2) / (fold / 2)) ** 2))
        art.rect(x, 10, x, low, shade)
        art.rect(x, 10, x, 12, mix(shade, "140a22", 0.45))
        if k not in (0, fold - 1):
            art.rect(x, low - 1, x, low, "fff1e4")
    art.rect(6, 10, W - 7, 10, "8a5a50")
    art.rect(6, 11, W - 7, 11, "4a2a3c")
    return art


def stall(name: str, lang: str) -> str:
    title, lines = STALLS[name][lang]
    cloth, goods = GOODS[name]
    art = _stall(cloth)
    goods(art, SPOT, COUNTER - 1)
    letters = Lettering()
    size = min(27.0, 27.0 * 284 / width(title, 27))
    head = letters.line(title, W, 61, size, anchor="middle")
    text = "".join(letters.line(row, 154, 109 + k * 22, 15.5, TEXT, room=230) for k, row in enumerate(lines))
    lamp = lantern(True, half=8, tall=17, rim=5, cap=2)
    lamps = "".join(
        f'<circle cx="{x}" cy="44" r="40" fill="url(#halo)"/><use href="#lamp" x="{x - lamp.w}"/>'
        for x in (28, W * 2 - 28)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W * 2} {H * 2}" width="{W * 2}" height="{H * 2}" role="img" '
        f'aria-label="{title}"><style>.s{{image-rendering:pixelated}}</style><defs>{halo()}'
        f'<image id="lamp" class="s" y="18" width="{lamp.w * 2}" height="{lamp.h * 2}" href="{lamp.uri()}"/>{letters.defs()}</defs>'
        f'<image class="s" width="{W * 2}" height="{H * 2}" href="{art.uri()}"/>{lamps}'
        f'<g fill="#{NIGHT}" fill-opacity=".45" transform="translate(0 2)">{head}</g><g fill="#fff8ee">{head}</g>'
        f'<g fill="#f6e6ef">{text}</g></svg>\n'
    )
