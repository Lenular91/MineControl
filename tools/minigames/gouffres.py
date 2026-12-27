"""The five other levels of the Dropper: thirty wells, each drawn by its own function (see puits.py).

A drawing fills ``D`` everywhere in the well: puits.py then keeps the way down of a player free, and closes the
straight ways. ``G`` tells where that player is at each height.
"""

import math

from arenas import hsh, noise, pick
from pagoda import RED
from puits import FIRST, LAST, Level, Well, floors, middle, of

SPAN = [(x, z) for x in range(-11, 12) for z in range(-11, 12)]


# ------------------------------------------------------------------ the shapes of the wells
def round_(x, z):
    return math.hypot(x, z)


def cave(x, z):
    a = math.atan2(z, x)
    return math.hypot(x, z) * (1 + 0.06 * math.sin(3 * a + 1) + 0.05 * math.sin(5 * a))


def octagon(x, z):
    return 1.03 * max(abs(x), abs(z), 0.7071 * (abs(x) + abs(z)))


def square(x, z):
    return 1.06 * max(abs(x), abs(z))


# ------------------------------------------------------------------ tools
def paint(block, *at):
    return block(*at) if callable(block) else block


def ball(D, x, y, z, r, block, flat=1.0):
    """block: a name, or a function of the place from the middle; None leaves a hole."""
    n = math.ceil(r) + 1
    cx, cy, cz = round(x), round(y), round(z)
    for a in range(-n, n + 1):
        for b in range(-n, n + 1):
            for c in range(-n, n + 1):
                p, q, s = cx + a - x, cy + b - y, cz + c - z
                if math.hypot(p, q / flat, s) <= r:
                    name = paint(block, p, q, s)
                    if name:
                        D[cx + a, cy + b, cz + c] = name


def line(D, p, q, r, block):
    """A round bar between two points; block may depend on how far along (0 to 1)."""
    long = math.dist(p, q)
    n = max(1, round(long * 2))
    for i in range(n + 1):
        t = i / n
        x, y, z = (a + (b - a) * t for a, b in zip(p, q))
        name = paint(block, t)
        width = r(t) if callable(r) else r
        if width < 0.8:
            D[round(x), round(y), round(z)] = name
        else:
            ball(D, x, y, z, width, name)


def turned(a, u, v):
    """The place (u ahead, v aside) once turned by ``a``."""
    return u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)


def spots(rnd, step, count, near=1.5, far=7.0):
    """Places at every height: (number, x, y, z, angle), spread around the well."""
    n = 0
    for k, y in enumerate(floors(step)):
        a = k * 2.4 + rnd.uniform(-0.5, 0.5)
        for j in range(count):
            r = rnd.uniform(near, far)
            b = a + j * math.tau / count + rnd.uniform(-0.4, 0.4)
            yield n, r * math.cos(b), y + rnd.uniform(-1, 1) * step * 0.3, r * math.sin(b), b
            n += 1


# ------------------------------------------------------------------ 2. the abysses
CORAL = ("pink_wool", "magenta_concrete", "orange_concrete", "yellow_wool", "cyan_wool", "red_concrete")


def reef(D, G, rnd):
    """Fans and balls of coral."""
    for n, x, y, z, _ in spots(rnd, 7, 4):
        col = CORAL[rnd.randrange(6)]
        if n % 3:
            for _ in range(5):  # a bush: branches that leave one foot
                b, up = rnd.random() * math.tau, rnd.uniform(1, 4)
                tip = (x + 3.4 * math.cos(b), y + up, z + 3.4 * math.sin(b))
                line(D, (x, y - 1, z), tip, 0.5, col)
                ball(D, *tip, 0.9, col)
        else:
            ball(
                D,
                x,
                y,
                z,
                2.8,
                lambda p, q, s, c=col: c if (round(p + q) + round(s)) % 3 else "sea_lantern",
                0.6,
            )


def jellyfish(D, G, rnd):
    """Bells of glass and their long threads."""
    for n, x, y, z, _ in spots(rnd, 8, 3, 1.0, 6.5):
        col = ("pink", "purple", "light_blue", "magenta")[n % 4]
        r = rnd.uniform(2.6, 3.6)
        ball(
            D, x, y, z, r,
            lambda p, q, s, r=r, c=col: None if q < 0 else "shroomlight"
            if math.hypot(p, q, s) < 1.1 else f"{c}_stained_glass" if math.hypot(p, q, s) > r - 1.1 else None,
            0.8,
        )  # fmt: skip
        for j in range(7):
            a = j * math.tau / 7
            for h in range(rnd.randrange(4, 10)):
                wave = 0.6 * math.sin(h * 0.8 + j)
                D[
                    round(x + (r - 0.6) * math.cos(a) + wave),
                    round(y) - h,
                    round(z + (r - 0.6) * math.sin(a)),
                ] = f"{col}_stained_glass" if h % 3 else f"{col}_wool"


def wreck(D, G, rnd):
    """The decks of a ship that lies on its side, its beams and its masts."""
    for k, y in enumerate(floors(10)):
        a, tilt = k * 1.9, rnd.uniform(0.25, 0.5)
        for x, z in SPAN:
            u, v = turned(a, x, z)
            h = y + round(tilt * u)
            beam = round(u) % 5 == 0
            D[x, h, z] = (
                "stripped_dark_oak_wood" if beam else "moss_block" if noise(x + 50, z + 50, 3, k) > 0.72
                else pick(hsh(round(v), k), ("spruce_planks", 0.6), ("dark_oak_planks", 0.4))
            )  # fmt: skip
            if beam:
                D[x, h - 1, z] = "dark_oak_planks"
        p, q = turned(-a, -9, rnd.uniform(-4, 4)), turned(-a, 9, rnd.uniform(-4, 4))
        line(D, (p[0], y - 5, p[1]), (q[0], y - 3, q[1]), 1.0, "stripped_spruce_wood")


def octopus(D, G, rnd):
    """Eight arms that curl from the bottom to the top, and its head."""
    n = 420
    for j in range(8):
        b, c = rnd.random() * 6, rnd.uniform(0.8, 1.2)
        for i in range(n):
            t = i / n
            y = LAST + 6 + t * (FIRST - LAST - 6)
            a = j * math.tau / 8 + 1.3 * math.sin(t * 21 * c + b) + t * 5
            r = 4.9 + 3.3 * math.sin(t * 33 * c + 2 * b)
            sucker = i % 9 < 2
            ball(
                D, r * math.cos(a), y, r * math.sin(a), 1.5 - 0.7 * t,
                lambda p, q, s, w=sucker: "pink_concrete" if w and q < 0 else "red_terracotta",
            )  # fmt: skip
    x, z = middle(G, LAST + 8)
    side = -1 if x > 0 else 1
    ball(
        D,
        6 * side,
        LAST + 8,
        0,
        4.0,
        lambda p, q, s: "orange_terracotta" if hsh(round(p), round(s), 3) < 0.2 else "red_terracotta",
    )
    for s in (-1, 1):
        ball(
            D,
            3 * side,
            LAST + 10,
            2 * s,
            1.2,
            lambda p, q, w: "black_concrete" if q > 0.5 else "ochre_froglight",
        )


def whale(D, G, rnd):
    """The skeleton of a whale, head down, and those of the fish it had swallowed."""
    for _, x, y, z, a in spots(rnd, 8, 2, 2.0, 6.0):
        b = a + rnd.uniform(0.8, 2.3)
        at = lambda u, v, h=0: (
            x + u * math.cos(b) - v * math.sin(b),
            y + h,
            z + u * math.sin(b) + v * math.cos(b),
        )
        line(D, at(-6, 0), at(4, 0), 0.5, "bone_block")
        for u in range(-6, 4, 2):
            wide = 2.6 - 0.3 * abs(u + 1)
            line(D, at(u, -wide, -1), at(u, wide, -1), 0.5, "smooth_quartz")
        ball(D, *at(5, 0), 1.6, "calcite", 0.7)
    for y in range(LAST, FIRST + 3):
        a = y / 15
        x, z = 3.2 * math.cos(a), 3.2 * math.sin(a)
        ball(D, x, y, z, 1.6 if y % 5 < 3 else 1.0, "bone_block", 0.6)
    for k, y in enumerate(floors(4)):
        a = y / 15
        for s in (-1, 1):
            for i in range(60):
                t = i / 59
                b = a + s * (0.25 + 2.7 * t)
                r = 3.2 + (3.9 if k % 2 else 1.8) * math.sin(math.pi * min(1, t * 1.15)) ** 0.7
                ball(
                    D,
                    r * math.cos(b),
                    y - 5 * t * t,
                    r * math.sin(b),
                    1.0,
                    "calcite" if k % 2 else "bone_block",
                )


def whirl(D, G, rnd):
    """The blades of a whirlpool: three slopes that turn around the middle."""
    way = rnd.choice((-1, 1))
    for y in range(LAST, FIRST + 1):
        for x, z in SPAN:
            r = math.hypot(x, z)
            turn = (math.atan2(z, x) * way - y * 0.21 + 0.10 * r) % (math.tau / 3)
            if turn * max(r, 2) < 1.25:
                D[x, y, z] = (
                    "white_stained_glass" if turn * max(r, 2) < 0.4 and r > 6
                    else pick(hsh(x + y, z, 8), ("prismarine", 0.5), ("light_blue_stained_glass", 0.3), ("prismarine_bricks", 0.2))
                )  # fmt: skip


# ------------------------------------------------------------------ 3. the giant feast
def dango(D, G, rnd):
    """Skewers of three balls."""
    for n, x, y, z, a in spots(rnd, 6, 2, 0.5, 5.5):
        b, up = a + rnd.uniform(0.9, 2.2), rnd.uniform(-0.25, 0.25)
        at = lambda u: (x + u * math.cos(b), y + u * up, z + u * math.sin(b))
        line(D, at(-9), at(9), 0.5, "stripped_birch_wood")
        for u, col in ((-4.3, "pink_wool"), (0, "white_wool"), (4.3, "lime_terracotta")):
            ball(D, *at(u), 2.2, col)


def sushi(D, G, rnd):
    """Nigiri, their slice of fish, and rolls."""
    for n, x, y, z, a in spots(rnd, 7, 3, 1.5, 7.0):
        kind = rnd.randrange(3)
        cx, cy, cz = round(x), round(y), round(z)
        for u, v in SPAN:
            p, q = turned(a, u, v)
            if kind == 2:  # a roll, lying flat
                r = math.hypot(u, v)
                if r <= 3.4:
                    for h in range(3):
                        D[cx + u, cy + h, cz + v] = (
                            "dried_kelp_block" if r > 2.4 else "orange_concrete" if r < 1.1 else "white_wool"
                        )  # fmt: skip
            elif abs(p) <= 4.4 and abs(q) <= 1.9:
                fish = ("orange_concrete", "white_concrete") if kind else ("red_concrete", "pink_concrete")
                D[cx + u, cy, cz + v] = D[cx + u, cy + 1, cz + v] = "white_wool"
                D[cx + u, cy + 2, cz + v] = fish[round(p + q) % 3 == 0]
                if abs(p) < 0.7:
                    D[cx + u, cy + 3, cz + v] = "dried_kelp_block"


def chopsticks(D, G, rnd):
    """A forest of chopsticks thrown from one wall to the other."""
    for n in range(64):
        a = rnd.random() * math.tau
        b = a + math.pi + rnd.uniform(-1.0, 1.0)
        y = FIRST - n * (FIRST - LAST) / 64
        up = rnd.uniform(-7, 7)
        col = ("red_nether_bricks", "dark_oak_planks", "black_concrete", "birch_planks")[n % 4]
        line(
            D, (10 * math.cos(a), y + up, 10 * math.sin(a)), (10 * math.cos(b), y - up, 10 * math.sin(b)), 0.75,
            lambda t, c=col: "gold_block" if 0.12 < t < 0.16 or 0.2 < t < 0.24 else c,
        )  # fmt: skip


def ramen(D, G, rnd):
    """Bowls of noodles, one over the other: only one place to go through each."""
    for k, y in enumerate(floors(11)):
        slices = [(rnd.uniform(-6, 6), rnd.uniform(-6, 6), j % 3) for j in range(5)]
        for x, z in SPAN:
            wave = x + 2.2 * math.sin((z + 3 * k) / 2.4)
            top = "yellow_terracotta" if round(wave) % 3 else "birch_planks"
            D[x, y, z] = "orange_terracotta"
            D[x, y + 1, z] = top
            for a, b, kind in slices:
                r = math.hypot(x - a, z - b)
                if r <= 2.6:
                    swirl = math.sin(3 * math.atan2(z - b, x - a) + 2 * r) > 0.4
                    D[x, y + 1, z] = (
                        ("pink_concrete" if swirl and r < 2 else "white_concrete")
                        if kind == 0
                        else ("orange_concrete" if r < 1.4 else "white_wool")
                        if kind == 1
                        else "dried_kelp_block"
                    )


def onigiri(D, G, rnd):
    """Rice balls in the shape of a mountain, with their band of seaweed."""
    for n, x, y, z, a in spots(rnd, 9, 3, 1.0, 6.5):
        cx, cy, cz = round(x), round(y), round(z)
        b = a + rnd.uniform(-0.6, 0.6)
        for u, v in SPAN:
            p, q = turned(b, u, v)
            for h in range(8):
                wide = 4.6 - 0.62 * h - (0.7 if h in (0, 7) else 0)
                if abs(p) <= wide and abs(q) <= 1.7:
                    D[cx + u, cy + h - 3, cz + v] = (
                        "black_wool" if h < 4 and abs(p) < 1.6 else "pink_wool"
                        if h == 5 and abs(p) < 1 else "white_wool"
                    )  # fmt: skip


def bento(D, G, rnd):
    """Boxes of black and red lacquer, with a dish in each part."""
    dishes = (
        "white_wool", "orange_concrete", "lime_terracotta", "pink_concrete", "yellow_wool", "red_concrete",
        "green_concrete", "brown_mushroom_block",
    )  # fmt: skip
    for k, y in enumerate(floors(9)):
        w = 4 + k % 2
        for x, z in SPAN:
            wall = (x + 20 + k) % (w + 1) == 0 or (z + 20 + 2 * k) % (w + 1) == 0
            part = hsh((x + 20 + k) // (w + 1), (z + 20 + 2 * k) // (w + 1), k + 3)
            D[x, y - 1, z] = "black_concrete"
            D[x, y, z] = "red_concrete" if wall else dishes[int(part * 8) % 8]
            if wall:
                D[x, y + 1, z] = "gold_block" if (x + z) % 7 == 0 else "black_concrete"


# ------------------------------------------------------------------ 4. the forge of the oni
def chains(D, G, rnd):
    """Links as high as a house."""
    for j in range(4):
        b = rnd.random() * math.tau
        for k, y in enumerate(range(FIRST - j * 2, LAST - 4, -6)):
            a = b + j * math.tau / 4 + 0.5 * math.sin(k * 0.9 + j)
            r = 4.6 + 2.4 * math.sin(k * 1.3 + 2 * j)
            x, z = r * math.cos(a), r * math.sin(a)
            face = a + (math.pi / 2) * (k % 2)
            for i in range(40):
                t = i * math.tau / 40
                u, h = 2.2 * math.cos(t), 4.2 * math.sin(t)
                ball(
                    D, x + u * math.cos(face), y + h, z + u * math.sin(face), 0.95,
                    ("gray_concrete", "polished_deepslate", "gold_block", "gray_concrete")[j],
                )  # fmt: skip


def hammers(D, G, rnd):
    """Hammers that come out of the walls."""
    for n, _, y, _, a in spots(rnd, 6, 2):
        far = rnd.uniform(-1.5, 4.5)
        at = lambda u, v=0, h=0: (u * math.cos(a) - v * math.sin(a), y + h, u * math.sin(a) + v * math.cos(a))
        line(D, at(11), at(far), 0.9, "stripped_mangrove_wood")
        for v in range(-7, 8):
            for h in range(-3, 4):
                for u in range(-3, 4):
                    p, q, s = at(far + u / 2, v / 2, h / 2)
                    D[round(p), round(q), round(s)] = "gold_block" if abs(v) == 5 else "polished_blackstone"


def fangs(D, G, rnd):
    """Jaws that close, one after the other."""
    for k, y in enumerate(floors(8)):
        turn = rnd.random() * math.tau
        for x, z in SPAN:
            r = octagon(x, z)
            if r > 7.4:
                D[x, y, z] = D[x, y + 1, z] = "nether_wart_block"
        for j in range(9):
            a = turn + j * math.tau / 9
            deep = rnd.uniform(0.6, 4.6)
            line(
                D, (9 * math.cos(a), y + 1, 9 * math.sin(a)),
                (deep * math.cos(a), y - 2 if j % 2 else y + 3, deep * math.sin(a)),
                lambda t: 1.7 - 1.2 * t, lambda t: "bone_block" if t < 0.75 else "smooth_quartz",
            )  # fmt: skip


def gears(D, G, rnd):
    """The wheels of the bellows, one into the other."""
    metal = ("waxed_cut_copper", "gold_block", "waxed_exposed_copper", "polished_blackstone")
    for k, y in enumerate(floors(5)):
        a = k * 2.2 + rnd.uniform(-0.5, 0.5)
        off, size, teeth = rnd.uniform(2.0, 4.5), rnd.uniform(5.6, 7.2), rnd.choice((8, 10, 12))
        cx, cz = off * math.cos(a), off * math.sin(a)
        for x, z in SPAN:
            r, b = math.hypot(x - cx, z - cz), math.atan2(z - cz, x - cx)
            tooth = math.sin(teeth * b) > 0
            spoke = min(abs(math.sin(2 * b + a)) * r, 9) < 1.6
            if r <= size + tooth and (r > size - 2.4 or r < 2.2 or spoke) and r > 0.8:
                D[x, y, z] = metal[k % 4]
                if r < 2.2:
                    D[x, y + 1, z] = "polished_blackstone"


def blades(D, G, rnd):
    """Swords planted across the well: choose a side of each, in time."""
    for k, y in enumerate(floors(7)):
        a = k * 1.25 + rnd.uniform(-0.3, 0.3)
        for off in (rnd.uniform(-5.5, -3.0), rnd.uniform(-0.8, 0.8), rnd.uniform(3.0, 5.5)):
            for u in range(-22, 23):
                x, z = turned(a, u / 2, off)
                for h in range(-2, 3):
                    D[round(x), y + h, round(z)] = (
                        "gold_block" if abs(u + 13) < 2 else "black_wool" if u < -13
                        else "iron_block" if h > -2 else "smooth_quartz"
                    )  # fmt: skip


def masks(D, G, rnd):
    """The faces of the oni: the way is through an eye or the mouth."""
    skins = (
        ("red_concrete", "red_terracotta"),
        ("blue_concrete", "blue_terracotta"),
        ("green_concrete", "green_terracotta"),
    )
    for k, y in enumerate(floors(10)):
        a, (skin, shade) = k * 2.0, skins[k % 3]
        for x, z in SPAN:
            u, v = turned(a, x, z)
            eye = math.hypot((abs(v) - 3.4) / 1.3, u - 1.5)
            horn = abs(abs(v) - 4.2 - 0.25 * (u - 5)) < 1.0 and u > 4.5
            D[x, y, z] = (
                "bone_block" if horn
                else "black_concrete" if eye < 0.8 else "gold_block" if eye < 1.9
                else shade if abs(u - 3.8 - 0.4 * abs(v)) < 0.7
                else ("bone_block" if round(v) % 3 == 0 else "black_concrete") if abs(u + 4.6) < 1.5 and abs(v) < 5
                else "black_wool" if u > 7 else shade if hsh(x, z, k) < 0.15 else skin
            )  # fmt: skip
            if horn or eye < 1.9:
                D[x, y + 1, z] = D[x, y, z]


# ------------------------------------------------------------------ 5. the milky way, in the open
def clouds(D, G, rnd):
    """Seas of clouds, with holes."""
    s = rnd.randrange(99)
    for k, y in enumerate(floors(6)):
        for x, z in SPAN:
            v = noise(x + 40 + 31 * k, z + 40, 5, s) - 0.3
            if v > 0:
                for h in range(1 + round(3 * v)):
                    D[x, y + h, z] = (
                        "white_stained_glass" if v < 0.07 else "white_wool" if h or v < 0.3 else "snow_block"
                    )


def cranes(D, G, rnd):
    """Paper cranes, wings wide open."""
    for n, x, y, z, a in spots(rnd, 6, 3, 1.0, 6.5):
        paper = ("white_wool", "pink_wool", "red_wool", "yellow_wool", "light_blue_wool")[rnd.randrange(5)]
        at = lambda u, v, h: (
            x + u * math.cos(a) - v * math.sin(a),
            y + h,
            z + u * math.sin(a) + v * math.cos(a),
        )
        line(D, at(-3.5, 0, 1.5), at(2.5, 0, 0), 0.5, paper)
        line(D, at(2.5, 0, 0), at(4.5, 0, 3), 0.5, paper)
        D[tuple(map(round, at(5.3, 0, 2.6)))] = "gold_block"
        for side in (-1, 1):
            for v in range(1, 12):
                for u in range(-4 + v // 3, 5 - v // 2):
                    place = at(u / 2, side * v / 2, v * 0.28)
                    D[tuple(map(round, place))] = paper


def carps(D, G, rnd):
    """Streamers in the shape of a carp, in the wind."""
    colours = (
        ("red_concrete", "white_wool"),
        ("blue_concrete", "light_blue_wool"),
        ("black_concrete", "gray_wool"),
        ("orange_concrete", "yellow_wool"),
    )
    for n, x, y, z, a in spots(rnd, 6, 2, 0.5, 6.0):
        scale, belly = colours[rnd.randrange(4)]
        b = a + rnd.uniform(0.6, 2.5)
        for u in range(-13, 14):
            t = u / 2
            wide = 2.1 if t > -3 else 2.1 + 0.25 * (t + 3)
            for i in range(28):
                c = i * math.tau / 28
                v, h = wide * math.cos(c), wide * math.sin(c)
                place = (
                    x + t * math.cos(b) - v * math.sin(b),
                    y + h + 0.5 * math.sin(t),
                    z + t * math.sin(b) + v * math.cos(b),
                )
                eye = 4.4 < t < 5.6 and abs(h - 0.8) < 0.5
                D[tuple(map(round, place))] = (
                    "white_concrete" if eye else belly if h < -0.6 or t > 5.6 or (u + i) % 4 == 0 else scale
                )  # fmt: skip


def moons(D, G, rnd):
    """The moon, night after night: each sky is whole but for one place."""
    for k, y in enumerate(floors(9)):
        phase, a = 7 - 2.2 * (k % 7), k * 0.8
        cx, cz = 2.5 * math.cos(a), 2.5 * math.sin(a)
        for x, z in SPAN:
            r = math.hypot(x - cx, z - cz)
            lit = r <= 5.6 and math.hypot(x - cx - phase, z - cz) > 5.2
            D[x, y, z] = (
                ("ochre_froglight" if hsh(x, z, k) < 0.25 else "yellow_wool") if lit
                else "sea_lantern" if hsh(x * 3, z * 5, k) < 0.03
                else "purple_stained_glass" if r <= 5.6
                else pick(noise(x + 40, z + 40, 4, k), ("blue_stained_glass", 0.5), ("blue_concrete", 0.5))
            )  # fmt: skip


def meteors(D, G, rnd):
    """Shooting stars and their tails."""
    for n in range(46):
        a, r = rnd.random() * math.tau, 7.5 * math.sqrt(rnd.random())
        y = FIRST - 3 - n * (FIRST - LAST - 3) / 46
        head = (r * math.cos(a), y, r * math.sin(a))
        b = rnd.random() * math.tau
        tail = (head[0] + 8 * math.cos(b), y + 7, head[2] + 8 * math.sin(b))
        line(
            D, head, tail, lambda t: 1.5 - 1.1 * t,
            lambda t: "orange_wool" if t < 0.35 else "yellow_wool" if t < 0.7 else "yellow_stained_glass",
        )  # fmt: skip
        ball(
            D,
            *head,
            rnd.uniform(1.8, 2.5),
            lambda p, q, s: (
                "shroomlight" if hsh(round(p * 3), round(s * 3), round(q)) < 0.25 else "blackstone"
            ),
        )


def stars(D, G, rnd):
    """Stars joined by lines, as on an old map of the sky."""
    here = []
    for n in range(74):
        a, r = rnd.random() * math.tau, 8.4 * math.sqrt(rnd.random())
        here.append((r * math.cos(a), FIRST - n * (FIRST - LAST) / 74, r * math.sin(a)))
    for i, p in enumerate(here):
        for q in sorted(here[i + 1 :], key=lambda q: math.dist(p, q))[:2]:
            line(D, p, q, 0.5, "light_blue_stained_glass" if i % 3 else "white_stained_glass")
    for i, p in enumerate(here):
        ball(D, *p, 1.3, ("sea_lantern", "pearlescent_froglight", "ochre_froglight")[i % 3])


# ------------------------------------------------------------------ 6. the cursed manor
def stairs(D, G, rnd):
    """A staircase that never ends, and another one upside down."""
    ring = [(8 - k, 8) for k in range(16)] + [(-8, 8 - k) for k in range(16)]
    ring += [(-a, -b) for a, b in ring]
    for start, way, wide in ((0, 1, 5), (rnd.randrange(64), 1, 5), (rnd.randrange(64), -1, 3)):
        for i in range(2 * (FIRST - LAST)):
            x, z = ring[(start + way * i) % 64]
            y = FIRST - i // 2
            for k in range(wide):  # from the wall to the middle
                a, b = (x - math.copysign(k, x), z) if abs(x) == 8 else (x, z - math.copysign(k, z))
                if abs(x) == abs(z) == 8:
                    a, b = x - math.copysign(k, x), z - math.copysign(k, z)
                edge = k == wide - 1
                D[int(a), y, int(b)] = "dark_oak_planks" if edge or y % 2 else "spruce_planks"
                if edge and i % 8 == 0:
                    D[int(a), y + 1, int(b)] = D[int(a), y + 2, int(b)] = "stripped_dark_oak_wood"
    for y in floors(13):  # chandeliers in the middle
        ball(
            D,
            rnd.uniform(-1.5, 1.5),
            y,
            rnd.uniform(-1.5, 1.5),
            2.6,
            lambda p, q, s: "ochre_froglight" if abs(q) < 0.6 and math.hypot(p, s) > 2 else "black_concrete",
            0.6,
        )


def webs(D, G, rnd):
    """Webs from wall to wall, and who made them."""
    for k, y in enumerate(floors(7)):
        cx, cz, a = rnd.uniform(-4, 4), rnd.uniform(-4, 4), rnd.random()
        for x, z in SPAN:
            r, b = math.hypot(x - cx, z - cz), math.atan2(z - cz, x - cx)
            ray = min((b + a) % (math.tau / 9), -(b + a) % (math.tau / 9)) * r < 0.6
            ringed = (r + 0.5 * math.cos(9 * (b + a))) % 2.6 < 0.95
            if ray or ringed:
                D[x, y, z] = "white_wool" if hsh(x, z, k) < 0.8 else "light_gray_wool"
        if k % 3 == 1:  # the spider
            ball(D, cx, y + 2, cz, 2.3, "black_wool", 0.8)
            for s in (-0.7, 0.7):
                D[round(cx + 2 * math.cos(s)), y + 3, round(cz + 2 * math.sin(s))] = "red_concrete"
            for j in range(8):
                b = j * math.tau / 8 + 0.4
                knee = (cx + 4 * math.cos(b), y + 4.5, cz + 4 * math.sin(b))
                line(D, (cx, y + 2, cz), knee, 0.5, "black_concrete")
                line(D, knee, (cx + 7 * math.cos(b), y + 1, cz + 7 * math.sin(b)), 0.5, "black_concrete")


def ghosts(D, G, rnd):
    """Old lanterns that opened one eye, and put out their tongue."""
    for n, x, y, z, a in spots(rnd, 8, 3, 2.0, 6.5):
        face = a + math.pi + rnd.uniform(-0.6, 0.6)  # towards the middle
        cx, cy, cz = round(x), round(y), round(z)
        for h in range(-4, 5):
            wide = 1.6 if abs(h) == 4 else 2.4 if abs(h) == 3 else 3.1
            for u, v in SPAN:
                r = math.hypot(u, v)
                if r > wide:
                    continue
                front = r > wide - 1.2 and math.cos(math.atan2(v, u) - face) > 0.62
                D[cx + u, cy + h, cz + v] = (
                    "dark_oak_planks" if abs(h) == 4
                    else "black_concrete" if front and h in (-1, 0)
                    else "white_concrete" if front and h in (1, 3)
                    else "red_concrete" if front and h == 2
                    else "orange_terracotta" if h % 2 else "white_terracotta"
                )  # fmt: skip
        tip = (x + 6 * math.cos(face), y - 3, z + 6 * math.sin(face))
        line(D, (x + 2.6 * math.cos(face), y - 1, z + 2.6 * math.sin(face)), tip, 0.8, "red_wool")


def hands(D, G, rnd):
    """Pale arms through the walls."""
    for n, _, y, _, a in spots(rnd, 5, 2):
        skin = "stripped_pale_oak_wood" if n % 4 else "mushroom_stem"
        deep, up = rnd.uniform(1.0, 5.5), rnd.uniform(-1, 3)
        palm = (deep * math.cos(a), y + up, deep * math.sin(a))
        line(D, (11 * math.cos(a), y - 2, 11 * math.sin(a)), palm, 1.2, skin)
        ball(D, *palm, 1.7, skin, 0.7)
        for j in range(5):
            b = a + math.pi + (j - 2) * 0.55
            knuckle = (palm[0] + 2.8 * math.cos(b), palm[1] + 1, palm[2] + 2.8 * math.sin(b))
            end = (palm[0] + 4.2 * math.cos(b), palm[1] - 1.8, palm[2] + 4.2 * math.sin(b))
            line(D, palm, knuckle, 0.7, skin)
            line(D, knuckle, end, 0.7, lambda t, s=skin: s if t < 0.8 else "black_concrete")


def eyes(D, G, rnd):
    """They look at whoever falls."""
    for n, x, y, z, _ in spots(rnd, 5, 2, 0.5, 7.0):
        r = rnd.uniform(2.0, 3.2)
        iris = ("red_concrete", "purple_concrete", "orange_concrete")[n % 3]
        lean = (-x / 9, -z / 9)
        ball(
            D, x, y, z, r,
            lambda p, q, s, r=r, c=iris, w=lean: "white_concrete"
            if q < 0.4 * r or (d := math.hypot(p - w[0] * r, s - w[1] * r)) > 0.62 * r
            else "black_concrete" if d < 0.3 * r else c,
        )  # fmt: skip


def hair(D, G, rnd):
    """Long black hair, and the pale face it hides."""
    s = rnd.randrange(99)
    for k, y in enumerate(floors(8)):
        for x, z in SPAN:
            if noise(x + 40 + 17 * k, z + 40, 2.6, s) > 0.47:
                for h in range(3 + int(6 * hsh(x, z, k))):
                    D[x, y - h, z] = "black_wool" if hsh(x, z, 1) < 0.7 else "black_concrete"
    for j, y in enumerate((FIRST - 20, FIRST - 62, LAST + 14)):
        a = j * 2.1 + rnd.random()
        x, z = 5 * math.cos(a), 5 * math.sin(a)
        ball(
            D,
            x,
            y,
            z,
            3.4,
            lambda p, q, w: (
                "black_concrete"
                if q > 1 and min(math.hypot(p - 1.5, w), math.hypot(p + 1.5, w)) < 1
                else "smooth_quartz"
            ),
            0.9,
        )


ABYSSES = Level(
    (
        Well("Le récif", reef, of(("dark_prismarine", 0.6), ("prismarine_bricks", 0.4)), "sea_lantern", "pink_wool", 1.4, 3.5, 0.3, 3, 4),
        Well("Les méduses", jellyfish, of(("blue_concrete", 0.6), ("blue_terracotta", 0.4)), "sea_lantern", "purple_wool", 1.35, 3.0, 0.25, 3, 12),
        Well("L'épave", wreck, of(("dark_prismarine", 0.5), ("moss_block", 0.2), ("prismarine", 0.3)), "verdant_froglight", "spruce_planks", 1.3, 3.0, 0.2, 2, 18),
        Well("Les os de la baleine", whale, of(("blue_terracotta", 0.5), ("black_terracotta", 0.5)), "sea_lantern", "bone_block", 1.3, 2.5, 0.2, 3, 2),
        Well("Le kraken", octopus, of(("dark_prismarine", 0.5), ("cyan_terracotta", 0.5)), "sea_lantern", "red_terracotta", 1.25, 2.5, 0.15, 3, 0),
        Well("Le tourbillon", whirl, of(("black_concrete", 0.5), ("blue_concrete", 0.5)), "sea_lantern", "prismarine", 1.25, 2.0, 0.15, 2, 2),
    ),
    rim=cave, post="dark_prismarine", floor="prismarine_bricks", lamp="sea_lantern", tile="prismarine",
    bottom="sand", edge="sea_lantern",
    lodge={RED: "dark_prismarine", "deepslate_tiles": "prismarine_bricks", "deepslate_tile_slab": "prismarine_brick_slab",
           "pink_stained_glass": "light_blue_stained_glass", "ochre_froglight": "sea_lantern"},
)  # fmt: skip
FESTIN = Level(
    (
        Well("Les dango", dango, of(("light_blue_terracotta", 0.3), ("white_concrete", 0.7)), "pearlescent_froglight", "pink_wool", 1.4, 3.5, 0.3, 3, 19),
        Well("Les sushis", sushi, of(("green_terracotta", 0.5), ("lime_terracotta", 0.5)), "ochre_froglight", "white_wool", 1.35, 3.0, 0.25, 3, 11),
        Well("Les baguettes", chopsticks, of(("white_terracotta", 0.6), ("smooth_sandstone", 0.4)), "ochre_froglight", "red_nether_bricks", 1.3, 3.0, 0.2, 3, 9),
        Well("Les onigiri", onigiri, of(("orange_terracotta", 0.5), ("terracotta", 0.5)), "shroomlight", "white_wool", 1.3, 2.5, 0.2, 3, 14),
        Well("Le ramen", ramen, of(("red_concrete", 0.7), ("red_terracotta", 0.3)), "ochre_froglight", "yellow_terracotta", 1.25, 2.5, 0.15, 2, 9),
        Well("Le bento", bento, of(("black_concrete", 0.8), ("red_concrete", 0.2)), "pearlescent_froglight", "red_concrete", 1.25, 2.0, 0.15, 2, 2),
    ),
    rim=round_, post="stripped_spruce_wood", floor="birch_planks", lamp="ochre_froglight", tile="red_concrete",
    bottom="white_concrete", edge="gold_block",
    lodge={RED: "stripped_spruce_wood", "deepslate_tiles": "red_concrete", "deepslate_tile_slab": "red_nether_brick_slab",
           "pink_stained_glass": "white_stained_glass"},
)  # fmt: skip
FORGE = Level(
    (
        Well("Les chaînes", chains, of(("blackstone", 0.6), ("basalt", 0.4)), "shroomlight", "gold_block", 1.4, 3.5, 0.3, 3, 9),
        Well("Les marteaux", hammers, of(("polished_blackstone_bricks", 0.7), ("cracked_polished_blackstone_bricks", 0.3)), "shroomlight", "polished_blackstone", 1.35, 3.0, 0.25, 3, 15),
        Well("Les crocs", fangs, of(("red_nether_bricks", 0.7), ("nether_wart_block", 0.3)), "ochre_froglight", "bone_block", 1.3, 3.0, 0.2, 3, 13),
        Well("Les rouages", gears, of(("waxed_oxidized_copper", 0.4), ("polished_deepslate", 0.6)), "shroomlight", "waxed_cut_copper", 1.3, 2.5, 0.2, 3, 19),
        Well("Les sabres", blades, of(("gray_concrete", 0.5), ("polished_blackstone", 0.5)), "ochre_froglight", "iron_block", 1.25, 2.5, 0.15, 2, 0),
        Well("Le masque de l'oni", masks, of(("black_terracotta", 0.5), ("red_nether_bricks", 0.5)), "shroomlight", "red_concrete", 1.25, 2.0, 0.15, 2, 5),
    ),
    rim=octagon, post="polished_blackstone", floor="polished_blackstone_bricks", lamp="shroomlight", tile="red_nether_bricks",
    bottom="blackstone", edge="gold_block",
    lodge={RED: "red_nether_bricks", "dark_oak_planks": "polished_blackstone", "bamboo_mosaic": "polished_blackstone_bricks",
           "deepslate_tiles": "red_nether_bricks", "deepslate_tile_slab": "red_nether_brick_slab",
           "pink_stained_glass": "orange_stained_glass", "ochre_froglight": "shroomlight"},
)  # fmt: skip
VOIE = Level(
    (
        Well("Les nuages", clouds, of(("white_wool", 1.0)), "pearlescent_froglight", "white_wool", 1.4, 3.5, 0.3, 3, 17),
        Well("Les grues en papier", cranes, of(("white_wool", 1.0)), "pearlescent_froglight", "red_wool", 1.35, 3.0, 0.25, 3, 11),
        Well("Les carpes du ciel", carps, of(("white_wool", 1.0)), "pearlescent_froglight", "blue_concrete", 1.3, 3.0, 0.2, 3, 5),
        Well("La constellation", stars, of(("white_wool", 1.0)), "pearlescent_froglight", "sea_lantern", 1.3, 2.5, 0.2, 3, 19),
        Well("Les étoiles filantes", meteors, of(("white_wool", 1.0)), "pearlescent_froglight", "blackstone", 1.25, 2.5, 0.15, 3, 0),
        Well("Les nuits de lune", moons, of(("white_wool", 1.0)), "pearlescent_froglight", "yellow_wool", 1.25, 2.0, 0.15, 2, 2),
    ),
    rim=round_, post="smooth_quartz", floor="white_wool", lamp="pearlescent_froglight", tile="smooth_quartz",
    bottom="white_wool", edge="pearlescent_froglight", open=True,
    lodge={RED: "smooth_quartz", "dark_oak_planks": "quartz_bricks", "bamboo_mosaic": "white_wool",
           "deepslate_tiles": "blue_concrete", "deepslate_tile_slab": "smooth_quartz_slab",
           "pink_stained_glass": "light_blue_stained_glass", "ochre_froglight": "pearlescent_froglight"},
)  # fmt: skip
MANOIR = Level(
    (
        Well("L'escalier sans fin", stairs, of(("dark_oak_planks", 0.7), ("spruce_planks", 0.3)), "ochre_froglight", "dark_oak_planks", 1.4, 3.5, 0.3, 3, 16),
        Well("Les lanternes hantées", ghosts, of(("black_terracotta", 0.6), ("gray_terracotta", 0.4)), "shroomlight", "orange_terracotta", 1.35, 3.0, 0.25, 3, 10),
        Well("Les mains", hands, of(("pale_oak_planks", 0.7), ("light_gray_terracotta", 0.3)), "pearlescent_froglight", "stripped_pale_oak_wood", 1.3, 3.0, 0.2, 3, 11),
        Well("Les toiles", webs, of(("cobbled_deepslate", 0.6), ("deepslate_bricks", 0.4)), "verdant_froglight", "white_wool", 1.3, 2.5, 0.2, 2, 1),
        Well("Les yeux", eyes, of(("purple_terracotta", 0.5), ("black_concrete", 0.5)), "shroomlight", "white_concrete", 1.25, 2.5, 0.15, 3, 7),
        Well("Le puits d'Okiku", hair, of(("mossy_cobblestone", 0.5), ("mossy_stone_bricks", 0.5)), "verdant_froglight", "black_wool", 1.25, 2.0, 0.15, 3, 14, hint="red_wool"),
    ),
    rim=square, post="stripped_dark_oak_wood", floor="spruce_planks", lamp="shroomlight", tile="blackstone",
    bottom="mossy_cobblestone", edge="crying_obsidian", light=11,
    lodge={RED: "stripped_dark_oak_wood", "bamboo_mosaic": "spruce_planks", "deepslate_tiles": "blackstone",
           "deepslate_tile_slab": "blackstone_slab", "pink_stained_glass": "gray_stained_glass",
           "ochre_froglight": "shroomlight", "lantern[hanging=true]": "soul_lantern[hanging=true]"},
)  # fmt: skip
