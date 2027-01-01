"""What the tracks of the boat race share: a loop of ice around a closed curve, its gates, its curbs.

A track is flat, since a boat cannot climb, and drawn around (0, 0). Everything is placed from its line, by
the number of blocks from the start of the curve. It may also leave the line: a shortcut (``ways``) or a lake
where one drives as one likes (``pool``). ``check`` stops the build when something stands in the way, or when
a boat could leave the ice for anything but a fall, which sends it back to the last gate.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, post, waiting_room
from outils.dessin.maisons import holds
from outils.dessin.pagoda import RED

Y = 84  # the ice; a boat floats one block above
HALF = 5.5  # from the line to the edge of the ice
LAPS = 3
START, SOUTH = 18, 74  # the first gate, on the southern straight, which goes to the west
GATES = 11  # of a lap, the line included
ROOM = (2, Y + 8, 90)
ICE = ("packed_ice", "blue_ice", "ice")
LEAVE = ("light[", "pink_petals")
AROUND = ((1, 0), (-1, 0), (0, 1), (0, -1))
SIGHT = 24  # how far from the line a cell still knows it
within = lambda i, span: span[0] <= i <= span[1]


def spline(points, loop=True):
    """One place for each block along the smooth curve through these points."""
    n, fine = len(points), []
    at = (lambda i: points[i % n]) if loop else (lambda i: points[min(max(i, 0), n - 1)])
    for i in range(n if loop else n - 1):
        a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
        for s in range(200):
            t = s / 200
            fine.append(
                tuple(
                    0.5
                    * (
                        2 * b[k]
                        + (c[k] - a[k]) * t
                        + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t
                        + (3 * b[k] - 3 * c[k] + d[k] - a[k]) * t**3
                    )
                    for k in (0, 1)
                )
            )
    out, left = [fine[0]], 1.0
    for p, q in zip(fine, [*fine[1:], fine[0]] if loop else fine[1:]):
        long = math.dist(p, q)
        while long >= left:
            p = tuple(p[k] + (q[k] - p[k]) * left / long for k in (0, 1))
            out.append(p)
            long, left = long - left, 1.0
        left -= long
    return out


def nearest(way):
    """For each cell of the map: how far the line is, and the number of its nearest point."""
    out = {}
    for i, (x, z) in enumerate(way):
        for a in range(math.floor(x) - SIGHT, math.floor(x) + SIGHT + 1):
            for b in range(math.floor(z) - SIGHT, math.floor(z) + SIGHT + 1):
                d = math.hypot(a - x, b - z)
                if d < out.get((a, b), (99, 0))[0]:
                    out[a, b] = (d, i)
    return out


class Track:
    """``bare``: stretches without a curb. ``plain``: others where no gate may stand. ``boosts``: strips of blue
    ice, twice as fast. ``ways``: (points, half its width, has it curbs), beside the line. ``pool``: free cells."""

    def __init__(self, line, *, bare=(), plain=(), boosts=(), ways=(), pool=frozenset(), gates=GATES):
        self.way = spline(line)
        self.long, self.count = len(self.way), gates
        self.near = nearest(self.way)
        self.bare, self.plain, self.boosts = bare, plain, boosts
        self.ice = {c for c, (d, _) in self.near.items() if d <= HALF}
        self.main = frozenset(self.ice)
        self.edge = {c: d - HALF for c, (d, _) in self.near.items()}  # blocks from the ice
        self.open = {c for c, (_, i) in self.near.items() if any(within(i, s) for s in bare)}
        for points, half, curbs in ways:
            for c, (d, _) in nearest(spline(points, loop=False)).items():
                if d <= half:
                    self.ice.add(c)
                if d - half < self.edge.get(c, 99):
                    self.edge[c] = d - half
                    (self.open.discard if curbs else self.open.add)(c)
        if pool:
            self.ice |= pool
            rim = [c for c in pool if any((c[0] + a, c[1] + b) not in pool for a, b in AROUND)]
            for x, z in rim:
                for a in range(-14, 15):
                    for b in range(-14, 15):
                        c, d = (x + a, z + b), math.hypot(a, b)
                        if c not in pool and d < self.edge.get(c, 99):
                            self.edge[c] = d
            self.edge.update(dict.fromkeys(pool, 0.0))
            wide = [
                i
                for side in (-1, 1)
                for i, x, z in self.along((0, self.long - 1), 1, HALF + 2, side)
                if (x, z) in pool
            ]
            self.plain = (*plain, (min(wide) - 6, max(wide) + 6))  # one would pass beside a gate

    def heading(self, i):
        a, b = self.way[(i - 3) % self.long], self.way[(i + 3) % self.long]
        return (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)

    def far(self, x, z):
        """Blocks from the ice, less than one under a boat."""
        return self.edge.get((x, z), 99)

    def index(self, x, z):
        return self.near.get((x, z), (99, 0))[1]

    def gates(self):
        """(x, z, along) of each gate, where the track is nearly straight on; the first is the line."""
        first = min(range(self.long), key=lambda i: math.dist(self.way[i], (START, SOUTH)))
        out = [first]
        for k in range(1, self.count):
            around = [(first + round(k * self.long / self.count) + e) % self.long for e in range(-22, 23)]
            plain = [
                i for i in around if not any(within(i, (a - 6, b + 6)) for a, b in (*self.bare, *self.plain))
            ]
            out.append(
                min(plain, key=lambda i: min(map(abs, self.heading(i))) + 0.004 * abs(plain.index(i) - 22))
            )
        return out

    def turns(self, i):
        """Is there a bend here?"""
        h, g = self.heading(i), self.heading((i + 12) % self.long)
        return abs(h[0] * g[1] - h[1] * g[0]) > 0.35

    def along(self, span, step, off, side):
        """Places beside the track."""
        for i in range(span[0], span[1] + 1, step):
            i %= self.long
            (x, z), (a, b) = self.way[i], self.heading(i)
            yield i, round(x - b * off * side), round(z + a * off * side)

    def box(self, i):
        """The cells to cross at a gate: the whole width of the ice, and seven blocks along."""
        (x, z), (a, b) = self.way[i], self.heading(i)
        x, z = math.floor(x), math.floor(z)
        p, q = (3, 8) if abs(a) > abs(b) else (8, 3)
        return x - p, z - q, x + p, z + q

    # ------------------------------------------------------------------ drawing
    def pave(self, B, floor, curb):
        """floor(x, z, i, kind): kind is « ice », « fast » or « arrow »; curb(x, z, i): (at the ice, above it)."""
        for x, z in self.ice:
            d, i = self.near.get((x, z), (99, 0))
            fast = (x, z) in self.main and any(within(i, s) for s in self.boosts) and d <= 2.6
            # arrows: dark ice that points where to go
            kind = "ice" if not fast else "arrow" if (i + round(d)) % 6 < 3 else "fast"
            B[x, Y, z] = floor(x, z, i, kind)
        for (x, z), d in self.edge.items():
            if (x, z) not in self.ice and d <= 1.5 and (x, z) not in self.open:
                B[x, Y, z], B[x, Y + 1, z] = curb(x, z, self.index(x, z))

    def line(self, B, posts=True):
        """The start: a chequered line of ice, and the largest torii of the map."""
        x = START
        for z in range(SOUTH - 6, SOUTH + 7):
            if (x, z) in self.ice:
                for a in (0, 1):
                    B[x - a, Y, z] = "blue_ice" if (z + a) % 2 else "packed_ice"
        gate(B, x, Y + 1, SOUTH, 8, 12, 1)
        for s in (-1, 1) if posts else ():
            for k in range(4):
                post(B, x + 6 + 5 * k, SOUTH + 8 * s, Y)

    def over(self, high=8):
        """What must stay free: above the ice, and the room above the first straight, with what it looks at."""
        out = {(x, Y + k, z) for x, z in self.ice for k in range(1, high)}
        return out | {
            (ROOM[0] + a, ROOM[1] + k, ROOM[2] + c)
            for a in range(-12, 13)
            for c in range(-12, 10)
            for k in range(-1, 12)
        }

    def check(self, B, spots):
        for x, z in self.ice:
            assert B[x, Y, z] in ICE, (x, z, B[x, Y, z])
            for k in range(1, 5):
                b = B.get((x, Y + k, z), "light[")
                assert b.startswith(LEAVE), ("in the way", x, Y + k, z, b)
            for a, b in AROUND:
                c = (x + a, z + b)
                if c not in self.ice and (c[0], Y + 1, c[1]) not in B:
                    below = [B.get((c[0], Y - k, c[1]), "") for k in range(3)]
                    assert below in (["", "", ""], ["", "", "water"]), ("a hole in the curb", c, below)
        for i in spots:
            a, b = self.heading(i)
            assert min(abs(a), abs(b)) < 0.4, ("a gate askew", i, a, b)
        for k, i in enumerate(spots):  # a box only touches its own part of the track
            x1, z1, x2, z2 = self.box(i)
            for c in self.ice:
                if x1 <= c[0] <= x2 and z1 <= c[1] <= z2:
                    n = self.near[c][1]
                    assert min((n - i) % self.long, (i - n) % self.long) < 16, ("two parts in a gate", k, c)
        holds({c: b for c, b in B.items() if not b.startswith("bamboo[") and "trapdoor" not in b})

    def finish(self, B, g, spots, legs=True):
        """The room where one waits, the checks, and what the rules need (bateaux.py). Returns the blocks."""
        seats = waiting_room(B, *ROOM, g["glass"])
        for a in (-8, 8) if legs else ():
            for c in (-4, 4):
                for y in range(Y + 1, ROOM[1]):
                    B[ROOM[0] + a, y, ROOM[2] + c] = B.get((ROOM[0] + a, y, ROOM[2] + c), RED)
        for x, z in self.ice:
            for k in range(1, 5):
                if B.get((x, Y + k, z), "").startswith("pink_petals"):
                    del B[x, Y + k, z]
        self.check(B, spots)
        cx = g["x"]
        g["laps"] = LAPS
        g["wait"] = (cx + seats[3][0], seats[3][1], seats[3][2])
        g["look"] = (180, 20)
        lanes = (-4, -1, 1, 4)
        g["starts"] = [(cx + START + 6 + 4 * r, Y + 1, SOUTH + a) for r in range(5) for a in lanes]
        wall = lambda x: (cx + x, Y + 1, SOUTH - 5, cx + x, Y + 3, SOUTH + 5)
        g["shutter"], g["behind"] = wall(START + 3), wall(START + 26)
        g["sign"] = (cx + START - 1.5, Y + 4.4, SOUTH - 8.5)
        g["checks"] = []
        for i in spots:
            (x, z), (a, b) = self.way[i], self.heading(i)
            yaw = round(math.degrees(math.atan2(-a, b)))
            g["checks"].append((cx + math.floor(x), Y + 1, math.floor(z), yaw, Y - 1))
        g["boxes"] = [(cx + x1, z1, cx + x2, z2) for x1, z1, x2, z2 in map(self.box, spots)]
        ways = [tuple(map(round, self.way[i])) for i in spots]
        print(g["map"] + ":", len(B), "blocks,", self.long, "a lap, gates at", ways)
        return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def far_edge(cells):
    """How many blocks each cell is from the void, up to 12."""
    out, rim = {}, {c for c in cells if any((c[0] + a, c[1] + b) not in cells for a, b in AROUND)}
    k = 0
    while rim and k < 12:
        out.update(dict.fromkeys(rim, k))
        rim = {
            (x + a, z + b)
            for x, z in rim
            for a, b in AROUND
            if (x + a, z + b) in cells and (x + a, z + b) not in out
        }
        k += 1
    return {c: out.get(c, 12) for c in cells}


def soil(B, cells, top, rock, under="dirt"):
    """The ground of an isle: top(x, z) at the level of the ice, three layers of soil, then rock."""
    for (x, z), e in far_edge(cells).items():
        # nobody sees its underside: flat, it is a few large boxes
        low = Y - 5 - (int(e * 0.55 + 3 * noise(x + 50, z + 50, 7, 403)) if e < 6 else 6)
        for y in range(low, Y + 1):
            B[x, y, z] = (
                top(x, z) if y == Y else under if y > Y - 3 else pick(hsh(x + y * 3, z - y, 405), *rock)
            )


def disc_of(radius, seed, rough=7):
    """The cells of a round isle with a ragged edge; the room where one waits is always on it."""
    out = set()
    for x in range(-98, 99):
        for z in range(-98, 99):
            corner = math.hypot(max(0, abs(x) - 58), max(0, abs(z) - 58))  # a square whose corners are round
            room = max(abs(x - ROOM[0]) - 13, abs(z - 88) - 9) <= 0
            if room or corner < radius - 58 + rough * (noise(x + 200, z + 200, 9, seed) - 0.5):
                out.add((x, z))
    return out


def sites(track, B, cells, seed, r, taken, gap=1, off=2.5, most=999, where=lambda x, z: True):
    """Free places for something that is ``r`` blocks wide on each side; those given are kept in ``taken``."""
    spots = sorted(((x, z) for x, z in cells if (x + z) % 2 == 0), key=lambda c: hsh(*c, seed))
    ring = sorted({(a, b) for a in (-r, -r // 2, 0, r // 2, r) for b in (-r, -r // 2, 0, r // 2, r)})
    for x, z in spots:
        if most <= 0:
            return
        if (
            where(x, z)
            and all(track.far(x + a, z + b) > off for a, b in ring)
            and all((x + a, z + b) in cells and (x + a, Y + 1, z + b) not in B for a, b in ring)
            and all(math.dist((x, z), (p, q)) > r + s + gap for p, q, s in taken)
        ):
            taken.append((x, z, r))
            most -= 1
            yield x, z


def moved(D, x, y, z, change=lambda b: b):
    return {(a + x, b + y, c + z): change(k) for (a, b, c), k in D.items()}


def lay(B, D, away=frozenset(), over=False):
    """Puts a drawing down, but where something must stay free or, unless ``over``, already stands."""
    for c, b in D.items():
        if c not in away and (over or c not in B):
            B[c] = b
