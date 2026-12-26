"""The caves: one huge cavern under each garden, a lava hall under its tip, and what links them all.

A layer is a floor and a ceiling for each column. Floors never rise by more than one block at a time,
so everything can be walked: players cannot place blocks outside their camp.
"""

import math

import numpy as np

from grid import BAY, BU, BV, N, R, U, V, along, curve, fair, gentle, smooth
from land import FUJI, FUJI_AT, GROUND, ISLET, PIT

PIT_R = 19  # the chasm
RAMP_IN = 13.6  # its spiral ramp goes from this radius to the wall
DEEP = 17  # floor of the great caverns
POOL = 17  # highest water of the pool under the chasm and of the cavern lakes
LAVA = 10
UPPER = 44  # floor of the mines
HEART = 52  # radius of the cavern under the great tree
RAMP_FROM = math.radians(-45)
RAMP_DROP = GROUND - DEEP
RAMP_TURN = math.radians(372)
# from the hall of the mine down to the lava hall, that it enters above its floor
DESCENT = (
    (280, -84, 44),
    (300, -66, 34.5),
    (320, -55, 26.5),
    (336, -45, 20),
    (346, -34, 14.5),
    (350, -29, 12.5),
)


def dome(t):
    t = np.clip(t, 0, 1)
    return np.sqrt(1 - (1 - t) ** 2)


class Layer:
    def __init__(self):
        self.inside = np.full((N, N), -99.0, np.float32)
        self.weight = np.zeros((N, N), np.float32)
        self.sum = np.zeros((N, N), np.float32)
        self.roof = np.zeros((N, N), np.float32)

    def add(self, s, floor, height, wide):
        w = np.clip(s + 1.5, 0, 14) ** 2
        self.weight += w
        self.sum += w * floor
        self.inside = np.maximum(self.inside, s)
        self.roof = np.maximum(self.roof, np.where(s > 0, floor + 1 + height * dome(s / wide), 0))

    def tunnel(self, points, radius, height, a=U, b=V, wide=None, rough=1.0):
        line = curve(points)
        d, level = along(line, a, b, radius + 10)
        s = radius + rough * WALL - d
        self.add(np.where(d < radius + 6, s, -99), level, height, wide or radius)

    def close(self):
        self.floor = np.where(self.weight > 0, self.sum / np.maximum(self.weight, 1e-6), 0)


WALL = 1.3 * fair(6, 71) + 0.6 * fair(3, 72)
VAULT = 0.8 * fair(7, 83) + 0.6 * fair(3, 84)
ROUGH = 5.0 * np.clip(fair(13, 73), -1.3, 1.6) + 2.0 * np.clip(fair(5, 74), -1.5, 1.5)


# in the frame of a petal
PILLARS = ((176, -44, 5.5), (203, -2, 4.5), (166, 22, 6.0), (231, -40, 4.0), (180, 66, 5.0), (150, -14, 4.0))
CAVERN = ((194, -14, 44, 50), (206, 44, 36, 34), (172, 34, 30, 40), (214, -56, 28, 30), (164, -36, 26, 30))
HALL = ((372, 4, 32, 46), (362, -34, 24, 26), (366, 36, 22, 24))  # lava, under the tip


def ellipses(shapes, a=U, b=V):
    """Smooth union, as a distance inside."""
    total = np.zeros((N, N), np.float32)
    for u, v, ru, rv in shapes:
        s = (1 - np.hypot((a - u) / ru, (b - v) / rv)) * min(ru, rv)
        total += np.exp(np.clip(s / 5.0, -20, 20))
    return 5.0 * np.log(np.maximum(total, 1e-9))


class Caves:
    def __init__(self, land):
        self.land = land
        self.deep = self.lower()
        self.up = self.upper()
        self.carve()

    # ------------------------------------------------------------- deep level
    def lower(self):
        la = Layer()
        # the great cavern of each garden, around the chasm
        s = ellipses(CAVERN) + ROUGH
        for u, v, r in PILLARS:
            d = np.hypot(U - u, V - v) - r - 0.5 * WALL
            s = np.minimum(s, np.where(d < 9, d * 2.2, 99))
        s = np.where((U > 120) & (U < 262), s, -99)
        self.great = s > 0
        ground = DEEP + 1.4 + 1.5 * fair(15, 75) + 0.012 * (np.hypot(U - 200, V)) * 1.0
        self.lakes = np.hypot((U - 188) / 1.25, V + 26) + 2.0 * fair(8, 76)
        ground = ground - 5.5 * smooth(15 - self.lakes, 0, 7)
        pool = np.hypot(U - PIT[0], V - PIT[1] - 5)
        t = smooth(pool, 9, 14)
        ground = ground * t + (DEEP - 4.2) * (1 - t)
        la.add(s, ground, 17, 20)  # not too high: other storeys lie above
        # the lava hall
        s = ellipses(HALL) + ROUGH * 0.8
        s = np.where((U > 335) & (U < 425), s, -99)
        self.lava = np.hypot(U - 374, V - 2) + 2.2 * fair(8, 77)
        ground = LAVA + 3.2 + 1.3 * fair(13, 78) + 0.05 * self.lava
        ring = smooth(self.lava, 7.5, 10) * smooth(25 - self.lava, 0, 5)  # an island in the middle
        ground = ground - 6.5 * ring
        bridge, _ = along([(374, 2, 0), (352, -12, 0), (344, -20, 0)], U, V)
        ground = np.where(bridge < 1.9, LAVA + 1.6, ground)
        la.add(s, ground, 22, 20)
        # around the camp, never under it
        la.tunnel([(236, 62, 18.5), (262, 74, 18), (300, 77, 16), (336, 68, 14.5), (358, 44, 13.5)], 7, 10)
        la.tunnel([(240, -58, 18.5), (262, -72, 18), (300, -76, 17), (330, -64, 15), (352, -40, 13.5)], 7, 10)
        # towards the great tree
        la.tunnel([(158, 0, 18.5), (128, 5, 18), (96, -4, 17), (66, 2, 16.5), (40, 0, 16.5)], 7, 10)
        # the ring: from a garden to the next, under the hamlets, and out to the islets
        la.tunnel(
            [
                (226, -66, 18.5),
                (212, -44, 18),
                (204, -22, 17),
                (202, 0, 16.5),
                (204, 22, 17),
                (212, 44, 18),
                (226, 66, 18.5),
            ],
            6.8,
            10,
            BU,
            BV,
        )
        far = np.where(FUJI == BAY, FUJI_AT, ISLET)
        la.tunnel([(202, 0, 16.5), (250, -7, 15), (300, 6, 14), (345, 0, 14), (372, 0, 15)], 6, 9, BU, BV)
        s = 20 + 0.6 * ROUGH - np.hypot(BU - far, BV)
        la.add(np.where(s > -20, s, -99), 15.5 + 0.8 * fair(9, 79), 15, 11)
        s = 11 + 0.4 * ROUGH - np.hypot(BU - 202, BV)
        la.add(np.where(s > -20, s, -99), 16.5 + 0 * U, 12, 8)
        # under the roots of the great tree
        s = HEART + 0.9 * ROUGH - R
        self.heart = 2.0 * fair(8, 80)
        moat = smooth(R + self.heart, 15, 18.5) * smooth(38 - R - self.heart, 0, 4)
        ways = np.abs(V) < 3.2
        ground = 16.5 + 0.9 * fair(11, 81) - np.where(ways, 0, 6.0 * moat)
        la.add(np.where(s > -20, s, -99), ground, 33, 26)
        la.close()
        return la

    # ------------------------------------------------------------ upper level
    def upper(self):
        la = Layer()
        # the mine: a ramp from the hill, a hall, a stone bridge across the cavern, a ramp to the lava hall
        self.mouth = (340, -98)
        la.tunnel(
            [(343, -80, 70.5), (338, -90, 66.5), (322, -99, 58.5), (302, -99, 49.5), (288, -95, 44.5)],
            3.6,
            5.5,
            rough=0.5,
        )
        s = 18 + 0.7 * ROUGH - np.hypot(U - 276, (V + 92) * 1.05)
        la.add(np.where(s > -20, s, -99), UPPER + 0.4 + 0.6 * fair(9, 82), 13.5, 12)
        la.tunnel([(272, -84, 44), (252, -72, 44), (236, -62, 44)], 5.4, 8)
        self.span_line = curve(
            [(236, -62, 44), (212, -40, 44), (190, -12, 44.5), (184, 22, 44.5), (190, 50, 44), (198, 65, 43)]
        )
        d, level = along(self.span_line, U, V)
        self.span = np.where(d < 2.9 + 0.5 * WALL, level, 0)
        self.span_d = d
        la.add(np.where(d < 9, 4.2 + 0.6 * WALL - d, -99), level, 7, 4.2)
        la.tunnel(DESCENT, 5.6, 8.5)
        la.close()
        return la

    # ---------------------------------------------------------------- opening
    def carve(self):
        top = self.land.top.astype(np.float32)
        wet = (~self.land.land) | self.land.water
        roof = top.copy()
        for _ in range(4):  # what stands above, four columns around
            m = roof
            for axis in (0, 1):
                for d in (1, -1):
                    m = np.minimum(m, np.roll(roof, d, axis))
            roof = m
        roof = roof - np.where(wet, 7, 7)
        self.pit = np.hypot(U - PIT[0], V - PIT[1])
        self.floor, self.ceil, self.open2 = [], [], []
        for la, clamp in ((self.deep, True), (self.up, False)):
            c = (
                np.minimum(la.roof, roof)
                if clamp
                else np.where(la.floor > 52, la.roof, np.minimum(la.roof, roof))
            )
            f = np.round(la.floor)
            tall = np.clip((c - f - 9) / 9, 0, 1)  # high vaults are rough, tunnels stay regular
            c = np.floor(c - tall * np.clip(1.6 + 2.2 * VAULT, 0, 7))
            ok = (la.inside > 0) & (c - f >= 4)
            f = gentle(np.where(ok, f, 1e9), 1, 80, ok)
            self.floor.append(np.where(ok, f, 999).astype(np.int16))
            self.ceil.append(np.where(ok, c, -1).astype(np.int16))
            self.open2.append(ok)
        # the lava hall would take away the floor of the gallery that comes down to it: a ramp goes on
        (low, high), both = self.floor, self.open2[0] & self.open2[1]
        self.floor[1] = high = np.where(both, np.maximum(low, high), high)
        self.ramp = np.where(both & (low < high) & (high < self.ceil[0]), high, 0)
        self.ramp_d, _ = along(curve(DESCENT), U, V)


if __name__ == "__main__":
    import sys
    import time

    from PIL import Image

    from land import Land

    t = time.time()
    land = Land()
    caves = Caves(land)
    print(round(time.time() - t, 1), "s")
    for i, name in enumerate(("deep", "upper")):
        f, c, ok = caves.floor[i], caves.ceil[i], caves.open2[i]
        print(
            name,
            "columns",
            int(ok.sum()),
            "volume",
            int((c - f - 1)[ok].sum()),
            "height",
            int((c - f)[ok].max()),
        )
        img = np.zeros((N, N, 3), np.float32)
        img[...] = 30
        img[land.land] = 55
        g = (c - f).astype(np.float32)
        img[ok] = np.stack([60 + g * 5, 60 + (f - 8) * 8, 200 - g * 3], -1)[ok]
        if i == 0:
            w = ok & (f < POOL) & (caves.floor[0] >= LAVA + 1)
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(f"{sys.argv[1]}/cave_{name}.png")
