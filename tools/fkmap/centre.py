"""The middle of the blossom: an island in its lake, and the great cherry tree that holds both portals."""

import math
import random

import numpy as np

from grid import HALF, TURN, N, R, X, Z, cell, fair, shifted, speck, world
from houses import shrine
from kit import (
    AIR2,
    ASH,
    BLACK,
    BRICK,
    CHAIN,
    GLOW,
    HUNG,
    MOSSY,
    NIGHT,
    RED,
    SPRUCE,
    TILE,
    chest,
    fence,
    mix,
    red_bridge,
    sign,
    stone_lantern,
    torii,
)
from land import LAKE
from scene import AIR, Frame, hsh, spin
from trees import PINK_LOW, PINK_TOP, limb
from ways import AROUND

BARK = (
    (("cherry_wood", "dark_oak_wood"), 6),
    (("dark_oak_wood", None), 1.6),
    (("mangrove_roots", "dark_oak_wood"), 0.35),
)
ROOT = ("cherry_wood", "dark_oak_wood", "mangrove_roots", "ochre_froglight")
FLOOR = 72  # ground inside the trunk, top of the terrace
HOLLOW = 10.6  # radius of the room in the trunk
CROWN = 116  # height of the great branches


def spirit_gate(s, floor, rope=("hay_block[axis=x]", None)):
    """A tall portal to the Nether held by a great red torii, on its dais."""
    y = floor + 1
    for x in range(-4, 4):  # the dais, with steps on both sides
        for z in range(-2, 3):
            edge = x in (-4, 3) or abs(z) == 2
            s.put(x, y, z, *(NIGHT.full if edge else BLACK))
    for x in range(-2, 2):
        s.put(x, y, -3, *NIGHT.stairs("south"))
        s.put(x, y, 3, *NIGHT.stairs("north"))
    for x in range(-3, 3):  # four blocks wide, five blocks high
        for h in range(7):
            rim = x in (-3, 2) or h in (0, 6)
            s.put(x, y + h, 0, *(("obsidian", None) if rim else ("nether_portal[axis=x]", None)))
    for x in (-4, 3):  # the posts of the torii
        for h in range(1, 10):
            s.put(x, y + h, 0, *(BLACK if h < 3 else RED))
    for x in range(-5, 5):  # its tie beam, right above the portal
        s.put(x, y + 7, 0, *RED)
    for x in range(-1, 1):
        s.put(x, y + 8, 0, *BLACK)
    for x in range(-6, 6):  # the lintel and its tiles, that rise at both ends
        up = max(0, abs(x + 0.5) - 4.5) > 0
        s.put(x, y + 9 + up, 0, *RED)
        s.put(x, y + 10 + up, 0, *TILE.slab())
        for z, side in ((-1, "south"), (1, "north")):
            s.put(x, y + 9 + up, z, *TILE.stairs(side))
    for x in (-3, 2):  # a rope of straw and paper streamers, lanterns
        for z in (-1, 1):
            s.put(x, y + 6, z, *HUNG)
            s.put(x, y + 7, z, *BLACK)
    for z in (-1, 1):
        for x in range(-2, 2):
            s.put(x, y + 7, z, *rope)
        for x in (-2, 1):
            s.put(x, y + 6, z, "white_stained_glass_pane")
        for x, h in ((-4, 2), (3, 2), (-4, 1), (3, 1)):  # crystals at the foot of the posts
            s.put(x, y + h, z, *(("amethyst_block", "purple_stained_glass") if h == 1 else GLOW))
    for x, z in ((-3, -2), (2, -2), (-3, 2), (2, 2)):  # violet flames at the corners of the dais
        s.put(x, y + 1, z, "crying_obsidian", "obsidian")
        s.put(x, y + 2, z, "pearlescent_froglight", "sea_lantern")
        s.put(x, y + 3, z, *TILE.slab())


class Centre:
    def __init__(self, ground):
        self.g, self.s, self.p, self.w = ground, ground.s, ground.p, ground.ways
        self.top = ground.top
        self.island()
        self.w.roots()  # the earth of the island has just filled the top of the stair
        self.trunk()
        self.canopy()
        self.portals()
        self.bridges()
        for k in range(5):
            self.grotto(k)
        self.glow()

    # ------------------------------------------------------------------------------- the island
    def island(self):
        """Two terraces held by walls of old stones, five ways that climb to the arches of the tree."""
        s, p, a = self.s, self.p, self.s.a
        edge = self.g.land.isle_edge
        across = np.minimum.reduce(
            [np.abs(X * math.cos(k * TURN) + Z * math.sin(k * TURN)) for k in range(5)]
        )
        ahead = np.maximum.reduce([X * math.sin(k * TURN) - Z * math.cos(k * TURN) for k in range(5)])
        way = (across < 2.6) & (ahead > 10) & (edge + 2 > R)
        rough = 0.9 * fair(5, 401)
        level = np.where(
            29 + rough > R,
            FLOOR,
            np.where(edge - 7 + rough > R, 70, np.where(edge - 1.7 > R, LAKE + 1, LAKE)),
        )
        level = np.where(edge < R, 0, level)
        inside = edge >= R
        stones = [
            (("stone", None), 3),
            (("andesite", None), 2.4),
            (("cobblestone", None), 2),
            (("mossy_cobblestone", None), 2.4),
            (("mossy_stone_bricks", None), 1.2),
        ]
        q = speck(402)
        number = np.array([p(*b) for b, _ in stones], np.uint16)
        limits = np.cumsum([w for _, w in stones]) / sum(w for _, w in stones)
        rock = number[np.minimum(np.searchsorted(limits, q), len(stones) - 1)]
        turf = np.where(
            q < 0.72, p("grass_block[snowy=false]", "grass_block"), p("moss_block", "grass_block")
        ).astype(np.uint16)
        for y in range(LAKE - 1, 80):
            layer = a[y]
            fill = inside & (level >= y)
            drop = np.zeros((N, N), bool)
            for dz, dx in AROUND:
                drop |= shifted(level, dz, dx, 0) < y
            layer[fill & (level > y)] = np.where(drop, rock, p("dirt"))[fill & (level > y)]
            layer[fill & (level == y)] = np.where(drop & (level > LAKE + 1), rock, turf)[fill & (level == y)]
            layer[inside & (level < y)] = AIR
        self.top[inside] = level[inside]
        # the ways: steps of stone, one half block at a time
        rise = np.where(
            ahead > 41,
            LAKE + 2,
            np.where(ahead < 25, FLOOR + 1, LAKE + 2 + (41 - ahead) / 16 * (FLOOR - LAKE - 1)),
        )
        rise = np.round(rise * 2) / 2
        zz, xx = np.nonzero(way & inside & (R > HOLLOW + 2))
        for j, i in zip(zz, xx, strict=True):
            x, z, e = i - HALF, j - HALF, rise[j, i]
            y = math.floor(e)
            for h in range(LAKE, y):
                s.put(x, h, z, *BRICK.full)
            for h in range(y, 78):
                s.put(x, h, z, *AIR2)
            s.put(x, y - 1, z, *mix(hsh(x, z, 403), (BRICK.full, 4), (ASH.full, 2), (MOSSY.full, 1.6)))
            if e > y:
                s.put(x, y, z, *BRICK.slab())
            self.top[j, i] = y - 1
        self.way = way

    # ------------------------------------------------------------------------------ the trunk
    def girth(self, y, angle):
        """Radius of the trunk: wide at its foot, fluted, slightly twisted."""
        t = max(0.0, (y - FLOOR) / 34)
        r = 14.2 - 7.4 * t**0.72 + 2.6 * max(0, 1 - (y - FLOOR) / 7) ** 2
        flute = math.cos(5 * angle + 0.05 * (y - FLOOR) + math.pi) * (0.9 - 0.5 * min(1, t))
        return r + flute + 0.5 * math.sin(11 * angle - 0.09 * y)

    def bark(self, x, y, z):
        return mix(hsh(x, y // 3, z, 411), *BARK)

    def trunk(self):
        s = self.s
        for y in range(FLOOR + 1, CROWN - 4):
            for x in range(-19, 20):
                for z in range(-19, 20):
                    r = math.hypot(x, z)
                    if r > 18.5:
                        continue
                    edge = self.girth(y, math.atan2(z, x))
                    h = y - FLOOR
                    room = HOLLOW * (1 if h < 9 else math.sqrt(max(0, 1 - ((h - 9) / 9) ** 2)))
                    if r <= edge and r > room:
                        s.put(x, y, z, *self.bark(x, y, z))
                    elif r <= room and not s.free(x, y, z):
                        s.put(x, y, z, *AIR2)
        for k in range(5):  # five arches, towards the five camps
            for t in np.arange(8.5, 21, 0.4):
                for v in np.arange(-3, 3.1, 0.4):
                    x, z = (round(c) for c in world(k, t, v))
                    for h in range(1, 9):
                        if abs(v) <= 2.6 * math.sqrt(max(0, 1 - (max(0, h - 4) / 4.4) ** 2)):
                            s.put(x, FLOOR + h, z, *AIR2)
        # great roots between the arches
        for k in range(5):
            for i, spread_ in enumerate((-0.26, 0.24)):
                a = (k + 0.5) * TURN - math.pi / 2 + spread_
                long = 25 + 4 * hsh(k, i, 412)
                for t in np.arange(12, long, 0.4):
                    u = (t - 12) / (long - 12)
                    bend = 0.22 * math.sin(u * 5 + k + i) * u
                    x, z = t * math.cos(a + bend), t * math.sin(a + bend)
                    high = FLOOR + 6.5 * (1 - u) ** 1.5 - 1.2 * u
                    wide = 2.3 * (1 - u) + 0.7
                    m = math.ceil(wide)
                    for da in range(-m, m + 1):
                        for db in range(-m, m + 1):
                            if math.hypot(da, db) > wide:
                                continue
                            c = (round(x + da), round(z + db))
                            if self.way[c[1] + HALF, c[0] + HALF]:
                                continue
                            for y in range(int(high - 0.6 * math.hypot(da, db)), FLOOR - 4, -1):
                                if s.free(c[0], y, c[1]) or y > FLOOR - 2:
                                    s.put(c[0], y, c[1], *self.bark(c[0], y, c[1]))
        # the floor of the room: a ledge all around, the way down open to the north
        for x in range(-12, 13):
            for z in range(-12, 13):
                r = math.hypot(x, z)
                if r > HOLLOW + 1.5:
                    continue
                turned = (math.atan2(z, x) + math.pi / 2) % (2 * math.pi)
                hole = 4.7 <= r <= 8.7 and turned < 2.35
                if hole:
                    continue
                if 4.7 <= r <= 8.7:
                    if turned > 2 * math.pi - 0.45:
                        continue  # the first steps
                    s.put(
                        x,
                        FLOOR,
                        z,
                        *mix(
                            hsh(x, z, 413), (SPRUCE.full, 3), (("stripped_dark_oak_wood", "dark_oak_wood"), 1)
                        ),
                    )
                else:
                    s.put(
                        x,
                        FLOOR,
                        z,
                        *mix(
                            hsh(x, z, 414),
                            (("moss_block", "grass_block"), 3),
                            (("rooted_dirt", "podzol"), 1),
                            (("cherry_wood", "dark_oak_wood"), 2),
                        ),
                    )
                for y in range(FLOOR + 1, FLOOR + 6):
                    if not s.free(x, y, z) and r < HOLLOW:
                        s.put(x, y, z, *AIR2)
                rim = (
                    (8.7 < r < 9.75 or 3.7 < r < 4.7)
                    and 0.42 < turned < 2.5
                    or 4.7 <= r <= 8.7
                    and 2.35 <= turned < 2.5
                )
                if rim:
                    s.put(x, FLOOR + 1, z, *fence("dark_oak"))
        for i in range(17):  # lanterns under the vault
            a, r = i * 2.4, 2.4 + 1.8 * math.sqrt(i)
            x, z = round(r * math.cos(a)), round(r * math.sin(a))
            y = FLOOR + 8
            while s.free(x, y, z):
                y += 1
            low = max(FLOOR + 7, y - 2 - int(6 * hsh(i, 415)))
            for h in range(low + 1, y):
                s.put(x, h, z, *CHAIN)
            s.put(x, low, z, *HUNG)

    # ------------------------------------------------------------------------------ the crown
    def canopy(self):
        """Great branches, clouds of blossom, veils and lanterns that hang from them."""
        s = self.s
        rnd = random.Random("canopy")
        wood, clouds = set(), []
        base = FLOOR + 27
        for i in range(9):
            a = i * 2 * math.pi / 9 + 0.3 + 0.25 * rnd.random()
            long = 27 + 9 * rnd.random() + 3 * (i % 2)
            up = 13 + 9 * rnd.random()
            p = (4.5 * math.cos(a), base - 3 + 3 * (i % 3), 4.5 * math.sin(a))
            q = (long * math.cos(a), base + up, long * math.sin(a))
            limb(wood, p, q, 5 * (1 if i % 2 else -1), a + math.pi / 2, 2)
            clouds.append((q, 10.5))
            for j in range(5):
                t = 0.42 + 0.13 * j
                k = math.sin(t * math.pi) * 5 * (1 if i % 2 else -1)
                c = [p[n] + (q[n] - p[n]) * t for n in range(3)]
                c[0] += math.cos(a + math.pi / 2) * k
                c[2] += math.sin(a + math.pi / 2) * k
                b = a + (0.95 if j % 2 else -0.95) + 0.4 * (rnd.random() - 0.5)
                m = 9 + 6 * rnd.random()
                e = (c[0] + math.cos(b) * m, c[1] + 3 + 5 * rnd.random(), c[2] + math.sin(b) * m)
                limb(wood, c, e, 1.5, b, 0)
                clouds.append((e, 6.5 + 2.6 * rnd.random()))
        for i in range(7):  # the top
            a = i * 2.4
            r = 4 + 3.4 * i
            q = (r * math.cos(a), base + 24 + 6 * rnd.random() - 0.3 * i, r * math.sin(a))
            limb(wood, (0, base + 4, 0), q, 1.5, a, 1)
            clouds.append((q, 9 + 2.5 * rnd.random()))
        leaves = {}
        for (x, y, z), r in clouds:
            x, y, z = round(x), round(y), round(z)
            m = math.ceil(r) + 1
            for a in range(-m, m + 1):
                for b in range(-m, m + 1):
                    d = math.hypot(a, b) / (r + 0.3)
                    if d > 1.05:
                        continue
                    lift = (1 - d * d) * r * 0.5
                    top = round(y + lift + 1.1 * (hsh((x + a) // 2, (z + b) // 2, 421) - 0.5))
                    low = round(y - 1.2 - 0.7 * (1 - d) + 1.4 * (hsh(x + a, z + b, 422) - 0.5))
                    for h in range(low, top + 1):
                        if top - h < 3 or h - low < 2 or d > 0.8:  # hollow inside
                            leaves[x + a, h, z + b] = leaves.get((x + a, h, z + b), 0) or 1
        under = {}
        for x, y, z in leaves:
            under[x, z] = min(y, under.get((x, z), 999))
        for (x, z), y in list(under.items()):  # veils of blossom, longer near the edge
            q = hsh(x, z, 423)
            r = math.hypot(x, z)
            if q < 0.055 and r > 13:
                for k in range(1, 2 + int((2 + r * 0.17) * hsh(x, z, 424))):
                    leaves[x, y - k, z] = 1
        for x, y, z in leaves:
            above = (x, y + 1, z) in leaves
            if s.free(x, y, z):
                s.put(x, y, z, *mix(hsh(x, y, z, 425), *(PINK_LOW if above else PINK_TOP)))
        for x, y, z in wood:
            s.put(x, y, z, *self.bark(x, y, z))
        n = 0
        for (x, z), y in sorted(under.items(), key=lambda c: hsh(*c[0], 426)):  # lanterns
            r = math.hypot(x, z)
            if n > 95 or not 16 < r < 45 or (x, y - 1, z) in leaves:
                continue
            long = 2 + int(6 * hsh(x, z, 427))
            if all(s.free(x, y - k, z) for k in range(1, long + 3)):
                for k in range(1, long):
                    s.put(x, y - k, z, *CHAIN)
                s.put(x, y - long, z, *HUNG)
                n += 1
        self.nest(base)

    def nest(self, base):
        """A hidden deck in the branches, at the end of a ladder that climbs inside the trunk."""
        s = self.s
        y1 = base + 6
        # the ladder follows the wall of the room, then its own chimney
        x, z = 10, 3
        for y in range(FLOOR + 1, y1 + 1):
            edge = self.girth(min(y, CROWN - 6), math.atan2(z, x))
            s.put(x, y, z, "ladder[facing=west]")
            s.put(x + 1, y, z, *self.bark(x + 1, y, z))
            if y > FLOOR + 3:
                for a, b in ((0, 1), (0, -1), (-1, 0)):
                    if s.free(x + a, y, z + b) and edge < 12 and y > FLOOR + 18:
                        s.put(x + a, y, z + b, *self.bark(x + a, y, z + b))
            if s.name(x - 1, y, z).split("[")[0] not in ("air",) and y < FLOOR + 18:
                s.put(x - 1, y, z, *AIR2)
        for a in range(-5, 6):
            for b in range(-5, 6):
                r = math.hypot(a, b)
                if r > 5.2:
                    continue
                c = (x - 3 + a, z + b)
                if c != (x, z):
                    s.put(c[0], y1, c[1], *SPRUCE.full)
                for h in range(1, 4):
                    if c != (x + 1, z):
                        s.put(c[0], y1 + h, c[1], *AIR2)
                if r > 4.3 and c not in ((x, z), (x + 1, z)):
                    s.put(c[0], y1 + 1, c[1], *fence("dark_oak"))
        s.put(x, y1 + 1, z, "ladder[facing=west]")
        s.put(x + 1, y1 + 1, z, *self.bark(x + 1, y1, z))
        s.put(x - 5, y1 + 1, z, *ASH.full)
        chest(s, x - 5, y1 + 2, z, "east", "Nid du grand cerisier")
        for b in (-2, 2):
            s.put(x - 5, y1 + 1, z + b, *GLOW)

    # ------------------------------------------------------------------------------ portals
    def portals(self):
        s = self.s
        spirit_gate(s, FLOOR)
        # the End, at the foot of the great root
        y = 18
        for a in range(-2, 3):
            for b in range(-2, 3):
                m = max(abs(a), abs(b))
                if m == 2 and abs(a) != abs(b):
                    face = "south" if b == -2 else "north" if b == 2 else "east" if a == -2 else "west"
                    s.put(a, y, b, f"end_portal_frame[eye=true,facing={face}]")
                elif m < 2:
                    s.put(a, y, b, "end_portal")
                    s.tile(a, y, b, kind="end_portal")
                    s.put(a, y - 1, b, *BLACK)
        for k in range(5):  # five openings in the root
            for t in (3.2, 3.8, 4.4, 5.0):
                for v in (-1, -0.4, 0.4, 1):
                    x, z = (round(c) for c in world(k + 0.5, t, v))
                    for h in range(18, 22):
                        if math.hypot(x, z) > 3 and s.name(x, h, z).split("[")[0] in ROOT:
                            s.put(x, h, z, *AIR2)
        for x in range(-4, 5):
            for z in range(-4, 5):
                if math.hypot(x, z) < 4.7 and max(abs(x), abs(z)) > 2 or abs(x) == abs(z) == 2:
                    s.put(x, 17, z, *ASH.full)
        s.put(0, 24, 0, "ochre_froglight", "glowstone")
        # an altar on the shore of the underground lake
        x, z = (round(c) for c in world(2.5, 12, 0))
        yy = self.w.floor_near(x, z, 17)
        s.put(x, yy + 1, z, *BLACK)
        chest(s, x, yy + 2, z, "north", "Crypte des racines")
        for a, b in ((2, 0), (-2, 0)):
            stone_lantern(s, x + a, self.w.floor_near(x + a, z + b, yy, 1), z + b)
        for a, b in ((0, -13), (0, 13)):
            sign(
                s,
                a,
                self.w.floor_near(a, b, 17, 2) + 1,
                b,
                8 if b < 0 else 0,
                "",
                "Coeur du monde",
                "Portail de l'End",
                "",
            )

    # ------------------------------------------------------------------------------ lights
    def glow(self):
        """The crown keeps the sun away: garlands on the trunk, and lanterns all over the two terraces."""
        s, top = self.s, self.top
        lamp = ("ochre_froglight", "glowstone")
        for k in range(10):  # garlands that climb along the bark
            for n, y in enumerate(range(FLOOR + 4 + 2 * (k % 2), CROWN - 8, 4)):
                a = k * TURN / 2 + 0.09 * n
                edge = self.girth(y, a) + 1.5
                for t in np.arange(edge, edge - 4, -0.3):
                    x, z = round(t * math.cos(a)), round(t * math.sin(a))
                    if s.name(x, y, z).split("[")[0] in ROOT:
                        s.put(x, y, z, *lamp)
                        break
        spots = [(x, z) for x in range(-44, 45) for z in range(-44, 45) if 11 < math.hypot(x, z) < 44]
        done = []
        for x, z in sorted(spots, key=lambda c: hsh(*c, 441)):
            j, i = z + HALF, x + HALF
            if self.way[j - 1 : j + 2, i - 1 : i + 2].any() or any(
                abs(x - a) + abs(z - b) < (6 if math.hypot(x, z) < 23 else 9) for a, b in done
            ):
                continue
            y = int(top[j, i])
            if y <= LAKE or s.free(x, y, z) or not all(s.free(x, y + h, z) for h in range(1, 7)):
                continue
            if hsh(x, z, 442) < 0.35:
                stone_lantern(s, x, y, z)
            else:
                s.put(x, y + 1, z, *fence("dark_oak"))
                s.put(x, y + 2, z, *GLOW)
            done.append((x, z))

    # ------------------------------------------------------------------------------ bridges
    def bridges(self):
        """Five red bridges, a great gate in front of each."""
        s, top = self.s, self.top
        for k in range(5):
            p, q = world(k, 81, 0), world(k, 43.5, 0)
            y0 = int(top[round(p[1]) + HALF, round(p[0]) + HALF])
            red_bridge(s, p, q, y0, LAKE + 1, half=3.1, rise=4.5, lamps=8)
            x, z = cell(k, 85, 0)
            f = Frame(s, x, int(top[z + HALF, x + HALF]), z, spin(k, 85, 0, 200, 0))
            torii(f, 5, 9)
            for b in (-5, 5):
                x, z = cell(k, 88, b * 1.4)
                stone_lantern(s, x, int(top[z + HALF, x + HALF]), z, 2)
        # a small shrine between two ways of the island; the others get lanterns
        x, z = (round(c) for c in world(2.5, 33, 0))
        f = Frame(s, x, int(top[z + HALF, x + HALF]), z, spin(2.5, 33, 0, 60, 0))
        c = shrine(f, 2, 2, 3)
        chest(s, *f.at(*c), f.turn("x[facing=north]")[9:-1], "Autel du grand cerisier")
        for k in range(5):
            for v in (-7, 7):
                x, z = (round(c) for c in world(k + 0.5, 37, v))
                stone_lantern(s, x, int(top[z + HALF, x + HALF]), z)

    def grotto(self, k):
        """Under the shore of the lake: a well in its bed, a flooded passage, then a dry room."""
        s = self.s
        ux, uz = world(k + 0.5, 1, 0)
        x, z = (round(c) for c in world(k + 0.5, 74, 0))
        low = 55
        walls = (
            (("prismarine", "stone"), 3),
            (("stone", None), 2),
            (("mossy_cobblestone", None), 1.4),
            (("dark_prismarine", "prismarine"), 1),
        )
        tiles = ((("prismarine_bricks", None), 2), (BRICK.full, 2))
        for a in range(-7, 8):
            for b in range(-7, 8):
                for h in range(low - 1, low + 8):
                    r = math.sqrt(a * a + b * b + (1.25 * (h - low - 1.5)) ** 2)
                    if r < 7:
                        if r >= 5.6 or h <= low:
                            s.put(x + a, h, z + b, *mix(hsh(a, h, b, 431), *walls))
                        elif h == low + 1:
                            s.put(x + a, h, z + b, *mix(hsh(a, b, 432), *tiles))
                        else:
                            s.put(x + a, h, z + b, *AIR2)
        well = (round(x - ux * 8), round(z - uz * 8))
        bed = max(self.bed(well[0] + a, well[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1))
        for a in range(-2, 3):
            for b in range(-2, 3):
                if max(abs(a), abs(b)) < 2:
                    s.put(well[0] + a, low - 2, well[1] + b, "sea_lantern")
                    for h in range(low - 1, bed + 1):
                        s.put(well[0] + a, h, well[1] + b, "water")
                else:  # its rim, on the bed of the lake
                    s.put(well[0] + a, self.bed(well[0] + a, well[1] + b), well[1] + b, "prismarine_bricks")
        for t in np.arange(0, 6.2, 0.4):
            c = (round(well[0] + ux * t), round(well[1] + uz * t))
            for a, b in ((0, 0), (1, 0), (0, 1)):
                for h in (low - 1, low):
                    s.put(c[0] + a, h, c[1] + b, "water")
        for a in (-1, 0, 1):  # the way up in the room: its water is level with the floor
            for b in (-1, 0, 1):
                for h in (low - 1, low, low + 1):
                    s.put(round(well[0] + ux * 5.4) + a, h, round(well[1] + uz * 5.4) + b, "water")
        face = ("west" if ux > 0 else "east") if abs(ux) > abs(uz) else ("north" if uz > 0 else "south")
        cx, cz = round(x + ux * 3.4), round(z + uz * 3.4)
        s.put(cx, low + 2, cz, *BRICK.full)
        chest(s, cx, low + 3, cz, face, f"Grotte du lac {k + 1}")
        for side in (-1, 1):
            s.put(round(cx - uz * 2.4 * side), low + 2, round(cz + ux * 2.4 * side), "sea_lantern")

    def bed(self, x, z):
        """Highest solid block under the water of the lake."""
        y = LAKE
        while self.s.name(x, y, z).split("[")[0] in ("water", "air", "seagrass"):
            y -= 1
        return y
