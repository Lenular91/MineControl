"""The cards of the PvP games: two teams, their islands in the sky and their beds."""

import numpy as np

from art import NIGHT, Art, branch, canopy, mix, petals
from scene import H, W, clouds, night, player

MAPLE = ["5a1626", "8d2032", "b8322f", "d9502f", "f07a3c", "ffb060"]
GINKGO = ["8a4a1e", "b8702a", "dc9a34", "f5c04a", "ffdb74", "fff0b0"]
WISTERIA = ["3f2a78", "5a3f9e", "7d5cc2", "a07edb", "c3a6ee", "e2d2fb"]
RED, BLUE = "d43a35", "3f7fc4"
BLADE = "7488c4"


def _sky(art: Art, colors: list[str]) -> None:
    art.ramp((art.y // 2 * 2) / H, colors, between=3)


def _sun(art: Art, x: int, y: int, radius: int, colors: list[str]) -> None:
    art.light(x, y, [(radius * 2.1, 0.10), (radius * 1.5, 0.14)], colors[0])
    disc = np.hypot(art.x - x, art.y - y) <= radius
    art.ramp((art.y - y + radius) / (2 * radius), colors, disc, between=2)


def _isle(art: Art, x0: int, x1: int, y: int, deep: int, seed: int) -> None:
    """A floating island: grass, then rock that hangs in the air."""
    r = np.random.default_rng(seed)
    xs = np.arange(W)
    along = np.clip(1 - np.abs((xs - (x0 + x1) / 2) / ((x1 - x0) / 2)) ** 2.4, 0, 1)
    rough = np.repeat(r.uniform(0.6, 1.1, W // 4 + 1), 4)[:W]
    low = (y + 4 + deep * along * rough)[art.x]
    inside = (art.x >= x0) & (art.x <= x1) & (art.y >= y) & (art.y <= low)
    level = 0.1 + (art.y - y) / (deep + 12) + (art.noise(4, seed) - 0.5) * 0.6
    art.ramp(level, ["a8809a", "8a5a78", "6b4366", "4e2f55", "382045"], inside)
    art.paint(inside & (art.y <= y + 2 + (art.noise(3, seed + 1) > 0.5)), "5f8a4a")
    art.paint(inside & (art.y == y), "9acb6b")


def _bed(art: Art, x: int, y: int, color: str, left: bool = True) -> None:
    """Seen from the side, its pillow on one end; (x, y): the middle of its feet."""
    side = -1 if left else 1
    for k in (-9, 8):
        art.rect(x + k, y - 2, x + k + 1, y, "5b3344")
    art.rect(x - 10, y - 5, x + 10, y - 3, "8a5a3a")
    art.rect(x - 10, y - 8, x + 10, y - 5, color)
    art.rect(x - 10, y - 9, x + 10, y - 9, mix(color, "ffffff", 0.4))
    a, b = sorted((x + side * 10, x + side * 5))
    art.rect(a, y - 10, b, y - 6, "fff8ea")
    art.rect(a, y - 6, b, y - 6, "d9c9dc")
    art.rect(x + side * 11, y - 12, x + side * 11, y, "5b3344")


def _block(art: Art, x: int, y: int, color: str, size: int = 6) -> None:
    """(x, y): its top left corner."""
    art.rect(x, y, x + size - 1, y + size - 1, color)
    art.rect(x, y, x + size - 1, y, mix(color, "ffffff", 0.4))
    art.rect(x + size - 1, y + 1, x + size - 1, y + size - 1, mix(color, NIGHT, 0.3))
    art.rect(x, y + size - 1, x + size - 1, y + size - 1, mix(color, NIGHT, 0.3))


def _pagoda(art: Art, x: int, base: int, floors: list[tuple[int, int]], wall: str, roof: str) -> None:
    """Each floor is (half width, reach of its roof), from the ground up."""
    for level, (half, reach) in enumerate(floors):
        y = base - level * 10
        art.rect(x - half, y - 6, x + half, y, wall)
        art.rect(x + half - 2, y - 6, x + half, y, mix(wall, NIGHT, 0.4))
        for k in range(-half + 2, half - 1, 4):
            art.rect(x + k, y - 5, x + k + 1, y - 1, "ffd98a")
        art.rect(x - reach, y - 8, x + reach, y - 7, roof)
        art.rect(x - reach + 2, y - 9, x + reach - 2, y - 9, mix(roof, "ffffff", 0.2))
        for side in (-1, 1):
            art.rect(x + side * reach, y - 9, x + side * reach, y - 8, roof)
            art.dot(x + side * (reach + 1), y - 9, roof)
    top = base - len(floors) * 10
    art.rect(x, top - 7, x, top + 1, roof)


def _gate(art: Art, x: int, y: int, half: int, tall: int) -> None:
    """A small torii."""
    for side in (-1, 1):
        art.rect(x + side * half - 1, y - tall, x + side * half + 1, y, "c83532")
        art.rect(x + side * half + 1, y - tall, x + side * half + 1, y, "8d2032")
    art.rect(x - half - 2, y - tall + 4, x + half + 2, y - tall + 5, "c83532")
    art.rect(x - half - 5, y - tall - 2, x + half + 5, y - tall, "e0522f")
    art.rect(x - half - 6, y - tall - 3, x + half + 6, y - tall - 3, "2a1430")


def _wave(art: Art, x: int, y: int, ground: int) -> None:
    """A wave of blue blocks that curls over its island; (x, y): the middle of the curl."""
    hole = np.hypot(art.x - x, (art.y - y) * 1.1) <= 23
    big = np.hypot(art.x - x - 15, art.y - y + 5) <= 38
    body = big & ~hole & (art.y < ground) & (art.x > x - 20)
    near = np.hypot(art.x - x, (art.y - y) * 1.1) - 23
    art.ramp(near / 26, ["a8dcf0", "5fa8dc", "2f6fb5", "245a9c", "1d3f7c"], body, between=2)
    for k in range(4):  # stripes that follow the water
        art.tint(body & (np.abs(near - 5 - k * 6) < 0.9), "d6f6ff", 0.45)
    r = np.random.default_rng(8)
    for angle in np.linspace(np.pi * 1.02, np.pi * 1.62, 19):  # the foam
        cx, cy = x + 15 + 36 * np.cos(angle), y - 5 + 36 * np.sin(angle)
        puff = np.hypot(art.x - cx, art.y - cy) <= r.uniform(2.8, 5.0)
        art.paint(puff, "cfe2f6")
        art.paint(puff & (art.y < cy + 1), "ffffff")
    for dx, dy in [(-22, -1), (-18, 3), (-24, 5), (-14, -3), (-20, 10), (-15, 9)]:
        art.rect(x + dx, y + dy, x + dx + 1, y + dy + 1, "ffffff")


def _blast(art: Art, x: int, y: int, size: int, seed: int) -> None:
    """Fire in the middle, smoke around, sparks everywhere."""
    r = np.random.default_rng(seed)
    art.light(x, y, [(size * 2.3, 0.12), (size * 1.7, 0.16)], "ffb060")
    for color, reach, width in [
        ("8c7a9c", 1.12, 0.42),
        ("c9a0a8", 0.98, 0.38),
        ("e0522f", 0.80, 0.40),
        ("ff8a3a", 0.58, 0.40),
        ("ffc65c", 0.36, 0.38),
        ("fffbe6", 0.10, 0.32),
    ]:
        for angle in np.linspace(0, 2 * np.pi, 10)[:-1] + r.uniform(0, 1):
            far, radius = size * reach * r.uniform(0.75, 1.1), size * width * r.uniform(0.7, 1.1)
            cx, cy = x + far * np.cos(angle), y + far * np.sin(angle) * 0.85
            art.paint(np.hypot(art.x - cx, art.y - cy) <= radius, color)
    for angle in np.linspace(0, 2 * np.pi, 14)[:-1]:
        far = size * r.uniform(1.5, 2.0)
        art.dot(x + far * np.cos(angle), y + far * np.sin(angle) * 0.85, "ffd65c")


def bedwars() -> Art:
    art = Art(W, H)
    _sky(art, ["4a2c78", "7a3f8a", "b8588e", "e67f8c", "ffab8a", "ffd2a0"])
    _sun(art, 119, 43, 17, ["fff8dc", "ffe6b0", "ffc78a"])
    clouds(art, 76, 5, ["ffd9cf", "f2a6a4", "c9738f", "7d3f7a"])
    for x, y, half, color in [(84, 21, 9, "7dffb0"), (127, 15, 8, "8fe8ff")]:  # what everybody fights for
        _isle(art, x - half, x + half, y, 9, x)
        art.light(x, y - 6, [(9, 0.16), (6, 0.22)], color)
        art.rect(x - 1, y - 9, x + 1, y - 3, color)
        art.rect(x - 2, y - 8, x + 2, y - 4, color)
        art.dot(x - 1, y - 7, "ffffff")
    _isle(art, 0, 88, 56, 24, 4)
    _pagoda(art, 19, 55, [(10, 15), (8, 12), (6, 10)], "c83532", "2a1430")
    branch(art, [(48, 56), (47, 46), (50, 36)], 2.0, 0.9)
    canopy(art, 49, 31, 15, 7, 12, 34, MAPLE, toward=(0.6, -0.6), size=(3.2, 5.8))
    _wave(art, 175, 46, 60)
    _isle(art, 152, 204, 58, 24, 9)
    _bed(art, 180, 57, BLUE, left=False)
    for k in range(9):  # the bridge of the attacker
        if k != 1:
            _block(art, 92 + k * 7, 58 + (k == 0) * 4, "4f8fd9", 7)
    _bed(art, 65, 55, RED)
    player(art, "guard", 84, 55, RED, tool=BLADE)
    player(art, "guard", 111, 57, BLUE, "5a3020", left=True, tool=BLADE)
    petals(art, 18, 3, 70)
    return art


def rush() -> Art:
    art = Art(W, H)
    _sky(art, ["6a9be0", "8bb8f0", "acd0f8", "cfe4fd", "f4e6f6", "ffd9e6"])
    line = np.interp(np.arange(W), [54, 84, 96, 108, 120, 150], [74, 40, 26, 26, 40, 74])[art.x]
    fuji = (art.x >= 54) & (art.x <= 150) & (art.y >= np.round(line))
    art.ramp(
        (art.y - 26) / 44 + (art.noise(4, 2) - 0.5) * 0.2, ["8f9fd6", "7a88c6", "8c94d0", "b4b8e4"], fuji
    )
    snow = 34 + 7 * art.noise(5, 6) + 3 * ((art.x // 3) % 2)
    art.paint(fuji & (art.y <= snow), "ffffff")
    clouds(art, 72, 15, ["ffffff", "f3ecfb", "d9d2f0", "9c8cc4"])
    _isle(art, 0, 58, 54, 26, 11)
    _pagoda(art, 14, 53, [(10, 15), (7, 12)], "c83532", "2a1430")
    branch(art, [(34, 54), (33, 44), (37, 34)], 2.0, 0.9)
    canopy(art, 36, 28, 15, 7, 21, 34, toward=(0.6, -0.6), size=(3.2, 5.8))
    _bed(art, 46, 53, RED)
    _isle(art, 146, 204, 54, 26, 13)
    _pagoda(art, 190, 53, [(10, 15), (7, 12)], "2f8a86", "1d3a4a")
    branch(art, [(170, 54), (171, 44), (167, 34)], 2.0, 0.9, side=-1)
    canopy(art, 168, 28, 15, 7, 24, 34, WISTERIA, toward=(-0.6, -0.6), size=(3.2, 5.8))
    _bed(art, 158, 53, BLUE, left=False)
    for x in (59, 65, 71, 77, 134, 140):
        _block(art, x, 54, "e9d3a0")
    _blast(art, 109, 58, 12, 7)  # the bridge has just been blown up
    for x, y in [(89, 47), (92, 67), (127, 41), (125, 66), (112, 35)]:
        _block(art, x, y, "e9d3a0", 5)
    player(art, "jump", 79, 45, RED)
    player(art, "fall", 138, 40, BLUE, "5a3020")
    petals(art, 20, 8, 66)
    return art


def towers() -> Art:
    """Three pagodas over the void, and a dive into the pool of the others."""
    art = Art(W, H)
    _sky(art, ["39306f", "6a4a96", "b8588e", "ea8a94", "ffb89a", "ffdcb8"])
    _sun(art, 92, 47, 15, ["fffbe6", "fff0c4", "ffd98a"])
    clouds(art, 84, 31, ["ffd9cf", "e9a0ac", "a8608f", "5f3a78"])
    for x, y, floors in [
        (62, 52, [(7, 11), (6, 10), (5, 8)]),
        (122, 52, [(7, 11), (6, 10), (5, 8)]),
        (92, 60, [(9, 14), (8, 12), (7, 11), (5, 9)]),
    ]:
        _isle(art, x - floors[0][1] - 1, x + floors[0][1] + 1, y, 17, x)
        _pagoda(art, x, y - 1, floors, "c83532", "2a1430")
    _isle(art, 0, 40, 60, 26, 41)  # where the runner comes from
    branch(art, [(10, 60), (9, 50), (13, 40)], 2.0, 0.9)
    canopy(art, 12, 34, 14, 7, 42, 34, toward=(0.6, -0.6), size=(3.2, 5.8))
    for x0, x1 in [(41, 78), (106, 146)]:  # the walks and their railing
        art.rect(x0, 61, x1, 63, "8a5a3a")
        art.rect(x0, 61, x1, 61, "c08a5a")
        art.rect(x0, 56, x1, 56, "c83532")
        for x in range(x0, x1 + 1, 6):
            art.rect(x, 56, x, 61, "8d2032")
        for x in range(x0 + 6, x1, 14):  # chains in the void
            art.rect(x, 64, x, 74, "5b4a78")
            art.rect(x - 1, 75, x + 1, 77, "ffd98a")
    _isle(art, 146, 204, 60, 26, 43)
    art.rect(154, 60, 198, 71, "8a6a96")
    art.rect(157, 61, 195, 69, "3f9fd6")
    art.rect(157, 61, 195, 63, "6fd0f0")
    for x, long in [(160, 7), (184, 8)]:
        art.rect(x, 62, x + long, 62, "d6f6ff")
    for x in (152, 199):  # a roof on two posts
        art.rect(x, 26, x + 1, 60, "c83532")
    art.rect(145, 23, 204, 25, "2a1430")
    art.rect(149, 21, 204, 22, "4a2f5a")
    art.rect(156, 26, 196, 29, "2f6fb5")  # the colour of the team
    for x, y in [(167, 57), (184, 56), (163, 53), (188, 52), (170, 52), (181, 50)]:  # splash
        art.rect(x, y, x + 1, y + 1, "d6f6ff")
    art.rect(169, 60, 183, 61, "ffffff")
    player(art, "dive", 176, 57, RED)
    player(art, "guard", 32, 59, RED, tool=BLADE)
    player(art, "guard", 135, 60, BLUE, "5a3020", left=True, tool=BLADE)
    petals(art, 22, 12, 72)
    return art


def castles() -> Art:
    art = Art(W, H)
    _sky(art, ["6a4a96", "a05c98", "d97a86", "f7a878", "ffd08c", "ffeab8"])
    _sun(art, 100, 58, 19, ["fffbe6", "fff0c4", "ffd98a"])
    hills = np.round(np.interp(np.arange(W), [0, 40, 90, 130, 170, 204], [62, 70, 60, 72, 62, 68]))
    art.ramp((art.y - 58) / 30, ["b8607c", "96507c", "6b3d78"], art.y >= hills[art.x])
    clouds(art, 84, 19, ["ffe0b8", "f2ab8e", "b8688a", "6f3a78"])
    branch(art, [(76, 92), (74, 74), (79, 58)], 2.4, 1.0)
    canopy(art, 78, 54, 15, 8, 30, 36, GINKGO, toward=(0.6, -0.5), size=(3.4, 6.0))
    for x0, x1, top, wall, team in [(6, 52, 44, "8c7a96", RED), (116, 192, 34, "9c8aa6", BLUE)]:
        tower = (art.x >= x0) & (art.x <= x1) & (art.y >= top)
        art.paint(tower, wall)
        art.tint(tower & (art.noise(3, x0) > 0.62), "ffffff", 0.12)
        art.tint(
            tower & (((art.y - top) % 8 == 0) | ((art.x + (art.y - top) // 8 * 5) % 11 == 0)), NIGHT, 0.24
        )
        art.tint(tower & (art.x > x1 - 7), NIGHT, 0.28)
        art.rect(x0 - 3, top, x1 + 3, top + 3, mix(wall, "ffffff", 0.25))
        art.rect(x0 - 3, top + 4, x1 + 3, top + 4, mix(wall, NIGHT, 0.4))
        middle = (x0 + x1) // 2
        art.rect(middle - 5, top + 12, middle + 5, top + 34, team)  # the colors of the team
        art.rect(middle - 5, top + 12, middle + 5, top + 13, "ffe9b4")
        for k in (-4, 0, 4):
            art.rect(middle + k, top + 35, middle + k, top + 37, team)
        art.rect(middle - 2, top + 19, middle + 2, top + 23, "fff1cf")
    for x, y0 in [(12, 48), (122, 38)]:  # ladders
        art.rect(x, y0, x, 92, "7a4a3a")
        art.rect(x + 7, y0, x + 7, 92, "7a4a3a")
        for y in range(y0 + 1, 92, 4):
            art.rect(x, y, x + 7, y, "a8683f")
    # The pool at the top of the tower, seen through its open side
    art.rect(134, 23, 188, 34, "8a6a96")
    art.rect(137, 25, 185, 33, "3f9fd6")
    art.rect(137, 25, 185, 27, "6fd0f0")
    for x, long in [(140, 7), (153, 5), (171, 9)]:
        art.rect(x, 26, x + long, 26, "d6f6ff")
    for x in (134, 187):
        art.rect(x, 4, x + 1, 23, "2f6fb5")
    art.rect(125, 1, 197, 3, "1d3a4a")
    art.rect(129, 0, 193, 0, "3f6a86")
    for side in (124, 198):
        art.rect(side, 0, side, 1, "1d3a4a")
    for x, y in [(152, 21), (169, 20), (148, 17), (174, 16), (154, 16), (167, 14)]:  # splash
        art.rect(x, y, x + 1, y + 1, "d6f6ff")
    art.rect(154, 24, 168, 25, "ffffff")
    player(art, "dive", 161, 21, RED)
    player(art, "climb", 16, 74, BLUE, "5a3020")
    player(art, "guard", 40, 43, RED, tool=BLADE)
    player(art, "climb", 126, 62, RED, "5a3020")
    petals(art, 10, 6, 60)
    return art


def hikabrain() -> Art:
    art = Art(W, H)
    night(art, ["100d33", "231650", "3f2468", "6b3780", "a5558d", "db7f96"], (102, 37, 25), 27)
    clouds(art, 82, 23, ["c9738f", "9a4f86", "6b3a7a", "42245f"])
    ring = np.hypot(art.x - 102, art.y - 41)  # the round gate of blossom, in front of the moon
    art.paint((ring >= 33) & (ring <= 36), "3a1d33")
    for k, angle in enumerate(np.linspace(0, 2 * np.pi, 41)[:-1]):
        x, y = 102 + 34.5 * np.cos(angle), 41 + 34.5 * np.sin(angle)
        canopy(art, x, y, 3, 3, 40 + k, 5, toward=(0, -0.6), size=(2.2, 3.8))
    for x0, x1, seed, bed, color, left in [(0, 50, 31, 21, RED, True), (154, 204, 33, 183, BLUE, False)]:
        _isle(art, x0, x1, 60, 24, seed)
        trunk = 9 if left else 195
        side = 1 if left else -1
        branch(art, [(trunk, 60), (trunk + side, 48), (trunk - side * 2, 36)], 2.2, 0.9, side=side)
        canopy(art, trunk, 30, 15, 8, seed, 36, toward=(side * 0.7, -0.5), size=(3.2, 5.8))
        _bed(art, bed, 59, color, left)
        _gate(art, 40 if left else 164, 59, 6, 19)
    for k, x in enumerate(range(50, 154, 6)):
        _block(art, x, 60, "ecd8a8" if k % 2 else "e2c98f")
    player(art, "guard", 91, 59, RED, tool=BLADE)
    player(art, "guard", 113, 59, BLUE, "5a3020", left=True, tool=BLADE)
    for dx, dy in [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-3, -3), (3, -3), (0, -5), (-3, 3), (3, 3)]:
        art.dot(102 + dx, 44 + dy, "e0522f" if abs(dx) + abs(dy) > 1 else "ffffff")  # the swords meet
    player(art, "fall", 134, 82, RED)
    petals(art, 26, 14, 70)
    return art
