"""The floors of Block Party: squares of 36 blocks where ten colours are always all there."""

import math
from collections import Counter, deque

from outils.dessin.bruit import hsh, noise

SIDE = 36
COLOURS = {  # block: name, colour of the words
    "white": ("blanc", "#ffffff"),
    "black": ("noir", "#6b6b78"),
    "red": ("rouge", "#ff5a4f"),
    "orange": ("orange", "#ff9a2e"),
    "yellow": ("jaune", "#ffe04a"),
    "lime": ("vert", "#7be04a"),
    "blue": ("bleu foncé", "#5a74ff"),
    "light_blue": ("bleu clair", "#6cd0ff"),
    "pink": ("rose", "#ff9ecf"),
    "purple": ("violet", "#b76cff"),
}
NAMES = list(COLOURS)
W, K, R, O, Y, L, B, C, P, V = range(10)
N = len(NAMES)
MID = (SIDE - 1) / 2
LEAST = 12  # blocks of each colour, in patches of four
FAR = 26  # the longest way to a colour


def tiles(size, s):
    """Squares of a size, neighbours never alike."""

    def at(x, z):
        i, j = x // size, z // size
        k = int(hsh(i, j, s) * N)
        while k in (int(hsh(i - 1, j, s) * N), int(hsh(i, j - 1, s) * N)):
            k = (k + 3) % N
        return k

    return at


def cells(count, s):
    """The nearest of a few points gives the colour, as in stained glass."""
    points = [(hsh(i, 1, s) * SIDE, hsh(i, 2, s) * SIDE, i % N) for i in range(count)]
    return lambda x, z: min((math.hypot(x - a, z - b), k) for a, b, k in points)[1]


def lattice(wide, deep, a, b, lean=False):
    """Every colour comes back at the same short distance: the floors of the last rounds."""

    def at(x, z):
        u, v = (x + z, x - z + SIDE) if lean else (x, z)
        return (u // wide * a + v // deep * b) % N

    return at


def scales(x, z):  # seigaiha, the waves of the prints
    best = None
    for row in range(-1, 9):
        for col in range(-1, 6):
            cx, cz = col * 9 + (row % 2) * 4.5, row * 4.5 + 4
            d = math.hypot(x - cx, z - cz)
            if d < 5.2 and z <= cz + 0.5:
                best = (col * 3 + row * 4 + int(d // 1.8)) % N
    return best if best is not None else (x // 3 + z // 3) % N


def sun(x, z):  # the rays of the rising sun
    d = math.hypot(x - MID, z - MID)
    if d < 6:
        return R
    a = math.degrees(math.atan2(z - MID, x - MID)) % 360
    return (W, C, P, Y, O, L, B, V, W, K)[int(a // 18) % N] if int(d) % 9 else R


def fuji(x, z):
    if math.hypot(x - 27, z - 8) < 4.5:
        return R
    top = 9 + abs(x - 15) * 1.15 + 1.6 * math.sin(x)
    if z > 28:
        return (B, C, B, V)[(z + int(2 * math.sin(x / 2))) % 4]
    if z > top:
        return W if z < top + 5 else (V if (x + z) % 7 else B)
    return (Y, O, P, O)[(z // 4) % 4] if z < 26 else (L if (x // 2) % 2 else K)


def koi(x, z):
    for cx, cz, turn, back in ((11, 12, 0.7, O), (25, 23, 3.6, R)):
        a, b = x - cx, z - cz
        u, v = a * math.cos(turn) + b * math.sin(turn), -a * math.sin(turn) + b * math.cos(turn)
        body = (u / 8.5) ** 2 + ((v - 1.4 * math.sin(u / 3)) / 3.4) ** 2
        if body < 1:
            return back if noise(x + 50, z + 50, 3.2, 5) > 0.5 else W
        if -13 < u < -7 and abs(v) < (-u - 5) * 0.6:
            return back if int(u) % 2 else Y
    ring = min(math.hypot(x - 28, z - 6), math.hypot(x - 7, z - 29))
    if ring < 5:
        return P if ring < 1.8 else L
    return (B, C, C, V)[int(math.hypot(x - 4, z - 2) // 2) % 4] if (x * 7 + z * 3) % 29 else K


def torii(x, z):
    a = abs(x - MID)
    if 7 <= z <= 9 and a < 16 or 13 <= z <= 14 and a < 12 or z > 8 and 8 < a < 11:
        return R if z != 7 else K
    if math.hypot(x - MID, z - 20) < 6:
        return Y if (x + z) % 5 else W
    return (O, P, V, B, C, L)[min(5, z // 6)] if (x + 2 * z) % 11 else W


def daruma(x, z):
    a, b = x - MID, z - 19
    if (a / 15) ** 2 + (b / 16) ** 2 < 1:
        if (a / 9.5) ** 2 + ((b + 4) / 7) ** 2 < 1:
            if min(math.hypot(a - 4.5, b + 5), math.hypot(a + 4.5, b + 5)) < 2.6:
                return K
            return O if abs(a) < 1.5 and b > -4 else W
        return Y if abs(b - 9) < 2.5 and abs(a) < 4 else R
    return (C, L, P, V, B)[(x // 4 + z // 4) % 5]


star = lambda x, z: (
    (int(math.hypot(x - MID, z - MID) + 4 * math.cos(5 * math.atan2(z - MID, x - MID))) // 2) % N
)
hexes = lambda x, z: ((x + (z // 4 % 2) * 3) // 6 * 3 + z // 4 * 4) % N
PATTERNS = (
    tiles(3, 1),
    tiles(4, 2),
    tiles(2, 3),
    lambda x, z: ((x + z) // 3) % N,  # slanted bands
    lambda x, z: ((x + z) // 2 + (x - z) // 6) % N,
    lambda x, z: (max(abs(x - MID), abs(z - MID)).__trunc__() // 2 + (x > MID) * 3 + (z > MID) * 5) % N,
    lambda x, z: int(math.hypot(x - MID, z - MID) / 1.9) % N,  # a target
    lambda x, z: int((math.degrees(math.atan2(z - MID, x - MID)) % 360) // 18) % N,  # a wheel
    lambda x, z: (int(x + 3 * math.sin(z / 3)) // 3 + 20) % N,  # ribbons
    lambda x, z: int(math.hypot(x - MID, z - MID) / 2 + math.atan2(z - MID, x - MID) * N / math.tau) % N,
    lambda x, z: (x // 6 * 3 + z // 6 * 7 + (x % 6 > 2) * 5) % N,
    lambda x, z: ((x + (z // 3 % 2) * 3) // 6 + z // 3 * 3) % N,  # bricks
    lambda x, z: ((z + abs(x % 12 - 6)) // 3) % N,  # chevrons
    lambda x, z: ((abs(x % 12 - 6) + abs(z % 12 - 6)) // 2 + x // 12 * 3 + z // 12 * 4) % N,  # diamonds
    scales,
    star,
    hexes,
    cells(60, 7),
    cells(28, 8),
    cells(110, 9),
    sun,
    fuji,
    koi,
    torii,
    daruma,
    lambda x, z: int(noise(x + 40, z + 40, 5, 12) * 9.99 * 1.6) % N,  # clouds of ink
    lattice(2, 2, 1, 3),
    lattice(2, 2, 3, 1),
    lattice(2, 2, 1, 7),
    lattice(2, 2, 4, 1),
    lattice(3, 2, 3, 1),
    lattice(3, 3, 1, 3),
    lattice(3, 3, 7, 1, True),
    lattice(2, 3, 3, 1),
    lattice(4, 2, 1, 3),
)


def away(floor, colour):
    """How far each block is from a colour."""
    out = {c: 0 for c, k in floor.items() if k == colour}
    queue = deque(out)
    while queue:
        x, z = queue.popleft()
        for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if c in floor and c not in out:
                out[c] = out[x, z] + 1
                queue.append(c)
    return out


farthest = lambda floor: max(max(away(floor, k).values()) for k in range(N))


def whole(at):
    """A pattern where no colour is missing or too far: small tiles are laid where it is."""
    floor = {(x, z): at(x, z) % N for x in range(SIDE) for z in range(SIDE)}
    count = Counter(floor.values())
    for k in range(N):
        for _ in range(40):
            far = away(floor, k) if count[k] else {}
            if far and max(far.values()) <= FAR and count[k] >= LEAST:
                break
            spots = [
                (far.get((x, z), 99), hsh(x, z, k), tile)
                for x in range(2, SIDE - 3, 2)
                for z in range(2, SIDE - 3, 2)
                for tile in ([(x, z), (x + 1, z), (x, z + 1), (x + 1, z + 1)],)
                if all(count[floor[c]] > 40 for c in tile)
            ]
            for c in max(spots)[2]:
                count[floor[c]] -= 1
                floor[c] = k
                count[k] += 1
    assert all(count[k] >= LEAST for k in range(N)), count
    return floor


def floors():
    """The floors, those where every colour is near first; and how far the farthest one is."""
    made = [whole(at) for at in PATTERNS]
    return sorted(((farthest(f), i, f) for i, f in enumerate(made)), key=lambda m: m[:2])


if __name__ == "__main__":
    print([m[0] for m in floors()])
    from PIL import Image

    paint = [(233, 236, 236), (20, 21, 26), (161, 39, 34), (240, 118, 19), (248, 197, 39), (112, 185, 25)]
    paint += [(53, 57, 157), (58, 175, 217), (237, 141, 172), (121, 42, 172)]
    sheet = Image.new("RGB", (8 * 40, 4 * 40))
    for i, (_, _, f) in enumerate(floors()):
        for (x, z), k in f.items():
            sheet.putpixel((i % 8 * 40 + x, i // 8 * 40 + z), paint[k])
    sheet.resize((1280, 640), 0).save(__import__("sys").argv[1])
