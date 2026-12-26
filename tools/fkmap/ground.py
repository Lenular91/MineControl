"""From the plans to blocks: soil, rock, water, then the caves and what makes them easy to walk."""

import numpy as np

from caves import DEEP, LAVA, PIT_R, POOL
from grid import BAY, BU, BV, PETAL, SEA, N, R, U, V, X, Z, fair, field, sample, speck, volume
from grid import rank_of as rank
from land import FUJI, FUJI_AT, ISLET, LAKE
from scene import AIR
from wild import Wild, around

YUKI, MOMIJI, TAKE, ICHO, FUJIYAMA, SAKURA = range(6)  # the five gardens, then the middle
CAVE_TOP = 86

# garden: (floor, wall, ceiling) of its cavern, as (block, 1.8 block or None, share)
SKIN = {
    YUKI: (
        [("snow_block", None, 5), ("packed_ice", None, 1.4), ("stone", None, 2.2), ("blue_ice", "packed_ice", 0.5)],
        [("stone", None, 5), ("packed_ice", None, 2.2), ("blue_ice", "light_blue_terracotta", 0.8), ("diorite", None, 1.5), ("calcite", "quartz_block", 0.6)],
        [("stone", None, 5), ("packed_ice", None, 2.4), ("blue_ice", "light_blue_stained_glass", 0.9), ("snow_block", None, 1)],
    ),
    MOMIJI: (
        [("stone", None, 3), ("granite", None, 2.4), ("coarse_dirt", None, 1.6), ("red_terracotta", None, 1.1), ("packed_mud", "orange_terracotta", 1)],
        [("stone", None, 4), ("granite", None, 2.4), ("red_terracotta", None, 1.3), ("terracotta", None, 1.2), ("magma_block", "netherrack", 0.35)],
        [("stone", None, 5), ("granite", None, 2), ("red_terracotta", None, 1), ("nether_wart_block", "red_terracotta", 0.5)],
    ),
    TAKE: (
        [("moss_block", "grass_block", 5), ("rooted_dirt", "podzol", 1.5), ("stone", None, 1.6), ("mossy_cobblestone", None, 1.2)],
        [("stone", None, 4), ("moss_block", "green_terracotta", 2.4), ("mossy_cobblestone", None, 1.6), ("tuff", "andesite", 1)],
        [("stone", None, 4), ("moss_block", "green_terracotta", 2.6), ("rooted_dirt", "coarse_dirt", 1)],
    ),
    ICHO: (
        [("stone", None, 2.4), ("sandstone", None, 2.2), ("yellow_terracotta", None, 1.4), ("sand", None, 1.2), ("honeycomb_block", "yellow_terracotta", 0.7)],
        [("stone", None, 4), ("sandstone", None, 1.8), ("yellow_terracotta", None, 1.5), ("honeycomb_block", "orange_terracotta", 0.9), ("ochre_froglight", "glowstone", 0.1)],
        [("stone", None, 5), ("yellow_terracotta", None, 1.4), ("honeycomb_block", "orange_terracotta", 1), ("ochre_froglight", "glowstone", 0.12)],
    ),
    FUJIYAMA: (
        [("stone", None, 3), ("tuff", "andesite", 1.6), ("purple_terracotta", None, 1.2), ("calcite", "diorite", 1), ("amethyst_block", "magenta_terracotta", 0.9)],
        [("stone", None, 4), ("amethyst_block", "purple_terracotta", 1.9), ("calcite", "diorite", 0.9), ("smooth_basalt", "blue_terracotta", 0.9)],
        [("stone", None, 4.4), ("amethyst_block", "purple_stained_glass", 1.6), ("smooth_basalt", "purple_terracotta", 1.2)],
    ),
    SAKURA: (
        [("stone", None, 3), ("moss_block", "grass_block", 2), ("andesite", None, 1.6), ("rooted_dirt", "podzol", 1.4)],
        [("stone", None, 5), ("andesite", None, 2), ("pink_terracotta", None, 0.8), ("mossy_cobblestone", None, 1.2)],
        [("stone", None, 5), ("rooted_dirt", "coarse_dirt", 1.6), ("pink_terracotta", None, 0.7), ("moss_block", "green_terracotta", 0.9)],
    ),
}  # fmt: skip
LAVA_SKIN = (
    [("stone", None, 3), ("blackstone", "black_terracotta", 0.7), ("smooth_basalt", "cyan_terracotta", 1.4), ("andesite", None, 1.6), ("magma_block", "netherrack", 0.5)],
    [("stone", None, 4), ("smooth_basalt", "cyan_terracotta", 1.3), ("andesite", None, 1.4), ("blackstone", "black_terracotta", 0.4), ("magma_block", "netherrack", 0.35)],
    [("stone", None, 5), ("smooth_basalt", "cyan_terracotta", 1.2), ("andesite", None, 1)],
)  # fmt: skip


def shares(p, choices):
    """Palette numbers and upper limits of a choice drawn from values between 0 and 1."""
    total = sum(c[2] for c in choices)
    ids = np.array([p(c[0], c[1]) for c in choices], np.uint16)
    return ids, np.cumsum([c[2] / total for c in choices])[:-1]


def choose(p, choices, q):
    ids, limits = shares(p, choices)
    return ids[np.searchsorted(limits, q, side="right")]


class Ground:
    def __init__(self, scene, land, caves):
        self.s, self.land, self.caves = scene, land, caves
        self.p = scene.p
        self.paved = np.zeros((N, N), bool)  # roads and paths: nothing grows there
        self.gardens()
        self.fill()
        self.open_caves()
        self.dress_caves()

    def gardens(self):
        edge = 206 + 13 * fair(15, 101) + 4 * fair(5, 102)
        self.garden = np.where(edge < R, PETAL, SAKURA)
        far = np.where(FUJI == BAY, FUJI_AT, ISLET)
        self.on_islet = self.land.islet
        # an islet belongs to both neighbours: green like the middle
        self.garden = np.where(self.on_islet, SAKURA, self.garden)
        self.islet_far = np.hypot(BU - far, BV)

    # ------------------------------------------------------------------ relief
    def fill(self):
        s, p, land = self.s, self.p, self.land
        a, top = s.a, land.top.astype(np.int16)
        blob = rank(volume(5, 111))
        grain = speck(112, (128, 128, 128))
        stone = shares(
            p, [("stone", None, 84), ("andesite", None, 6), ("diorite", None, 4), ("granite", None, 6)]
        )
        dirt, bedrock, water = p("dirt"), p("bedrock"), p("water")
        tile = np.arange(N) % 128
        soil = 3 + (speck(113) < 0.5)
        beach = land.beach | (~land.land & (top > SEA - 7))
        rocky = self.steep(top)
        mountain = self.on_islet & (FUJI == BAY)
        for y in range(top.max() + 1):
            noise = blob[y % 128][np.ix_(tile, tile)] * 0.9 + 0.1 * grain[(y * 7) % 128][np.ix_(tile, tile)]
            rock = stone[0][np.searchsorted(stone[1], noise, side="right")]
            depth = top - y
            layer = np.where(depth < 0, 0, rock)
            soft = (depth >= 1) & (depth <= soil) & land.land & ~rocky & ~mountain
            layer = np.where(soft, np.where(beach, p("sand") if y > 3 else rock, dirt), layer)
            layer = np.where((depth > soil) & (depth < soil + 3) & beach, p("sandstone"), layer)
            wet = (depth < 0) & (((y <= SEA) & ~land.land) | ((y <= LAKE) & land.water))
            layer = np.where(wet, water, layer)
            a[y] = layer
        for y in range(top.max() + 1, SEA + 1):
            a[y] = np.where(~land.land, water, 0)
        a[0] = bedrock
        self.turf(top, rocky, mountain, beach)

    def steep(self, top):
        """Where the ground falls away: bare rock instead of soil."""
        t = top.astype(np.float32)
        drop = np.zeros_like(t)
        for axis in (0, 1):
            for d in (1, -1):
                drop = np.maximum(drop, t - np.roll(t, d, axis))
        return (drop >= 3) & self.land.land

    def turf(self, top, rocky, mountain, beach):
        p, land = self.p, self.land
        q = rank(sample(field(6, 121), X, Z)) * 0.75 + 0.25 * speck(122)
        q = rank(q)
        cover = {
            YUKI: [("grass_block[snowy=true]", "grass_block", 7), ("snow_block", None, 2.6), ("podzol[snowy=true]", "podzol", 0.6)],
            MOMIJI: [("grass_block[snowy=false]", "grass_block", 7), ("podzol[snowy=false]", "podzol", 2), ("coarse_dirt", None, 0.9)],
            TAKE: [("grass_block[snowy=false]", "grass_block", 6), ("moss_block", "grass_block", 3), ("podzol[snowy=false]", "podzol", 0.9)],
            ICHO: [("grass_block[snowy=false]", "grass_block", 8), ("coarse_dirt", None, 1), ("rooted_dirt", "podzol", 0.7)],
            FUJIYAMA: [("grass_block[snowy=false]", "grass_block", 8), ("moss_block", "grass_block", 1.4), ("mycelium[snowy=false]", "mycelium", 0.7)],
            SAKURA: [("grass_block[snowy=false]", "grass_block", 8.4), ("moss_block", "grass_block", 1.6)],
        }  # fmt: skip
        turf = np.zeros((N, N), np.uint16)
        for g, choices in cover.items():
            turf = np.where(self.garden == g, choose(p, choices, q), turf)
        flat = np.hypot(U - 300, V) < 34  # camps start alike, whatever their garden
        turf = np.where(
            flat,
            np.where(
                self.garden == YUKI,
                p("grass_block[snowy=true]", "grass_block"),
                p("grass_block[snowy=false]", "grass_block"),
            ),
            turf,
        )
        turf = np.where(beach, np.where(q < 0.86, p("sand"), p("gravel")), turf)
        cliff = [
            ("stone", None, 5),
            ("andesite", None, 2),
            ("cobblestone", None, 1),
            ("mossy_cobblestone", None, 0.8),
        ]
        turf = np.where(rocky & ~beach & (speck(123) < 0.62), choose(p, cliff, q), turf)
        # the mountain: ash, bare rock, then snow
        h = top + 5 * sample(field(5, 124), X, Z)
        ash = [
            ("stone", None, 3),
            ("andesite", None, 3),
            ("tuff", "andesite", 2),
            ("smooth_basalt", "blue_terracotta", 1.2),
            ("coarse_dirt", None, 1),
        ]
        turf = np.where(mountain & (h > 76), choose(p, ash, q), turf)
        turf = np.where(mountain & (h > 91), p("snow_block"), turf)
        bed = [("sand", None, 5), ("gravel", None, 2.4), ("clay", None, 1.4), ("stone", None, 0.7)]
        turf = np.where(~land.land, choose(p, bed, q), turf)
        lake = [
            ("clay", None, 2),
            ("sand", None, 2.4),
            ("gravel", None, 2),
            ("mossy_cobblestone", None, 0.8),
            ("prismarine", None, 0.5),
        ]
        turf = np.where(land.water, choose(p, lake, q), turf)
        self.s.paint(np.ones((N, N), bool), top, turf)
        self.top = top.copy()

    # ------------------------------------------------------------------- caves
    def open_caves(self):
        """Empty the caves. ``self.open`` remembers every block taken away."""
        a, c, p = self.s.a, self.caves, self.p
        self.open = np.zeros((CAVE_TOP, N, N), bool)
        (f0, f1), (c0, c1), (o0, o1) = c.floor, c.ceil, c.open2
        pit = c.pit + 0.9 * fair(5, 131)
        self.pit_mask = pit < PIT_R
        water, lava = p("water"), p("lava")
        tile = np.arange(N) % 128
        bumps = rank(volume(2.2, 132) + 0.5 * volume(1.2, 133))
        firm = (np.maximum(np.abs(U - 300), np.abs(V)) > 26) & (np.hypot(U - 374, V - 2) > 34)
        low = np.where(o0, f0, 999)  # niches start above the floor next to them
        for axis in (0, 1):
            for d in (1, -1):
                low = np.minimum(low, np.roll(np.where(o0, f0, 999), d, axis))
        low = np.where(low > 900, 20, low)
        low = np.where(
            (low < POOL + 2) & (U > 120) & (U < 262) & (R > 100), POOL + 1, low
        )  # none under water
        pond = self.ponds(f0 < POOL, f0 < DEEP - 2)
        wild = Wild(self.land, c).open
        self.wild = np.zeros_like(self.open)
        for y in range(3, CAVE_TOP):
            hole = (o0 & (f0 < y) & (y < c0)) | (o1 & (f1 < y) & (y < c1))
            hole |= self.pit_mask & (y > DEEP + 1) & (y <= self.top + 6)
            hole &= y <= self.top + 6
            if y < len(wild):
                self.wild[y] = wild[y] & ~hole
                hole |= wild[y]
            shut = around(self.wild[y], 3)  # smooth walls there
            if 8 < y < 60:  # the walls are not straight: niches, one or two blocks deep
                rough = bumps[y % 128][np.ix_(tile, tile)]
                for limit in (0.52, 0.74):
                    side = np.zeros((N, N), bool)
                    for axis in (0, 1):
                        for d in (1, -1):
                            side |= np.roll(hole, d, axis)
                    hole = hole | (side & (rough > limit) & firm & ~shut & (y < self.top - 6) & (y > low))
            self.open[y] = hole
            layer = a[y]
            layer[hole & (layer != water)] = AIR
            if y <= POOL:
                layer[hole & pond] = water
            if y <= LAVA + 1:
                layer[hole & (y <= LAVA + 1) & (np.hypot(U - 374, V - 2) < 60)] = lava
            if y <= 15:
                layer[hole & (R < 60)] = water
        # the stone bridge that crosses the cavern at mid-height
        span = np.round(c.span).astype(int)
        for d in range(4):
            here = (
                (c.span > 0)
                & (c.span_d < 2.9 - 0.55 * d)
                & self.open[np.clip(span - d, 0, CAVE_TOP - 1), np.arange(N)[:, None], np.arange(N)[None, :]]
            )
            here &= ~self.pit_mask
            self.s.paint(here, span - d, p("andesite") if d else p("stone"))
            zz, xx = np.nonzero(here)
            self.open[(span - d)[zz, xx], zz, xx] = False
        # the ramp of the mine in the lava hall, wider at its foot
        for y in range(LAVA, int(c.ramp.max()) + 1):
            depth = c.ramp - y
            here = (depth >= 0) & (c.ramp_d < 2.7 + 0.4 * depth) & self.open[y]
            a[y][here] = p("andesite")
            self.open[y][here] = False

    def ponds(self, low, deep):
        """Lakes of the great caverns: the hollows that hold deep water, up to their shores."""
        low = low & self.caves.great
        pond = low & deep
        while True:
            grown = pond.copy()
            for axis in (0, 1):
                for d in (1, -1):
                    grown |= np.roll(pond, d, axis)
            grown &= low
            if np.array_equal(grown, pond):
                return pond
            pond = grown

    def dress_caves(self):
        """Give each cavern the stone of its garden."""
        a, p = self.s.a, self.p
        rock = np.array(
            [n.split("[")[0] in ("stone", "andesite", "diorite", "granite", "dirt") for n, _ in p.pairs]
        )
        tile = np.arange(N) % 128
        q3 = rank(volume(4, 141) + 0.35 * volume(2, 142))
        under = np.where(self.on_islet | (R < 100), SAKURA, PETAL)
        lava = (np.hypot(U - 374, V - 2) < 78) & (U > 325)
        themes = [(under == g) & ~lava for g in range(6)] + [lava]
        skins = [SKIN[g] for g in range(6)] + [LAVA_SKIN]
        self.kinds = [[shares(p, part) for part in skin] for skin in skins]
        theme = np.select(themes, list(range(7)), 0)
        o = self.open
        blob = rank(volume(6, 143) + 0.3 * volume(2.5, 144))
        plain = np.array([n.split("[")[0] in ("stone", "andesite", "diorite", "granite") for n, _ in p.pairs])
        for y in range(4, 62):
            here = o[y]
            side = np.zeros((N, N), bool)
            for axis in (0, 1):
                for d in (1, -1):
                    side |= np.roll(here, d, axis)
            floor, roof = o[y + 1], o[y - 1]
            ok = rock[np.minimum(a[y], len(rock) - 1)] & ~here
            q = q3[y % 128][np.ix_(tile, tile)]
            # the natural caves: stone with patches of dirt and gravel, and now and then the stone of the garden
            wild = around(self.wild[y]) | self.wild[y + 1] | self.wild[y - 1]
            b = blob[y % 128][np.ix_(tile, tile)]
            bare = wild & plain[np.minimum(a[y], len(plain) - 1)] & ~here & (side | roof | floor)
            a[y][bare & (b < 0.13)] = p("dirt")
            a[y][bare & (b > 0.93)] = p("gravel")
            ok &= ~wild | (b > 0.2) & (b < 0.4)
            for part, mask in ((1, side), (2, roof), (0, floor)):
                m = ok & mask
                if not m.any():
                    continue
                for t in range(7):
                    w = m & (theme == t)
                    if w.any():
                        ids, limits = self.kinds[t][part]
                        a[y][w] = ids[np.searchsorted(limits, q[w], side="right")]
