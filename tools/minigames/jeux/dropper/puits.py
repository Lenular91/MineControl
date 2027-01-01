"""The Dropper: six wells to fall through, one after the other, drawn around (0, 0).

Each well starts from the fall of a real player who steers a little (``fall``): the obstacles are drawn
everywhere but around that way down. ``passes`` then proves that the finished well lets them through with
room to spare, and ``straight`` that nobody can cross a well without steering. chute.py tells how hard the
wells are.
"""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.pagoda import RED
from outils.dessin.pavillon import AIR, WAIT, lodge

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
ROOM = [(x, z) for x in range(-9, 10) for z in range(-9, 10) if math.hypot(x, z) <= INNER]


def heights():
    """Height of the feet at each tick, from the jump to the water."""
    y, v, out = TOP + 1.0, 0.0, []
    while y > WATER:
        out.append(y)
        v = (v - 0.08) * 0.98
        y += v
    return [*out, y]


FALL = heights()


def fall(rnd, water, turns, rim=math.hypot):
    """The way down of a player who changes direction now and then: [(x, z)] at each tick."""
    a = rnd.random() * math.tau
    x, z, vx, vz = 3.5 * math.cos(a), 3.5 * math.sin(a), 0.0, 0.0
    way, goal = [(x, z)], None
    legs = [round(len(FALL) * p / turns) for p in range(turns)]  # from one side to the other
    end = (rnd.uniform(-1, 1) * water * 0.35, rnd.uniform(-1, 1) * water * 0.35)
    for t in range(1, len(FALL)):
        if t - 1 in legs:
            a += math.pi + rnd.uniform(-1.1, 1.1)
            far = SWING if rim is math.hypot else (SWING - 0.6) / rim(math.cos(a), math.sin(a))
            goal = (far * math.cos(a), far * math.sin(a)) if t - 1 != legs[-1] else end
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


def of(*parts):
    """The walls of a well: (block, share) for each of its materials."""
    return parts


@dataclass(frozen=True)
class Well:
    """One well: what is drawn in it and how close the way down passes."""

    name: str
    draw: Callable
    wall: tuple  # (block, share)
    band: str  # what lights the walls, every 12 blocks
    plug: str  # what closes the last straight ways
    clear: float  # clearance around the way down
    water: float  # radius of the water
    wide: float  # what the check asks for around the player
    turns: int  # changes of direction on the way
    seed: int = 0  # the drawing, chosen with chute.py
    hint: str = ""  # what stands along the way down, where everything else looks the same


@dataclass(frozen=True)
class Level:
    """Six wells of the same world, and what their tops are made of."""

    wells: tuple
    rim: Callable = math.hypot  # how far from the middle: the walls start at INNER
    post: str = "dark_oak_planks"
    floor: str = "bamboo_mosaic"
    lamp: str = "ochre_froglight"
    tile: str = "deepslate_tiles"
    bottom: str = "polished_blackstone"
    edge: str = "gold_block"
    light: int = 15
    open: bool = False  # no walls: the sky, and a barrier nobody sees
    lodge: dict = field(default_factory=dict)  # other blocks for the pavilion

    @cached_property
    def disc(self):
        return [(x, z) for x in range(-12, 13) for z in range(-12, 13) if self.rim(x, z) <= OUTER]

    @cached_property
    def room(self):
        return [(x, z) for x, z in self.disc if self.rim(x, z) <= INNER]


PUITS = Level(
    (
        Well(
            "Les lanternes",
            lanterns,
            of(("black_terracotta", 0.5), ("deepslate_bricks", 0.35), ("cracked_deepslate_bricks", 0.15)),
            "shroomlight",
            "orange_wool",
            2.2,
            5.0,
            0.6,
            2,
            5,
        ),
        Well(
            "Le cerisier géant",
            cherry,
            of(("purple_terracotta", 0.45), ("magenta_terracotta", 0.35), ("pink_terracotta", 0.2)),
            "pearlescent_froglight",
            "cherry_leaves[persistent=true]",
            1.4,
            4.0,
            0.3,
            3,
            4,
        ),
        Well(
            "Les torii",
            torii,
            of(("deepslate_tiles", 0.6), ("polished_deepslate", 0.4)),
            "ochre_froglight",
            "red_wool",
            1.4,
            3.5,
            0.3,
            3,
            37,
        ),
        Well(
            "La bambouseraie",
            bamboo,
            of(("moss_block", 0.4), ("mossy_stone_bricks", 0.35), ("mossy_cobblestone", 0.25)),
            "verdant_froglight",
            "bamboo_block",
            1.3,
            3.0,
            0.2,
            2,
            14,
            hint="verdant_froglight",
        ),
        Well(
            "La pagode",
            pagoda,
            of(("smooth_quartz", 0.8), ("calcite", 0.2)),
            "ochre_froglight",
            "shroomlight",
            1.3,
            2.5,
            0.2,
            2,
            13,
        ),
        Well(
            "Le dragon",
            dragon,
            of(("blue_terracotta", 0.5), ("lapis_block", 0.12), ("cyan_terracotta", 0.38)),
            "sea_lantern",
            "gold_block",
            1.25,
            2.0,
            0.15,
            2,
            0,
        ),
    )
)


def well(L, k, seed):
    """One well around (0, 0): its blocks and the way down."""
    W = L.wells[k]
    clear, water = W.clear, W.water
    rnd = random.Random(seed * 100 + k)
    way = fall(rnd, water, W.turns, L.rim)
    guide = by_height(way)
    D = {}
    W.draw(D, guide, rnd)
    B = {}
    for (x, y, z), b in D.items():
        if not LAST - 3 <= y <= FIRST + 4 or L.rim(x, z) > INNER:
            continue
        # from the middle of the player to the edge of the block
        near = min(
            (math.hypot(max(0, abs(x - p) - 0.5), max(0, abs(z - q) - 0.5)) for p, q in guide.get(y, ())),
            default=99,
        )
        if near >= clear - 0.5:
            # the canes all look the same: light shows where they open
            B[x, y, z] = W.hint if W.hint and near < clear + 0.3 else b
    if not plug(B, L, k, guide):
        return None, way
    for x, z in L.disc:
        r = L.rim(x, z)
        for y in range(LOW - 1, TOP + 8):
            if r > INNER:
                post = abs(x) == abs(z) or 0 in (x, z)
                B[x, y, z] = (
                    "barrier"
                    if L.open and y > LOW + 6 and y != TOP + 1
                    else W.band
                    if (y - LOW) % 12 == 6 and not post
                    else L.post
                    if (y - LOW) % 12 in (5, 7) or post
                    else pick(hsh(x * 3 + y, z * 5 - y, 60 + k), *W.wall)
                )
        if r <= INNER:
            d = math.hypot(x, z)
            pond = d <= water
            B[x, LOW - 1, z] = L.post
            for y in range(LOW, WATER):
                B[x, y, z] = "water" if pond else L.bottom
            if pond:
                B[x, LOW, z] = "sea_lantern"
            elif d <= water + 1.2:
                B[x, WATER - 1, z] = L.edge
            if max(abs(x), abs(z)) > HOLE:
                B[x, TOP, z] = L.post if max(abs(x), abs(z)) == HOLE + 1 else L.floor
            B[x, TOP + 7, z] = "barrier" if L.open else L.post if (x * z) % 4 else L.lamp
    for y in range(LAST, TOP, 6):
        for x, z in ((0, 0), (6, 0), (-6, 0), (0, 6), (0, -6)):
            B.setdefault((x, y, z), f"light[level={L.light}]")
    for x in range(-12, 13):  # eaves, seen from the pavilion
        for z in range(-12, 13):
            r = L.rim(x, z)
            if r <= 12.4 and not L.open:
                for h in range(4):
                    if r <= 12.4 - 3 * h:
                        B[x, TOP + 8 + h, z] = L.tile if r > 11.4 - 3 * h or h == 3 else L.post
    return B, way


GRID = 0.25


def blocked(B, y, wide, room=ROOM):
    """Places of the grid where a player this wide would touch a block of this height."""
    out = set()
    far = 0.3 + wide
    for x, z in room:
        if B.get((x, y, z), "light[").startswith((*AIR, "water")):
            continue
        for i in range(math.ceil((x - far) / GRID), math.floor((x + 1 + far) / GRID) + 1):
            for j in range(math.ceil((z - far) / GRID), math.floor((z + 1 + far) / GRID) + 1):
                out.add((i, j))
    return out


def layers(B, wide, room=ROOM):
    """What is in the way during each tick."""
    seen = {y: blocked(B, y, wide, room) for y in range(WATER, TOP)}
    for t in range(1, len(FALL)):
        rows = range(max(WATER, math.floor(FALL[t])), min(TOP, math.floor(FALL[t - 1]) + 2))
        yield set().union(*(seen[y] for y in rows))


def straight(B, room=ROOM):
    """The places of the opening that lead to the water without steering."""
    shut = set().union(*(blocked(B, y, 0, room) for y in range(WATER, TOP)))
    n = round((HOLE + 0.7) / GRID)
    return [(i, j) for i in range(-n + 2, n + 3) for j in range(-n + 2, n + 3) if (i, j) not in shut]


def plug(B, L, k, guide):
    """Something of the scenery in each straight way, where the player of the check is far from it."""
    clear, block = L.wells[k].clear, L.wells[k].plug
    for _ in range(30):
        ways = straight(B, L.room)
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
                if L.rim(x + a, z + b) <= INNER:
                    B[x + a, y, z + b] = block
        if size:
            B[x, y + 1, z] = B[x, y - 1, z] = block
    return False


def cells(L):
    """Where a player must not be: the walls too, but in the first level, chosen without them."""
    return L.room if L.rim is math.hypot and not L.open else L.disc


def passes(B, L, k, way):
    """The player of ``way``, wider than a real one, touches nothing and ends in the water."""
    water, wide = L.wells[k].water, L.wells[k].wide
    for shut, (x1, z1), (x2, z2) in zip(layers(B, wide, cells(L)), way, way[1:]):
        for x, z in ((x1, z1), (x2, z2), ((x1 + x2) / 2, (z1 + z2) / 2)):
            if (round((x + 0.5) / GRID), round((z + 0.5) / GRID)) in shut:
                return False
    return math.hypot(*way[-1]) < water - 0.5


def levels():
    """The levels, in the order of the window: the first one, then those of gouffres.py."""
    from jeux.dropper.gouffres import ABYSSES, FESTIN, FORGE, MANOIR, VOIE

    return PUITS, ABYSSES, FESTIN, FORGE, VOIE, MANOIR


def puits(g):
    """The blocks; fills ``g`` with what the rules need."""
    B, L = {}, levels()[g.get("level", 1) - 1]
    g["checks"] = []
    cx = g["x"]
    for k, (px, pz) in enumerate(PLACES):
        W, way = well(L, k, L.wells[k].seed)
        assert W and passes(W, L, k, way), ("no way down", k)
        assert not straight(W, L.room), ("too easy", k)
        B.update({(x + px, y, z + pz): b for (x, y, z), b in W.items()})
        # on the edge of the opening, facing it
        g["checks"].append((cx + px, TOP + 1, pz + HOLE + 2, 180, TOP - 1))
    T = {}
    lodge(T)
    B.update({c: L.lodge.get(b, b) for c, b in T.items()})
    x, z = PLACES[0]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["shutter"] = (cx + x - HOLE, TOP, z - HOLE, cx + x + HOLE, TOP, z + HOLE)
    around = [(7 * math.cos(i * math.tau / 20), 7 * math.sin(i * math.tau / 20)) for i in range(20)]
    g["starts"] = [
        (cx + x + round(a), TOP + 1, z + round(b), round(math.degrees(math.atan2(a, -b))) % 360)
        for a, b in around
    ]
    g["sign"] = (cx + x + 0.5, TOP + 4.2, z - 6.5)
    g["names"] = [W.name for W in L.wells]
    g["water"] = [WATER] * len(PLACES)
    for a, y, b, _ in g["starts"]:
        assert B.get((a - cx, y - 1, b)) and (a - cx, y, b) not in B, ("bad start", a - cx, b)
    print("puits:", g["map"], len(B), "blocks, seeds", *(W.seed for W in L.wells))
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


if __name__ == "__main__":
    puits(dict(x=0, map="Puits"))
