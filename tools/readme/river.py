"""The river of the first and last pictures: a red bridge, a pagoda and cherry trees, by night or at dawn."""

from dataclasses import dataclass

import numpy as np

from art import BLOSSOM, Art, Mask, branch, canopy, rgb, stars

W, H = 520, 200
WATER = 134  # first row of the water
MID = W // 2
MOON = (MID, 99, 33)


@dataclass(frozen=True)
class Hour:
    """What changes between night and dawn: colors, from the top down or from dark to light."""

    sky: list[str]
    disc: list[str]
    marks: tuple[str, str]
    clouds: tuple[str, str]
    far_hills: list[str]
    near_hills: list[str]
    houses: tuple[str, str, str, str]  # wall, roof, lit edge of the roof, window
    stone: list[str]
    joint: str
    grass: tuple[str, str]
    lamp: tuple[str, str]
    blossom: list[str]
    front: list[str]
    water: tuple[str, str]
    clear: float  # how much the water darkens or fades the reflection


NIGHT = Hour(
    sky=["0d0a26", "120d30", "1a113f", "27184f", "3b1f62", "562a70", "77367c", "9c4685", "c05c8b"],
    disc=["fffbe6", "fff1c6", "ffe3a4", "ffcf8d", "ffb685"],
    marks=("ffe9b4", "ffdb9f"),
    clouds=("a04b86", "7c3a7d"),
    far_hills=["2c1a52", "3a2060", "50296d", "6d3578"],
    near_hills=["1d1240", "261649", "341d57"],
    houses=("24133f", "150b2b", "4b2d66", "ffc76f"),
    stone=["241539", "33204c", "44305f", "57406f"],
    joint="1b0f2f",
    grass=("3f6242", "6f9a55"),
    lamp=("ffd27c", "fff3cd"),
    blossom=["5d2352", *BLOSSOM[:-1]],
    front=["37163f", "5a2553", "86386a", "b5527f", "dd78a2", "f7a3c0"],
    water=("170f38", "0f0920"),
    clear=0.72,
)
DAWN = Hour(
    sky=["5a63ac", "7a77ba", "a08cc6", "cba1c6", "ecb3bd", "ffc9b5", "ffdbb9", "ffeccb", "fff6dc"],
    disc=["fffef6", "fffbe6", "fff6d2", "fff0bd", "ffe8a8"],
    marks=("fffbe6", "fff6d2"),
    clouds=("fff1dc", "f7c3c0"),
    far_hills=["9a86bb", "ae93c0", "c5a2c4", "dcb3c6"],
    near_hills=["7866a0", "8a73aa", "9d82b3"],
    houses=("8a7299", "54426f", "a48bb4", "5d4a78"),
    stone=["7d6b96", "8f7ba6", "a38db6", "b8a1c4"],
    joint="65547f",
    grass=("6f9a55", "a5cf74"),
    lamp=("e4d3cf", "f7ece2"),
    blossom=["c75f8c", "ea86ac", "f9a5c1", "ffc2d5", "ffdbe6", "fff0f4"],
    front=["b04f80", "dc7aa3", "f59cbb", "ffbdd2", "ffd9e4", "fff1f5"],
    water=("a894c8", "8f86c0"),
    clear=0.80,
)


def _ridge(points: list[tuple[int, int]], rough: float, seed: int) -> np.ndarray:
    xs, ys = zip(*points, strict=True)
    r = np.random.default_rng(seed)
    return np.round(np.interp(np.arange(W), xs, ys) + np.repeat(r.normal(0, rough, W // 3 + 1), 3)[:W])


def _sky(art: Art, hour: Hour) -> None:
    far = np.hypot(art.x - MOON[0], art.y - MOON[1])
    glow = np.clip(1 - (far - MOON[2]) / 105, 0, 1) ** 2.1 * 0.36
    art.ramp((art.y // 2 * 2 / 150) ** 1.25 * 0.92 + glow, hour.sky, between=4)
    if hour is NIGHT:
        stars(art, 170, 5, 92, far > MOON[2] + 14)
    disc: Mask = far <= MOON[2]
    art.ramp((art.y - MOON[1] + MOON[2]) / (2 * MOON[2]) * 0.95, hour.disc, disc, between=3)
    for x, y, radius in [(-13, -14, 5), (9, -19, 3), (17, -6, 6), (-20, 2, 3), (2, -5, 2), (-4, -23, 2)]:
        mark = np.hypot(art.x - MOON[0] - x, (art.y - MOON[1] - y) * 1.2) <= radius
        art.paint(mark & disc, hour.marks[0 if y < -10 else 1])
    bands = [(-74, -8, 92), (-60, 6, 94), (-44, -20, 96), (4, 70, 84), (18, 88, 86), (30, 58, 88)]
    bands += [(-168, -110, 66), (-156, -88, 68), (112, 170, 58), (100, 152, 60)]
    for k, (x0, x1, y) in enumerate(bands):
        streak = (art.y == y) & (art.x >= MID + x0) & (art.x <= MID + x1) & (art.noise(5, y) > 0.26)
        art.paint(streak, hour.clouds[k % 2])


def _hills(art: Art, hour: Hour) -> None:
    points = [
        (0, 100),
        (60, 92),
        (130, 108),
        (200, 116),
        (250, 121),
        (300, 118),
        (360, 106),
        (430, 92),
        (480, 98),
    ]
    far = _ridge([*points, (W, 90)], 0.6, 5)
    art.ramp((art.y - 90) / 44, hour.far_hills, (art.y >= far[art.x]) & (art.y < WATER), between=2)
    points = [(0, 112), (70, 106), (150, 116), (215, 124), (300, 125), (350, 117), (440, 108), (W, 112)]
    near = _ridge(points, 1.7, 8)
    art.ramp((art.y - 104) / 30, hour.near_hills, (art.y >= near[art.x]) & (art.y < WATER), between=2)


def _house(art: Art, hour: Hour, x: int, base: int, half: int, tall: int, windows: tuple[int, ...]) -> None:
    wall, roof, edge, window = hour.houses
    art.rect(x - half, base - tall, x + half, base, wall)
    for k in windows:
        art.rect(x + k, base - tall + 3, x + k + 2, base - 3, window)
    for k in range(5):  # a curved roof
        reach = half + 5 - k - (1 if k > 1 else 0)
        art.rect(x - reach, base - tall - k, x + reach, base - tall - k, roof)
    for side in (-1, 1):
        art.rect(x + side * (half + 5), base - tall - 1, x + side * (half + 6), base - tall - 1, roof)
    art.rect(x - half + 1, base - tall - 5, x + half - 1, base - tall - 5, edge)


def _pagoda(art: Art, hour: Hour, x: int, base: int) -> None:
    wall, roof, edge, window = hour.houses
    for level, (half, reach) in enumerate([(9, 15), (8, 13), (7, 12), (6, 10), (5, 9)]):
        y = base - level * 10
        art.rect(x - half, y - 6, x + half, y, wall)
        for k in range(-half + 2, half - 1, 4):
            art.rect(x + k, y - 4, x + k + 1, y - 1, window)
        art.rect(x - reach, y - 8, x + reach, y - 7, roof)
        art.rect(x - reach + 2, y - 9, x + reach - 2, y - 9, edge)
        for side in (-1, 1):
            art.rect(x + side * reach, y - 9, x + side * (reach + 1), y - 8, roof)
            art.dot(x + side * (reach + 1), y - 9, roof)
    art.rect(x, base - 62, x, base - 49, roof)
    for y in (base - 53, base - 56, base - 59):
        art.rect(x - 1, y, x + 1, y, edge)


def _banks(art: Art, hour: Hour) -> None:
    for side in (-1, 1):  # open under the bridge
        away = side * (art.x - MID) - 66
        top = np.round(127 - np.clip(away / 60, 0, 1) * 4)
        wall = (away > 0) & (art.y >= top) & (art.y < WATER)
        art.ramp(art.noise(4, 60 + side) * 0.7 + (WATER - art.y) * 0.03, hour.stone, wall)
        course = (art.y - 124) // 3
        art.paint(wall & (((art.x + course * 5) % 11 == 0) | ((art.y - 124) % 3 == 0)), hour.joint)
        grass = (away > 0) & (art.y >= top - 1) & (art.y <= top + (art.noise(3, 64 + side) > 0.55))
        art.paint(grass, hour.grass[0])
        art.paint(grass & (art.y == top - 1) & (art.noise(4, 66 + side) > 0.4), hour.grass[1])


def _bridge(art: Art) -> None:
    half, rise = 66, 25

    def deck(x: float) -> int:
        return round(130 - rise * (1 - min(abs(x - MID) / half, 1) ** 2))

    for leg in (-40, -20, 20, 40):
        art.rect(MID + leg - 1, deck(MID + leg) + 3, MID + leg + 1, WATER, "7b1b30")
        art.rect(MID + leg + 1, deck(MID + leg) + 3, MID + leg + 1, WATER, "571327")
    for a, b in ((-40, -20), (20, 40)):
        art.rect(MID + a, 124, MID + b, 125, "7b1b30")
    for x in range(MID - half - 4, MID + half + 5):
        y = deck(x)
        art.rect(x, y, x, y + 4, "d43a35")
        art.dot(x, y, "ff8a5e")
        art.dot(x, y + 1, "ee5643")
        art.rect(x, y + 4, x, y + 5, "8d2032")
        art.rect(x, y - 7, x, y - 6, "d43a35")
        art.dot(x, y - 7, "ff8a5e")
        art.dot(x, y - 3, "a92a34")
    for k in range(-6, 7):
        x = MID + k * 10
        art.rect(x, deck(x) - 8, x + 1, deck(x), "b52f35")
        art.dot(x, deck(x) - 8, "ff8a5e")
    for side in (-1, 1):  # end posts and their dark caps
        x = MID + side * (half + 3)
        art.rect(x - 2, 115, x + 2, 131, "c83532")
        art.rect(x - 2, 115, x - 2, 131, "ef5a45")
        art.rect(x + 2, 115, x + 2, 131, "8d2032")
        art.rect(x - 2, 112, x + 2, 114, "20123a")
        art.rect(x - 1, 109, x + 1, 111, "3d2358")
        art.dot(x, 108, "3d2358")


def _lamp(art: Art, hour: Hour, x: int, y: int) -> None:
    if hour is NIGHT:
        art.light(x, y - 13, [(17, 0.10), (12, 0.16), (7, 0.26)], "ffc27a")
    art.rect(x, y - 9, x, y, "1b0f2f")
    art.rect(x - 2, y - 16, x + 2, y - 10, hour.lamp[0])
    art.rect(x - 1, y - 15, x + 1, y - 11, hour.lamp[1])
    art.rect(x - 3, y - 17, x + 3, y - 17, "2b1547")
    art.rect(x - 2, y - 18, x + 2, y - 18, "3d2358")
    art.rect(x - 2, y - 9, x + 2, y - 9, "2b1547")


def _trees(art: Art, hour: Hour) -> None:
    """In the distance, on both sides of the bridge."""
    trees = [(-112, 104, 24, 11, 21), (-158, 99, 26, 14, 24), (78, 108, 15, 8, 27), (142, 101, 22, 12, 30)]
    for x, y, rx, ry, seed in [*trees, (178, 97, 24, 14, 33)]:
        side = 1 if x < 0 else -1
        branch(
            art, [(MID + x, 126), (MID + x + side, 115), (MID + x + 3 * side, y)], 2.2, 1.0, side, young=False
        )
        canopy(art, MID + x, y, rx, ry, seed, int(rx * ry / 3.6), hour.blossom, (0.35 * side, 0.75))


def _old_trees(art: Art, hour: Hour) -> None:
    """The two that frame the picture, their branches over the water."""
    clusters = [(212, 26, 30, 15, 60), (180, 13, 32, 11, 52), (140, 8, 28, 7, 34), (104, 6, 20, 5, 16)]
    clusters += [(200, 60, 28, 13, 50), (164, 52, 20, 8, 22), (226, 84, 20, 12, 28), (136, 60, 11, 5, 9)]
    clusters += [(98, 18, 8, 4, 7), (186, 80, 11, 5, 9), (250, 50, 18, 24, 50)]
    for side in (-1, 1):

        def at(*points: tuple[int, int], side: int = side) -> list[tuple[float, float]]:
            return [(MID + side * x, y) for x, y in points]

        branch(art, at((206, 134), (202, 106), (196, 82), (182, 56), (164, 36)), 6.0, 2.4, -side, young=False)
        branch(art, at((198, 86), (214, 62), (228, 40)), 3.4, 1.6, -side, young=False)
        branch(art, at((186, 62), (164, 54), (146, 56), (126, 62)), 2.2, 0.6, -side, young=False)
        branch(art, at((168, 40), (146, 26), (122, 18), (94, 19)), 2.0, 0.6, -side, young=False)
        for x, y, rx, ry, count in clusters:
            seed = 300 + x + (100 if side > 0 else 0)
            canopy(art, MID + side * x, y, rx, ry, seed, count, hour.front, (side * -0.45, 0.8))


def _water(art: Art, hour: Hour) -> None:
    depth = H - WATER
    wave = np.cumsum(np.random.default_rng(9).normal(0, 0.9, depth))
    base, deep = (np.array(rgb(c), float) for c in hour.water)
    above = art.px[:WATER, :, :3].astype(float)
    for k in range(depth):
        far = k / depth
        shift = np.sin(k * 1.35 + wave[k] * 0.25) * (0.6 + far * 3.4) + np.sin(k * 0.45) * far * 2
        row = np.roll(above[WATER - 1 - round(k * 0.98)], int(np.round(shift)), axis=0)
        shade = hour.clear - far * 0.30
        color = row * shade + base * (1 - shade)
        fade = far**1.5 * 0.62
        art.px[WATER + k, :, :3] = np.round(color * (1 - fade) + deep * fade).astype(np.uint8)
        art.px[WATER + k, :, 3] = 255
    water = art.y >= WATER
    ripple = np.random.default_rng(12).random((H, W // 7 + 1)).repeat(7, 1)[:, :W]
    art.tint(water & (ripple > 0.90) & (art.y % 2 == 0), "ffe3f0", 0.11)
    art.tint(water & (ripple < 0.10) & (art.y % 2 == 1), "0b0618", 0.20)
    art.rect(0, WATER, W, WATER, hour.joint)


def _afloat(art: Art) -> None:
    """Petals on the water, mostly along the banks."""
    r = np.random.default_rng(31)
    for _ in range(360):
        x, near = r.uniform(0, W), r.uniform(0, 1) ** 0.8
        if r.random() < 0.10 + min(1.0, abs(x - MID) / 230) ** 1.6 * 0.95:
            tones = ["b0588a", "d67aa3", "f39abb"] if near < 0.5 else ["8a4377", "b0588a", "d67aa3"]
            y = WATER + 3 + (H - WATER - 4) * near
            art.rect(x, y, x + int(r.integers(1, 3)) + (near > 0.4), y, str(r.choice(tones)))


def river(hour: Hour) -> Art:
    art = Art(W, H)
    _sky(art, hour)
    _hills(art, hour)
    _house(art, hour, MID - 132, 125, 11, 10, (-8, -1, 5))
    _house(art, hour, MID - 100, 126, 8, 8, (-5, 3))
    _house(art, hour, MID + 158, 125, 11, 10, (-7, 0, 6))
    _pagoda(art, hour, MID + 111, 125)
    _banks(art, hour)
    _trees(art, hour)
    _bridge(art)
    for x in (-236, -168, -134, -84, 84, 168, 236):
        _lamp(art, hour, MID + x, 125 if abs(x) < 100 else 122)
    _old_trees(art, hour)
    _water(art, hour)
    _afloat(art)
    return art
