"""Life in the caves: lights, crystals, stalactites, small plants, hidden rooms, and the ores, the same for all."""

import math

import numpy as np

from check import BURNS, MINERAL
from grid import HALF, PETAL, N, R, U, V, X, Z, cell, field, rank_of, sample, world
from ground import FUJIYAMA, ICHO, MOMIJI, SAKURA, TAKE, YUKI
from kit import CHAIN, HUNG, mix, sign
from land import BASE, PIT
from light import dims, flood, shines
from scene import AIR, hsh
from ways import AROUND, NAMES
from wild import around

GLOWS = {
    YUKI: ("sea_lantern", None), MOMIJI: ("shroomlight", "glowstone"), TAKE: ("verdant_froglight", "sea_lantern"),
    ICHO: ("ochre_froglight", "glowstone"), FUJIYAMA: ("pearlescent_froglight", "sea_lantern"),
    SAKURA: ("ochre_froglight", "glowstone"),
}  # fmt: skip
CRYSTAL = {  # body of the crystals of each cavern
    YUKI: (("packed_ice", None), ("blue_ice", "light_blue_stained_glass"), ("packed_ice", None)),
    MOMIJI: (("red_terracotta", None), ("nether_wart_block", "red_wool"), ("orange_terracotta", None)),
    TAKE: (("moss_block", "green_terracotta"), ("lime_terracotta", None), ("green_terracotta", None)),
    ICHO: (("honeycomb_block", "orange_stained_glass"), ("yellow_terracotta", None), ("yellow_stained_glass", None)),
    FUJIYAMA: (("amethyst_block", "purple_stained_glass"), ("purple_stained_glass", "magenta_stained_glass"), ("amethyst_block", "purple_terracotta")),
    SAKURA: (("pink_terracotta", None), ("cherry_leaves[persistent=true]", "pink_wool"), ("pink_stained_glass", None)),
}  # fmt: skip
ROCKY = {
    YUKI: ((("stone", None), 4), (("packed_ice", None), 3), (("andesite", None), 1)),
    MOMIJI: ((("stone", None), 4), (("granite", None), 3), (("red_terracotta", None), 1)),
    TAKE: ((("stone", None), 4), (("mossy_cobblestone", None), 2), (("moss_block", "green_terracotta"), 1.4)),
    ICHO: ((("stone", None), 4), (("sandstone", None), 2), (("yellow_terracotta", None), 1.2)),
    FUJIYAMA: ((("stone", None), 4), (("calcite", "diorite"), 1.4), (("smooth_basalt", "purple_terracotta"), 1.4)),
    SAKURA: ((("stone", None), 5), (("andesite", None), 2), (("mossy_cobblestone", None), 1.4)),
}  # fmt: skip
# ore: (veins around each camp, blocks in a vein, lowest and highest y, share kept for the lava hall)
VEINS = {
    "coal_ore": (680, 10, 6, 62, 0.04),
    "iron_ore": (800, 7, 6, 60, 0.05),
    "gold_ore": (170, 6, 5, 36, 0.12),
    "redstone_ore": (165, 7, 5, 26, 0.12),
    "lapis_ore": (140, 5, 5, 36, 0.1),
    "diamond_ore": (66, 4, 5, 18, 0.2),
    "emerald_ore": (80, 2, 6, 44, 0.1),
}

NATURAL = (
    "stone", "andesite", "diorite", "granite", "tuff", "calcite", "smooth_basalt", "blackstone", "cobblestone", "mossy_cobblestone",
    "sandstone", "sand", "gravel", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "grass_block", "moss_block", "packed_mud", "snow_block",
    "packed_ice", "blue_ice", "terracotta", "red_terracotta", "yellow_terracotta", "purple_terracotta", "pink_terracotta",
    "honeycomb_block", "amethyst_block",
)  # fmt: skip
FIRM = ("stone", "andesite", "diorite", "granite", "dirt")
GAP = 10  # blocks between two glowing stones
FAR = 18  # the same in the natural caves, darker


def spread(size, seed, share=1.0, reach=440):
    """Points of a petal, one by square of a loose grid: the same list for the five gardens."""
    out = []
    for i in range(reach // size + 1):
        for j in range(-reach // size, reach // size + 1):
            u = (i + 0.12 + 0.76 * hsh(i, j, seed)) * size
            v = (j + 0.12 + 0.76 * hsh(i, j, seed + 1)) * size
            if abs(v) <= u * 0.7265 and hsh(i, j, seed + 2) < share:
                out.append((u, v, hsh(i, j, seed + 3)))
    return out


class Hollows:
    def __init__(self, ground):
        self.g, self.s, self.p, self.w = ground, ground.s, ground.p, ground.ways
        self.c = ground.caves
        under = np.where(ground.on_islet | (R < 100), SAKURA, PETAL)
        self.theme = under
        self.lava = (np.hypot(U - 374, V - 2) < 78) & (U > 325) & ~ground.on_islet
        self.way = self.w.way.copy()
        for _ in range(2):
            for d, a in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
                self.way |= np.roll(self.way, d, a)
        self.rooms()
        self.hang()
        self.stand()
        self.lamps()
        self.embers()
        self.cover()
        self.names()
        self.glints()
        self.ores()

    # -------------------------------------------------------------------------- helpers
    def column(self, k, u, v):
        """Floor and ceiling of the great caves in a column, or None: read in the blocks."""
        x, z = cell(k, u, v)
        i, j = x + HALF, z + HALF
        if not (0 <= i < N and 0 <= j < N) or not self.c.open2[0][j, i]:
            return None
        col = self.s.a[:80, j, i]
        y = max(3, int(self.c.floor[0][j, i]) - 1)
        while y < 60 and col[y + 1] != AIR:
            y += 1
        top = y + 1
        while top < 79 and col[top] == AIR:
            top += 1
        return x, z, y, top, int(self.theme[j, i]), bool(self.lava[j, i]), bool(self.way[j, i])

    def wet(self, x, y, z):
        return self.s.name(x, y, z).startswith(("water", "lava"))

    def crystal(self, x, y, z, lean, length, body, core=None, up=1):
        """A prism that leans; ``core`` shines through its foot."""
        s = self.s
        ax, az = lean
        for i in range(-2, length + 1):
            r = 1.25 * (1 - max(0, i) / (length + 1)) + 0.35
            cx, cz = x + ax * i, z + az * i
            for a in range(-2, 3):
                for b in range(-2, 3):
                    if math.hypot(a + round(cx) - cx, b + round(cz) - cz) <= r:
                        q = (round(cx) + a, y + i * up, round(cz) + b)
                        if s.free(*q):
                            s.put(*q, *body[int(3 * hsh(*q, 31))])
        if core:
            for a, b in AROUND:
                q = (x + a, y + up, z + b)
                if hsh(x, z, a + 3 * b, 32) < 0.55 and not self.wet(*q):
                    s.put(*q, *core)

    # --------------------------------------------------------------------- hanging stones
    def hang(self):
        s = self.s
        for u, v, q in spread(6, 201, 0.72):
            cols = [self.column(k, u, v) for k in range(5)]
            for k, col in enumerate(cols):
                if (
                    col is None
                    or col[3] - col[2] < 11
                    or math.hypot(u - PIT[0], v - PIT[1]) < 24
                    or col[3] > 74
                ):
                    continue
                x, z, y, top, g, lava, _ = col
                room = top - y
                length = round(2 + q * min(13, room * 0.4))
                r0 = 0.7 + length * 0.2
                for a in range(-4, 5):
                    for b in range(-4, 5):
                        d = math.hypot(a, b) + 0.5 * hsh(x + a, z + b, 33)
                        if d > r0:
                            continue
                        n = round(length * (1 - d / (r0 + 0.3)))
                        h = top + 3
                        while h > top - 5 and not s.free(x + a, h, z + b):
                            h -= 1
                        for i in range(n):
                            if s.free(x + a, h - i, z + b):
                                s.put(
                                    x + a,
                                    h - i,
                                    z + b,
                                    *(
                                        ("stone", None)
                                        if lava
                                        else mix(hsh(x + a, h - i, z + b, 34), *ROCKY[g])
                                    ),
                                )
                tip = top - length
                if hsh(int(u), int(v), 35) < 0.5 and s.free(x, tip, z) and not s.free(x, tip + 1, z):
                    s.put(
                        x,
                        tip,
                        z,
                        "pointed_dripstone[thickness=tip,vertical_direction=down]",
                        "cobblestone_wall",
                    )

    # -------------------------------------------------------------------- standing things
    def stand(self):
        """Lights that grow from the ground of the caverns, away from the ways."""
        for u, v, q in spread(11, 211, 0.9):
            cols = [self.column(k, u, v) for k in range(5)]
            if (
                any(c is None or c[3] - c[2] < 8 or c[6] for c in cols)
                or math.hypot(u - PIT[0], v - PIT[1]) < 23
            ):
                continue
            for col in cols:
                x, z, y, top, g, lava, _ = col
                if self.wet(x, y, z):
                    continue
                room = top - y
                if lava:
                    if math.hypot(u - 374, v - 2) > 27:
                        self.ember(x, y, z, q)
                    continue
                if g == MOMIJI:
                    self.toadstool(x, y, z, q, room)
                elif g == TAKE:
                    self.canes(x, y, z, q, room)
                elif g == SAKURA:
                    self.bonsai(x, y, z, q, room)
                else:
                    n = 2 + int(3 * hsh(int(u), int(v), 36))
                    for i in range(n):
                        a = 6.283 * (i / n + hsh(int(u), i, 37))
                        t = 0.12 + 0.42 * hsh(i, int(v), 38) if i else 0.05
                        length = min(room - 4, round((3 + 6 * q) * (1 if i == 0 else 0.6)))
                        self.crystal(
                            x,
                            y,
                            z,
                            (math.cos(a) * t, math.sin(a) * t),
                            length,
                            CRYSTAL[g],
                            GLOWS[g] if i == 0 else None,
                        )

    def ember(self, x, y, z, q):
        """Basalt columns, hot at their foot."""
        s = self.s
        for i, (a, b) in enumerate(((0, 0), *AROUND, (1, 1))):
            h0 = self.w.floor_of(x + a, z + b, y, 2, 2)
            if h0 is None:
                continue
            h = round((2 + 5 * q) * (1 if i == 0 else 0.25 + 0.6 * hsh(x + a, z + b, 52)))
            for j in range(1, h + 1):
                if s.free(x + a, h0 + j, z + b):
                    s.put(x + a, h0 + j, z + b, "basalt[axis=y]", "cyan_terracotta")
            if i in (1, 4):
                s.put(x + a, h0 + 1, z + b, "shroomlight", "glowstone")

    def toadstool(self, x, y, z, q, room):
        s = self.s
        h = min(room - 4, 3 + round(5 * q))
        for i in range(1, h + 1):
            s.put(x, y + i, z, "mushroom_stem", "white_terracotta")
        r = 2 + (q > 0.45)
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                d = math.hypot(a, b)
                if d <= r + 0.3 and s.free(x + a, y + h, z + b):
                    low = d > r - 0.9
                    body = (
                        ("nether_wart_block", "red_wool")
                        if hsh(x + a, z + b, 41) < 0.8
                        else ("red_terracotta", None)
                    )
                    s.put(x + a, y + h - (1 if low else 0), z + b, *body)
                    if not low:
                        s.put(x + a, y + h, z + b, *body)
        for a, b in AROUND:
            s.put(x + a, y + h - 1, z + b, *GLOWS[MOMIJI])
        s.put(x, y + h + 1, z, "nether_wart_block", "red_wool")

    def canes(self, x, y, z, q, room):
        """Giant bamboo that reaches for the vault."""
        s = self.s
        for i in range(3 + int(3 * q)):
            a = x + round(3.4 * (hsh(x, i, 42) - 0.5) * 2)
            b = z + round(3.4 * (hsh(z, i, 43) - 0.5) * 2)
            h0 = self.w.floor_of(a, b, y, 3, 3)
            if h0 is None or not s.free(a, h0 + 1, b):
                continue
            h = min(room - 2, 6 + round(9 * hsh(a, b, 44)))
            for j in range(1, h + 1):
                if not s.free(a, h0 + j, b):
                    break
                s.put(
                    a,
                    h0 + j,
                    b,
                    *(
                        ("bamboo_block[axis=y]", "lime_terracotta")
                        if j % 4
                        else ("stripped_bamboo_block[axis=y]", "green_terracotta")
                    ),
                )
                if j > h - 4 and j % 2:
                    for da, db in AROUND:
                        if hsh(a + da, j, b + db, 45) < 0.6 and s.free(a + da, h0 + j, b + db):
                            s.put(a + da, h0 + j, b + db, "jungle_leaves[persistent=true]")
        s.put(x, y + 1, z, *GLOWS[TAKE])
        for da, db in AROUND:
            if hsh(x + da, z + db, 46) < 0.5 and s.free(x + da, y + 1, z + db):
                s.put(x + da, y + 1, z + db, "moss_block", "grass_block")
        s.put(x, y + 2, z, "moss_carpet", "green_carpet")

    def bonsai(self, x, y, z, q, room):
        """A small cherry tree that glows in the dark."""
        s = self.s
        h = min(room - 5, 3 + round(3 * q))
        if h < 2:
            return
        s.put(x, y, z, "moss_block", "grass_block")
        for i in range(1, h + 1):
            s.put(x, y + i, z, "cherry_wood", "dark_oak_wood")
        r = 2 + (q > 0.4)
        for a in range(-r - 1, r + 2):
            for b in range(-r - 1, r + 2):
                for c in range(-1, 3):
                    d = math.hypot(a, b) / (r + 0.5) + (abs(c) / 2.6) ** 2
                    p = (x + a, y + h + c, z + b)
                    if d < 1 - 0.3 * hsh(*p, 47) and s.free(*p):
                        s.put(
                            *p,
                            *(
                                ("cherry_leaves[persistent=true]", "pink_wool")
                                if hsh(*p, 48) < 0.66
                                else ("cherry_leaves[persistent=true]", "pink_stained_glass")
                            ),
                        )
        for a, b in AROUND:
            if hsh(x + a, z + b, 49) < 0.6:
                s.put(x + a, y + h - 1, z + b, *GLOWS[SAKURA])

    # ----------------------------------------------------------------------------- lamps
    def lamps(self):
        """Lanterns under the low ceilings, glowing stones in the walls where it stays dark."""
        s = self.s
        for u, v, q in spread(9, 221, 0.7):
            cols = [self.column(k, u, v) for k in range(5)]
            if any(c is None for c in cols):
                continue
            for col in cols:
                x, z, y, top, _, lava, _ = col
                room = top - y
                if 5 <= room <= 12 and not s.free(x, top, z):
                    n = 1 if room > 6 else 0
                    for i in range(1, n + 1):
                        s.put(x, top - i, z, *CHAIN)
                    s.put(x, top - n - 1, z, *HUNG)
                elif room > 12 and lava:
                    s.put(x, top, z, "shroomlight", "glowstone")
        # glowing stones, low on the walls
        o = self.g.open
        for u, v, q in spread(7, 231, 0.7):
            for k in range(5):
                x, z = cell(k, u, v)
                if not (2 < x + HALF < N - 3 and 2 < z + HALF < N - 3):
                    continue
                j, i = z + HALF, x + HALF
                y = 10 + int(14 * q) if q < 0.62 else 20 + int(26 * (q - 0.62) / 0.38)
                if o[y, j, i] or s.a[y, j, i] == AIR:
                    continue
                if self.g.wild[y, j - 1 : j + 2, i - 1 : i + 2].any() and q % 0.1 < 0.07:
                    continue
                if any(o[y, j + b, i + a] and s.a[y, j + b, i + a] == AIR for a, b in AROUND):
                    s.put(
                        x,
                        y,
                        z,
                        *GLOWS[int(self.theme[j, i])]
                        if not self.lava[j, i]
                        else ("shroomlight", "glowstone"),
                    )

    def glints(self):
        """Stones that glow in the ground, wherever the caves would stay dark: the same for the five gardens."""
        a, p = self.s.a, self.p
        names = [n.split("[")[0] for n, _ in p.pairs]
        natural = np.isin(names, NATURAL)
        lamp = np.array([shines(n) for n, _ in p.pairs], np.uint8)
        dim = np.array([dims(n) for n, _ in p.pairs], np.uint8)
        # the sector of the first garden, with what is around it
        z0, x0, x1 = HALF - 470, HALF - 350, HALF + 350
        part = np.ascontiguousarray(a[:66, z0 : HALF + 20, x0:x1])
        light = flood(lamp[part], dim[part])
        mine = ((PETAL == 0) & (np.abs(V) < U * 0.7265))[z0 : HALF + 20, x0:x1]
        dark = []
        for y in range(5, 60):
            here = natural[part[y]] & (part[y + 1] == AIR) & (part[y + 2] == AIR) & (light[y + 1] < 6) & mine
            here &= self.g.open[y + 1, z0 : HALF + 20, x0:x1]
            zz, xx = np.nonzero(here)
            far = self.g.wild[y + 1, z0 : HALF + 20, x0:x1][zz, xx]
            dark += [
                (HALF - z0 - int(z), y, int(x) + x0 - HALF, FAR if w else GAP)
                for z, x, w in zip(zz, xx, far, strict=True)
            ]
        chosen, grid = [], {}
        for u, y, v, gap in sorted(dark, key=lambda c: hsh(*c[:3], 53)):
            box = (u // FAR, y // FAR, v // FAR)
            near = (
                q
                for i in (-1, 0, 1)
                for j in (-1, 0, 1)
                for n in (-1, 0, 1)
                for q in grid.get((box[0] + i, box[1] + j, box[2] + n), ())
            )
            if all(abs(u - q[0]) + abs(y - q[1]) + abs(v - q[2]) >= gap for q in near):
                grid.setdefault(box, []).append((u, y, v))
                chosen.append((u, y, v))
        for u, y, v in chosen:
            for k in range(5):
                x, z = cell(k, u, v)
                h = self.w.floor_of(x, z, y, 3, 3)
                if h is not None and natural[a[h, z + HALF, x + HALF]]:
                    i = (z + HALF, x + HALF)
                    self.s.put(
                        x,
                        h,
                        z,
                        *(("shroomlight", "glowstone") if self.lava[i] else GLOWS[int(self.theme[i])]),
                    )

    # ----------------------------------------------------------------------------- floors
    def cover(self):
        """Snow, moss, roots and grass on the ground of the caverns."""
        p, a = self.p, self.s.a
        q = np.random.default_rng(251).random((N, N), dtype=np.float32)
        patch = rank_of(sample(field(5, 252), X, Z))
        solid = np.array([n.split("[")[0] for n, _ in p.pairs])
        lava = p("lava")
        green = np.isin(solid, ["grass_block", "moss_block", "rooted_dirt", "podzol"])
        cold = np.isin(solid, ["snow_block", "packed_ice", "stone", "andesite", "diorite", "granite"])
        snow = [p(f"snow[layers={n}]") for n in (1, 1, 2, 3)]
        plants = [p("grass"), p("fern"), p("moss_carpet", "green_carpet"), p("fern"), p("grass")]
        for y in range(9, 30):
            floor = self.g.open[y + 1] & (a[y + 1] == AIR) & (a[y] != AIR) & (a[y + 2] == AIR) & ~self.way
            floor &= ~around((a[y - 3 : y + 5] == lava).any(0), 6)  # nothing that could burn
            if not floor.any():
                continue
            wild = self.g.wild[y + 1]
            here = (
                floor
                & ~wild
                & (self.theme == YUKI)
                & cold[np.minimum(a[y], len(cold) - 1)]
                & (patch < 0.72)
                & ~self.lava
            )
            layer = np.select([q < 0.45, q < 0.7, q < 0.9], [snow[0], snow[1], snow[2]], snow[3]).astype(
                np.uint16
            )
            a[y + 1][here] = layer[here]
            here = (
                floor
                & ~wild
                & np.isin(self.theme, (TAKE, SAKURA))
                & green[np.minimum(a[y], len(green) - 1)]
                & (q < 0.34)
                & ~self.lava
            )
            kind = np.select(
                [patch < 0.35, patch < 0.55, patch < 0.8, patch < 0.88], plants[:4], plants[4]
            ).astype(np.uint16)
            a[y + 1][here] = kind[here]
        for y in range(5, 60):  # mushrooms in the natural caves
            floor = self.g.wild[y + 1] & (a[y + 1] == AIR) & (a[y + 2] == AIR) & ~self.way
            floor &= np.isin(solid, FIRM)[np.minimum(a[y], len(solid) - 1)] & (patch > 0.6) & (q < 0.03)
            a[y + 1][floor & (q < 0.022)] = p("brown_mushroom")
            a[y + 1][floor & (q >= 0.022)] = p("red_mushroom")

    def embers(self):
        """Small pools of lava, level with the ground of the deepest caves: they light the way to the diamonds."""
        s, a, walked = self.s, self.s.a, self.g.walked
        names = [n.split("[")[0] for n, _ in self.p.pairs]
        firm = np.isin(names, FIRM)
        fuel = np.array([any(k in n for k in BURNS) and not any(k in n for k in MINERAL) for n in names])
        lava, self.pools = self.p("lava"), 0
        for u, v, q in spread(17, 271, 0.8):
            for k in range(5):
                x, z = cell(k, u, v)
                i, j = x + HALF, z + HALF
                if not (6 < i < N - 7 and 6 < j < N - 7):
                    continue
                y = next((h for h in range(6, 26) if walked[h, j, i] and self.g.wild[h, j, i]), None)
                if y is None or fuel[a[y - 4 : y + 5, j - 6 : j + 7, i - 6 : i + 7]].any():
                    continue
                r = 1 + 1.3 * q
                pool = [
                    (j + b, i + c)
                    for b in range(-2, 3)
                    for c in range(-2, 3)
                    if math.hypot(b, c) <= r and a[y, j + b, i + c] == AIR and not self.way[j + b, i + c]
                ]
                for b, c in pool:
                    if firm[a[y - 2, b, c]] and all(
                        firm[a[y - 1, b + e, c + d]]
                        or (b + e, c + d) in pool
                        and a[y - 1, b + e, c + d] == lava
                        for d, e in ((0, 0), *AROUND)
                    ):
                        s.put(c - HALF, y - 1, b - HALF, "lava")
                        self.pools += 1

    # ------------------------------------------------------------------------ hidden rooms
    def rooms(self):
        """Two forgotten cellars under each garden, each with its spawner; and the crypt of the heart."""
        s = self.s
        for k in range(5):
            for v, side, beast in ((92, 1, "skeleton"), (-91, -1, "zombie")):
                x, z = cell(k, 300, v)
                y = 16
                for a in range(-4, 5):
                    for b in range(-4, 5):
                        for h in range(6):
                            inside = abs(a) < 4 and abs(b) < 4 and 0 < h < 5
                            s.put(
                                x + a,
                                y + h,
                                z + b,
                                *(
                                    ("air", "air")
                                    if inside
                                    else mix(
                                        hsh(x + a, h, z + b, 51),
                                        (("mossy_cobblestone", None), 3),
                                        (("cobblestone", None), 3),
                                        (("mossy_stone_bricks", None), 1.4),
                                    )
                                ),
                            )
                s.put(x, y + 1, z, "spawner")
                s.tile(x, y + 1, z, kind="spawner", beast=beast)
                # a low passage to the tunnel around the camp
                (x0, z0), (x1, z1) = cell(k, 300, v - side * 4), cell(k, 300, v - side * 14)
                n = 24
                for i in range(n + 1):
                    a, b = round(x0 + (x1 - x0) * i / n), round(z0 + (z1 - z0) * i / n)
                    for c, d in ((0, 0), (1, 0), (0, 1)):
                        for h in (1, 2, 3):
                            if not self.g.open[y + h, b + d + HALF, a + c + HALF]:
                                s.put(a + c, y + h, b + d, "air")
                        if s.free(a + c, y, b + d):
                            s.put(a + c, y, b + d, "mossy_cobblestone")

    def names(self):
        """Where each tunnel leads."""
        s = self.s
        for k in range(5):
            after, before = NAMES[(k + 1) % 5], NAMES[(k - 1) % 5]
            for u, v, u2, v2, *text in (
                (240, 64, 226, 40, "", "Salle de lave", "par la galerie", "du sud"),
                (241, -62, 226, -30, "", "Salle de lave", "et cave", "oubliée"),
                (157, 4, 190, 4, "", "Le grand arbre", "Le coeur", ""),
                (226, 76, 226, 50, "", "L'anneau", "vers " + after, ""),
                (226, -76, 226, -50, "", "L'anneau", "vers " + before, ""),
            ):
                x, z = cell(k, u, v)
                y = self.w.floor_near(x, z, 18)
                x2, z2 = world(k, u2, v2)
                rot = round(math.degrees(math.atan2(-(x2 - x), z2 - z)) / 22.5) % 16
                for a, b in ((0, 0), *AROUND, (1, 1), (-1, -1), (2, 0), (0, 2)):
                    h = self.w.floor_of(x + a, z + b, y, 2, 2)
                    if (
                        h is not None
                        and s.free(x + a, h + 1, z + b)
                        and "slab" not in s.name(x + a, h, z + b)
                    ):
                        sign(s, x + a, h + 1, z + b, rot, *text)
                        break

    # ------------------------------------------------------------------------------- ores
    def ores(self):
        """Veins on the walls of the caves: the same seeds, and exactly as many blocks, for the five gardens."""
        p, a = self.p, self.s.a
        o = self.g.open
        names = [n.split("[")[0] for n, _ in p.pairs]
        rock = np.isin(names, ["stone", "andesite", "diorite", "granite", "tuff", "calcite", "smooth_basalt", "sandstone",
            "mossy_cobblestone", "packed_ice", "amethyst_block", "red_terracotta", "terracotta", "yellow_terracotta", "blackstone",
            "moss_block", "rooted_dirt", "honeycomb_block", "purple_terracotta", "pink_terracotta", "blue_ice"])  # fmt: skip
        # rock that shows in the caves of the first garden and that a player can reach, as (u, y, v)
        rng = np.random.default_rng(261)
        zone = (PETAL == 0) & (np.abs(V) < U * 0.7265) & (np.maximum(np.abs(U - BASE), np.abs(V)) > 22)
        self.close = np.zeros((66, N, N), bool)
        for y in range(3, 64):
            feet = self.g.walked[y - 2 : y + 2].any(0)  # from the ground to a little above the eyes
            self.close[y] = around(feet, 2)
        seeds = {}
        found = []
        for y in range(5, 63):
            here = o[y] & (a[y] == AIR)
            shows = around(here) | (o[y + 1] & (a[y + 1] == AIR))
            near = shows & ~o[y] & rock[a[y]] & zone & self.close[y]
            zz, xx = np.nonzero(near)
            ones = np.ones(len(zz))
            found.append(np.stack([U[zz, xx], y * ones, V[zz, xx], ones, self.lava[zz, xx]], 1))
        wall = np.concatenate(found)
        self.count = {}
        for n, (ore, (veins, size, low, high, hot)) in enumerate(VEINS.items()):
            number = p(ore)
            ok = (wall[:, 1] >= low) & (wall[:, 1] <= high)
            w = wall[:, 3] * ok
            lava = wall[:, 4] > 0
            w = np.where(
                lava, w * hot / max(1e-9, (w * lava).sum()), w * (1 - hot) / max(1e-9, (w * ~lava).sum())
            )
            picks = rng.choice(len(wall), veins, replace=False, p=w / w.sum())
            seeds[ore] = wall[picks]
            for m, (u, y, v, *_) in enumerate(seeds[ore]):
                for k in range(5):
                    self.vein(
                        k,
                        u,
                        int(y),
                        v,
                        number,
                        round(size * (0.6 + 0.8 * hsh(n, m, 262))),
                        rock,
                        n * 1000 + m,
                    )

        self.even()

    def even(self):
        """The same number of ores in sight for the five gardens: the surplus goes back to stone."""
        a, stone = self.s.a, self.p("stone")
        empty = a[:66] == AIR
        shows = np.zeros((65, N, N), bool)
        for y in range(1, 65):
            shows[y] = around(empty[y]) | empty[y + 1] | empty[y - 1]
        rng = np.random.default_rng(263)
        for ore in VEINS:
            y, z, x = np.nonzero((a[:65] == self.p(ore)) & shows)
            garden = PETAL[z, x]
            least = min(int((garden == k).sum()) for k in range(5))
            self.count[ore] = least
            for k in range(5):
                here = np.flatnonzero(garden == k)
                gone = rng.choice(here, len(here) - least, replace=False)
                a[y[gone], z[gone], x[gone]] = stone
        print("ores in sight in each garden", self.count, flush=True)

    def vein(self, k, u, y, v, number, size, rock, salt):
        """Grow a vein of exactly ``size`` blocks from the rock closest to a point, along the wall."""
        a, o = self.s.a, self.g.open
        x, z = cell(k, u, v)
        best = None
        for dx in range(-3, 4):
            for dy in range(-2, 3):
                for dz in range(-3, 4):
                    i, h, j = x + dx + HALF, y + dy, z + dz + HALF
                    if h < 3 or a[h, j, i] >= len(rock) or not rock[a[h, j, i]] or o[h, j, i]:
                        continue
                    if self.close[min(h, 65), j, i] and self.bare(i, h, j):
                        d = dx * dx + dy * dy + dz * dz
                        if best is None or d < best[0]:
                            best = (d, i, h, j)
        self.placed = 0
        if best is None:
            return
        todo, seen = [best[1:]], {best[1:]}
        while todo and self.placed < size:
            todo.sort(key=lambda c: hsh(c[0], c[1], c[2], salt) - 0.9 * self.bare(*c))
            i, h, j = todo.pop(0)
            a[h, j, i] = number
            self.placed += 1
            for di, dh, dj in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                c = (i + di, h + dh, j + dj)
                if (
                    c not in seen
                    and c[1] > 2
                    and a[c[1], c[2], c[0]] < len(rock)
                    and rock[a[c[1], c[2], c[0]]]
                    and not o[c[1], c[2], c[0]]
                    and (self.close[min(c[1], 65), c[2], c[0]] or not self.bare(*c))
                ):
                    seen.add(c)
                    todo.append(c)

    def bare(self, i, h, j):
        a = self.s.a
        return any(
            a[h + dh, j + dj, i + di] == AIR
            for di, dh, dj in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
        )
