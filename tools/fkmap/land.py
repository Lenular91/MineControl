"""The island seen from above: outline of the blossom, heights, lake, streams and islets."""

import itertools
import math

import numpy as np

from grid import (
    BAY,
    BU,
    BV,
    HALF,
    PETAL,
    SEA,
    TURN,
    R,
    U,
    V,
    X,
    Z,
    along,
    blur,
    bump,
    cell,
    curve,
    distance,
    fair,
    field,
    sample,
    smooth,
    world,
)
from scene import Frame, spin

GROUND = 69  # highest solid block of the plains
LAKE = 67  # highest block of water in the central lake and its streams
FLOOR = 44  # sea bed at the edge of the map; the endless sea around it has the same

BASE = 300  # distance from the great tree to the middle of each camp
PLOT = 15  # radius of the plot of a camp: 31 blocks on a side
CELLAR = 42  # highest cave under a camp: the teams dig their chest rooms above
PIT = (216, 50)  # the chasm of each petal, in its frame
ISLET = 390  # distance from the centre to the islets, on the bays
ISLET_R = 50
FUJI = 4  # the bay whose islet is the mountain, a little larger and further away
FUJI_R = 58
FUJI_AT = 402
CRATER = 10
HAMLET = 176  # distance of the hamlets, on the bays
RING = 190  # radius of the road that links them
GLADE = (322, 92)  # the monument of each garden, in its frame
GATE = 94  # the clearing before each great gate of the island in the middle
# paths of a petal, in its frame
PATHS = (
    ((276, 0), (267, -16), (271, -36), (300, -45), (330, -37), (351, -15), (372, 0), (406, 0)),
    ((276, 0), (267, 16), (271, 36), (300, 45), (330, 37), (351, 15), (372, 0)),
    ((330, -37), (339, -56), (343, -73)),  # the mine
    ((339, -56), (354, -92), (367, -122), (373, -146)),  # a red bridge
    ((330, 37), (332, 58), (324, 78)),  # the monument
    ((332, 58), (352, 92), (367, 122), (373, 146)),  # the other bridge
    ((234, 0), (239, 20), (233, 33)),  # the chasm
    ((238, 0), (239, -30), (234, -61)),  # the shaft
    ((372, 0), (380, -8), (384, -18)),  # the second one
)
CLIMB = ((372, 0), (372, 6), (374, 0), (370, -4), (358, 0))  # way up from the caves on each islet, in its bay
HILL = (398, 0)  # the shrine of the foxes, on the first islet
KEEP = (401, 0)  # the castle
PAGODA = (396, 0)
LANDING = 388  # where the bridges reach the islets


def petal_half_width(u):
    s = np.clip((u - 318) / 142, -1, 1)
    return 158 * np.sqrt(1 - s * s) * (1 + 0.16 * s)


def outline():
    """True on land, without the islets."""
    warp = 4.2 * fair(17, 11) + 1.6 * fair(6, 12)
    side = 4.2 * fair(17, 13)
    u, v = U + warp, V + side
    petal = np.abs(v) < petal_half_width(u)
    notch = u > 462 - 58 * np.exp(-((V / 26) ** 2))  # the tip of a cherry petal is cleft
    disc = R + 5 * fair(20, 14) < 208
    return (petal & ~notch) | disc


def torii_way():
    """The way of the thousand torii: three straight flights around the hill, along the axes of the world."""
    x, z = cell(0.5, *HILL)
    f = Frame(None, x, 0, z, spin(0.5, *HILL, 0, 0))
    ex, ez = cell(0.5, *CLIMB[0])  # the way up from the caves: the first flight starts beside it
    side = (
        1 if math.dist((ex, ez), f.at(-15, 0, -20)[::2]) < math.dist((ex, ez), f.at(15, 0, -20)[::2]) else -1
    )
    return (
        f,
        side,
        [f.at(a, 0, b)[::2] for a, b in ((-4 * side, -20), (15 * side, -20), (15 * side, -3), (0, -3))],
    )


def mountain_way():
    """The path that winds around the mountain, over its rim and down into the crater."""
    cx, cz = world(FUJI + 0.5, FUJI_AT, 0)
    start = (FUJI + 0.5) * TURN + math.pi / 2  # towards the middle of the map
    out = []
    for i in range(27):
        t = i / 26
        r = 41 - 30.5 * t**0.85
        a = start + 0.5 + t * 7.6
        out.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    for i, r in enumerate((7.5, 4.5)):
        out.append((cx + r * math.cos(a + 0.35 + 0.3 * i), cz + r * math.sin(a + 0.35 + 0.3 * i)))
    return out


def islet_ways():
    """Paths of the islets, in the world: from both bridges to the way up from the caves, then to what stands there."""
    out = []
    for k, (bu, bv) in enumerate(CLIMB):
        reach = 53 if k == FUJI else 46
        line = [
            (LANDING, -reach),
            (LANDING - 9, -30),
            (bu - 7, bv - 12),
            (bu - 9, bv),
            (bu - 7, bv + 12),
            (LANDING - 9, 30),
            (LANDING, reach),
        ]
        out.append([world(k + 0.5, *q) for q in line])
    for k, (u, v) in ((1, KEEP), (3, PAGODA)):
        bu, bv = CLIMB[k]
        for side in (-1, 1):
            out.append(
                [
                    world(k + 0.5, *q)
                    for q in ((bu - 7, bv + 12 * side), (bu + 4, bv + 11 * side), (u - 20, v + 4 * side))
                ]
            )
    _, side, flights = torii_way()
    out.append([world(0.5, CLIMB[0][0] - 9, 0), flights[0]])
    for p, q in itertools.pairwise(flights):
        out.append([p, q])
    climb = mountain_way()
    out.append([world(FUJI + 0.5, CLIMB[FUJI][0] - 7, 12), climb[0], *climb[1:]])
    return out


def islets():
    """Distance inside each islet, 0 outside, and its number."""
    rough = 1 + 0.13 * sample(field(18, 21), X, Z) + 0.05 * sample(field(7, 22), X, Z)
    size = np.where(FUJI == BAY, FUJI_R, ISLET_R)
    return np.maximum(0, size - np.hypot(BU - np.where(FUJI == BAY, FUJI_AT, ISLET), BV) * rough)


class Land:
    def __init__(self):
        main = outline()
        inside = islets()
        self.main, self.islet = main, inside > 0
        self.land = land = main | self.islet
        self.shore = distance(~land)  # on land: how far the sea is
        self.offshore = distance(land)
        self.lake_shape()
        self.top = self.heights(inside)

    def lake_shape(self):
        edge = 3.0 * fair(14, 31)
        self.isle_edge = 46 + 0.6 * edge  # the island of the great tree
        self.lake = (self.isle_edge < R) & (77 + edge > R)
        # one stream by bay, from the lake to the sea
        self.stream_v = 5.0 * np.sin(BU / 17.0) * smooth(BU, 78, 110) * smooth(215 - BU, 0, 40)
        self.stream = (np.abs(BV - self.stream_v) < 2.6) & (BU > 70) & (BU < 214)
        self.water = (self.lake | self.stream) & self.main

    def heights(self, inside):
        d = self.shore
        au = np.abs(V)
        plain = GROUND + 1.5 * fair(26, 41) + 0.7 * fair(9, 42)
        # hills on both sides of a petal, open towards the bridges and the tip
        ridge = bump(d, 27, 15) * smooth(au, 62, 104) * smooth(U, 222, 262)
        ridge *= 0.75 + 0.45 * np.clip(fair(22, 43), -1.2, 1.6)
        opening = np.exp(-(((U - 372) / 15) ** 2))  # where the red bridges land
        hills = 19 * np.maximum(ridge, 0) * (1 - 0.93 * opening)
        # wooded knolls between the camp and the chasm
        for u, v, r, h in ((238, -58, 24, 6), (342, 62, 22, 5), (262, 96, 24, 8), (184, -62, 26, 4)):
            hills = hills + h * np.exp(-(((U - u) ** 2 + (V - v) ** 2) / r**2))
        hills = hills * smooth(np.hypot(U - BASE, V), 40, 60)
        height = plain + hills
        # flat where people build
        for u, v, r, soft in ((BASE, 0, 36, 24), (*PIT, 26, 12), (*GLADE, 13, 9)):
            t = smooth(np.hypot(U - u, V - v), r, r + soft)
            height = GROUND + (height - GROUND) * t
        t = smooth(np.hypot(BU - HAMLET, BV), 40, 56)  # hamlets
        height = GROUND + (height - GROUND) * t
        road = smooth(np.abs(V), 5, 16) + smooth(U, 276, 300) * (1 - smooth(U, 318, 330))
        height = GROUND + (height - GROUND) * np.clip(road, 0, 1)
        self.walk = np.full(height.shape, 99.0, np.float32)
        height = self.paths(height, [[world(0, *q) for q in points] for points in PATHS], (U, V))
        # shores: beaches at the tip of the petals and at the end of the bays, cliffs elsewhere
        beach = np.maximum(
            smooth(U, 375, 410) * smooth(48 - au, 0, 20), smooth(28 - np.abs(BV), 0, 12) * (R < 260)
        )
        slope = SEA - 0.3 + d * 0.42  # level with the water: a swimmer cannot climb a whole block
        cliff = SEA + 1.2 + d * 1.5 + 1.2 * fair(5, 44)
        coast = slope * beach + cliff * (1 - beach)
        height = np.minimum(height, coast)
        self.beach = (beach > 0.35) & (height < SEA + 5.2) & self.main & (d < 24) & (R > 190)
        self.islet_heights(height, inside)
        level = self.paths(np.where(self.islet, height, SEA + 1.0), islet_ways(), (X, Z), 4, 7)
        height = np.where(self.islet, level, height)
        # the lake and its streams
        bank = distance(~self.lake)
        bed = LAKE - 1.2 - np.minimum(bank * 0.55, 8) - 0.6 * fair(7, 45)
        height = np.where(self.lake & self.main, np.minimum(bed, LAKE - 1), height)
        height = np.where(self.stream & self.main & ~self.lake, LAKE - 2, height)
        height = np.where(self.water, height, np.maximum(height, SEA))
        near = distance(self.water)
        height = np.where(
            ~self.water & self.main & (near < 9), np.clip(height, LAKE, LAKE + (near - 1) * 0.6), height
        )
        # the sea bed
        deep = SEA - 2.5 - np.minimum(self.offshore * 0.42, 17) - 1.3 * sample(field(12, 46), X, Z)
        edge = smooth(np.maximum(np.abs(X), np.abs(Z)), 470, 500)
        deep = deep * (1 - edge) + FLOOR * edge
        height = np.round(np.where(self.land, height, np.minimum(deep, SEA - 1))).astype(np.int16)
        return self.climbable(height)

    def climbable(self, height):
        """Raise the hollows that nobody could leave, one block at a time, without placing blocks."""
        dry = self.land & ~self.water
        good = dry & ((self.walk < 1.5) | (np.hypot(U - BASE, V) < 10) | (self.shore < 3))
        front = np.nonzero(good)
        while len(front[0]):
            found = []
            for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                z, x = front[0] + dz, front[1] + dx
                new = dry[z, x] & ~good[z, x] & (height[front] <= height[z, x] + 1)
                good[z[new], x[new]] = True
                found.append((z[new], x[new]))
            front = tuple(np.concatenate(c) for c in zip(*found, strict=True))
            if not len(front[0]):  # what is left lies too low: lift its edge
                level = np.where(good, height, 999)
                near = np.minimum.reduce([np.roll(level, d, axis) for axis in (0, 1) for d in (1, -1)])
                edge = dry & ~good & (near < 999)
                height = np.where(edge, near - 1, height).astype(np.int16)
                good |= edge
                front = np.nonzero(edge)
        return height

    def paths(self, height, ways, axes, soft=5, blend=11):
        """Paths that climb gently: the ground follows them up to ``blend`` blocks away.

        ``axes``: the frame where the ways are drawn."""
        smoothed = blur(height, soft)
        level = np.zeros(height.shape, np.float32)
        walk = np.full(height.shape, 99.0, np.float32)
        for points in ways:
            line = curve([(*q, 0) for q in points], 5 if len(points) > 9 else 14 if len(points) > 2 else 30)
            h = np.array([smoothed[round(z) + HALF, round(x) + HALF] for x, z, _ in line])
            gap = np.array([0, *(np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise(line))])
            for _ in range(400):  # never more than two blocks up for five forward
                old = h.copy()
                for i in range(1, len(h)):
                    step = 0.38 * gap[i]
                    d = h[i] - h[i - 1]
                    if abs(d) > step:
                        m = (abs(d) - step) / 2 * np.sign(d)
                        h[i] -= m
                        h[i - 1] += m
                if len(ways) == len(PATHS):
                    h[0] = old[0]
                if np.abs(h - old).max() < 0.01:
                    break
            # the ways of the gardens are drawn once, in the frame of the first petal
            flat = [(-z, x) for x, z, _ in line] if axes[0] is U else [(x, z) for x, z, _ in line]
            d, e = along([(*q, y) for q, y in zip(flat, h, strict=True)], *axes, reach=14)
            near = d < walk
            level = np.where(near, e, level)
            walk = np.minimum(walk, d)
        self.walk = np.minimum(self.walk, walk)
        t = smooth(walk, 2.6, blend)
        return level * (1 - t) + height * t

    def islet_heights(self, height, inside):
        plateau = np.minimum(SEA - 0.2 + inside * 0.66, 70.0) + 0.5 * sample(field(9, 51), X, Z) * smooth(
            inside, 1, 5
        )
        far = np.hypot(BU - ISLET, BV)
        shape = {
            0: plateau
            + 15 * smooth(33 - np.hypot(BU - HILL[0], BV), 0, 30),  # the hill of the thousand torii
            1: plateau + 7 * smooth(33 - far, 0, 5),  # the castle, on its mound
            2: np.minimum(plateau, SEA + 4.4),  # the harbour
            3: plateau + 5 * smooth(34 - far, 0, 6),  # the great pagoda
        }
        for k, h in shape.items():
            here = (k == BAY) & self.islet
            height[here] = h[here]
        # the mountain: gentle below, steep at the top, then the rim of its crater
        far = np.hypot(BU - FUJI_AT, BV)
        t = np.clip((FUJI_R - far) / (FUJI_R - CRATER), 0, 1)
        peak = (
            SEA
            + 1.5
            + 50 * t**1.75
            + 1.1 * sample(field(6, 52), X, Z) * smooth(t, 0, 0.3) * smooth(far, 8, 14)
        )
        peak = np.where(far < CRATER, SEA + 51.5 - np.minimum((CRATER - far) * 0.9, 4), peak)
        here = (BAY == FUJI) & self.islet
        height[here] = np.minimum(peak, SEA - 0.2 + inside * 1.3)[here]
        for k, (u, v) in enumerate(CLIMB):  # level ground around the ways up
            x, z = cell(k + 0.5, u, v)
            t = smooth(np.hypot(BU - u, BV - v), 9, 17)
            here = (k == BAY) & self.islet & (t < 1)
            flat = round(float(height[z + HALF, x + HALF]))
            height[here] = (flat + (height - flat) * t)[here]


if __name__ == "__main__":
    import sys
    import time

    from PIL import Image

    t = time.time()
    land = Land()
    print("land", round(time.time() - t, 1), "s; dry columns", int(land.land.sum()), "max", land.top.max())
    h = land.top.astype(np.float32)
    shade = np.clip(0.5 + 0.13 * (h - np.roll(h, (1, 1), (0, 1))), 0.2, 1)
    tint = np.array(
        [[70, 110, 190], [190, 60, 50], [70, 150, 60], [215, 180, 60], [140, 90, 190]], np.float32
    )[PETAL]
    tint[R < 208] = (230, 150, 190)
    tint[land.beach] = (235, 220, 160)
    tint[land.islet] = (150, 150, 150)
    tint[land.water] = (60, 120, 200)
    sea = np.stack([30 + (h - 40) * 1.2, 70 + (h - 40) * 3, 130 + (h - 40) * 3], -1)
    rgb = np.where((land.land)[..., None], tint * (0.55 + 0.75 * shade[..., None]), sea)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(sys.argv[1])
