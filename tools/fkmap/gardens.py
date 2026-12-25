"""The surface of the five gardens: roads, camps, lanterns, forests."""

import math

import numpy as np

from grid import BU, BV, HALF, N, R, U, V, cell, fair, shifted, smooth, speck
from ground import FUJIYAMA, ICHO, MOMIJI, SAKURA, TAKE, YUKI
from hamlets import SITES
from hollows import spread
from kit import COBBLE, GLOW, RED, TEAM, TILE, fence, stone_lantern
from land import BASE, GATE, GLADE, GROUND, HAMLET, PIT, PLOT, RING
from scene import AIR, hsh
from trees import Forest
from ways import AROUND, POSTS, WELLS

SPECIES = {  # trees of each garden: along the road, in the woods, alone in the meadows
    YUKI: (("sapin", "pin"), ("sapin_grand", "sapin", "sapin_petit", "sapin_grand", "pin"), ("pin", "sapin_petit")),
    MOMIJI: (("erable", "erable_feu"), ("erable", "erable_feu", "erable_grand", "erable_ambre", "chene_noir"), ("erable_grand", "erable_feu")),
    TAKE: (("bambou", "bambou"), ("bambou_grand", "bambou", "jungle", "bambou_grand", "bambou"), ("jungle", "saule")),
    ICHO: (("ginkgo", "ginkgo_petit"), ("ginkgo", "ginkgo_grand", "ginkgo_petit", "bouleau", "ginkgo"), ("ginkgo_grand", "ginkgo")),
    FUJIYAMA: (("glycine", "glycine_rose"), ("glycine", "glycine_grande", "glycine_rose", "chene_noir", "glycine"), ("glycine_grande", "glycine_rose")),
    SAKURA: (("sakura", "sakura_grand"), ("sakura", "sakura_petit", "sakura_grand", "chene", "sakura"), ("sakura_grand", "sakura")),
}  # fmt: skip


class Gardens:
    def __init__(self, ground):
        self.g, self.s, self.p = ground, ground.s, ground.p
        self.land = ground.land
        self.top = ground.top
        self.forest = ground.forest = Forest(ground)
        self.paving()
        for k in range(5):
            self.camp(k)
        self.lanterns()
        self.reserve()
        self.avenues()
        self.woods()

    # ------------------------------------------------------------------------------- roads
    def paving(self):
        s, p, land = self.s, self.p, self.land
        a = s.a
        edge = 0.55 * fair(3, 301)
        road = (np.abs(V) < 2.6 + edge) & (U > 79) & (U < 279)
        ring = (np.abs(R - RING) < 2.4 + edge) & ~land.water
        small = (land.walk < 1.75 + edge) & (U > 200)
        self.road = (road | ring | small) & land.land & ~land.water & ~self.g.pit_mask
        self.g.paved |= self.road
        zz, xx = np.nonzero(self.road)
        yy = self.top[zz, xx]
        ok = (a[yy, zz, xx] != AIR) & (a[yy + 1, zz, xx] == AIR)
        zz, xx, yy = zz[ok], xx[ok], yy[ok]
        q = speck(302)[zz, xx]
        big = (road | ring)[zz, xx]
        kinds = [p("dirt_path", "gravel"), p("gravel"), p("coarse_dirt"), p("cobblestone"), p("andesite")]
        a[yy, zz, xx] = np.select(
            [q < np.where(big, 0.42, 0.5), q < 0.66, q < np.where(big, 0.76, 0.88), q < 0.88],
            kinds[:4],
            kinds[4],
        )
        # half steps where the road climbs
        slab = p(*COBBLE.slab())
        up = np.zeros((N, N), bool)
        for dz, dx in AROUND:
            up |= (
                self.road & shifted(self.road, dz, dx, False) & (shifted(self.top, dz, dx, 0) == self.top + 1)
            )
        up &= a[np.minimum(self.top + 1, a.shape[0] - 1), np.arange(N)[:, None], np.arange(N)[None, :]] == AIR
        s.paint(up, self.top + 1, slab)
        self.half = up

    def lanterns(self):
        """Stone lanterns along the great roads, on one side then the other."""
        for k in range(5):
            for i, u in enumerate(range(92, 276, 13)):
                if abs(u - RING) < 5:
                    continue
                wide = 6.6 if u < 110 else 4.4  # nothing in the clearing before the gate
                v = wide if i % 2 else -wide
                self.lantern(*cell(k, u, v))
            for i, b in enumerate(range(-54, 55, 12)):
                r = RING + (4.3 if i % 2 else -4.3)
                t = b / RING
                if abs(b) > 9:
                    self.lantern(*cell(k + 0.5, r * math.cos(t), r * math.sin(t)))
            for side in (-1, 1):  # around the camp
                for u, v in ((271, 21), (281, 46.5), (318, 46.5), (345, 29), (362, 14)):
                    self.lantern(*cell(k, u, v * side), post=POSTS[k])

    def lantern(self, x, z, post=None):
        y = int(self.top[z + HALF, x + HALF])
        if self.land.water[z + HALF, x + HALF] or not self.s.free(x, y + 1, z):
            return
        if post:
            for h in (1, 2):
                self.s.put(x, y + h, z, *fence(post))
            self.s.put(x, y + 3, z, *GLOW)
        else:
            stone_lantern(self.s, x, y, z)

    # -------------------------------------------------------------------------------- camps
    def camp(self, k):
        """A bare, flat square with a kerb, the crest of the garden in its middle, and nothing else."""
        s, p = self.s, self.p
        cx, cz = cell(k, BASE, 0)
        grass = p("grass_block[snowy=false]", "grass_block")
        for x in range(cx - PLOT, cx + PLOT + 1):
            for z in range(cz - PLOT, cz + PLOT + 1):
                edge = max(abs(x - cx), abs(z - cz)) == PLOT
                s.put(x, GROUND, z, "polished_andesite" if edge else grass)
                for y in range(GROUND + 1, GROUND + 5):
                    s.put(x, y, z, "air")
                self.half[z + HALF, x + HALF] = False
        wool = TEAM[k] + "_wool"
        for a in range(-3, 4):  # a cherry blossom drawn on the ground
            for b in range(-3, 4):
                r = math.hypot(a, b)
                petal = math.cos(5 * (math.atan2(a, -b))) * 0.8 + 2.5
                if r < petal:
                    s.put(cx + a, GROUND, cz + b, "white_terracotta" if r < 0.8 else wool)
        # four red posts mark the corners from afar, outside the plot
        for a in (-1, 1):
            for b in (-1, 1):
                x, z = cx + a * (PLOT + 4), cz + b * (PLOT + 4)
                y = int(self.top[z + HALF, x + HALF])
                s.put(x, y + 1, z, "polished_andesite")
                for h in (2, 3, 4):
                    s.put(x, y + h, z, *RED)
                s.put(x, y + 5, z, "ochre_froglight", "glowstone")
                s.put(x, y + 6, z, *TILE.slab())
        s.camps = [*getattr(s, "camps", []), (TEAM[k], cx, cz)]

    # ------------------------------------------------------------------------------- forests
    def reserve(self):
        """Where no tree may stand, the same for the five gardens."""
        keep = self.forest.keep
        land = self.land
        keep(~land.land | land.water)
        near = self.road.copy()
        for _ in range(3):
            for dz, dx in AROUND:
                near |= shifted(near, dz, dx, False)
        keep(near)
        keep(np.hypot(U - BASE, V) < 39)
        keep(np.hypot(U - PIT[0], V - PIT[1]) < 27)
        keep(np.hypot(U - PIT[0], V - PIT[1] - 36) < 12)
        keep(np.hypot(U - GLADE[0], V - GLADE[1]) < 18)
        keep(np.hypot(U - 343, V + 80) < 11)
        for u, v in WELLS:
            keep(np.hypot(U - u, V - v) < 7)
        keep(np.hypot(BU - HAMLET, BV) < 38)
        for u, v, r in SITES.values():
            keep(np.hypot(BU - u, BV - v) < r + 4)
        keep((np.abs(np.abs(V) - 150) < 9) & (np.abs(U - 373) < 9))
        keep(land.islet)
        keep(R < 90)
        keep(np.hypot(U - GATE, V) < 17)
        keep(land.beach)

    def grow(self, spots):
        """Plant the same trees in every garden: (u, v, role, number); a place refused once is refused five times."""
        f = self.forest
        done = 0
        for u, v, role, n, seed in spots:
            cells = [cell(k, u, v) for k in range(5)]
            if any(f.taken[z + HALF, x + HALF] for x, z in cells):
                continue
            for k, (x, z) in enumerate(cells):
                kinds = SPECIES[SAKURA if u < 206 else k][role]
                f.plant(kinds[n % len(kinds)], x, z, seed=seed)
                r = 3 if role == 1 else 4
                f.taken[z + HALF - r : z + HALF + r + 1, x + HALF - r : x + HALF + r + 1] = True
            done += 1
        return done

    def avenues(self):
        """Rows of trees on both sides of the roads that lead to the camps."""
        spots = []
        for i, u in enumerate((98, 111, 124, 137, 150, 163, 176, 207, 220, 248, 261)):
            for side in (-1, 1):
                if u in (207, 220) and side == 1:
                    continue  # the chasm
                spots.append((u, side * 9.5, 0, i % 2, i % 3))
        self.grow(spots)

    def woods(self):
        d = self.land.shore
        rows = []
        for u, v, q in spread(9, 311, 1.0):
            x, z = cell(0, u, v)
            if not (0 <= x + HALF < N and 0 <= z + HALF < N):
                continue
            shore, au = d[z + HALF, x + HALF], abs(v)
            if u > 206:
                hill = float(smooth(np.float32(au), 58, 84) * smooth(np.float32(u), 214, 240))
                dense = 0.92 * hill + 0.16 * (1 - hill)
                if (
                    math.hypot(u - 238, v + 58) < 26
                    or math.hypot(u - 342, v - 62) < 22
                    or math.hypot(u - 262, v - 96) < 24
                ):
                    dense = 0.85
                if shore < 6:
                    dense *= 0.35
                role = 1 if dense > 0.5 else 2
            else:
                dense, role = 0.3, 1
            if hsh(int(u * 3), int(v * 3), 312) < dense:
                rows.append((u, v, role, int(5 * q), int(4 * hsh(int(u), int(v), 313))))
        n = self.grow(rows)
        print("trees in each garden", n, flush=True)
