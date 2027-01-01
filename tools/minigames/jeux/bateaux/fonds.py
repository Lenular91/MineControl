"""Boat race, fifth track: the sea bed, up to the palace of the dragon king (pistes.py).

Nobody swims: it is the open air under a blue mist, with corals, kelp and jellyfish. The way passes between the
ribs of a whale, under a living one, beside a ship that sank and over an abyss.
"""

import math

from outils.dessin import ornements
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate
from outils.dessin.formes import line
from outils.dessin.pagoda import Draw, pagoda_shell
from outils.dessin.pagoda import G as PAGODA_G
from outils.dessin.pistes import AROUND, ROOM, Track, Y, disc_of, lay, sites, soil, within
from outils.dessin.sculpte import ball, bend, body, stand

LINE = [
    (50, 74), (28, 74), (0, 74), (-28, 74), (-57, 74), (-80, 62), (-84, 40), (-68, 26), (-46, 32), (-26, 46),
    (-4, 44), (6, 26), (-6, 8), (-30, 2), (-56, 2), (-78, -10), (-84, -36), (-72, -60), (-50, -62), (-34, -44),
    (-20, -26), (0, -24), (14, -40), (14, -62), (28, -80), (54, -82), (74, -70), (74, -48), (54, -36),
    (38, -22), (46, -4), (68, 2), (84, 18), (85, 44), (73, 67),
]  # fmt: skip
BOOSTS = ((38, 88), (300, 344), (590, 624))
RIBS = (344, 392)  # the whale that died there, long ago
PALACE = (45, 32)
CORAL = (
    "pink_wool",
    "magenta_concrete",
    "orange_concrete",
    "yellow_wool",
    "red_concrete",
    "purple_wool",
    "cyan_wool",
)
BELLS = ("pink", "purple", "light_blue", "magenta")


def abyss(x, z):
    """A crack without a bottom, from one side of the map to the other."""
    middle = -38 + 13 * math.sin(x / 23 + 0.6) + 6 * noise(x + 120, z + 120, 9, 901)
    return abs(z - middle) < 5.5 + 3 * noise(x + 90, 40, 8, 902) and -70 < x < 66


def crack(B, T, cells):
    """Takes the ground away; the way goes over it, without a curb where it does so for long enough."""
    here = {c for c in cells if abyss(*c)}
    spans, run = [], []
    for i, (x, z) in enumerate(T.way):
        if (round(x), round(z)) in here:
            run.append(i)
        elif run:
            spans.append((run[0], run[-1]))
            run = []
    gone = {
        c
        for c in here
        if T.far(*c) > 2.6 or T.far(*c) > 0 and any(within(T.index(*c), (a + 5, b - 5)) for a, b in spans)
    }
    for x, z in gone:
        for y in range(Y - 14, Y + 1):
            B.pop((x, y, z), None)
    for x, z in cells - gone:  # its walls glow, deeper and deeper
        if any((x + a, z + b) in gone for a, b in AROUND) and (x, Y, z) in B:
            for y in range(Y - 11, Y):
                r = hsh(x + y * 3, z, 903)
                B[x, y, z] = "sea_lantern" if r < 0.05 else "dark_prismarine" if r < 0.5 else "deepslate"
    for x, z in T.ice:
        if (x, z) in here:
            for y in range(Y - 14, Y - 1):
                B.pop((x, y, z), None)
            B[x, Y - 1, z] = "dark_prismarine" if (x + z) % 3 else "sea_lantern"
    return gone, spans


def bush(D, x, z, s):
    """A coral: branches, a ball or a group of tubes."""
    col, kind = CORAL[int(7 * hsh(x, z, s))], int(4 * hsh(z, x, s))
    y = Y + 1
    if kind < 2:
        for k in range(6 + 3 * kind):
            a, up, out = math.tau * hsh(k, x, s + 1), 3 + 6 * hsh(k, z, s + 2), 2 + 2.6 * hsh(k, x + z, s + 3)
            tip = x + out * math.cos(a), y + up, z + out * math.sin(a)
            line(
                D,
                (x, y - 1, z),
                (x + out * 0.6 * math.cos(a), y + up * 0.5, z + out * 0.6 * math.sin(a)),
                0.5,
                col,
            )
            line(D, (x + out * 0.6 * math.cos(a), y + up * 0.5, z + out * 0.6 * math.sin(a)), tip, 0.5, col)
            ball(D, *tip, 1, 1, 1, lambda a, b, c: "sea_lantern" if (a + b + c) % 5 == 0 else col)
    elif kind == 2:
        r = 2.4 + 2 * hsh(x, z, s + 4)
        rib = lambda a, b, c: (
            "sea_lantern" if hsh(a + b, c, s) < 0.05 else col if (a + b * 2 + c) % 3 else "white_concrete"
        )
        ball(D, x, y + r * 0.3, z, r, r * 0.8, r, rib)
    else:
        for a, b, h in ((0, 0, 8), (2, 1, 5), (-1, 2, 6), (1, -2, 4), (-2, -1, 7)):
            h = round(h * (0.7 + 0.6 * hsh(x + a, z + b, s)))
            for k in range(h):
                for p, q in ((0, 0), *AROUND):
                    if k < h - 1 or (p, q) != (0, 0):
                        D[x + a + p, y + k, z + b + q] = col
            D[x + a, y + h - 1, z + b] = "ochre_froglight"


def kelp(D, x, z, s):
    h = 11 + int(17 * hsh(x, z, s))
    for k in range(h):
        a = round(1.6 * math.sin(k / 4 + 6 * hsh(z, x, s)))
        c = x + a, Y + 1 + k, z + round(1.2 * math.cos(k / 5))
        D[c] = "green_concrete" if k % 5 else "lime_concrete"
        if k % 3 == 1:
            p, q = AROUND[(k // 3) % 4]
            D[c[0] + p, c[1], c[2] + q] = "lime_terracotta"


def jellyfish(B, x, y, z, r, s, away):
    D, col = {}, BELLS[s % 4]
    skin = lambda a, b, c: f"{col}_stained_glass"
    ball(D, x, y, z, r, r * 0.8, r, skin, cut=lambda a, b, c: b >= y - 1)
    ball(D, x, y, z, r - 1.3, r * 0.8 - 1.3, r - 1.3, lambda a, b, c: None, cut=lambda a, b, c: b >= y - 1)
    ball(
        D,
        x,
        y + r * 0.2,
        z,
        r * 0.36,
        r * 0.36,
        r * 0.36,
        "pearlescent_froglight" if s % 2 else "sea_lantern",
    )
    for j in range(9):
        a = j * math.tau / 9
        for k in range(5 + int(12 * hsh(j, x, s))):
            w = (r - 0.8) * (0.5 + 0.5 * (j % 2)) + 0.9 * math.sin(k * 0.6 + j)
            c = round(x + w * math.cos(a)), round(y) - 1 - k, round(z + w * math.sin(a))
            D[c] = f"{col}_stained_glass" if k % 3 else f"{col}_wool"
    lay(B, {c: b for c, b in D.items() if b}, away)


def whale():
    """Sixty blocks of a blue whale; it swims to the south."""
    D = {}
    n = 74
    way = [
        (
            2.4 * math.sin(i / 15),
            5 * math.sin(i / 23) - 2,
            i - 40,
            0.9 + 8.6 * math.sin(math.pi * min(1, 0.03 + (i / n) ** 0.72 * 0.88)) ** 0.8,
        )
        for i in range(n)
    ]

    def skin(c, t, up):
        if up < -0.25:
            return "light_gray_concrete" if t > 0.5 and c[0] % 3 == 0 else "white_concrete"
        return (
            "light_blue_terracotta"
            if hsh(c[0] * 3 + c[1], c[2], 911) < 0.1
            else "cyan_terracotta"
            if up < 0.15
            else "blue_terracotta"
        )

    body(D, bend(way), skin)
    for s in (-1, 1):
        for k in range(15):  # fins
            for v in range(6 - k // 3):
                D[round(s * (7 + k * 0.8)), round(-6 - k * 0.45), 14 - v - k // 2] = "blue_terracotta"
        for k in range(13):  # tail
            for v in range(5 - k // 4):
                for h in (0, 1):
                    D[s * k, round(way[0][1]) + h + k // 5, -41 - v - k // 2] = "blue_terracotta"
        x = max(abs(c[0]) for c in D if c[1] == 0 and c[2] == 24)
        ball(D, s * x, 0, 24, 1.2, 1.4, 1.6, "white_concrete")
        ball(D, s * (x + 1), 0, 24, 0.7, 0.8, 0.9, "black_concrete")
    return D


def ribs(B, T, away):
    """Bones that stand as gates over the way, and the skull at the end of them."""
    first, last = RIBS
    for i in range(first, last + 1):
        (x, z), (a, b) = T.way[i], T.heading(i)
        for p in (-1, 0, 1):  # the spine
            c = round(x - b * p), Y + 13, round(z + a * p)
            B[c] = "bone_block" if i % 4 else "calcite"
            if p == 0 and i % 4 == 0:
                B[c[0], Y + 14, c[2]] = B[c[0], Y + 15, c[2]] = "bone_block"
        if (i - first) % 6:
            continue
        for s in (-1, 1):
            for k in range(60):
                t = k / 59 * 1.9
                w, h = 9.3 * math.sin(t) ** 0.8, 13 * max(0, math.cos(t * 0.83)) ** 0.75
                for e in (0, 1):
                    c = round(x - b * s * w + a * e), Y + max(1, round(h)), round(z + a * s * w + b * e)
                    if c not in away:
                        B[c] = "bone_block" if (k + e) % 9 else "calcite"
    for side in (-1, 1):
        for i, x, z in T.along((last + 4, last + 4), 1, 15, side):
            D = {}
            ball(
                D, 0, 5, 0, 7, 5, 11, lambda a, b, c: "bone_block" if hsh(a + b, c, 921) < 0.7 else "calcite"
            )
            for s in (-1, 1):
                ball(D, s * 6, 5, -3, 2.4, 2, 2.6, "black_concrete")
            if all(T.far(x + a, z + b) > 1.5 for a in range(-8, 9, 4) for b in range(-11, 12, 4)):
                stand(B, {c: b for c, b in D.items() if c[1] > 0}, x, Y, z, 90, away)
                return


def court(b):
    """The palace is a pagoda of coral, pearl and gold."""
    name = b.split("[")[0]
    if "deepslate" in name:
        return "dark_prismarine_slab" + b[len(name) :] if "slab" in name else "prismarine_bricks"
    if "blackstone" in name:
        return (
            "gold_block"
            if name == "polished_blackstone"
            else "prismarine_wall"
            if name.endswith("wall")
            else None
        )
    if "mangrove" in name:
        return "red_concrete"
    if name in ("calcite", "white_concrete", "white_terracotta", "birch_planks"):
        return "pink_concrete"
    return "sea_lantern" if "lantern" in name or "froglight" in name else b


def palace(B, x0, z0, away):
    d = Draw()
    pagoda_shell(d)
    D = {(x, y - PAGODA_G, z): court(b) for (x, y, z), b in d.B.items() if b and y > PAGODA_G}
    lay(B, {(x + x0, y + Y, z + z0): b for (x, y, z), b in D.items() if b}, away, over=True)
    for x in range(-15, 16):
        for z in range(-15, 16):
            if math.hypot(x, z) < 15.5 and (x0 + x, Y, z0 + z) in B and (x0 + x, z0 + z) not in away:
                if (x0 + x, Y + 1, z0 + z) not in B:
                    B[x0 + x, Y, z0 + z] = "prismarine_bricks" if (x + z) % 2 else "smooth_quartz"


def clam(B, x, z, away):
    """A shell as large as a house, its pearl inside."""
    D = {}
    for s in (0, 1):
        for a in range(-7, 8):
            for b in range(-6, 7):
                r = math.hypot(a / 7.2, b / 6.2)
                if r > 1 - 0.07 * (a % 2):
                    continue
                h = round(2.2 * r**2) if not s else round(5 - 0.9 * b + 2.4 * (1 - r**2))
                D[a, 1 + h, b] = (
                    ("purple_wool" if a % 3 == 0 else "pink_wool") if r > 0.55 else "white_concrete"
                )
    ball(D, 0, 4, 1, 2.2, 2.2, 2.2, "pearlescent_froglight")
    stand(B, D, x, Y, z, 90 * int(4 * hsh(x, z, 931)), away)


def octopus(B, x, z, away):
    D = {}
    skin = lambda a, b, c: (
        "orange_terracotta" if noise(a + 60, b + c + 60, 3, 941) > 0.66 else "red_terracotta"
    )
    ball(D, x, Y + 13, z, 8, 9.4, 8, skin)
    ball(D, x, Y + 5, z, 6, 5, 6, skin)
    for s in (-1, 1):
        ball(D, x + s * 4, Y + 10, z + 6.4, 2.2, 2.2, 1.8, "ochre_froglight")
        ball(D, x + s * 4, Y + 10, z + 8, 1.2, 0.8, 0.8, "black_concrete")
    for j in range(8):
        a0 = j * math.tau / 8 + 0.3
        places = []
        for k in range(30):
            t = k / 29
            a, r = a0 + 0.9 * math.sin(t * 5 + j), 4 + 17 * t
            up = 3 + 4 * math.sin(t * 6 + j) + 13 * t**2
            places.append((x + r * math.cos(a), Y + max(1.5, up), z + r * math.sin(a), 2.5 - 1.8 * t))
        body(D, bend(places, 0.7), lambda c, t, up: "pink_concrete" if up < -0.4 else skin(*c))
    lay(B, {c: b for c, b in D.items() if c[1] > Y}, away)


def turtle():
    D = {}
    shell = lambda x, y, z: "moss_block" if (x // 2 + z // 2) % 2 else "green_terracotta"
    ball(D, 0, 0, 0, 5.4, 2.8, 6.6, shell, cut=lambda x, y, z: y >= 0)
    ball(D, 0, 0, 0, 5, 1.2, 6, "yellow_terracotta", cut=lambda x, y, z: y < 0)
    ball(D, 0, 0.6, 8, 1.8, 1.6, 2.2, "lime_terracotta")
    for s in (-1, 1):
        D[s * 2, 1, 9] = "black_concrete"
        for k in range(8):
            for v in range(3):
                D[s * (5 + k), -k // 3, 5 - k // 2 - v] = "lime_terracotta"
            if k < 4:
                D[s * (3 + k), 0, -6 - k // 2] = D[s * (3 + k), 0, -5 - k // 2] = "lime_terracotta"
    return D


def shoals(B, away):
    """Fish by the dozen, all turned the same way around."""
    for n in range(26):
        x0, z0 = 170 * hsh(n, 1, 951) - 85, 170 * hsh(n, 2, 951) - 85
        y0, r = Y + 13 + 24 * hsh(n, 3, 951), 4 + 5 * hsh(n, 4, 951)
        one, two = (
            ("orange_concrete", "white_concrete"),
            ("yellow_concrete", "blue_concrete"),
            ("cyan_concrete", "white_concrete"),
            ("magenta_concrete", "yellow_concrete"),
        )[n % 4]
        D = {}
        for k in range(15):
            a = math.tau * hsh(n, k, 952)
            x, y, z = x0 + r * math.cos(a), y0 + 7 * hsh(k, n, 953) - 3, z0 + r * math.sin(a)
            for t, b in ((0, one), (1, two), (2, one), (3, one)):
                D[round(x - t * math.sin(a)), round(y), round(z + t * math.cos(a))] = b
            D[round(x - math.sin(a)), round(y) + 1, round(z + math.cos(a))] = one
        lay(B, D, away)


def fonds(g):
    """The blocks; fills ``g`` with what the rules need."""
    first = Track(LINE)
    over_it = [i for i, (x, z) in enumerate(first.way) if abyss(round(x), round(z))]
    runs = [[over_it[0]]]
    for i in over_it[1:]:
        runs[-1].append(i) if i == runs[-1][-1] + 1 else runs.append([i])
    T = Track(LINE, boosts=BOOSTS, bare=[(r[0], r[-1]) for r in runs])
    B, cells = {}, disc_of(97, 900)
    sand = lambda x, z: pick(
        0.7 * noise(x + 20, z + 20, 9, 904) + 0.3 * hsh(x, z, 905),
        ("smooth_sandstone", 0.42),
        ("sandstone", 0.12),
        ("prismarine", 0.22),
        ("dark_prismarine", 0.24),
    )
    soil(B, cells, sand, (("deepslate", 0.6), ("dark_prismarine", 0.4)), under="sandstone")

    def curb(x, z, i):
        if T.turns(i):
            return "dark_prismarine", "magenta_concrete" if i // 3 % 2 else "white_concrete"
        return "dark_prismarine", {0: "sea_lantern", 1: "gold_block", 13: "gold_block"}.get(
            i % 14, "prismarine_bricks"
        )

    streak = lambda x, z: abs(noise(x + 300, z + 300, 9, 906) - 0.5) < 0.05
    gone, _ = crack(B, T, cells)
    T.open = gone
    T.pave(
        B,
        lambda x, z, i, kind: "blue_ice" if kind == "fast" else "ice" if streak(x, z) else "packed_ice",
        curb,
    )
    for x, z in T.ice:
        if streak(x, z):
            B[x, Y - 1, z] = "sea_lantern" if hsh(x, z, 907) < 0.35 else "prismarine_bricks"
    spots = T.gates()
    T.line(B)
    over = T.over()
    ribs(B, T, over)
    palace(B, *PALACE, over)
    for i in spots[1:]:
        (x, z), (a, b) = T.way[i], T.heading(i)
        if not within(i, (RIBS[0] - 6, RIBS[1] + 6)):
            gate(B, round(x), Y + 1, round(z), 8, 9, 1 if abs(a) > abs(b) else 0)
    stand(B, whale(), -20, Y + 33, 16, 62, over)
    taken = [(*PALACE, 16), (ROOM[0], 88, 12)]
    dry = cells - gone
    free = lambda seed, r, **more: sites(T, B, dry, seed, r, taken, **more)
    for x, z in free(961, 9, most=1, gap=2):
        octopus(B, x, z, over)
    for n, (x, z) in enumerate(free(962, 8, most=2, gap=2)):
        ornements.ship(B, x, z, 200 * hsh(x, z, 963), n)
    for x, z in free(964, 7, most=3, gap=2):
        clam(B, x, z, over)
    for n, (x, z) in enumerate(free(965, 3, most=70, gap=1.5)):
        D = {}
        bush(D, x, z, 970 + n)
        lay(B, {c: b for c, b in D.items() if c[1] > Y}, over)
    for n, (x, z) in enumerate(free(966, 1, most=170, gap=0.8)):
        D = {}
        kelp(D, x, z, n)
        lay(B, D, over)
    for n in range(24):
        x, z = 176 * hsh(n, 1, 967) - 88, 176 * hsh(n, 2, 967) - 88
        jellyfish(
            B, round(x), Y + 24 + round(28 * hsh(n, 3, 967)), round(z), 3 + 3.4 * hsh(n, 4, 967), n, over
        )
    for n, (x, y, z) in enumerate(((34, 22, 58), (-56, 20, -30), (62, 26, -26))):
        stand(B, turtle(), x, Y + y, z, 130 * n, over)
    shoals(B, over)
    for n, (x, z) in enumerate(free(968, 1, most=22, gap=4)):  # bubbles
        for k in range(8 + n):
            c = x + round(1.4 * math.sin(k * 1.3 + n)), Y + 1 + 2 * k, z + round(1.4 * math.cos(k * 1.7))
            if c not in over:
                B.setdefault(c, "light_blue_stained_glass" if k % 3 else "white_stained_glass")
    return T.finish(B, g, spots)


if __name__ == "__main__":
    fonds(dict(x=0, map="Palais sous la mer", glass="light_blue_stained_glass"))
