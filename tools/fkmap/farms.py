"""A farm behind each camp: a pen with a cow spawner and a chicken spawner, for food, leather and arrows."""

import numpy as np

from grid import HALF, cell
from kit import ASH, BLACK, DARK, GLOW, HUNG, RED, SPRUCE, TILE, fence, lane, terrace
from land import BASE, GROUND, PLOT
from scene import Frame, spin
from ways import POSTS

AT = BASE + 34  # distance of the spawners from the centre; the camp ends at least three blocks before the pen
HALFSIDE = 6  # animals appear up to four blocks from the spawner: they stay inside
KINDS = (("cow", -1), ("chicken", 1))


class Farms:
    def __init__(self, ground):
        self.g, self.s = ground, ground.s
        for k in range(5):
            self.farm(k)

    def farm(self, k):
        s, n = self.s, HALFSIDE
        x, z = cell(k, AT, 0)
        f = Frame(s, x, GROUND, z, spin(k, AT, 0, 0, 0))  # its gate looks at the camp
        terrace(self.g, f, n + 1, n + 1, 10)
        wood = POSTS[k]
        for i in range(-n, n + 1):
            for a, b in ((i, -n), (i, n), (-n, i), (n, i)):
                f.put(a, 1, b, *fence(wood))
        for a in (-n, n):
            for b in (-n, n):
                f.put(a, 1, b, *ASH.full)
                f.put(a, 2, b, *GLOW)
        for a in (-1, 0, 1):
            f.put(a, 1, -n, "spruce_fence_gate[facing=north,open=false]")
        for a in (-2, 2):  # the gate, seen from the camp
            for h in (1, 2, 3):
                f.put(a, h, -n, *(BLACK if h == 1 else RED))
        for a in range(-3, 4):
            f.put(a, 4, -n, *RED)
        for a in (-2, 2):
            for b in (-2, 2):
                for h in (1, 2, 3):
                    f.put(a, h, b, *fence(wood))
        for i in range(-2, 3):
            for side in (-2, 2):
                f.put(i, 4, side, *DARK.full)
                f.put(side, 4, i, *DARK.full)
        for a in range(-3, 4):  # a small roof of tiles
            for b in range(-3, 4):
                ring = 3 - max(abs(a), abs(b))
                f.put(a, 5, b, *(TILE.full if ring else TILE.slab()))
                if ring > 1:
                    f.put(a, 6, b, *(TILE.full if ring == 3 else TILE.slab()))
        f.put(0, 7, 0, *BLACK)
        for a, b in ((0, -2), (0, 2)):
            f.put(a, 3, b, *HUNG)
        f.put(0, 1, 0, *SPRUCE.full)
        f.put(0, 2, 0, *GLOW)
        for beast, a in KINDS:
            f.put(a, 1, 0, "spawner")
            s.tile(*f.at(a, 1, 0), kind="spawner", beast=beast)
        lane(self.g, [f.at(0, 0, -n - 1)[::2], cell(k, BASE + PLOT + 2, 0)], 1.2)
        i, j = z + HALF, x + HALF
        own = np.s_[i - n - 1 : i + n + 2, j - n - 1 : j + n + 2]
        self.g.paved[own] = True  # no snow, no plant: the animals only appear on bare grass
        self.g.forest.taken[own] = True


def places():
    return [cell(k, AT, 0) for k in range(5)]
