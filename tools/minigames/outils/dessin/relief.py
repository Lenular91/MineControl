"""Elytra race, maps 3 to 6 (gorge.py, neo.py, geant.py, yomi.py): what they share.

A map is told as the places of its rings, (x, y, z, kind) from the middle. The first descent gets its heights here:
a steady slope, for a glider lives on what it loses. The land is then drawn around the way: nothing may stand
in its air.
"""

import math

from outils.dessin.bruit import hsh, noise
from outils.dessin.decor import AROUND, haze
from outils.dessin.plane import angle, curve, polar, tube

EDGE = 226  # radius of a map
TOP = 281  # height of the first ring
FAR = 60  # how far from the way a place still knows it
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
smooth = lambda t: max(0.0, min(1.0, t)) ** 2 * (3 - 2 * max(0.0, min(1.0, t)))
ROUND = lambda r: [
    (a, b)
    for a in range(-math.ceil(r), math.ceil(r) + 1)
    for b in range(-math.ceil(r), math.ceil(r) + 1)
    if a * a + b * b <= r * r
]


def course(places, low, bend=0.8, gold=0.62):
    """The points of plane.py. « low »: the height at which the first climb starts. After « gold » of the descent, every ring pushes."""
    first = next(i for i, p in enumerate(places) if p[3] in (3, 4))
    far = [0.0]
    for a, b in zip(places, places[1 : first + 1]):
        far.append(far[-1] + math.dist(a[::2], b[::2]))
    out = []
    for i, (x, y, z, kind) in enumerate(places):
        if 0 < i <= first:
            t = far[i] / far[first]
            y = round(TOP - (TOP - low) * t**bend)
            kind = 2 if kind == 1 and t > gold and i < first else kind
        out.append((math.degrees(math.atan2(x, -z)) % 360, math.hypot(x, z), y, kind))
    return out


class Sky:
    """The way of a map, and the air that belongs to it."""

    def __init__(self, points):
        self.way, self.at = curve([polar(a, r, y) for a, r, y, _ in points])
        self.clear = tube(self.way, lambda i: 9.0)
        self.wide = tube(self.way, lambda i: 11.0)  # what is built stays farther than what grows
        self.bed = {}  # (x, z): (distance to the way, its height there, how far along)

    def yaw(self, k, n=6):
        return angle(self.way[max(0, k - n)], self.way[min(len(self.way) - 1, k + n)])

    def beside(self, k, far, up=0.0):
        """A place « far » blocks to the left of the way."""
        x, y, z = self.way[k]
        a = math.radians(self.yaw(k))
        return x + far * math.cos(a), y + up, z + far * math.sin(a)

    def beds(self, cut, last=None):
        """For each column: the lowest « cut(height of the way, distance, how far along) » of the places nearby.

        Fills « bed » with the closest place too."""
        low, spots = {}, [(a, b, math.hypot(a, b)) for a, b in ROUND(FAR)]
        for i in range(0, last or len(self.way), 3):
            x, y, z = self.way[i]
            x, z = round(x), round(z)
            for a, b, d in spots:
                c = x + a, z + b
                h = cut(y, d, i)
                if h < low.get(c, 999):
                    low[c] = h
                if d < self.bed.get(c, (999,))[0]:
                    self.bed[c] = (d, y, i)
        return low

    def far(self, x, z):
        return self.bed.get((round(x), round(z)), (FAR, 0, 0))[0]

    def free(self, D, x, y, z, step=1):
        """Whether a drawing may stand there: out of the way."""
        return not any((round(x) + a, round(y) + k, round(z) + b) in self.wide for a, k, b in list(D)[::step])


def shore(x, z, edge=EDGE, s=3):
    """How far inside the edge of the land, which is not quite round."""
    a = math.atan2(z, x)
    return edge * (0.93 + 0.08 * noise(math.cos(a) * 90 + 200, math.sin(a) * 90 + 200, 26, s)) - math.hypot(
        x, z
    )


def skin(top, paint, bottom=60):
    """What can be seen of the land, and no more. paint(x, y, z, depth under the surface, steepness)."""
    B = {}
    for (x, z), y in top.items():
        near = [top.get((x + a, z + b), bottom) for a, b in AROUND]
        for k in range(y, max(min(*near, y - 1), bottom) - 1, -1):
            B[x, k, z] = paint(x, k, z, y - k, y - min(near))
    return B


def bore(B, inside, wall, thick=2, keep=lambda c: True):
    """Empties a cave and lines it with rock. wall(cell); keep: where the rock may appear out of the land."""
    for x, y, z in inside:
        for a, k, b in SIDES:
            for n in range(1, thick + 1):
                c = x + a * n, y + k * n, z + b * n
                if c not in inside and (c in B or keep(c)):
                    B[c] = wall(c)
    for c in inside:
        B.pop(c, None)


def mist(B, y, edge=EDGE, s=0, tall=16):
    """Banks of mist all around the land."""
    for i in range(84):
        a, far = i * 360 / 84 + 5 * hsh(i, 1, s + 381), edge - 8 + 6 * hsh(i, 2, s + 381)
        x, _, z = map(round, polar(a, far, 0))
        long = min(11 + round(6 * hsh(i, 3, s + 381)), 235 - abs(x))
        wide = min(6 + round(4 * hsh(i, 4, s + 381)), 235 - abs(z))
        if long > 3 and wide > 3:
            haze(B, x, y + round(tall * hsh(i, 5, s + 381)), z, long, wide, i)


def bridge(B, top, sky, k, down, deck, rail, lantern, sag=-4):
    """From one side of the way to the other, well under it. Returns whether both sides hold it."""
    x, y, z = sky.way[k]
    a = math.radians(sky.yaw(k))
    ux, uz = math.cos(a), math.sin(a)
    y = math.floor(y) - down
    ends = []
    for s in (-1, 1):
        spot = lambda d: (round(x + s * d * ux), round(z + s * d * uz))
        far = next((d for d in range(7, 46) if top.get(spot(d), 0) >= y), None)
        if far is None:
            return False
        ends.append(s * (far + 1))
    a, b = ends
    for i in range(int((b - a) * 2) + 1):
        d = a + i / 2
        t = (d - a) / (b - a)
        low = round(sag * 4 * t * (1 - t))
        for w in range(-6, 7):
            p = w / 2
            c = round(x + d * ux - p * uz), y + low, round(z + d * uz + p * ux)
            if c in sky.clear:
                continue
            if abs(p) <= 1.6:
                B[c] = deck if i // 2 % 3 else "dark_oak_planks"
            elif abs(p) <= 2.5:
                B[c] = "stripped_dark_oak_wood"
                B[c[0], c[1] + 1, c[2]] = rail
                if i % 16 == 8:
                    B[c[0], c[1] + 2, c[2]] = lantern
    return True


def lanterns(B, sky, count, s, colours, low, high, keep=lambda x, z: True):
    """Paper lanterns that float in the air, away from the way."""
    put = 0
    for i in range(count):
        a, far = 360 * hsh(i, 1, s), 30 + 180 * math.sqrt(hsh(i, 2, s))
        x, y, z = map(round, polar(a, far, low + (high - low) * hsh(i, 3, s)))
        cells = [(x + p, y + k, z + q) for p in (0, 1) for k in (0, 1, 2) for q in (0, 1)]
        if not keep(x, z) or any(c in B or c in sky.wide for c in cells):
            continue
        put += 1
        for c in cells:
            B[c] = "ochre_froglight" if c[1] == y else colours[i % len(colours)]
    return put
