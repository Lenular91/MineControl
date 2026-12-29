"""The minigames, each in its arena, with players that belong to this page only."""

import numpy as np

from art import NIGHT, RIM, Art, branch, canopy, mix, petals
from duels import bedwars, castles, hikabrain, rush, towers
from lettering import Lettering
from newcomers import banniere, gun_game, imposteur, peinture, pictionary, telephone
from scene import POSES, H, W, clouds, night, player
from texts import GAMES

TALL = 236  # the picture, then its name: five cards fit in a row


def _tile(art: Art, x: int, y: int, top: str, left: str, right: str, deep: int) -> None:
    """A square slab seen from above: 20 wide, 10 high."""
    for k in range(10):
        half = 2 * k + 1 if k < 5 else 2 * (9 - k) + 1
        art.rect(x - half, y + k, x + half, y + k, top)
    for i in range(-9, 10):
        edge = y + 9 - abs(i) // 2
        art.dot(x + i, edge, mix(top, "ffffff", 0.35))
        art.rect(x + i, edge + 1, x + i, edge + deep, left if i < 0 else right)


def _at(center: tuple[int, int], i: float, j: float) -> tuple[int, int]:
    """The middle of a square of the floor."""
    return round(center[0] + (i - j) * 10), round(center[1] + (i + j) * 5 + 5)


def _floor(art: Art, center: tuple[int, int], squares: list[tuple[int, int]], colors, deep: int = 6) -> None:
    for i, j in sorted(squares, key=lambda s: (s[0] + s[1], s[0])):
        _tile(art, center[0] + (i - j) * 10, center[1] + (i + j) * 5, *colors(i, j), deep)


def tnt_run() -> Art:
    art = Art(W, H)
    night(art, ["15103a", "2a1650", "4b2468", "7d3b83", "c05c8b", "f0998f"], (174, 20, 14), 3)
    clouds(art, 74, 8, ["f2a6a4", "d9809a", "a8558c", "6f3a78"])
    center = (96, 6)
    squares = [(i, j) for i in range(8) for j in range(8)]
    trail = [(1, 6), (2, 6), (2, 5), (2, 4), (3, 4), (4, 4), (4, 5), (5, 5), (5, 4), (5, 3), (6, 3)]
    _floor(
        art,
        (96, 48),
        [s for s in squares if (s[0] * 7 + s[1] * 3) % 5],
        lambda i, j: ("8a4a80", "4c2468", "3a1a54"),
    )
    for k, (i, j) in enumerate(trail[-5:]):  # the last tiles are still falling
        x, y = _at(center, i, j)
        glow = ("ffb04f", "b5542f", "8a3a2a") if k > 1 else ("d9809a", "7d3f66", "5f2d56")
        _tile(art, x, y - 1 + (4 - k) * 5, *glow, 4)

    def color(i: int, j: int) -> tuple[str, str, str]:
        if (i, j) in ((6, 2), (7, 2), (7, 3)):
            return "ffc46b", "c9643a", "a04a35"
        return "ffd9cf" if (i + j) % 2 else "f7bcb8", "b0688a", "8a4a78"

    left = [s for s in squares if s not in trail]
    _floor(art, center, left, color)
    x, y = _at(center, 4.5, 4.5)
    player(art, "fall", x, y + 6, "d43a35")
    _floor(art, center, [s for s in left if sum(s) >= 11], color)  # in front of the falling player
    x, y = _at(center, 6.6, 2.2)
    player(art, "run", x, y, "3f7fc4")
    x, y = _at(center, 1.2, 2.6)
    player(art, "run", x, y, "4f9a5b", "5a3020", left=True)
    petals(art, 26, 4, 70)
    return art


def _pine(art: Art, x: int, y: int, tall: int) -> None:
    art.rect(x - 1, y - 4, x + 1, y, "3a1d33")
    for level in range(4):
        base = y - 4 - level * tall // 5
        for k in range(tall // 3):
            half = round((tall / 3 - k) * (0.95 - level * 0.16))
            if half >= 0:
                art.rect(x - half, base - k, x + half, base - k, "24405a" if k < 2 else "2f5570")
                art.rect(x - half, base - k, x - half + half // 2, base - k, "dfe9fb" if k > 1 else "9db4dc")


def spleef() -> Art:
    art = Art(W, H)
    night(art, ["0e1236", "18214f", "2a3a70", "46609a", "7f9cc9", "b9cde9"], (30, 20, 12), 6)
    for x, y, tall in [(8, 60, 34), (26, 54, 26), (186, 58, 36), (168, 52, 26), (200, 62, 28)]:
        _pine(art, x, y, tall)
    clouds(art, 78, 12, ["dfe9fb", "a9bfe4", "6f8ac0", "3f5690"])
    center = (102, 2)
    holes = {(5, 5), (5, 6), (6, 5), (6, 6), (4, 6), (2, 3), (3, 3), (3, 2), (7, 3), (7, 2), (1, 6)}
    squares = [
        (i, j)
        for i in range(9)
        for j in range(9)
        if (i - 4) ** 2 + (j - 4) ** 2 <= 20 and (i, j) not in holes
    ]

    def color(i: int, j: int) -> tuple[str, str, str]:
        return "ffffff" if (i + j) % 2 else "e6eefc", "8fa3d0", "6b7fb3"

    _floor(art, center, squares, color, 9)
    x, y = _at(center, 5.4, 5.5)
    player(art, "fall", x, y + 7, "8a4a9e", "5a3020")
    _floor(art, center, [s for s in squares if sum(s) >= 13], color, 9)  # in front of the falling player
    x, y = _at(center, 3.4, 5.0)
    player(art, "dig", x - 4, y - 3, "d8527f")
    x, y = _at(center, 6.2, 1.4)
    player(art, "dig", x, y, "e08a3c", left=True)
    r = np.random.default_rng(9)
    for _ in range(90):
        x, y = int(r.integers(0, W)), int(r.integers(0, H - 10))
        art.rect(x, y, x + (r.random() < 0.25), y, "ffffff")
    return art


def jump() -> Art:
    art = Art(W, H)
    night(art, ["120f38", "26174f", "4a266a", "8a3f84", "dd6a88", "ffb596"], (150, 34, 24), 11)
    for x0, x1, y in [(118, 176, 38), (128, 190, 40), (20, 64, 22), (30, 76, 24)]:
        art.paint((art.y == y) & (art.x >= x0) & (art.x <= x1) & (art.noise(5, y) > 0.28), "b65187")
    r = np.random.default_rng(2)
    line = np.interp(np.arange(W), [96, 112, 128, 140, 150, 170, 184, 204], [104, 84, 66, 46, 40, 40, 52, 64])
    line = np.round(line + np.repeat(r.normal(0, 1.1, W // 3 + 1), 3)[:W])
    rock = (art.x >= 98) & (art.y >= line[art.x])
    shade = 0.25 + (art.x - 98) / 210 + (art.noise(5, 3) - 0.5) * 0.7 + (art.y - 40) / 220
    art.ramp(shade, ["a8809a", "8a5a78", "6b4366", "4e2f55", "382045"], rock)
    art.paint(
        rock & ((art.y <= line[art.x] + 1 + (art.noise(3, 5) > 0.5)) | (art.noise(4, 9) > 0.80)), "5f8a4a"
    )
    x, base = 160, 40  # the pagoda at the top
    for level, (half, reach) in enumerate([(9, 14), (7, 12), (5, 9)]):
        y = base - level * 10
        art.rect(x - half, y - 6, x + half, y, "c83532")
        art.rect(x + half - 2, y - 6, x + half, y, "8d2032")
        for k in range(-half + 2, half - 1, 4):
            art.rect(x + k, y - 5, x + k + 1, y - 1, "ffd98a")
        art.rect(x - reach, y - 8, x + reach, y - 7, "1d1038")
        art.rect(x - reach + 2, y - 9, x + reach - 2, y - 9, "4b2d66")
        for side in (-1, 1):
            art.rect(x + side * reach, y - 9, x + side * reach, y - 8, "1d1038")
            art.dot(x + side * (reach + 1), y - 9, "1d1038")
    art.rect(x, base - 38, x, base - 29, "1d1038")
    branch(art, [(188, 54), (187, 44), (184, 34)], 1.8, 0.8)
    canopy(art, 185, 32, 13, 7, 60, 26, toward=(-0.6, -0.5), size=(3.2, 5.6))
    steps = [(12, 76, 11), (38, 68, 8), (62, 56, 7), (86, 63, 6), (100, 48, 6), (120, 37, 5)]
    for k, (cx, y, half) in enumerate(steps):
        for i in range(-half, half + 1):
            deep = round(7 * (1 - (abs(i) / (half + 1)) ** 1.5))
            art.rect(cx + i, y, cx + i, y + 2 + deep, "6b4366" if (i + k) % 4 else "4e2f55")
            art.rect(cx + i, y, cx + i, y + 1, "5f8a4a")
            art.dot(cx + i, y, "9acb6b")
    for cx, y in [(12, 75), (62, 55)]:  # the flags of two stages
        art.rect(cx - 5, y - 13, cx - 5, y, "c9a873")
        art.rect(cx - 4, y - 13, cx + 2, y - 9, "ff9cbc")
        art.rect(cx - 4, y - 9, cx, y - 8, "d8527f")
    for t in np.linspace(0.08, 0.92, 9):  # the path of the jump
        art.dot(62 + 24 * t, 48 + 7 * t - 44 * t * (1 - t), "fff1cf")
    player(art, "jump", 76, 45, "3f7fc4")
    player(art, "run", 20, 75, "e08a3c", "5a3020")
    petals(art, 34, 7, 84)
    return art


def _oar(art: Art, x: int, y: int, wood: str, coat: str, hair: str) -> None:
    """A racer seen from behind the prow; (x, y) is the middle of the keel, on the ice."""
    art.tint(np.hypot((art.x - x) / 17, (art.y - y - 1) / 3.2) <= 1, "1b3f7a", 0.45)
    for j in range(8):  # the hull, wider at the top
        half = 9 + j
        art.rect(x - half, y - j, x + half, y - j, mix(wood, "1c0d24", 0.42 - j * 0.05))
    art.rect(x - 17, y - 9, x + 17, y - 8, mix(wood, "ffffff", 0.28))
    art.rect(x - 13, y - 9, x + 13, y - 8, mix(wood, "140a22", 0.55))
    player(art, "sit", x, y - 6, coat, hair)
    art.rect(x - 14, y - 7, x + 14, y - 2, wood)
    art.rect(x - 14, y - 7, x + 14, y - 7, mix(wood, "ffffff", 0.35))
    art.rect(x - 13, y - 4, x + 13, y - 4, mix(wood, "140a22", 0.25))
    for side in (-1, 1):
        for k in range(10):
            art.rect(x + side * (13 + k), y - 9 + k * 7 // 9, x + side * (14 + k), y - 9 + k * 7 // 9, "c9a873")
        art.rect(x + side * 21 - 1, y - 3, x + side * 23 + 1, y, "e3c391")


def bateaux() -> Art:
    art = Art(W, H)
    night(art, ["120f38", "26174f", "4a266a", "8a3f84", "dd6a88", "ffb596"], (42, 20, 13), 23)
    for x, half, tall in ((18, 34, 13), (92, 30, 9), (150, 44, 17), (200, 26, 11)):  # hills
        t = np.clip(1 - ((art.x - x) / half) ** 2, 0, 1)
        art.paint((art.y >= 40 - tall * np.sqrt(t)) & (t > 0) & (art.y <= 44), "4e2a5e")
    ground = art.y >= 40
    art.ramp((art.y - 40) / 52 + (art.noise(6, 4) - 0.5) * 0.3, ["3c5a4a", "33503f", "294536", "1f362c"], ground)
    deep = np.clip((art.y - 40) / 51, 0, 1)  # the track comes towards us in a bend
    middle = 128 - 62 * np.sin(deep * 2.1) + 34 * deep**2
    half = 5 + 78 * deep**1.25
    far = np.abs(art.x - middle)
    ice = ground & (far <= half)
    art.paint(ground & (far <= half + 2 + 5 * deep), "f6f8ff")
    art.paint(
        ground & (far <= half + 2 + 5 * deep) & (far > half) & ((art.y * 3 / (2 + 8 * deep)).astype(int) % 2 == 0),
        "d8405a",
    )
    art.ramp(deep * 0.7 + art.noise(7, 8) * 0.4, ["c9e6ff", "a9d2fb", "8dbdf2", "78a8e6"], ice, between=2)
    art.paint(ice & (np.abs(art.noise(9, 13) - 0.5) < 0.018), "eaf6ff")
    art.paint(ice & (far < half * 0.18) & (art.noise(5, 17) > 0.44), "5f93e0")  # the fast ice
    x, y = 126, 45  # the gate of the lap
    for side in (-1, 1):
        art.rect(x + side * 15 - 1, y - 22, x + side * 15 + 1, y, "c83532")
        art.rect(x + side * 15 + 1, y - 22, x + side * 15 + 1, y, "8d2032")
    art.rect(x - 18, y - 18, x + 18, y - 16, "c83532")
    art.rect(x - 21, y - 25, x + 21, y - 23, "c83532")
    art.rect(x - 23, y - 27, x + 23, y - 26, "1d1038")
    art.rect(x - 2, y - 23, x + 2, y - 18, "ffd98a")
    for tx, ty, tall in ((180, 52, 30), (14, 54, 26)):  # a cherry tree and a maple
        branch(art, [(tx, ty), (tx - 1, ty - tall // 2), (tx + 2, ty - tall)], 2.2, 1.0)
        canopy(art, tx + 2, ty - tall - 2, 21, 10, 90, 7 + tx, toward=(-0.5, -0.6), size=(3.4, 6.2))
    for lx, ly in ((46, 58), (168, 66)):  # stone lanterns
        art.light(lx, ly - 7, [(15, 0.10), (9, 0.18), (5, 0.30)], "ffb45a")
        art.rect(lx - 1, ly - 4, lx + 1, ly, "7a7488")
        art.rect(lx - 3, ly - 9, lx + 3, ly - 4, "938ca3")
        art.rect(lx - 1, ly - 8, lx + 1, ly - 5, "ffd98a")
        art.rect(lx - 5, ly - 11, lx + 5, ly - 10, "5c566b")
    _oar(art, 74, 68, "c98a5a", "4f8fe0", "2a1430")
    _oar(art, 122, 82, "e39ab0", "d8527f", "3a2114")
    petals(art, 26, 5, 84)
    return art


def _home(art: Art, ground: int, x: int, half: int, tall: int, wall: str) -> None:
    art.rect(x - half, ground - tall, x + half, ground, wall)
    for a in (x - half, x + half - 1):
        art.rect(a, ground - tall, a + 1, ground, "3a1d33")
    art.rect(x - half, ground - 3, x + half, ground, "5b3344")
    for k in range(-half + 5, half - 8, 13):  # paper windows
        art.rect(x + k, ground - tall + 6, x + k + 9, ground - 7, "3a1d33")
        art.rect(x + k + 1, ground - tall + 7, x + k + 8, ground - 8, "ffd98a")
        art.rect(x + k + 4, ground - tall + 7, x + k + 5, ground - 8, "b5734a")
        art.rect(x + k + 1, ground - tall // 2 - 1, x + k + 8, ground - tall // 2 - 1, "b5734a")
    for k in range(10):
        reach = half + 9 - round(k * 1.1) - (1 if k > 1 else 0)
        color = "57407c" if k == 9 else "35235f" if k % 2 == 0 and k else "2a1a50" if k else "1b1038"
        art.rect(x - reach, ground - tall - k, x + reach, ground - tall - k, color)
    for side in (-1, 1):
        a, b = sorted((x + side * (half + 9), x + side * (half + 11)))
        art.rect(a, ground - tall - 2, b, ground - tall - 1, "1b1038")


def _barrel(art: Art, x: int, y: int, eyes: bool) -> None:
    art.rect(x - 7, y - 15, x + 7, y, "a8683f")
    art.rect(x - 8, y - 12, x + 8, y - 3, "a8683f")
    for k in range(-6, 8, 4):
        art.rect(x + k, y - 14, x + k, y - 1, "8a5030")
    for row in (y - 13, y - 3):
        art.rect(x - 8, row, x + 8, row + 1, "4b3a52")
    art.rect(x - 7, y - 16, x + 7, y - 15, "d9a06a")
    if eyes:
        for side in (-1, 1):
            art.rect(x + side * 4 - 2, y - 10, x + side * 4 + 1, y - 6, "fff8ea")
            art.rect(x + side * 4 - 2, y - 9, x + side * 4 - 1, y - 7, NIGHT)
            art.rect(x + side * 5 - 2, y + 1, x + side * 5 + 1, y + 2, "c98a5a")


def hide_and_seek() -> Art:
    art = Art(W, H)
    ground = 66
    night(art, ["1a1240", "33205a", "5d2f74", "9c4685", "e07a8c", "ffbf9a"], None, 14)
    hills = np.round(np.interp(np.arange(W), [0, 40, 90, 140, 204], [42, 34, 46, 36, 44]))
    art.ramp((art.y - 32) / 36, ["4a2668", "5d2f74", "7c3a7d"], (art.y >= hills[art.x]) & (art.y < ground))
    _home(art, ground, 36, 30, 31, "c9a08a")
    _home(art, ground, 172, 32, 27, "bfa3a8")
    branch(art, [(106, 66), (105, 52), (108, 40), (106, 30)], 2.6, 1.0)
    canopy(art, 106, 26, 26, 11, 70, 74, toward=(0, -0.5), size=(4.0, 6.6))
    art.paint(art.y >= ground, "4a3358")
    art.paint((art.y >= ground) & (art.noise(4, 8) > 0.6), "573d66")
    art.rect(0, ground, W, ground, "6b4e7a")
    for x in range(4, W, 23):
        art.rect(x, ground + 4 + (x % 3) * 4, x + 9, ground + 4 + (x % 3) * 4, "3d294c")
    _barrel(art, 121, 74, False)
    _barrel(art, 142, 79, True)
    for x, y in [(163, 76), (176, 79)]:  # melons
        ball = ((art.x - x) / 7) ** 2 + ((art.y - y + 6) / 6.4) ** 2 <= 1
        art.ramp(0.9 - (art.x - x) / 18 - (art.y - y + 6) / 14, ["2f5a3a", "4a8a4a", "7fbf5f"], ball)
        for k in (-3, 1, 5):
            art.paint(ball & (art.x == x + k), "2f5a3a")
    along = art.x - 55  # the light of the seeker's lantern
    beam = (along >= 0) & (along <= 74) & (np.abs(art.y - 72) <= 4 + along * 0.17)
    art.tint(beam, "ffd98a", np.clip(0.44 - along / 180, 0, 1))
    player(art, "seek", 47, 78, "d43a35", tool="ffe9a8")
    art.light(51, 74, [(15, 0.12), (9, 0.22)], "ffd98a")
    return art


def _shadow(art: Art, pose: str, x: int, y: int, scale: int) -> None:
    """Somebody behind the paper: only their shape."""
    rows = POSES[pose].strip("\n").split("\n")
    for j, row in enumerate(rows):
        for i, sign in enumerate(row):
            if sign != ".":
                a, b = x + (i - 5) * scale, y + (j - len(rows)) * scale
                art.rect(a, b, a + scale - 1, b + scale - 1, "8d2032" if sign == "I" else "3a1d33")


def murder() -> Art:
    art = Art(W, H)
    ground = 70
    wood, dark, light = "4a2a3c", "2c1830", "6b4048"
    art.paint(art.y < ground, dark)
    art.rect(0, 0, W, 5, "1d1038")
    art.rect(0, 6, W, 8, light)
    far = np.hypot(art.x - 102, (art.y - 40) * 1.3)
    glow = np.clip(1.02 - far / 170, 0, 1)
    for k in range(5):  # sliding doors of paper, lit from the room behind
        x0 = 2 + k * 40
        door = (art.x >= x0 + 2) & (art.x <= x0 + 37) & (art.y >= 13) & (art.y <= ground - 5)
        art.rect(x0, 11, x0 + 39, ground - 1, wood)
        art.ramp(glow, ["8a4a50", "c9784f", "f0b060", "ffd98a", "ffedc0"], door, between=2)
    _shadow(art, "stab", 100, ground - 5, 3)
    for k in range(5):
        x0 = 2 + k * 40
        for x in (x0 + 13, x0 + 25):
            art.rect(x, 13, x, ground - 5, wood)
        for y in (24, 36, 48):
            art.rect(x0 + 2, y, x0 + 37, y, wood)
        art.rect(x0, ground - 12, x0 + 39, ground - 1, wood)
        art.rect(x0 + 3, ground - 10, x0 + 36, ground - 3, "5b3344")
        art.rect(x0, 11, x0, ground - 1, dark)
    art.ramp((art.y - ground) / 24, ["8a5548", "6b4048", "4a2a3c", "35203a"], art.y >= ground, between=2)
    for y in (ground + 5, ground + 12):
        art.rect(0, y, W, y, "3a2036")
    for x, y in [(30, 0), (74, 6), (130, 0), (168, 6), (52, 13), (110, 13), (190, 13)]:
        art.rect(x, ground + y, x, ground + y + 5, "3a2036")
    art.tint((art.y >= ground) & (np.abs(art.x - 102) < 62 - (art.y - ground)), "ffb060", 0.22)
    for x in (22, 182):  # two lanterns under the beam
        art.rect(x, 9, x, 13, "1d1038")
        art.rect(x - 5, 14, x + 5, 27, "e8577e")
        art.rect(x - 4, 13, x + 4, 28, "ff85a8")
        art.rect(x - 2, 16, x + 2, 25, "ffe9b4")
        art.rect(x - 3, 12, x + 3, 13, "1d1038")
        art.rect(x - 3, 28, x + 3, 29, "1d1038")
        art.light(x, 20, [(24, 0.10), (14, 0.16)], "ffb9d1")
    player(art, "aim", 38, 84, "3f7fc4", tool="fff1cf")
    player(art, "run", 172, 83, "4f9a5b", "5a3020")
    for x, y in [(146, 85), (120, 80)]:  # ingots left on the floor
        art.rect(x - 4, y - 2, x + 4, y, "e0a030")
        art.rect(x - 3, y - 4, x + 3, y - 3, "ffd65c")
        art.rect(x - 2, y - 4, x, y - 4, "fff1cf")
        art.light(x, y - 2, [(9, 0.14)], "ffd65c")
    return art


def _wolf(art: Art, x: int, y: int) -> None:
    """Two eyes and two ears in the dark, by the corner of a house."""
    art.rect(x - 7, y - 12, x + 7, y, "150c26")
    art.rect(x - 7, y - 16, x - 4, y - 12, "150c26")
    art.rect(x + 4, y - 16, x + 7, y - 12, "150c26")
    art.rect(x - 9, y - 6, x + 9, y, "150c26")
    for side in (-4, 3):
        art.rect(x + side, y - 9, x + side + 1, y - 8, "ff5a5a")
        art.light(x + side, y - 9, [(3, 0.12)], "ff5a5a")
    art.rect(x - 2, y - 4, x + 2, y - 4, "e9d9e6")


def loup_garou() -> Art:
    art = Art(W, H)
    ground = 62
    night(art, ["0d0a26", "1a1240", "2a1a52", "44265f", "6b3667", "8d4a6a"], (152, 19, 11), 21)
    hills = np.round(np.interp(np.arange(W), [0, 50, 100, 150, 204], [44, 36, 46, 38, 46]))
    art.ramp((art.y - 34) / 34, ["2a1a4a", "351f57", "44265f"], (art.y >= hills[art.x]) & (art.y < ground))
    _home(art, ground, 30, 28, 27, "9a7480")
    _home(art, ground, 178, 28, 25, "8f6c7c")
    art.paint(art.y >= ground, "2f2145")
    art.paint((art.y >= ground) & (art.noise(4, 5) > 0.6), "382850")
    art.rect(0, ground, W, ground, "4a3560")
    _wolf(art, 137, ground)
    ring = ((art.x - 98) / 78) ** 2 + ((art.y - 77) / 17) ** 2  # the light of the fire on the ground
    art.tint((ring <= 1) & (art.y >= ground), "ff9a4a", np.clip(0.55 * (1 - ring), 0, 1))
    for x in range(86, 111, 6):  # stones, then logs
        art.rect(x, 79, x + 4, 82, "6b5a72")
        art.rect(x, 79, x + 4, 79, "8a7690")
    art.rect(88, 76, 108, 78, "4a2a24")
    art.rect(91, 74, 105, 75, "6b3a2a")
    for half, tall, color in [(10, 30, "e0522f"), (7, 23, "ff8a3a"), (4, 15, "ffc65c"), (2, 8, "fff1cf")]:
        up = (76 - art.y) / tall
        sway = np.round(2 * np.sin(art.y / 4))
        art.paint(
            (up >= 0) & (up <= 1) & (np.abs(art.x - 98 - sway) <= half * np.clip(1 - up, 0, 1) ** 0.7), color
        )
    for x, y in [(90, 44), (105, 38), (96, 33), (110, 50)]:
        art.dot(x, y, "ffc65c")
    art.light(98, 64, [(52, 0.07), (34, 0.10), (20, 0.14)], "ffb060")
    player(art, "sit", 50, 78, "3f7fc4", tool="b04a78")
    player(art, "sit", 71, 82, "4f9a5b", tool="b04a78")
    player(art, "vote", 141, 84, "d43a35", left=True)
    return art


def _blocks(art: Art, x: int, ground: int, shape: str, colors: dict[str, str], size: int = 5) -> None:
    """A construction seen from the front, one sign for each block; x is its left side."""
    rows = shape.strip("\n").split("\n")
    for j, row in enumerate(rows):
        for i, sign in enumerate(row):
            if sign in colors:
                a, b, color = x + i * size, ground - (len(rows) - j) * size, colors[sign]
                art.rect(a, b, a + size - 1, b + size - 1, color)
                art.rect(a, b, a + size - 1, b, mix(color, "ffffff", 0.3))
                art.rect(a + size - 1, b, a + size - 1, b + size - 1, mix(color, NIGHT, 0.3))


CAT = """
P...P...
PPPPP...
PEPEP..P
PPNPP..P
.PPPPPPP
.PPPPPP.
.P.PP.P."""

PAGODA = """
..RRRRR..
...WYW...
...WYW...
.RRRRRRR.
..WYWYW..
..WYWYW..
RRRRRRRRR
.WYWYWYW.
.WYWYWYW."""

TORII = """
TTTTTTTTT
.TTTTTTT.
..T...T..
.TTTTTTT.
..T...T..
..T...T..
..T...T.."""


def build_battle() -> Art:
    art = Art(W, H)
    ground = 70
    night(art, ["17123e", "2b1c58", "4b2a70", "7b3f86", "b95c8c", "f2a08f"], (22, 18, 11), 17)
    hills = np.round(np.interp(np.arange(W), [0, 45, 100, 150, 204], [50, 42, 52, 40, 48]))
    art.ramp((art.y - 40) / 32, ["3f2563", "52306f", "6b3d78"], (art.y >= hills[art.x]) & (art.y < ground))
    art.paint(art.y >= ground, "5b4a6e")  # the alleys, then a lawn for each builder
    art.paint((art.y >= ground) & (art.noise(3, 4) > 0.6), "6b587e")
    for x0, x1 in [(6, 62), (74, 130), (142, 198)]:
        art.rect(x0, ground, x1, ground + 15, "4f8a4a")
        art.rect(x0, ground, x1, ground, "8fcf6b")
        art.paint(
            (art.x >= x0)
            & (art.x <= x1)
            & (art.y > ground)
            & (art.y < ground + 16)
            & (art.noise(3, 8) > 0.62),
            "457c44",
        )
        art.rect(x0, ground + 16, x1, ground + 19, "6b4336")
    for x in (68, 136):  # a stone lantern in each alley
        art.rect(x - 1, ground - 8, x + 1, ground + 2, "8a7a9c")
        art.rect(x - 4, ground - 15, x + 4, ground - 9, "a797b5")
        art.rect(x - 2, ground - 14, x + 2, ground - 10, "ffd98a")
        art.rect(x - 6, ground - 17, x + 6, ground - 16, "6f5f86")
        art.light(x, ground - 12, [(17, 0.10), (9, 0.16)], "ffd98a")
    _blocks(art, 14, ground, CAT, {"P": "ffb08a", "E": "2a1430", "N": "ff7ba6"})
    _blocks(art, 79, ground, PAGODA, {"R": "c83532", "W": "fff1e0", "Y": "ffc65c"})
    _blocks(art, 148, ground, TORII, {"T": "e0522f"})
    _blocks(art, 109, ground - 45, "R", {"R": "ff8a7a"})  # the block that is being placed
    player(art, "vote", 95, ground - 46, "3f7fc4")
    player(art, "run", 54, ground + 13, "4f9a5b", "5a3020", left=True)
    player(art, "jump", 184, 32, "8a4a9e", left=True)
    petals(art, 26, 12, 84)
    return art


def dropper() -> Art:
    """Straight down a well: square rings, darker and darker, then the lit water."""
    art = Art(W, H)
    cx, cy = 102, 44
    far = np.maximum(np.abs(art.x - cx) / 102, np.abs(art.y - cy) / 48)
    depth = np.clip(1 - far, 0, 1)
    art.ramp(depth, ["8a5a8c", "6b4379", "4d2f66", "352152", "221640", "17102f"])
    side = np.abs(art.x - cx) / 102 > np.abs(art.y - cy) / 48
    along = np.where(side, (art.y - cy) / 48, (art.x - cx) / 102) / np.maximum(far, 0.05)
    ring = np.log(np.maximum(far, 0.05)) * 7  # courses of stone, closer and closer
    course = np.floor(ring)
    joint = np.abs((along * 3 + course * 0.5) % 1 - 0.5) > 0.47
    art.tint((ring - course < 0.13) | joint, NIGHT, 0.38)
    art.tint(side, "140a22", 0.22)
    for corner in (1, -1):
        edge = np.abs((art.x - cx) / 102 - corner * (art.y - cy) / 48) < 0.02
        art.tint(edge, NIGHT, 0.45)
    art.light(cx, cy, [(46, 0.12), (34, 0.16), (25, 0.22)], "5fc4e8")
    art.rect(cx - 15, cy - 7, cx + 15, cy + 7, "3f9fd6")
    art.rect(cx - 13, cy - 6, cx + 13, cy + 6, "6fd0f0")
    for x, y, long in [(-9, -3, 6), (2, 0, 8), (-6, 3, 5), (5, -5, 4)]:
        art.rect(cx + x, cy + y, cx + x + long, cy + y, "d6f6ff")
    for x0, y0, x1, y1 in [(0, 62, 74, 67), (128, 18, 203, 23)]:  # red beams across the well
        art.rect(x0, y0 + 3, x1, y1 + 3, "3a1430")
        art.rect(x0, y0, x1, y1, "c83532")
        art.rect(x0, y0, x1, y0 + 1, "ff7a5c")
    for x, y in [(60, 68), (142, 24), (26, 14), (180, 64)]:  # paper lanterns
        art.light(x, y + 5, [(20, 0.12), (11, 0.2)], "ffd98a")
        art.rect(x - 2, y, x + 2, y, "4a2438")
        art.rect(x - 4, y + 1, x + 4, y + 9, "ffb45c")
        art.rect(x - 2, y + 2, x + 2, y + 8, "ffe7a8")
        art.rect(x - 2, y + 10, x + 2, y + 10, "4a2438")
    player(art, "fall", 102, 38, "d43a35")
    player(art, "fall", 36, 50, "3f7fc4", "5a3020")
    player(art, "fall", 164, 88, "4f9a5b")
    petals(art, 30, 14, 90)
    return art


def de_a_coudre() -> Art:
    art = Art(W, H)
    night(art, ["17123e", "2b1c58", "4b2a70", "7b3f86", "b95c8c", "f2a08f"], (30, 20, 12), 21)
    hills = np.round(np.interp(np.arange(W), [0, 50, 95, 150, 204], [44, 34, 46, 32, 42]))
    art.ramp((art.y - 34) / 40, ["3f2563", "52306f", "6b3d78"], art.y >= hills[art.x])
    art.paint(art.y >= 66, "5b4a6e")
    art.paint((art.y >= 66) & (art.noise(3, 4) > 0.6), "6b587e")
    center = (92, 38)
    squares = [(i, j) for i in range(8) for j in range(8)]
    blocks = {
        (1, 5): "e0522f",
        (2, 5): "3f7fc4",
        (2, 2): "4f9a5b",
        (5, 6): "ffc65c",
        (6, 5): "e0522f",
        (5, 1): "ff7ba6",
        (6, 2): "8a4a9e",
        (3, 6): "3f7fc4",
    }

    def color(i: int, j: int) -> tuple[str, str, str]:
        if i in (0, 7) or j in (0, 7):  # the stone edge
            return ("a797b5" if (i + j) % 2 else "9a89ab"), "6f5f86", "584a70"
        block = blocks.get((i, j))
        if block:
            return block, mix(block, "140a22", 0.35), mix(block, "140a22", 0.5)
        return ("6fd0f0" if (i + j) % 2 else "5bbfe6"), "2f7fb5", "2a6a9e"

    _floor(art, center, squares, color, 8)
    for x, y in [(70, 62), (104, 56), (92, 82)]:  # it is a hot spring
        for k in range(4):
            art.tint(np.hypot(art.x - x - k * 2 % 5, (art.y - y + k * 6) * 1.5) < 6 - k, "ffffff", 0.2)
    for x in (178, 196):  # the diving tower
        art.rect(x, 21, x + 2, 86, "8d2a30")
        art.rect(x, 21, x, 86, "d4493f")
    for y in range(29, 84, 9):
        art.rect(180, y, 196, y + 1, "7a4a3a")
    art.rect(140, 18, 200, 21, "c98a5a")
    art.rect(140, 18, 200, 18, "ffcf9a")
    art.rect(172, 22, 203, 23, "8d2a30")
    player(art, "run", 188, 17, "4f9a5b", "5a3020", left=True)
    player(art, "fall", 114, 38, "d43a35")
    x, y = _at(center, 4, 4)
    art.rect(x - 9, y - 1, x + 9, y, "d6f6ff")  # where the player is about to fall
    player(art, "vote", 16, 74, "3f7fc4")
    petals(art, 26, 5, 80)
    return art


def elytres() -> Art:
    art = Art(W, H)
    night(art, ["2a1f5c", "5a3a86", "a8558f", "ee7f7d", "ffb27a", "ffe0a0"], (150, 34, 15), 41)
    peak = 42 + 0.92 * np.abs(art.x - 46) + (art.noise(5, 3) - 0.5) * 6 - 26  # the great white mountain
    art.paint((art.y >= peak) & (art.y <= 70), "6a4a86")
    art.paint((art.y >= peak) & (art.y <= 70) & (art.x > 46 + (art.noise(6, 5) - 0.5) * 10), "523a72")
    art.paint((art.y >= peak) & (art.y < 34 + (art.noise(4, 9) - 0.5) * 12), "f6f2ff")
    art.paint((art.y >= peak) & (art.y < 34 + (art.noise(4, 9) - 0.5) * 12) & (art.x > 48), "cfc2e8")
    for x, half, tall in ((110, 40, 14), (176, 48, 22), (8, 30, 12)):  # nearer hills
        t = np.clip(1 - ((art.x - x) / half) ** 2, 0, 1)
        art.paint((art.y >= 66 - tall * np.sqrt(t)) & (t > 0) & (art.y <= 72), "4a3568")
    lake = art.y >= 68
    art.ramp((art.y - 68) / 24 + (art.noise(6, 4) - 0.5) * 0.3, ["f09a86", "b9688f", "74488a", "46306e"], lake)
    art.paint(lake & (np.abs(art.x - 150) < 3 + (art.y - 68) * 0.5) & (art.noise(3, 12) > 0.5), "ffdf9a")
    x, y = 172, 80  # a torii in the water
    for side in (-1, 1):
        art.rect(x + side * 9 - 1, y - 20, x + side * 9 + 1, y, "c83532")
    art.rect(x - 12, y - 16, x + 12, y - 15, "c83532")
    art.rect(x - 14, y - 21, x + 14, y - 19, "c83532")
    art.rect(x - 15, y - 23, x + 15, y - 22, "1d1038")
    branch(art, [(18, 91), (16, 78), (21, 66)], 2.4, 1.0)
    canopy(art, 20, 62, 24, 11, 90, 19, toward=(0.5, -0.6), size=(3.4, 6.2))
    ring = np.hypot((art.x - 137) / 0.62, art.y - 42)  # the golden ring, seen from the side
    art.light(137, 42, [(38, 0.08), (28, 0.10)], "ffd65c")
    art.paint(np.abs(ring - 26) <= 2.6, "f0a92e")
    art.paint(np.abs(ring - 25) <= 1.0, "fff0b0")
    small = np.hypot((art.x - 188) / 0.62, art.y - 24)  # the next one, blue
    art.paint(np.abs(small - 9) <= 1.2, "8fd8ff")

    def flyer(x: int, y: int, wing: str, shade: str, coat: str, hair: str) -> None:
        for k in range(20):  # two open wings, swept back
            deep = 13 - round(k * 0.55)
            art.rect(x - 4 - k, y - 4 - k // 2, x - 4 - k, y - 4 - k // 2 + deep, wing if k % 4 else shade)
            deep = 9 - round(k * 0.4)
            art.rect(x + 2 - k // 3, y - 6 - k, x + 2 - k // 3 + deep, y - 6 - k, shade if k % 4 else wing)
        art.rect(x - 15, y + 1, x - 5, y + 4, "2b2347")  # legs, body, arm, head
        art.rect(x - 6, y - 2, x + 6, y + 4, coat)
        art.rect(x + 6, y + 1, x + 13, y + 3, coat)
        art.rect(x + 7, y - 8, x + 15, y, "f2c6a4")
        art.rect(x + 6, y - 9, x + 14, y - 6, hair)
        art.rect(x + 6, y - 8, x + 8, y - 2, hair)
        art.dot(x + 13, y - 4, "2b2347")

    flyer(98, 48, "ffb7d5", "e07fae", "4f8fe0", "3a2114")
    flyer(56, 24, "a8d8ff", "76aee0", "d8527f", "1d1038")
    for a, b, long in ((62, 52, 14), (58, 58, 18), (24, 26, 12)):  # the wind
        art.rect(a - long, b, a, b, "fff0e0")
    petals(art, 26, 5, 84)
    return art


def block_party() -> Art:
    art = Art(W, H)
    night(art, ["120f38", "2a1650", "57236e", "9a3f86", "e0678c", "ffb08e"], (160, 15, 9), 31)
    middle, back, front = 102, 47, 92
    colors = ["e8455c", "f7c948", "4aa3f0", "7ed957", "ff8fc8", "f28a30", "8a58d6", "f4f1ec"]
    deep = np.clip((art.y - back) / (front - back), 0.001, 1)  # a floor that comes towards us
    across = (art.x - middle) / (58 + 74 * deep)
    row, column = np.floor(deep**0.62 * 4.999).astype(int), np.floor((across + 1) * 3.5).astype(int)
    floor = (art.y >= back) & (np.abs(across) < 1)
    kind = (column * 3 + row * 5 + column * row) % 8
    art.paint(art.y >= back, "1a1036")
    for k, color in enumerate(colors):
        gone = floor & (kind == k)
        if color == "f7c948":
            art.paint(gone, color)
            continue
        art.paint(gone & (row < 2), color)  # behind, the floor is still there
        art.tint(gone & (row < 2), "1a1036", 0.25)
        art.paint(gone & (row >= 2) & (art.noise(5, 40 + k) > 0.66), color)  # in front, it falls apart
    edge = (np.abs(art.y - back) <= 1) & (np.abs(art.x - middle) <= 60)
    art.paint(edge, "ffd98a")
    for side in (-1, 1):  # the drum towers
        x = middle + side * 84
        art.rect(x - 12, 26, x - 10, back + 4, "8d2032")
        art.rect(x + 10, 26, x + 12, back + 4, "8d2032")
        art.rect(x - 13, 33, x + 13, 41, "f4f1ec")
        for k in range(-13, 13, 6):
            art.rect(x + k, 33, x + k + 2, 41, "c83532")
        for k in range(7):
            art.rect(x - 18 + 2 * k, 26 - k, x + 18 - 2 * k, 26 - k, "2a2748")
    for a, b in ((-72, 0), (0, 72)):  # garlands of lanterns up to the great one
        for k in range(1, 8):
            t = k / 8
            x = middle + a + (b - a) * t
            y = 11 + 13 * abs(x - middle) / 72 + 7 * np.sin(np.pi * t)
            art.light(x, y, [(6, 0.12), (3, 0.3)], "ffb45a")
            art.rect(x - 1, y - 1, x + 1, y + 2, "ffd98a" if k % 2 else "ff9ecf")
    art.light(middle, 13, [(30, 0.10), (20, 0.16)], "ffb45a")
    lantern = ((art.x - middle) / 12) ** 2 + ((art.y - 13) / 11) ** 2 <= 1
    art.paint(lantern, "ffb866")
    art.paint(lantern & (art.y % 4 == 0), "d8703c")
    art.rect(middle - 6, 1, middle + 6, 3, "1d1038")
    art.rect(middle - 6, 23, middle + 6, 25, "1d1038")

    def dancer(x: int, y: int, coat: str, hair: str, up: bool) -> None:
        art.rect(x - 3, y - 6, x - 1, y, "2b2347")
        art.rect(x + 1, y - 6, x + 3, y, "2b2347")
        art.rect(x - 4, y - 15, x + 4, y - 7, coat)
        for side in (-1, 1):
            low = y - 20 if up else y - 14
            art.rect(x + side * 6 - 1, low, x + side * 6 + 1, low + 7, coat)
        art.rect(x - 4, y - 24, x + 4, y - 16, "f2c6a4")
        art.rect(x - 4, y - 24, x + 4, y - 21, hair)
        art.dot(x - 2, y - 19, "2b2347")
        art.dot(x + 2, y - 19, "2b2347")

    dancer(75, 57, "4aa3f0", "3a2418", True)
    dancer(133, 60, "ff8fc8", "1d1038", False)
    # one stands on the last yellow square, the other falls
    art.rect(87, 82, 121, 86, "f7c948")
    art.rect(87, 87, 121, 90, "b98a22")
    dancer(104, 82, "e8455c", "6b3a1e", True)
    dancer(165, 90, "7ed957", "c98a3a", True)
    return art


def hanako() -> Art:
    """The corridor of the old school: a lamp, and what stands at the end of its light."""
    art = Art(W, H)
    cx, cy = 118, 40  # where the lines meet
    dx, dy = (art.x - cx) / 100, (art.y - cy) / 48
    far = np.maximum(np.abs(dx), np.abs(dy))
    near = np.clip(far, 0.12, 1)
    wall, floor = np.abs(dx) > np.abs(dy), dy > 0
    art.ramp(near, ["0d0a1c", "141027", "1c1633", "241c3e"], wall)
    art.ramp(near, ["120c1a", "1f1524", "2c1d2c", "3a2632"], ~wall & floor)
    art.ramp(near, ["0a0816", "100c20", "161129", "1c1631"], ~wall & ~floor)
    deep = np.log(near) * 4
    course = deep - np.floor(deep)
    art.tint(~wall & floor & (np.abs((dx / near * 5) % 1 - 0.5) > 0.44), NIGHT, 0.5)  # boards
    height = np.where(wall, dy / near, 0)
    door = wall & (height > -0.55) & (course > 0.25) & (course < 0.75)
    art.paint(door & (near > 0.13), "2b1d33")
    art.tint(door & (height > -0.4) & (height < 0.1) & (course > 0.36) & (course < 0.64), "5b6f96", 0.35)
    art.tint(wall & (np.abs(height - 0.45) < 0.03), NIGHT, 0.6)
    # the beam of the lamp
    hand = (57, 77)
    along = (art.x - hand[0]) / (cx - hand[0])
    axis = hand[1] + (cy + 4 - hand[1]) * along
    for wide, much in ((26, 0.10), (19, 0.14), (12, 0.16)):
        lit = (along > 0) & (np.abs(art.y - axis) < 2 + wide * np.clip(along, 0, 1.2))
        art.tint(lit, "ffe2a0", much * np.clip((1.75 - along) / 0.6, 0, 1))
    # her: long black hair, a white blouse, a red skirt
    x, y = cx, cy + 22
    art.rect(x - 4, y - 7, x - 2, y, "cbb9c9")
    art.rect(x + 1, y - 7, x + 3, y, "cbb9c9")
    art.rect(x - 6, y - 16, x + 5, y - 7, "a8212c")
    art.rect(x - 6, y - 16, x + 5, y - 15, "d43a35")
    art.rect(x - 5, y - 27, x + 4, y - 17, "e9e0ee")
    art.rect(x - 8, y - 27, x - 6, y - 12, "d8cddf")
    art.rect(x + 5, y - 27, x + 7, y - 12, "d8cddf")
    art.rect(x - 6, y - 39, x + 5, y - 28, "0b0714")
    art.rect(x - 7, y - 36, x - 4, y - 17, "0b0714")
    art.rect(x + 3, y - 36, x + 6, y - 17, "0b0714")
    art.rect(x - 3, y - 35, x + 2, y - 29, "f4edf6")
    art.rect(x - 3, y - 34, x - 2, y - 32, "120a18")
    art.rect(x + 1, y - 34, x + 2, y - 32, "120a18")
    art.dot(x - 2, y - 33, "ff3b3b")
    art.dot(x + 1, y - 33, "ff3b3b")
    art.rect(x - 1, y - 30, x, y - 29, "5a0f1c")
    player(art, "run", 44, 84, "3f7fc4")
    art.rect(50, 77, 54, 78, "8a7a9c")
    art.rect(55, 76, 56, 79, "ffe7a8")
    # a talisman on the wall, the only other light
    art.light(182, 40, [(16, 0.10), (9, 0.18)], "ffb45c")
    art.rect(179, 33, 185, 48, "f4e6c8")
    art.rect(181, 35, 183, 46, "c83532")
    art.rect(180, 38, 184, 38, "c83532")
    art.rect(180, 42, 184, 42, "c83532")
    return art


def kamikakushi() -> Art:
    """The last train among the trees, its two lights, and the little girl who waits on the rails."""
    art = Art(W, H)
    deep = art.y / H
    art.ramp(np.clip(deep, 0, 1), ["060912", "0b111d", "121b29", "18222e"])
    for k, (x, wide, colour) in enumerate(  # trunks, the far ones first
        (
            *((9 + 17 * j, 3, "162030") for j in range(13)),
            *((2 + 41 * j, 6, "0f1723") for j in range(6)),
            (84, 9, "090e17"),
            (188, 11, "090e17"),
        )
    ):
        art.rect(x, 0, x + wide, 70 + (k > 12) * 5 + (k > 18) * 6, colour)
    ground = art.y > 68 + 2 * np.sin(art.x / 9)
    art.paint(ground, "141a1c")
    art.tint(ground & ((art.x * 7 + art.y * 13) % 11 < 2), "2c3a34", 0.6)
    # the rails go to her
    for x in range(58, 200, 9):
        art.rect(x, 79, x + 4, 81, "2f2430")
    art.rect(52, 77, 200, 77, "59627a")
    art.rect(52, 83, 200, 83, "59627a")
    # the train: cream above, red below, nobody at the window
    art.rect(0, 30, 50, 80, "7d2432")
    art.rect(0, 30, 50, 55, "d9cbb0")
    art.rect(0, 26, 52, 30, "3a3f4c")
    art.rect(0, 55, 51, 57, "4a1722")
    art.rect(34, 35, 47, 49, "1b2230")
    art.rect(12, 35, 27, 49, "1b2230")
    art.rect(0, 80, 48, 84, "11141c")
    for wide, much in ((24, 0.09), (17, 0.12), (10, 0.15)):  # the headlights
        along = (art.x - 51) / 100
        lit = (along > 0) & (np.abs(art.y - 66) < 3 + wide * np.clip(along, 0, 1.3))
        art.tint(lit, "ffe9b8", much * np.clip((1.5 - along) / 0.7, 0, 1))
    art.light(51, 66, [(9, 0.25), (5, 0.4)], "fff0c4")
    art.rect(49, 63, 52, 69, "fff6da")
    # her: short hair, a red coat, and a shadow far too tall
    x, y = 142, 80
    art.rect(x + 14, y - 62, x + 21, y - 4, "05070c")
    art.rect(x + 12, y - 70, x + 23, y - 58, "05070c")
    art.rect(x - 3, y - 5, x - 1, y, "cbb9c9")
    art.rect(x + 1, y - 5, x + 3, y, "cbb9c9")
    art.rect(x - 5, y - 17, x + 5, y - 5, "a8212c")
    art.rect(x - 5, y - 17, x + 5, y - 16, "d43a35")
    art.rect(x - 5, y - 27, x + 5, y - 18, "0b0714")
    art.rect(x - 3, y - 24, x + 3, y - 18, "f4edf6")
    art.dot(x - 2, y - 22, "120a18")
    art.dot(x + 2, y - 22, "120a18")
    art.rect(x - 2, y - 20, x + 2, y - 20, "5a0f1c")
    for x, y in ((112, 60), (170, 64), (194, 56)):  # blue fires
        art.light(x, y, [(9, 0.12), (5, 0.25)], "6fd0ff")
        art.rect(x - 1, y - 2, x + 1, y + 1, "a8e8ff")
    return art


ARENAS = {
    "bedwars": bedwars,
    "rush": rush,
    "the-towers": towers,
    "shiro": castles,
    "hikabrain": hikabrain,
    "gun-game": gun_game,
    "peinture": peinture,
    "banniere": banniere,
    "tnt-run": tnt_run,
    "spleef": spleef,
    "de-a-coudre": de_a_coudre,
    "block-party": block_party,
    "jump": jump,
    "bateaux": bateaux,
    "dropper": dropper,
    "elytres": elytres,
    "hide-and-seek": hide_and_seek,
    "murder": murder,
    "loup-garou": loup_garou,
    "imposteur": imposteur,
    "hanako": hanako,
    "kamikakushi": kamikakushi,
    "build-battle": build_battle,
    "pictionary": pictionary,
    "telephone": telephone,
}


def game(name: str, lang: str) -> str:
    """One card. Its rule is only in the alternative text: with every game it would hide the page."""
    title, _ = GAMES[name][lang]
    letters = Lettering()
    w = W * 2
    head = letters.line(title, w / 2, 218, 38, anchor="middle", room=w - 40)
    art = ARENAS[name]()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {TALL}" width="{w}" height="{TALL}" role="img" aria-label="{title}">'
        '<style>.s{image-rendering:pixelated}</style><defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#{NIGHT}" stop-opacity="0"/><stop offset="1" stop-color="#{NIGHT}"/></linearGradient>'
        f'<clipPath id="r"><rect width="{w}" height="{TALL}" rx="12"/></clipPath>{letters.defs()}</defs>'
        f'<g clip-path="url(#r)"><rect width="{w}" height="{TALL}" fill="#{NIGHT}"/>'
        f'<image class="s" width="{w}" height="{H * 2}" href="{art.uri()}"/><rect y="150" width="{w}" height="35" fill="url(#a)"/>'
        f'<g fill="#ffb9d1">{head}</g><rect x="1" y="1" width="{w - 2}" height="{TALL - 2}" rx="11" '
        f'fill="none" stroke="#{RIM}" stroke-opacity=".6" stroke-width="2"/></g></svg>\n'
    )
