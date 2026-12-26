"""The world being drawn: one number of the palette for each block, and the tools to change it."""

import numpy as np

from blocks import Palette
from grid import HALF, H, N, world

AIR = 0


class Scene:
    def __init__(self):
        self.a = np.zeros((H, N, N), np.uint16)  # [y][z][x]
        self.p = Palette()
        self.tiles = {}  # block entities: (x, y, z) -> description
        self.beasts = []  # animals: (kind, x, y, z)
        self.spots = []  # places made for a lock chest
        self.ramps = []  # spiral ways: (x, z, step, height of the feet)
        self.trails = []  # ways on foot: (name, places of the feet one after the other)

    def put(self, x, y, z, new, was=None):
        x, y, z = int(x), int(y), int(z)
        if 0 <= y < H and -HALF <= x < HALF and -HALF <= z < HALF:
            self.a[y, z + HALF, x + HALF] = new if isinstance(new, (int, np.integer)) else self.p(new, was)

    def get(self, x, y, z):
        return int(self.a[int(y), int(z) + HALF, int(x) + HALF])

    def name(self, x, y, z):
        return self.p.pairs[self.get(x, y, z)][0]

    def free(self, x, y, z):
        return self.get(x, y, z) == AIR

    def paint(self, mask, y, block):
        """Write a block on every column of a mask, at one height or at a height for each column."""
        zz, xx = np.nonzero(mask)
        yy = np.full(zz.shape, y) if np.isscalar(y) else np.asarray(y)[mask].astype(int)
        ok = (yy >= 0) & (yy < H)
        value = block if np.isscalar(block) else np.asarray(block)[mask][ok]
        self.a[yy[ok], zz[ok], xx[ok]] = value

    def top(self, x, z, start=H - 1):
        """Highest block that is not air."""
        column = self.a[: start + 1, int(z) + HALF, int(x) + HALF]
        solid = np.nonzero(column)[0]
        return int(solid[-1]) if len(solid) else -1

    def tile(self, x, y, z, **what):
        self.tiles[int(x), int(y), int(z)] = what


class Frame:
    """Draw a building in its own axes: a to its right, b away from its front, turned by quarter turns."""

    SIDES = ("north", "east", "south", "west")

    def __init__(self, scene, x, y, z, turns=0):
        self.s, self.x, self.y, self.z, self.t = scene, round(x), round(y), round(z), turns % 4

    def at(self, a, h, b):
        for _ in range(self.t):
            a, b = -b, a
        return self.x + a, self.y + h, self.z + b

    def turn(self, state):
        """Rotate the properties of a block."""
        if state is None or "[" not in state or not self.t:
            return state
        name, _, rest = state.partition("[")
        out = []
        sides = {}
        for item in rest.rstrip("]").split(","):
            k, v = item.split("=")
            if k in self.SIDES:
                sides[self.SIDES[(self.SIDES.index(k) + self.t) % 4]] = v
                continue
            if v in self.SIDES:
                v = self.SIDES[(self.SIDES.index(v) + self.t) % 4]
            elif k == "axis" and self.t % 2 and v in "xz":
                v = "z" if v == "x" else "x"
            elif k == "rotation":
                v = str((int(v) + 4 * self.t) % 16)
            elif k == "shape" and self.t % 2 and v in ("north_south", "east_west"):
                v = "east_west" if v == "north_south" else "north_south"
            out.append(f"{k}={v}")
        out += [f"{k}={v}" for k, v in sides.items()]
        return f"{name}[{','.join(out)}]"

    def put(self, a, h, b, new, was=None):
        self.s.put(*self.at(a, h, b), self.turn(new), self.turn(was))

    def get(self, a, h, b):
        return self.s.get(*self.at(a, h, b))

    def fill(self, a0, h0, b0, a1, h1, b1, new, was=None):
        for a in range(min(a0, a1), max(a0, a1) + 1):
            for b in range(min(b0, b1), max(b0, b1) + 1):
                for h in range(min(h0, h1), max(h0, h1) + 1):
                    self.put(a, h, b, new, was)

    def clear(self, a0, h0, b0, a1, h1, b1):
        self.fill(a0, h0, b0, a1, h1, b1, "air")


def towards(x, z):
    """Quarter turns that make the front of a building (its north side) look at the point (x, z)."""
    if abs(x) > abs(z):
        return 1 if x > 0 else 3
    return 2 if z > 0 else 0


def spin(k, u, v, u2, v2):
    """Quarter turns for a building at (u, v) of petal k whose front looks at (u2, v2)."""
    x, z = world(k, u, v)
    x2, z2 = world(k, u2, v2)
    return towards(x2 - x, z2 - z)


def hsh(*k):
    """A steady pseudo-random number between 0 and 1."""
    n = 0
    for i, v in enumerate(k):
        n = (n * 31 + (int(v) + 7919 * (i + 1)) * 2654435761) & 0xFFFFFFFF
        n ^= n >> 13
    n = (n * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 0x1000000


def pick(q, *choices):
    """Choose among (block, share) pairs."""
    total = sum(c[1] for c in choices)
    for block, share in choices:
        q -= share / total
        if q < 0:
            return block
    return choices[-1][0]
