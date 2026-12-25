"""What grows, falls or walks on the ground: snow, petals, dead leaves, flowers, sea grass, stones, animals.

Nothing here gives an advantage to a garden: no food, and the animals are the same everywhere."""

import math

import numpy as np

from caves import PIT_R
from grid import HALF, SEA, N, R, U, V, X, Z, cell, fair, field, rank_of, sample, speck
from ground import FUJIYAMA, ICHO, MOMIJI, SAKURA, TAKE, YUKI
from hollows import spread
from kit import mix
from land import BASE, LAKE, PIT
from scene import AIR, hsh
from ways import AROUND

GREEN = ("grass_block", "moss_block", "podzol", "dirt", "coarse_dirt", "rooted_dirt", "mycelium")
# plants of the meadows: (block, 1.8 block or None, share); the last share is bare ground
MEADOW = {
    YUKI: [("fern", None, 3), ("grass", None, 4), ("dead_bush", None, 0.5), (None, None, 60)],
    MOMIJI: [("grass", None, 20), ("fern", None, 7), ("poppy", None, 1.6), ("orange_tulip", None, 2), ("red_tulip", None, 1.6), (None, None, 60)],
    TAKE: [("grass", None, 18), ("fern", None, 16), ("moss_carpet", "green_carpet", 2.4), ("blue_orchid", None, 0.8), (None, None, 56)],
    ICHO: [("grass", None, 24), ("dandelion", None, 4), ("oxeye_daisy", None, 1.4), ("orange_tulip", None, 1), (None, None, 60)],
    FUJIYAMA: [("grass", None, 18), ("allium", None, 5), ("azure_bluet", None, 2), ("blue_orchid", None, 1.6), (None, None, 60)],
    SAKURA: [("grass", None, 20), ("pink_tulip", None, 2.4), ("white_tulip", None, 1.4), ("oxeye_daisy", None, 1), ("azure_bluet", None, 0.8), (None, None, 60)],
}  # fmt: skip
TALL = {  # plants of two blocks
    MOMIJI: ("large_fern", "rose_bush"), TAKE: ("large_fern", "large_fern"), ICHO: ("sunflower", "tall_grass"),
    FUJIYAMA: ("lilac", "tall_grass"), SAKURA: ("peony", "tall_grass"),
}  # fmt: skip
PETALS = [("pink_petals[flower_amount=4,facing=north]", "pink_carpet"), ("pink_petals[flower_amount=3,facing=east]", "air"),
          ("pink_petals[flower_amount=2,facing=south]", "pink_carpet"), ("pink_petals[flower_amount=4,facing=west]", "pink_tulip")]  # fmt: skip
FALLEN = {  # under the trees: what falls from them, and how much of it
    "cherry_leaves": (PETALS, 0.5),
    "red_wool": ([("red_carpet", None), ("orange_carpet", None), ("red_carpet", None)], 0.2),
    "orange_wool": ([("orange_carpet", None), ("red_carpet", None), ("yellow_carpet", None)], 0.2),
    "yellow_wool": ([("yellow_carpet", None), ("yellow_carpet", None), ("orange_carpet", None)], 0.24),
    "purple_wool": ([("purple_carpet", None), ("magenta_carpet", None)], 0.13),
    "magenta_wool": ([("magenta_carpet", None), ("purple_carpet", None)], 0.13),
}
HERDS = (("sheep", 4), ("cow", 4), ("pig", 4), ("chicken", 5), ("rabbit", 3))  # in the meadows of each garden


class Cover:
    def __init__(self, ground):
        self.g, self.s, self.p = ground, ground.s, ground.p
        self.land, self.top = ground.land, ground.top
        self.clear = np.maximum(np.abs(U - BASE), np.abs(V)) < 26  # the camps stay bare
        self.stones()
        self.canopy = self.roofs()
        self.falling()
        self.meadows()
        self.snow()
        self.water()
        self.creepers()
        self.herds()

    # ------------------------------------------------------------------------------- helpers
    def names(self):
        return np.array([n.split("[")[0] for n, _ in self.p.pairs])

    def soil(self, names=GREEN):
        """Columns whose ground is bare soil, with room for a plant above."""
        a = self.s.a
        zz, xx = np.mgrid[0:N, 0:N]
        y = np.clip(self.top, 1, a.shape[0] - 3)
        good = np.isin(self.names(), names)
        return (
            good[a[y, zz, xx]] & (a[y + 1, zz, xx] == AIR) & ~self.g.paved & self.land.land & ~self.land.water
        )

    def put(self, mask, block, above=1):
        self.s.paint(mask, self.top + above, block)

    def roofs(self):
        """For each column, the first leaves above the ground within twenty blocks (number of the block, 0 if none)."""
        a = self.s.a
        zz, xx = np.mgrid[0:N, 0:N]
        kind = np.zeros((N, N), np.uint16)
        for d in range(3, 22):
            b = a[np.minimum(self.top + d, a.shape[0] - 1), zz, xx]
            kind = np.where((kind == 0) & (b != 0), b, kind)
        return kind

    # --------------------------------------------------------------------------------- stones
    def stones(self):
        """Boulders and bushes: the same places in the five gardens."""
        s, taken = self.s, self.g.forest.taken
        for u, v, q in spread(17, 701, 0.62):
            cells = [cell(k, u, v) for k in range(5)]
            i, j = cells[0][1] + HALF, cells[0][0] + HALF
            if not (8 < i < N - 8 and 8 < j < N - 8):
                continue
            if any(
                taken[z + HALF, x + HALF]
                or self.g.paved[z + HALF, x + HALF]
                or self.clear[z + HALF, x + HALF]
                for x, z in cells
            ):
                continue
            for k, (x, z) in enumerate(cells):
                y = int(self.top[z + HALF, x + HALF])
                if not s.free(x, y + 1, z) or s.name(x, y, z).split("[")[0] not in GREEN + ("snow_block",):
                    continue
                self.boulder(x, y, z, q) if q < 0.45 else self.bush(k if u > 206 else SAKURA, x, y, z, q)

    def boulder(self, x, y, z, q):
        s, r = self.s, 1.1 + 2.6 * q
        for a in range(-3, 4):
            for b in range(-3, 4):
                for h in range(-1, 4):
                    d = math.sqrt(a * a + b * b * 1.3 + (h * 1.35) ** 2) + 0.7 * hsh(x + a, y + h, z + b, 702)
                    if d < r + 0.4 and (s.free(x + a, y + 1 + h, z + b) or h < 0):
                        s.put(
                            x + a,
                            y + 1 + h,
                            z + b,
                            *mix(
                                hsh(x + a, h, z + b, 703),
                                (("stone", None), 3),
                                (("andesite", None), 2),
                                (("mossy_cobblestone", None), 2),
                                (("cobblestone", None), 1),
                            ),
                        )

    def bush(self, g, x, y, z, q):
        s = self.s
        leaf = {
            YUKI: ("spruce_leaves[persistent=true]", None), MOMIJI: ("orange_wool", None), TAKE: ("jungle_leaves[persistent=true]", None),
            ICHO: ("birch_leaves[persistent=true]", None), FUJIYAMA: ("flowering_azalea_leaves[persistent=true]", "magenta_wool"),
            SAKURA: ("cherry_leaves[persistent=true]", "pink_wool"),
        }[g]  # fmt: skip
        r = 1 + (q > 0.7)
        for a in range(-2, 3):
            for b in range(-2, 3):
                for h in (1, 2):
                    if math.hypot(a, b) + (h - 1) * 1.1 < r + 0.5 * hsh(x + a, h, z + b, 704) and s.free(
                        x + a, y + h, z + b
                    ):
                        s.put(
                            x + a,
                            y + h,
                            z + b,
                            *(
                                leaf
                                if hsh(a, h, b, x) < 0.7
                                else ("oak_leaves[persistent=true]", None)
                                if g != YUKI
                                else leaf
                            ),
                        )

    # ------------------------------------------------------------------------ petals and leaves
    def falling(self):
        """The ground under a tree wears its colours."""
        names = self.names()
        q, hue = speck(711), speck(712)
        soil = self.soil() & ~self.clear
        above = names[self.canopy]
        for leaf, (kinds, share) in FALLEN.items():
            here = soil & (above == leaf)
            near = here.copy()
            for _ in range(3):  # the wind carries some of it further
                for dz, dx in AROUND:
                    near |= np.roll(here, (dz * 2, dx * 2), (0, 1))
            near &= soil & ~here
            lot = (here & (q < share)) | (near & (q < share * 0.3))
            if lot.any():
                numbers = np.array([self.p(*b) for b in kinds], np.uint16)
                self.put(lot, numbers[(hue * len(numbers)).astype(int)])
                soil &= ~lot

    def meadows(self):
        """Grass and flowers, in patches."""
        q = speck(721)
        patch = rank_of(sample(field(7, 722), X, Z))
        kind = rank_of(sample(field(9, 723), X, Z)) * 0.6 + 0.4 * speck(724)
        kind = rank_of(kind)
        soil = self.soil(GREEN[:5]) & ~self.clear
        for g, plants in MEADOW.items():
            total = sum(c[2] for c in plants)
            grown = 1 - plants[-1][2] / total
            here = soil & (self.g.garden == g) & (q < grown * (0.35 + 1.3 * patch))
            numbers = np.array([self.p(*c[:2]) for c in plants[:-1]], np.uint16)
            limits = np.cumsum([c[2] for c in plants[:-1]]) / sum(c[2] for c in plants[:-1])
            self.put(here, numbers[np.minimum(np.searchsorted(limits, kind), len(numbers) - 1)])
            if g in TALL:
                free = soil & (self.g.garden == g) & ~here & (speck(725) < 0.012 + 0.03 * (patch > 0.8))
                for n, name in enumerate(TALL[g]):
                    lot = free & ((speck(726) < 0.5) == (n == 0))
                    self.put(lot, self.p(f"{name}[half=lower]"))
                    self.put(lot, self.p(f"{name}[half=upper]"), 2)

    # ---------------------------------------------------------------------------------- snow
    def snow(self):
        """Yuki under the snow: drifts on the ground, caps on the trees and on the roofs."""
        s, p, a = self.s, self.p, self.s.a
        names = self.names()
        here = (self.g.garden == YUKI) & self.land.main & ~self.land.water & (R > 200) & ~self.g.pit_mask
        here &= np.maximum(np.abs(U - BASE), np.abs(V)) > 24
        top = a.shape[0] - 1 - (a[::-1] != 0).argmax(0)
        zz, xx = np.mgrid[0:N, 0:N]
        block = names[a[top, zz, xx]]
        ends = (
            "_leaves",
            "_wood",
            "_log",
            "_planks",
            "_tiles",
            "_bricks",
            "_block",
            "prismarine",
            "_ice",
            "dirt",
            "stone",
            "andesite",
            "podzol",
        )
        full = np.array([n.endswith(ends) and "slab" not in n and "stairs" not in n for n in names])[
            a[top, zz, xx]
        ] | (block == "podzol")
        depth = 1.6 + 1.5 * fair(6, 731) + 0.8 * (speck(732) - 0.5)
        depth = np.where(self.g.paved, depth - 2.2, depth)
        depth = np.where(top > self.top + 1, np.clip(depth, 0, 2.4), depth)
        layers = np.clip(np.round(depth), 0, 5).astype(int)
        beach = self.land.beach
        numbers = np.array([0] + [p(f"snow[layers={n}]") for n in range(1, 6)], np.uint16)
        lot = here & full & (layers > 0) & ~beach
        s.paint(lot, top + 1, numbers[layers])

    # ----------------------------------------------------------------------------------- water
    def water(self):
        """Sea grass and kelp under the sea, lily pads on the lake."""
        a, p, land = self.s.a, self.p, self.land
        q, h = speck(741), speck(742)
        bed = self.top
        patch = fair(11, 743)
        sea = ~land.land & (R < 505)
        zz, xx = np.mgrid[0:N, 0:N]
        water = p("water")
        wet = (a[bed, zz, xx] != water) & (a[bed + 1, zz, xx] == water) & (a[bed + 2, zz, xx] == water)
        lawn = (sea | land.lake) & wet & (q < 0.13 + 0.16 * (patch > 0.4)) & (patch > -0.7)
        self.put(lawn, p("seagrass", "water"))
        kelp = sea & wet & ~lawn & (patch > 1.0) & (q > 0.9) & (bed < SEA - 6) & (R > 215)
        tall = np.minimum(3 + (h * 11).astype(int), SEA - 2 - bed)
        for d in range(1, 15):
            here = kelp & (d <= tall)
            here &= a[np.minimum(bed + d, a.shape[0] - 1), zz, xx] == water
            self.put(here & (d < tall), p("kelp_plant", "water"), d)
            self.put(here & (d == tall), p("kelp[age=25]", "water"), d)
        # lily pads near the banks of the lake
        near = land.lake & (np.abs((R - 62) / 15.0) > 0.62) & (speck(744) < 0.12) & (fair(5, 745) > 0.3)
        near &= (a[LAKE] == water) & (a[LAKE + 1] == AIR)
        a[LAKE + 1][near] = p("lily_pad")

    # ----------------------------------------------------------------------------------- vines
    def creepers(self):
        """Vines hang on the walls of the chasms."""
        s = self.s
        hard = (
            "stone",
            "andesite",
            "diorite",
            "granite",
            "cobblestone",
            "mossy_cobblestone",
            "dirt",
            "coarse_dirt",
        )
        for k in range(5):
            cx, cz = cell(k, *PIT)
            for i in range(-PIT_R - 3, PIT_R + 4):
                for j in range(-PIT_R - 3, PIT_R + 4):
                    x, z = cx + i, cz + j
                    r = math.hypot(i, j)
                    if not PIT_R - 3 < r < PIT_R + 2.5 or hsh(x, z, 751) > 0.2:
                        continue
                    y = 66 - int(24 * hsh(x, z, 752))
                    side = next(
                        (
                            n
                            for n, (dz, dx) in zip(("south", "north", "east", "west"), AROUND, strict=True)
                            if s.name(x + dx, y, z + dz) in hard
                        ),
                        None,
                    )
                    if side is None:
                        continue
                    dz, dx = dict(zip(("south", "north", "east", "west"), AROUND, strict=True))[side]
                    for h in range(y, y - 4 - int(11 * hsh(x, z, 753)), -1):
                        if not s.free(x, h, z) or s.name(x + dx, h, z + dz) not in hard:
                            break
                        s.put(x, h, z, f"vine[{side}=true]")

    # --------------------------------------------------------------------------------- animals
    def herds(self):
        """The same animals at the same places in the five gardens."""
        s = self.s
        spots = []
        for u, v, q in sorted(spread(15, 761, 1.0), key=lambda c: hsh(int(c[0] * 7), int(c[1] * 7), 762)):
            if not 215 < u < 400:
                continue
            cells = [cell(k, u, v) for k in range(5)]
            if any(
                self.g.forest.taken[z + HALF, x + HALF]
                or self.clear[z + HALF, x + HALF]
                or self.land.shore[z + HALF, x + HALF] < 9
                for x, z in cells
            ):
                continue
            feet = [(x, int(self.top[z + HALF, x + HALF]) + 1, z) for x, z in cells]
            if all(
                s.free(x, y + 1, z) and s.name(x, y - 1, z).split("[")[0] in GREEN + ("snow_block",)
                for x, y, z in feet
            ):
                spots.append(feet)
        wanted = [kind for kind, n in HERDS for _ in range(n)]
        if len(spots) * 2 < len(wanted):
            raise ValueError(f"only {len(spots)} meadows for {len(wanted)} animals")
        for i, kind in enumerate(wanted):
            for x, y, z in spots[(i * 7) % len(spots) if len(spots) >= len(wanted) else i % len(spots)]:
                s.beasts.append((kind, x, y, z))
