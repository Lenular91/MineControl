"""The Jump: a timed climb around a mountain, from a pond to a small pagoda, drawn around (0, 0).

The path is a list of pads placed one after the other along a spiral: each one is moved until the gap
from the last one is the wanted share of what a sprinting player can jump. ``check`` then proves that
every jump is possible and that nothing is in the way, or stops the build.
"""

import math

from arenas import hsh, noise, pick
from hub import LEAF, bed, rock, torii
from hub import cherry as lobby_cherry
from pagoda import RED, Draw, roof, turn

Y0 = 84  # floor of the start
WATER = Y0 - 3
R = 33  # radius of the path
WAIT = (0, Y0 + 22, 57)  # where players wait and watch
START = (0, 10, 29, 37)  # x1, x2, z1, z2
AIR = ("light[", "pink_petals", "short_grass", "fern", "moss_carpet")
# name, pads, share of the longest jump, one block up every so many pads
SECTIONS = [
    ("L'étang", "stone", 10, 0.52, (0, 1, 0, 1)),
    ("Les bambous", "bamboo", 11, 0.60, (1, 0, 1, 1)),
    ("Les cerisiers", "cherry", 11, 0.68, (1, 1, 0, 1)),
    ("Les toits", "roof", 11, 0.74, (1, 1, 0, 1)),
    ("Le ciel", "sky", 14, 0.78, (1, 1, 1, 0)),
]


def reach(rise):
    """Longest gap, edge to edge, of a sprinting jump that lands ``rise`` higher."""
    v, vy, y, x = 0.2806, 0.42, 0.0, 0.0
    for t in range(1, 40):
        v = v * 0.546 + 0.3274 if t == 1 else v * (0.546 if t == 2 else 0.91) + 0.02548
        if vy < 0 and y + vy < rise:
            return x + v + 0.6  # half a player over each edge
        x += v
        y += vy
        vy = (vy - 0.08) * 0.98
    raise AssertionError(rise)


def gap(a, b):
    """Shortest distance between two sets of cells."""
    return min(math.hypot(max(0, abs(x - i) - 1), max(0, abs(z - j) - 1)) for x, z in a for i, j in b)


def pad(kind, i, n):
    """Blocks of a pad around its middle, and the cells players stand on (at height 0)."""
    B = {}
    long = [(0, 0), (1, 0), (-1, 0)] if n % 2 == 0 else [(0, 0), (0, 1), (0, -1)]
    square = [(0, 0), (1, 0), (0, 1), (1, 1)]
    cross = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]
    axis = "x" if n % 2 == 0 else "z"
    if kind == "stone":
        cells = cross if i % 3 == 0 else square
        for x, z in cells:
            B[x, 0, z] = "polished_andesite" if hsh(x + i * 7, z, 1) < 0.65 else "mossy_cobblestone"
        for k in range(1, 9):
            B[0, -k, 0] = "mossy_cobblestone" if k % 3 else "andesite"
    elif kind == "bamboo":
        cells = [square, [(0, 0)], long][i % 3]
        for x, z in cells:
            B[x, 0, z] = (
                "bamboo_mosaic"
                if i % 3 == 0
                else f"stripped_bamboo_block[axis={'y' if i % 3 == 1 else axis}]"
            )
        for k in range(1, 5):
            B[0, -k, 0] = "bamboo_block"
        if i % 3 != 1:
            e = cells[-1]
            B[e[0], -1, e[1]] = "iron_chain"
            B[e[0], -2, e[1]] = "lantern[hanging=true]"
    elif kind == "cherry":
        cells = [cross, long, square][i % 3]
        for x, z in cells:
            B[x, 0, z] = LEAF if i % 3 == 0 else f"cherry_log[axis={axis}]" if i % 3 == 1 else "cherry_planks"
        B[0, -1, 0] = "cherry_wood"
        for x, z in cross[1:]:
            if hsh(x + i, z, 5) < 0.7:
                B[x, -1, z] = LEAF
        B[0, -2, 0] = "lantern[hanging=true]"
    elif kind == "roof":
        cells = square if i % 2 == 0 else long
        for x, z in cells:
            B[x, 0, z] = "deepslate_tiles" if i % 2 == 0 else f"stripped_mangrove_log[axis={axis}]"
            B[x, -1, z] = "mangrove_planks" if i % 2 == 0 else "dark_oak_planks"
        e = cells[-1]
        B[e[0], -2, e[1]] = "lantern[hanging=true]"
    else:
        cells = [[(0, 0)], square, [(0, 0)], long][i % 4]
        for x, z in cells:
            B[x, 0, z] = ("pearlescent_froglight", "calcite", "amethyst_block", "smooth_quartz")[i % 4]
        B[0, -1, 0] = "iron_chain" if i % 4 else "amethyst_block"
        B[0, -2, 0] = "lantern[hanging=true]" if i % 4 else "amethyst_cluster[facing=down]"
    return B, cells


def island(B, x, y, z, r):
    """A floating garden; returns the cells one can stand on."""
    out = []
    for a in range(-r - 1, r + 2):
        for b in range(-r - 1, r + 2):
            d = math.hypot(a, b)
            if d > r + 0.4:
                continue
            out.append((x + a, z + b))
            deep = round((r + 1 - d) * (1.0 + 0.8 * hsh(x + a, z + b, 2)))
            for k in range(deep + 1):
                B[x + a, y - k, z + b] = (
                    ("moss_block" if hsh(a + x, b + z, 3) < 0.5 else "grass_block")
                    if k == 0
                    else "dirt"
                    if k == 1
                    else pick(
                        hsh(x + a + k, z + b, 4), ("stone", 0.5), ("tuff", 0.3), ("mossy_cobblestone", 0.2)
                    )
                )
    return out


def cherry(B, x, z, y, kind, s=0):
    """The lobby's trees; drawn far away, because over the lobby some places must stay free of leaves."""
    far = 1000
    T = {
        (a + far, b + far, c): n for (a, b, c), n in B.items() if abs(a - x) < 4 and abs(c - z) < 4 and b == y
    }
    ground = set(T)
    lobby_cherry(T, x + far, z, y + far, kind, s)
    for (a, b, c), n in T.items():
        if (a, b, c) not in ground or n == "cherry_wood":
            k = (a - far, b - far, c)
            B[k] = n if n == "cherry_wood" else B.get(k, n)


def quarter(phi):
    """The quarter turn a gate needs so that the path at that angle goes through it."""
    return 1 if abs(math.cos(phi)) > abs(math.sin(phi)) else 0


def gate(B, x, y, z, w, h, n):
    d = Draw()
    torii(d, w, h, 0, y)
    for (a, b, c), k in d.B.items():
        if k.startswith("iron_chain"):
            continue  # too short a rope on small gates
        for _ in range(n):
            a, c = -c, a
        B[x + a, b, z + c] = turn(k, n)


def course():
    """[(section, middle, cells, floor, blocks)], the checkpoints, and where the path ends."""
    x1, x2, z1, z2 = START
    last, y, phi = [(x, z) for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)], Y0, 0.0
    path = [(0, (5, 33), last, Y0, {})]
    checks = [(5, Y0, 33)]
    r = float(R)
    for s, (_, kind, count, share, rises) in enumerate(SECTIONS):
        for i in range(count + (s + 1 < len(SECTIONS))):
            island_ = i == count
            up = 0 if island_ else rises[i % len(rises)]
            want = share * reach(up)
            if s == len(SECTIONS) - 1:
                r = R - (R - 16) * (i + 1) / count  # the last pads close in on the summit
            sides = (0, 1, -1, 2, -2, 3, -3) if s + 1 < len(SECTIONS) else (0, -1, 1, -2)
            tries = ((phi + k * 0.004, side) for k in range(16, 200) for side in sides)
            for angle, side in tries:  # a step aside when the grid makes the jump too long
                c = (round(-(r + side) * math.sin(angle)), round((r + side) * math.cos(angle)))
                if island_:
                    B, cells = (
                        {},
                        [(a, b) for a in range(-3, 4) for b in range(-3, 4) if math.hypot(a, b) <= 3.4],
                    )
                else:
                    B, cells = pad(kind, i, quarter(angle) + 1)
                here = [(c[0] + a, c[1] + b) for a, b in cells]
                if want - 0.4 <= gap(last, here) <= min(want + 0.8, reach(up) - 0.45):
                    break
            else:
                raise AssertionError(("no place", s, i))
            phi = angle
            y += up
            path.append((s, c, here, y, B))
            last = here
            if island_:
                checks.append((c[0], y, c[1]))
    return path, checks, phi


def summit(B, y, phi, top):
    """Round garden with the finish gate, a three storey pagoda and an old cherry tree."""
    for x in range(-top - 1, top + 2):
        for z in range(-top - 1, top + 2):
            d = math.hypot(x, z)
            if d <= top + 0.4:
                B[x, y, z] = (
                    "polished_andesite"
                    if d > top - 1
                    else "smooth_stone"
                    if d < 6.5 and (x + z) % 2
                    else "polished_andesite"
                    if d < 6.5
                    else "moss_block"
                    if noise(x + 50, z + 50, 4, 8) > 0.45
                    else "grass_block"
                )
                B[x, y - 1, z] = "stone"
    d = Draw()
    f = y
    for w in (4, 3, 2):
        for a in range(-w, w + 1):
            for k in range(1, 5):
                post = abs(a) == w
                d.four(a, f + k, w, RED if post else "stripped_birch_wood" if k in (1, 4) else None)
                if not post and k in (2, 3):
                    d.four(a, f + k, w, "birch_trapdoor[open=true,facing=south,half=bottom]")
        for a in range(-w, w + 1):
            for b in range(-w, w + 1):
                d.p(a, f + 5, b, "ochre_froglight" if (a, b) == (0, 0) else "dark_oak_planks")
        roof(d, w + 2, w, f + 5, (0, 0, 1, 2, 4, 6))
        f += 6
    roof(d, 4, 0, f, (0, 0, 2, 4, 6))
    for k in range(3, 7):
        d.p(0, f + k, 0, "gold_block" if k == 6 else "waxed_cut_copper")
    d.p(0, f + 7, 0, "lightning_rod")
    B.update(d.B)
    out = (-math.sin(phi), math.cos(phi))  # towards the end of the path
    cherry(B, round(-out[0] * 9), round(-out[1] * 9), y, "moyen", 3)
    for a in range(0, 360, 6):  # railing, open where the path arrives
        t = math.radians(a)
        x, z = round(top * math.sin(t)), round(top * math.cos(t))
        if x * out[0] + z * out[1] < top * 0.8 and (x, y, z) in B:
            B.setdefault((x, y + 1, z), "polished_blackstone_wall" if a % 30 == 0 else "mangrove_fence")
            if a % 30 == 0:
                B[x, y + 2, z] = "lantern"


def mountain(B, y1, top):
    """Steep rock with mossy ledges, a pond all around and a rocky underside."""
    edge = 45
    for x in range(-edge - 4, edge + 5):
        for z in range(-edge - 4, edge + 5):
            d = math.hypot(x, z)
            a = math.atan2(z, x)
            lim = edge + 3 * noise(math.cos(a) * 20 + 60, math.sin(a) * 20 + 60, 5, 1)
            if d > lim:
                continue
            t = 1 - d / lim
            shore = d > lim - 3 - 2 * noise(x + 80, z + 80, 5, 2)
            floor = WATER if shore else WATER - 2
            low = floor - 2 - int(20 * t**0.6 * (0.5 + 0.7 * noise(x + 90, z + 90, 8, 3)))
            for y in range(low, floor + 1):
                B[x, y, z] = (
                    ("moss_block" if hsh(x, z, 6) < 0.35 else "grass_block")
                    if y == floor and shore
                    else pick(hsh(x, z, 7), ("sand", 0.5), ("gravel", 0.25), ("clay", 0.25))
                    if y == floor
                    else pick(
                        noise(x + y + 99, z - y + 99, 5, 8) * 0.6 + hsh(x + y, z - y, 9) * 0.4,
                        ("deepslate", 0.4),
                        ("tuff", 0.3),
                        ("stone", 0.3),
                    )
                )
            if not shore:
                B[x, WATER - 1, z] = B[x, WATER, z] = "water"
                if d > 25 and hsh(x, z, 10) < 0.05:
                    B[x, WATER + 1, z] = "lily_pad"
    for y in range(WATER - 2, y1):
        t = (y - WATER) / (y1 - WATER)
        base = 21 + (top - 21) * max(0, t) ** 0.7
        for x in range(-27, 28):
            for z in range(-27, 28):
                d = math.hypot(x, z)
                a = math.atan2(z, x)
                n = noise(math.cos(a) * 14 + 40, math.sin(a) * 14 + 40 + (y // 6) * 4, 5, 11) - 0.5
                if d <= base + 10 * n * min(1, (1 - t) * 4):
                    B[x, y, z] = pick(
                        noise(x + 70 + y, z + 70 - y, 5, 12) * 0.6 + hsh(x + y * 7, z - y * 3, 13) * 0.4,
                        ("stone", 0.38),
                        ("andesite", 0.24),
                        ("tuff", 0.2),
                        ("mossy_cobblestone", 0.18),
                    )
    ledges = [
        k
        for k, b in B.items()
        if WATER < k[1] < y1 - 1 and (k[0], k[1] + 1, k[2]) not in B and b != "lily_pad"
    ]
    for x, y, z in ledges:
        q = hsh(x, z, y)
        B[x, y, z] = "moss_block"
        f = (
            "azalea"
            if q < 0.06
            else "flowering_azalea"
            if q < 0.12
            else "fern"
            if q < 0.2
            else "pink_petals[flower_amount=3]"
            if q < 0.42
            else "lantern"
            if q > 0.95
            else None
        )
        if f:
            B[x, y + 1, z] = f
    k = 0  # small cherry trees where a ledge is wide enough
    for x, y, z in sorted(ledges, key=lambda c: hsh(c[0], c[2], c[1])):
        flat = all(B.get((x + a, y, z + b)) in ("moss_block", "grass_block") for a in (0, 1) for b in (0, 1))
        if k < 10 and flat and all(math.dist((x, y, z), t) > 11 for t in TREES):
            B.pop((x, y + 1, z), None)
            TREES.append((x, y, z))
            cherry(B, x, z, y, "petit", k)
            k += 1
    spots = 0  # shore: trees, rocks and flower beds
    for a in range(0, 360, 24):
        x, z = round(44 * math.cos(math.radians(a))), round(44 * math.sin(math.radians(a)))
        if B.get((x, WATER, z)) in ("moss_block", "grass_block"):
            spots += 1
            if spots % 3 == 0:
                cherry(B, x, z, WATER, "moyen", spots)
            elif spots % 3 == 1:
                rock(B, x, WATER + 1, z, 1, spots)
            else:
                bed(B, x, z, WATER, 2, spots)


TREES = []


def lodge(B):
    """Open pavilion facing the mountain, for those who wait or watch."""
    cx, y, cz = WAIT[0], WAIT[1] - 1, WAIT[2]
    island(B, cx, y - 1, cz, 9)
    d = Draw(cx, cz)
    for x in range(-8, 9):
        for z in range(-4, 5):
            rim = abs(x) == 8 or abs(z) == 4
            d.p(x, y, z, "dark_oak_planks" if rim else "bamboo_mosaic")
            if rim:
                corner = abs(x) in (0, 8) and abs(z) == 4 or abs(x) == 4 and abs(z) == 4
                for k in range(1, 6):
                    d.p(x, y + k, z, RED if corner and x else "pink_stained_glass" if k == 1 else "barrier")
            d.p(x, y + 6, z, "ochre_froglight" if x in (-4, 0, 4) and z == 0 else "dark_oak_planks")
    for x in range(-10, 11):
        for z in range(-6, 7):
            m = min(10 - abs(x), 6 - abs(z))
            d.p(
                x, y + 6 + m // 2, z, "deepslate_tiles" if m % 2 else "deepslate_tile_slab"
            ) if m < 2 else None
            d.p(
                x, y + 7 + (m - 2) // 2, z, "deepslate_tiles" if m % 2 else "deepslate_tile_slab"
            ) if m >= 2 else None
    for x in (-10, 10):
        for z in (-6, 6):
            d.p(x, y + 7, z, "deepslate_tile_slab")
            d.p(x, y + 5, z, "lantern[hanging=true]")
    B.update(d.B)


def start(B):
    x1, x2, z1, z2 = START
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            rim = x in (x1, x2) or z in (z1, z2)
            B[x, Y0, z] = (
                "polished_blackstone"
                if rim
                else "cherry_planks"
                if (x // 2 + z // 2) % 2
                else "bamboo_mosaic"
            )
            B[x, Y0 - 1, z] = "dark_oak_planks"
            if rim and x != x1:
                B[x, Y0 + 1, z] = "mangrove_fence"
                for k in range(2, 6):
                    B[x, Y0 + k, z] = "barrier"
    for x in (x1 + 1, x2 - 1):
        for z in (z1 + 1, z2 - 1):
            for y in range(WATER - 1, Y0 - 1):
                B[x, y, z] = RED
    for z in (z1, z2):
        for x in (x2, x2 - 5):
            B[x, Y0 + 1, z] = RED
            B[x, Y0 + 2, z] = "lantern"
    gate(B, x1, Y0, (z1 + z2) // 2, 4, 8, 1)


def shutter():
    """The glass that holds everyone until the start."""
    x1, _, z1, z2 = START
    return (x1, Y0 + 1, z1 + 1, x1, Y0 + 4, z2 - 1)


def crossing(B, a, b, low, high):
    """The shortest clear jump from the cells ``a`` to the cells ``b``, or None."""
    most = reach(high - low) - 0.45

    def clear(p, q):
        for k in range(21):
            for ox in (-0.31, 0.31):
                for oz in (-0.31, 0.31):
                    x = math.floor(p[0] + 0.5 + (q[0] - p[0]) * k / 20 + ox)
                    z = math.floor(p[1] + 0.5 + (q[1] - p[1]) * k / 20 + oz)
                    for y in range(max(low, high) + 1, low + 5):
                        if not B.get((x, y, z), "light[").startswith(AIR):
                            return False
        return True

    steps = sorted((gap([p], [q]), p, q) for p in a for q in b)
    return next((d for d, p, q in steps if d <= most and clear(p, q)), None)


def check(B, path, finish):
    """Every jump, one after the other: near enough, and nothing in the way."""
    stops = [(cells, y) for _, _, cells, y, _ in path] + [finish]
    hardest = 0.0
    for i, ((a, low), (b, high)) in enumerate(zip(stops, stops[1:], strict=False)):
        assert high - low <= 1 and all((x, high, z) in B for x, z in b), ("no floor", i + 1)
        d = crossing(B, a, b, low, high)
        assert d is not None, ("no way", i, a[0], b[0])
        hardest = max(hardest, d / reach(high - low))
    return hardest


def jump(g):
    """The blocks; fills ``g`` with what the rules need."""
    TREES.clear()
    path, checks, phi = course()
    y1, top = path[-1][3] + 1, 13
    B = {}
    mountain(B, y1, top)
    summit(B, y1, phi, top)
    tight = {}
    for s, c, _, y, blocks in path[1:]:
        if not blocks:
            island(B, c[0], y, c[1], 3)
            a = math.atan2(c[1], c[0])
            tx, tz = round(c[0] + 6 * math.cos(a)), round(c[1] + 6 * math.sin(a))
            island(B, tx, y, tz, 2)
            cherry(B, tx, tz, y, "petit", s)
    for _, c, cells, y, _ in path[1:]:  # keep the air free around the path
        for x, z in cells:
            for a in range(-2, 3):
                for b in range(-2, 3):
                    for k in range(1, 6):
                        if math.hypot(x + a, z + b) > top + 0.5:
                            B.pop((x + a, y + k, z + b), None)
    for s, c, _, y, blocks in path[1:]:
        for (a, k, b), n in blocks.items():
            if s == 0 or y + k > WATER:
                tight[c[0] + a, y + k, c[1] + b] = n
        if blocks:
            tight[c[0], y + 2, c[1]] = "light[level=12]"
    for (x, y, z), n in tight.items():
        if B.get((x, y, z)) not in ("sand", "gravel", "clay"):
            B[x, y, z] = n
    for before, here, after in zip(path, path[1:], path[2:], strict=False):
        if here[4]:
            continue
        x, z = here[1]  # a gate across the way players come from, unless it closes the way out
        n = 1 if abs(x - before[1][0]) > abs(z - before[1][1]) else 0
        for turned in (n, 1 - n):
            gate(new := {}, x, here[3], z, 3, 8, turned)
            both = B | new
            if all(crossing(both, a[2], b[2], a[3], b[3]) for a, b in ((before, here), (here, after))):
                B.update(new)
                break
        else:
            raise AssertionError(("no gate", x, z))
    start(B)
    lodge(B)
    out = (-math.sin(phi), math.cos(phi))
    n = quarter(phi)
    gate(B, round(out[0] * 10), y1, round(out[1] * 10), 3, 9, n)
    ground = [
        (x, z)
        for x in range(-top - 1, top + 2)
        for z in range(-top - 1, top + 2)
        if math.hypot(x, z) <= top + 0.4
    ]
    ground = [(x, z) for x, z in ground if (x, y1 + 1, z) not in B]
    hardest = check(B, path, (ground, y1))
    floors = [min(p[3] for p in path if p[0] == s) for s in range(len(SECTIONS))]
    after = lambda c: next(
        p for p, q in zip(path[1:], path) if q[1] == (c[0], c[2]) or q is path[0] and c is checks[0]
    )
    cx = g["x"]
    g["checks"] = [
        (
            cx + x,
            y + 1,
            z,
            round(
                math.degrees(
                    math.atan2(
                        -(after((x, y, z) if i else checks[0])[1][0] - x),
                        after((x, y, z) if i else checks[0])[1][1] - z,
                    )
                )
            ),
            low - 1,
        )
        for i, ((x, y, z), low) in enumerate(zip(checks, floors, strict=True))
    ]
    assert max(p[3] for p in path) < y1  # standing that high means being on the summit
    g["finish"] = (cx, y1 + 1, 0, top + 1)
    g["shutter"] = tuple(v + cx * (i in (0, 3)) for i, v in enumerate(shutter()))
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["starts"] = [(cx + x, Y0 + 1, z) for z in (30, 32, 34, 36) for x in (2, 4, 6, 8, 9)]
    print(f"jump: {len(path) - 1} pads, {y1 - Y0} up, {math.degrees(phi):.0f} degrees, hardest {hardest:.0%}")
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


if __name__ == "__main__":
    jump(dict(x=0))
