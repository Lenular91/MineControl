"""The Dropper: six wells to fall through, one after the other, drawn around (0, 0).

Each well starts from the fall of a real player who steers a little (``fall``): the obstacles are drawn
everywhere but around that way down. ``passes`` then proves that the finished well lets them through with
room to spare, and ``straight`` that nobody can cross a well without steering. chute.py tells how hard the
wells are.
"""

import math
import random

from arenas import hsh, noise, pick
from jump import AIR, WAIT, lodge
from pagoda import RED

LOW = 64  # floor of the wells
WATER = LOW + 4  # surface of the water
TOP = LOW + 152  # where one jumps from
INNER, OUTER = 8.9, 10.3  # radius of the inside, and of the wall
HOLE = 4  # half width of the opening one jumps through
SPACING = 26
PLACES = [(x * SPACING, z * SPACING) for z in (0, -1) for x in (-1, 0, 1)]
FIRST, LAST = TOP - 16, WATER + 9  # where obstacles start and end
PULL = 0.0245  # what a player gains each tick in the air, a little less than when sprinting
SWING = 8.5  # how far from the middle a player goes before turning back
# name, clearance around the way down, radius of the water, what the check asks for around the player,
# changes of direction on the way
WELLS = [
    ("Les lanternes", 2.2, 5.0, 0.6, 2),
    ("Le cerisier géant", 1.4, 4.0, 0.3, 3),
    ("Les torii", 1.4, 3.5, 0.3, 3),
    ("La bambouseraie", 1.3, 3.0, 0.2, 2),
    ("La pagode", 1.3, 2.5, 0.2, 2),
    ("Le dragon", 1.25, 2.0, 0.15, 2),
]
SEEDS = [5, 4, 37, 14, 13, 0]  # the drawing of each well, chosen with chute.py
DISC = [(x, z) for x in range(-11, 12) for z in range(-11, 12) if math.hypot(x, z) <= OUTER]
ROOM = [(x, z) for x, z in DISC if math.hypot(x, z) <= INNER]


def heights():
    """Height of the feet at each tick, from the jump to the water."""
    y, v, out = TOP + 1.0, 0.0, []
    while y > WATER:
        out.append(y)
        v = (v - 0.08) * 0.98
        y += v
    return [*out, y]


FALL = heights()


def fall(rnd, water, turns):
    """The way down of a player who changes direction now and then: [(x, z)] at each tick."""
    a = rnd.random() * math.tau
    x, z, vx, vz = 3.5 * math.cos(a), 3.5 * math.sin(a), 0.0, 0.0
    way, goal = [(x, z)], None
    legs = [round(len(FALL) * p / turns) for p in range(turns)]  # from one side to the other
    end = (rnd.uniform(-1, 1) * water * 0.35, rnd.uniform(-1, 1) * water * 0.35)
    for t in range(1, len(FALL)):
        if t - 1 in legs:
            a += math.pi + rnd.uniform(-1.1, 1.1)
            goal = (SWING * math.cos(a), SWING * math.sin(a)) if t - 1 != legs[-1] else end
        # brakes before the goal, as one does
        dx, dz = goal[0] - x - 6 * vx, goal[1] - z - 6 * vz
        d = math.hypot(dx, dz)
        k = PULL * min(1, d) / max(d, 0.01)
        vx, vz = vx * 0.91 + dx * k, vz * 0.91 + dz * k
        x, z = x + vx, z + vz
        way.append((x, z))
    return way


def by_height(way):
    """Where the player of ``way`` is while crossing each height."""
    out = {}
    for (y1, a), (y2, b) in zip(zip(FALL, way), zip(FALL[1:], way[1:])):
        for y in range(math.floor(y2) - 1, math.floor(y1) + 3):
            out.setdefault(y, []).extend((a, b, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
    return out


def blob(D, x, y, z, r, flat, s, block):
    for a in range(-r - 1, r + 2):
        for b in range(-r, r + 1):
            for c in range(-r - 1, r + 2):
                e = (a * a + c * c) / (r + 0.4) ** 2 + (b / (r * flat + 0.3)) ** 2
                if e < 1 - 0.3 * hsh(x + a + b * 31, z + c, s):
                    D[x + a, y + b, z + c] = block


def lanterns(D, G, rnd):
    """Big paper lanterns, hung from the wall."""
    for k, y in enumerate(range(FIRST, LAST, -9)):
        for j in range(3):
            a = k * 2.4 + j * math.tau / 3 + rnd.uniform(-0.4, 0.4)
            x, z = round(4.6 * math.cos(a)), round(4.6 * math.sin(a))
            paper = ("red_wool", "orange_wool", "pink_wool", "white_wool")[(k + j) % 4]
            for b, r in ((-3, 1), (-2, 2.3), (-1, 2.8), (0, 2.8), (1, 2.3), (2, 1)):
                for p in range(-3, 4):
                    for q in range(-3, 4):
                        if math.hypot(p, q) <= r:
                            edge = b in (-3, 2)
                            D[x + p, y + b, z + q] = (
                                "dark_oak_planks"
                                if edge
                                else "shroomlight"
                                if math.hypot(p, q) < 1
                                else paper
                            )


def cherry(D, G, rnd):
    """A trunk that winds down the well, its branches and their clouds of flowers."""
    for y in range(LAST, FIRST + 3):
        a = y / 19
        cx, cz = 2.2 * math.cos(a), 2.2 * math.sin(a)
        for p in range(-3, 4):
            for q in range(-3, 4):
                if math.hypot(p, q) <= 1.7:
                    D[round(cx) + p, y, round(cz) + q] = "cherry_wood"
    for k, y in enumerate(range(FIRST, LAST, -7)):
        for j in range(3):
            a = k * 1.1 + j * math.tau / 3
            for s in range(2, 8):
                D[round(s * math.cos(a)), y - 2 + s // 3, round(s * math.sin(a))] = "cherry_wood"
            blob(
                D,
                round(6.3 * math.cos(a)),
                y + 1,
                round(6.3 * math.sin(a)),
                4,
                0.45,
                k * 7 + j,
                "cherry_leaves[persistent=true]",
            )


def floors(step):
    return range(FIRST, LAST, -step)


def middle(G, y):
    p = G[y]
    return sum(x for x, _ in p) / len(p), sum(z for _, z in p) / len(p)


def torii(D, G, rnd):
    """Gates lying across the well: glass closes all but the way between their posts."""
    for k, y in enumerate(floors(12)):
        x, z = (round(v) for v in middle(G, y))
        for a, b in ROOM:
            p, q = (a - x, b - z) if k % 2 else (b - z, a - x)
            if abs(p) == 3 and -4 <= q <= 8 or q in (-4, -7) and abs(p) <= 5 + (q == -7):
                D[a, y, b] = RED
                if q == -7:
                    D[a, y + 1, b] = "deepslate_tiles"
            elif (p, q) in ((0, -5), (0, -6)):
                D[a, y, b] = "gold_block"
            else:
                D[a, y, b] = "pink_stained_glass"


def bamboo(D, G, rnd):
    """Rows of canes laid across, one way then the other."""
    for k, y in enumerate(floors(11)):
        for h in (0, 1):
            along = (k + h) % 2
            for a, b in ROOM:
                D[a, y - h, b] = "%s[axis=%s]" % (
                    "bamboo_block" if (a if along else b) % 3 else "stripped_bamboo_block",
                    "z" if along else "x",
                )


def pagoda(D, G, rnd):
    """The storeys of a tower, each with a hole in its floor."""
    for k, y in enumerate(floors(10)):
        for a, b in ROOM:
            r = math.hypot(a, b)
            D[a, y, b] = (
                "dark_oak_planks"
                if r > 7.6 or not a % 5 or not b % 5
                else ("bamboo_mosaic", "cherry_planks", "birch_planks")[k % 3]
            )
            D[a, y - 1, b] = "dark_oak_planks"
            if r > 7.6 and (a + b) % 4 == 0:
                for h in range(1, 4):
                    D[a, y + h, b] = RED


def dragon(D, G, rnd):
    """A long body coiled along the wall, clouds in the middle, its head above the water."""
    n = 900
    for i in range(n + 1):
        t = i / n
        y = FIRST - t * (FIRST - LAST - 3)
        a = t * 34
        r = 5.4 + 0.9 * math.sin(t * 23)
        thick = 1.0 + 1.2 * math.sin(math.pi * min(1, 0.12 + t))
        x, z = r * math.cos(a), r * math.sin(a)
        if i > n - 45:
            thick = 2.9
        for p in range(-3, 4):
            for q in range(-3, 4):
                for b in range(-3, 4):
                    if math.dist((round(x) + p, round(y) + b, round(z) + q), (x, y, z)) <= thick:
                        c = (round(x) + p, round(y) + b, round(z) + q)
                        D[c] = (
                            "gold_block"
                            if b >= thick - 1 and i % 3 == 0
                            else "dark_prismarine"
                            if hsh(c[0] + c[1], c[2], 5) < 0.4
                            else "prismarine_bricks"
                        )
    for k, y in enumerate(floors(10)):
        for a, b in ROOM:
            if noise(a + 40 + 30 * k, b + 40, 4, 9) > 0.25:
                D[a, y, b] = "white_stained_glass" if (a + b) % 5 else "white_wool"


DRAWINGS = (lanterns, cherry, torii, bamboo, pagoda, dragon)
WALLS = (
    (("black_terracotta", 0.5), ("deepslate_bricks", 0.35), ("cracked_deepslate_bricks", 0.15)),
    (("purple_terracotta", 0.45), ("magenta_terracotta", 0.35), ("pink_terracotta", 0.2)),
    (("deepslate_tiles", 0.6), ("polished_deepslate", 0.4)),
    (("moss_block", 0.4), ("mossy_stone_bricks", 0.35), ("mossy_cobblestone", 0.25)),
    (("smooth_quartz", 0.8), ("calcite", 0.2)),
    (("blue_terracotta", 0.5), ("lapis_block", 0.12), ("cyan_terracotta", 0.38)),
)
BANDS = (
    "shroomlight",
    "pearlescent_froglight",
    "ochre_froglight",
    "verdant_froglight",
    "ochre_froglight",
    "sea_lantern",
)


def well(k, seed):
    """One well around (0, 0): its blocks and the way down."""
    _, clear, water, _, turns = WELLS[k]
    rnd = random.Random(seed * 100 + k)
    way = fall(rnd, water, turns)
    guide = by_height(way)
    D = {}
    DRAWINGS[k](D, guide, rnd)
    B = {}
    for (x, y, z), b in D.items():
        if not LAST - 3 <= y <= FIRST + 4 or math.hypot(x, z) > INNER:
            continue
        # from the middle of the player to the edge of the block
        near = min(
            (math.hypot(max(0, abs(x - p) - 0.5), max(0, abs(z - q) - 0.5)) for p, q in guide.get(y, ())),
            default=99,
        )
        if near >= clear - 0.5:
            # the canes all look the same: light shows where they open
            B[x, y, z] = "verdant_froglight" if k == 3 and near < clear + 0.3 else b
    if not plug(B, k, guide):
        return None, way
    for x, z in DISC:
        r = math.hypot(x, z)
        for y in range(LOW - 1, TOP + 8):
            if r > INNER:
                post = abs(x) == abs(z) or 0 in (x, z)
                B[x, y, z] = (
                    BANDS[k]
                    if (y - LOW) % 12 == 6 and not post
                    else "dark_oak_planks"
                    if (y - LOW) % 12 in (5, 7) or post
                    else pick(hsh(x * 3 + y, z * 5 - y, 60 + k), *WALLS[k])
                )
        if r <= INNER:
            pond = r <= water
            B[x, LOW - 1, z] = "dark_oak_planks"
            for y in range(LOW, WATER):
                B[x, y, z] = "water" if pond else "polished_blackstone"
            if pond:
                B[x, LOW, z] = "sea_lantern"
            elif r <= water + 1.2:
                B[x, WATER - 1, z] = "gold_block"
            if max(abs(x), abs(z)) > HOLE:
                B[x, TOP, z] = "dark_oak_planks" if max(abs(x), abs(z)) == HOLE + 1 else "bamboo_mosaic"
            B[x, TOP + 7, z] = "dark_oak_planks" if (x * z) % 4 else "ochre_froglight"
    for y in range(LAST, TOP, 6):
        for x, z in ((0, 0), (6, 0), (-6, 0), (0, 6), (0, -6)):
            B.setdefault((x, y, z), "light[level=15]")
    for x in range(-12, 13):  # eaves, seen from the pavilion
        for z in range(-12, 13):
            r = math.hypot(x, z)
            if r <= 12.4:
                for h in range(4):
                    if r <= 12.4 - 3 * h:
                        B[x, TOP + 8 + h, z] = (
                            "deepslate_tiles" if r > 11.4 - 3 * h or h == 3 else "dark_oak_planks"
                        )
    return B, way


GRID = 0.25


def blocked(B, y, wide):
    """Places of the grid where a player this wide would touch a block of this height."""
    out = set()
    far = 0.3 + wide
    for x, z in ROOM:
        if B.get((x, y, z), "light[").startswith((*AIR, "water")):
            continue
        for i in range(math.ceil((x - far) / GRID), math.floor((x + 1 + far) / GRID) + 1):
            for j in range(math.ceil((z - far) / GRID), math.floor((z + 1 + far) / GRID) + 1):
                out.add((i, j))
    return out


def layers(B, wide):
    """What is in the way during each tick."""
    seen = {y: blocked(B, y, wide) for y in range(WATER, TOP)}
    for t in range(1, len(FALL)):
        rows = range(max(WATER, math.floor(FALL[t])), min(TOP, math.floor(FALL[t - 1]) + 2))
        yield set().union(*(seen[y] for y in rows))


def straight(B):
    """The places of the opening that lead to the water without steering."""
    shut = set().union(*(blocked(B, y, 0) for y in range(WATER, TOP)))
    n = round((HOLE + 0.7) / GRID)
    return [(i, j) for i in range(-n + 2, n + 3) for j in range(-n + 2, n + 3) if (i, j) not in shut]


PLUGS = (
    "orange_wool",
    "cherry_leaves[persistent=true]",
    "red_wool",
    "bamboo_block",
    "shroomlight",
    "gold_block",
)


def plug(B, k, guide):
    """Something of the scenery in each straight way, where the player of the check is far from it."""
    clear = WELLS[k][1]
    for _ in range(30):
        ways = straight(B)
        if not ways:
            return True
        i, j = ways[len(ways) // 2]
        x, z = math.floor(i * GRID), math.floor(j * GRID)
        far = lambda y: min(max(abs(x - p), abs(z - q)) for p, q in guide[y])
        y = max(range(LAST + 4, FIRST - 8), key=lambda y: (min(4, far(y)), hsh(x, z, y)))
        size = min(1, math.floor(far(y) - clear))
        if size < 0:
            return False
        for a in range(-size, size + 1):
            for b in range(-size, size + 1):
                if math.hypot(x + a, z + b) <= INNER:
                    B[x + a, y, z + b] = PLUGS[k]
        if size:
            B[x, y + 1, z] = B[x, y - 1, z] = PLUGS[k]
    return False


def passes(B, k, way):
    """The player of ``way``, wider than a real one, touches nothing and ends in the water."""
    _, _, water, wide, _ = WELLS[k]
    for shut, (x1, z1), (x2, z2) in zip(layers(B, wide), way, way[1:]):
        for x, z in ((x1, z1), (x2, z2), ((x1 + x2) / 2, (z1 + z2) / 2)):
            if (round((x + 0.5) / GRID), round((z + 0.5) / GRID)) in shut:
                return False
    return math.hypot(*way[-1]) < water - 0.5


def puits(g):
    """The blocks; fills ``g`` with what the rules need."""
    B, told = {}, []
    g["checks"] = []
    cx = g["x"]
    for k, (px, pz) in enumerate(PLACES):
        W, way = well(k, SEEDS[k])
        assert W and passes(W, k, way), ("no way down", k)
        assert not straight(W), ("too easy", k)
        told.append(str(SEEDS[k]))
        B.update({(x + px, y, z + pz): b for (x, y, z), b in W.items()})
        # on the edge of the opening, facing it
        g["checks"].append((cx + px, TOP + 1, pz + HOLE + 2, 180, TOP - 1))
    T = {}
    lodge(T)
    B.update(T)
    x, z = PLACES[0]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["shutter"] = (cx + x - HOLE, TOP, z - HOLE, cx + x + HOLE, TOP, z + HOLE)
    around = [(7 * math.cos(i * math.tau / 20), 7 * math.sin(i * math.tau / 20)) for i in range(20)]
    g["starts"] = [
        (cx + x + round(a), TOP + 1, z + round(b), round(math.degrees(math.atan2(a, -b))) % 360)
        for a, b in around
    ]
    g["sign"] = (cx + x + 0.5, TOP + 4.2, z - 6.5)
    g["names"] = [name for name, *_ in WELLS]
    g["water"] = [WATER] * len(PLACES)
    for a, y, b, _ in g["starts"]:
        assert B.get((a - cx, y - 1, b)) and (a - cx, y, b) not in B, ("bad start", a - cx, b)
    print("puits:", len(B), "blocks, seeds", " ".join(told))
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


if __name__ == "__main__":
    puits(dict(x=0))
