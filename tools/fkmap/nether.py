"""The Nether of the map: a closed cavern in the shape of the cherry blossom, that nobody can dig out of.

The portal stands in the middle, on an island in a lake of lava. Five bridges lead to five temples, each with
a blaze spawner; between them, five gardens of nether wart. The same things in each fifth, whoever comes first.

Nothing can burn: blazes set fire to wood and wool. Nothing spawns by itself either: in recent versions only
endermen live in this biome, and they need darker places; in Minecraft 1.8 the biome has no monster at all.
"""

import math

import numpy as np

from blocks import parse
from centre import spirit_gate
from check import Walk, burning, floating, loose
from grid import BU, BV, HALF, PHI, TURN, N, R, U, V, cell, fair, speck, world
from kit import (
    BLACK,
    CHAIN,
    GLOW,
    HUNG,
    NIGHT,
    RED,
    TILE,
    hipped,
    lamp_post,
    mix,
    pavilion,
    red_bridge,
    torii,
)
from light import lights
from scene import AIR, Frame, Scene, hsh, spin

SIDE = (
    512  # blocks on a side: all bedrock around the cavern, so that nothing has to be generated in sight of it
)
FLOOR = 40  # highest solid block of the ground
LAVA = 36  # highest block of the lake
ROOF = 128
ISLAND, SHORE = 15.5, 27  # the lake lies between them
TEMPLE = 46  # distance of the temples, on the petals
GARDEN = 37  # distance of the gardens, on the bays
CRUST = 5  # rock to dig before the bedrock
LIT = 8  # no enderman where the light of the blocks reaches this
KINDS = (("warped_forest", 14),)  # recent name, number in Minecraft 1.8 (the mushroom island)
SAFE = (  # what the building kit makes of wood, in materials that do not burn: (part of the name, recent, 1.8)
    ("_planks", "crimson_planks", "nether_bricks"),
    ("_slab", "crimson_slab", "nether_brick_slab"),
    ("_stairs", "crimson_stairs", "nether_brick_stairs"),
    ("_fence", "crimson_fence", "nether_brick_fence"),
    ("_trapdoor", "crimson_trapdoor", "iron_trapdoor"),
    ("_log", "stripped_crimson_stem", "black_terracotta"),
)
WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry")
GROUND = (
    (("crimson_nylium", "netherrack"), 5),
    (("nether_wart_block", "red_terracotta"), 3),
    (("netherrack", None), 3),
    (("blackstone", "black_terracotta"), 1),
)
WALL = (
    (("netherrack", None), 6),
    (("blackstone", "black_terracotta"), 2.4),
    (("basalt[axis=y]", "gray_terracotta"), 1.4),
    (("nether_wart_block", "red_terracotta"), 1),
    (("nether_quartz_ore", None), 0.35),
)
PATH = (
    (("polished_blackstone_bricks", "nether_bricks"), 4),
    (("cracked_polished_blackstone_bricks", "nether_bricks"), 1.4),
    (("red_nether_bricks", "nether_bricks"), 1),
)
BLOSSOM = (  # leaves of the red cherry trees
    (("nether_wart_block", "red_terracotta"), 4),
    (("pink_concrete", "pink_terracotta"), 3),
    (("magenta_terracotta", None), 1.4),
    (("shroomlight", "glowstone"), 0.45),
)


class Nether:
    def __init__(self):
        self.s = Scene()
        self.cavern()
        self.dress()
        self.island()
        for k in range(5):
            self.bridge(k)
            self.temple(k)
            self.garden(k)
            self.falls(k)
        self.trees()
        self.posts()
        self.stars()
        self.fireproof()
        self.lamps = self.light()

    # ------------------------------------------------------------------------------- the rock
    def cavern(self):
        a, p = self.s.a, self.s.p
        theta = PHI - np.round(PHI / TURN) * TURN
        rim = 50 + 13 * np.cos(2.5 * theta) + 1.6 * fair(7, 901)
        inside = np.clip(1 - (R / rim) ** 2, 0, 1)
        self.roof = np.round(FLOOR + 9 + 20 * np.sqrt(inside) + 1.7 * fair(4, 902)).astype(int)
        edge = 1.2 * fair(6, 903)
        lake = (ISLAND + 0.5 * edge < R) & (SHORE + edge > R)
        hills = np.clip(np.round(0.8 * fair(8, 904)), 0, 2) * ((R > SHORE + 6) & (rim - 3 > R))
        self.top = np.where(lake, LAVA - 3, FLOOR + hills).astype(int)
        self.land = (rim > R) & ~lake
        self.lake = lake
        self.rim = rim
        y = np.arange(ROOF)[:, None, None]
        room = (y > self.top) & (y <= self.roof) & (rim > R)
        a[:ROOF] = p("bedrock")
        near = room.copy()
        for _ in range(CRUST):
            wide = near.copy()
            for axis in range(3):
                wide |= np.roll(near, 1, axis) | np.roll(near, -1, axis)
            near = wide
        a[:ROOF][near] = p("netherrack")
        a[:ROOF][room] = AIR
        a[:ROOF][room & (y <= LAVA)] = p("lava")

    def dress(self):
        """Other rocks on what can be seen."""
        a, p = self.s.a[:ROOF], self.s.p
        empty = (a == AIR) | (a == p("lava"))
        seen = np.zeros_like(empty)
        for axis in range(3):
            seen |= np.roll(empty, 1, axis) | np.roll(empty, -1, axis)
        ground = np.zeros_like(empty)
        ground[:-1] = empty[1:]
        for y, z, x in np.argwhere(seen & (a == p("netherrack"))):
            on_top = ground[y, z, x] and y >= FLOOR
            q = 0.55 * hsh(x // 3, y // 2, z // 3, 905) + 0.45 * hsh(x, y, z, 906)
            q = min(0.999, max(0, (q - 0.5) * 1.35 + 0.5))
            a[y, z, x] = p(*mix(q, *(GROUND if on_top else WALL)))
        theta = np.abs(R - SHORE - 4.5) < 1.7
        way = (
            theta
            | (np.abs(V) < 2.2) & (U > SHORE) & (U < TEMPLE)
            | (np.abs(BV) < 1.7) & (BU > SHORE) & (GARDEN > BU)
        )
        for z, x in np.argwhere(way & self.land):
            a[self.top[z, x], z, x] = p(*mix(hsh(x, z, 907), *PATH))
        # teeth of rock under the roof
        for z, x in np.argwhere((speck(908) < 0.05) & (self.rim - 4 > R)):
            for h in range(int(1 + 5 * hsh(x, z, 909))):
                a[self.roof[z, x] - h, z, x] = p("blackstone", "black_terracotta")

    # ------------------------------------------------------------------------------- the middle
    def island(self):
        s = self.s
        for x in range(-16, 17):
            for z in range(-16, 17):
                r, t = math.hypot(x + 0.5, z), math.atan2(x + 0.5, -z)
                if r > ISLAND - 1.5 or s.free(x, FLOOR, z):
                    continue
                petal = 7.5 + 4.5 * abs(math.cos(2.5 * t))
                block = (
                    BLACK
                    if abs(r - petal) < 0.7 or r > ISLAND - 2.6
                    else mix(hsh(x, z, 911), (RED, 3), (("pink_concrete", "pink_terracotta"), 2))
                    if r < petal
                    else mix(hsh(x, z, 912), *PATH)
                )
                s.put(x, FLOOR, z, *block)
        spirit_gate(s, FLOOR, rope=("yellow_terracotta", None))
        for k in range(5):
            x, z = cell(k + 0.5, 11.5, 0)
            lamp_post(s, x, FLOOR, z)

    def bridge(self, k):
        red_bridge(
            self.s,
            world(k, ISLAND - 2.5, 0),
            world(k, SHORE + 3, 0),
            FLOOR,
            FLOOR,
            half=2.2,
            rise=1.6,
            deck=NIGHT,
            lamps=8,
            piers=False,
        )
        f = Frame(self.s, *self.at(k, SHORE + 5, 0), spin(k, SHORE + 5, 0, 0, 0))
        if k == 0:  # the axes of the others are not those of the world: posts would stand on the way
            torii(f, 4, 7, lamps=True)

    def at(self, k, u, v):
        x, z = cell(k, u, v)
        return x, FLOOR, z

    def flat(self, f, half, block):
        """Level ground under a building."""
        for a in range(-half, half + 1):
            for b in range(-half, half + 1):
                for h in range(1, 7):
                    f.put(a, h, b, "air")
                for h in range(-3, 1):
                    f.put(a, h, b, *(block if h == 0 else ("netherrack", None)))

    # ------------------------------------------------------------------------------- the temples
    def temple(self, k):
        """An open temple on a dais. The spawner stands high in the middle: blazes appear around it, players fight from the steps."""
        x, y, z = self.at(k, TEMPLE, 0)
        low = Frame(self.s, x, y, z, spin(k, TEMPLE, 0, 0, 0))
        self.flat(low, 7, NIGHT.full)
        f = Frame(self.s, x, y + 1, z, low.t)
        for i in range(-6, 7):
            for side, face in ((-6, "south"), (6, "north")):
                f.put(i, 0, side, *NIGHT.stairs(face))
            for side, face in ((-6, "east"), (6, "west")):
                f.put(side, 0, i, *NIGHT.stairs(face))
        for a in (-6, 6):
            for b in (-6, 6):
                f.put(a, 0, b, *BLACK)
                f.put(a, 1, b, *GLOW)
        top = pavilion(f, 5, 7, floor=NIGHT)
        hipped(f, 3, 3, top - 1, (0, 1, 3, 5), lamps=False)
        for a in range(-4, 5):
            for b in range(-4, 5):
                if max(abs(a), abs(b)) == 2:
                    f.put(a, 0, b, *RED)
        for a in (-5, 5):  # a post on each side of the four ways in, and bars in the corners
            for b in (-2, 2):
                for h in range(1, 7):
                    f.put(a, h, b, *RED)
                    f.put(b, h, a, *RED)
            for b in (-4, -3, 3, 4):
                for h in (1, 2):
                    f.put(a, h, b, "crimson_fence", "nether_brick_fence")
                    f.put(b, h, a, "crimson_fence", "nether_brick_fence")
        f.put(0, 1, 0, *BLACK)
        f.put(0, 2, 0, "crying_obsidian", "obsidian")
        f.put(0, 3, 0, "spawner")
        self.s.tile(*f.at(0, 3, 0), kind="spawner", beast="blaze")
        for a, b in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            f.put(a, 0, b, "shroomlight", "glowstone")
        for a, b in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
            f.put(a, 6, b, *CHAIN)
            f.put(a, 5, b, *HUNG)

    # ------------------------------------------------------------------------------- the gardens
    def garden(self, k):
        """Three beds of soul sand covered with ripe nether wart: 81 plants, that anyone can plant again."""
        f = Frame(self.s, *self.at(k + 0.5, GARDEN, 0), spin(k + 0.5, GARDEN, 0, 0, 0))
        self.flat(f, 6, NIGHT.full)
        for a in range(-5, 6):
            for b in range(-4, 5):
                if abs(a) == 2:
                    f.put(a, 0, b, *mix(hsh(a, b, k, 913), *PATH))
                else:
                    f.put(a, 0, b, "soul_sand")
                    f.put(a, 1, b, "nether_wart[age=3]")
        for a in (-6, 6):
            for b in (-6, 6):
                for h in (1, 2):
                    f.put(a, h, b, *RED)
                f.put(a, 3, b, "pearlescent_froglight", "sea_lantern")
                f.put(a, 4, b, *TILE.slab())
        for a in (-2, 2):  # lanterns over the paths, held by a beam
            for b in (-5, 5):
                for h in range(1, 5):
                    f.put(a, h, b, "crimson_fence", "nether_brick_fence")
            for b in range(-5, 6):
                f.put(a, 5, b, *RED)
            for b in (-2, 2):
                f.put(a, 4, b, *HUNG)

    def falls(self, k):
        """Lava that falls from the roof into the lake."""
        x, z = cell(k + 0.5, 21.5, 0)
        i, j = z + HALF, x + HALF
        y = int(self.roof[i, j]) + 1
        for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            for h in range(-2, 4):
                self.s.put(x + a, y + h, z + b, "blackstone", "black_terracotta")
        self.s.put(x, y + 1, z, "lava")
        for h in range(LAVA + 1, y + 1):
            self.s.put(x, h, z, "lava[level=8]")

    # ------------------------------------------------------------------------------- the rest
    def trees(self):
        """Red cherry trees that do not burn, the same in each fifth."""
        for u, v, tall in ((37, 14, 7), (37, -14, 6), (54, 10.5, 6), (54, -10.5, 7)):
            for k in range(5):
                x, z = cell(k, u, v)
                y = int(self.top[z + HALF, x + HALF])
                if not self.land[z + HALF, x + HALF]:
                    continue
                for h in range(1, tall + 1):
                    self.s.put(x, y + h, z, "crimson_hyphae[axis=y]", "brown_terracotta")
                for a in range(-4, 5):
                    for b in range(-4, 5):
                        r = math.hypot(a, b)
                        if r > 4.2 + 0.6 * hsh(a, b, k, 914):
                            continue
                        high = round(2.6 * math.sqrt(max(0, 1 - (r / 4.9) ** 2)))
                        for h in range(-1 if r > 2.6 else 0, high + 1):
                            c = x + a, y + tall + h, z + b
                            if self.s.free(*c):
                                self.s.put(*c, *mix(hsh(*c, 915), *BLOSSOM))
                        if r > 3 and hsh(a, b, k, u, 916) < 0.2:
                            for h in range(1, 2 + int(2 * hsh(a, b, 917))):
                                if self.s.free(x + a, y + tall - 1 - h, z + b):
                                    self.s.put(
                                        x + a, y + tall - 1 - h, z + b, "nether_wart_block", "red_terracotta"
                                    )

    def posts(self):
        for k in range(5):
            for t in (0.22, 0.36, 0.64, 0.78):
                x, z = cell(k + t, SHORE + 7.2, 0)
                y = int(self.top[z + HALF, x + HALF])
                if self.land[z + HALF, x + HALF] and all(self.s.free(x, y + h, z) for h in range(1, 5)):
                    lamp_post(self.s, x, y, z)

    def stars(self):
        """Lights under the roof."""
        s = self.s
        for z, x in np.argwhere((speck(918) < 0.012) & (self.rim - 5 > R)):
            y = int(self.roof[z, x])
            x, z = int(x) - HALF, int(z) - HALF
            if not s.free(x, y, z) or not all(s.free(x, y - h, z) for h in range(9)):
                continue
            if hsh(x, z, 919) < 0.45:
                for h in range(1 + int(5 * hsh(x, z, 920))):
                    s.put(x, y - h, z, *CHAIN)
                s.put(x, y - h - 1, z, *HUNG)
            else:
                for a, b, c in ((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0)):
                    if hsh(x + a, y - b, z + c, 921) < 0.8 and s.free(x + a, y - b, z + c):
                        s.put(x + a, y - b, z + c, "glowstone")

    def fireproof(self):
        """The building kit is made of wood: change it, in the drawing itself."""
        p, a = self.s.p, self.s.a
        change = np.arange(len(p.pairs) + 200, dtype=a.dtype)
        for i, pair in enumerate(list(p.pairs)):
            out = []
            for side, state in enumerate(pair):
                name, bracket, rest = state.partition("[")
                bare = name.removeprefix("stripped_")
                part = next((s for s in SAFE if bare.endswith(s[0]) and bare[: -len(s[0])] in WOODS), None)
                if part:
                    keep = bracket + rest if side == 0 or part[0] not in ("_planks", "_log", "_fence") else ""
                    state = part[1 + side] + keep
                out.append(state)
            change[i] = p(*out)
        self.s.a = change[a]

    def light(self):
        """Lamps in the ground until no walkable place is dark. Returns how many."""
        s, m, n = self.s, 80, 0
        lamp, box = s.p("shroomlight", "glowstone"), np.s_[:, HALF - m : HALF + m, HALF - m : HALF + m]
        while True:
            a = s.a[:ROOF][box]
            dark = np.zeros(a.shape, bool)
            solid = np.array(
                [
                    parse(t)[0] not in ("air", "lava", "nether_wart", "spawner") and "slab" not in t
                    for t, _ in s.p.pairs
                ]
            )[a]
            stand = np.zeros(a.shape, bool)
            stand[1:-1] = solid[:-2] & (a[1:-1] == AIR) & (a[2:] == AIR)
            for side in (0, 1):
                dark |= lights(a, [t[side] for t in s.p.pairs], old=side == 1)[0] < LIT
            dark &= stand
            dark[ROOF - 4 :] = False
            dark[: FLOOR - 1] = False
            places = np.argwhere(dark)
            if not len(places):
                return n
            taken = []
            for y, z, x in places[np.argsort([hsh(*c, 922) for c in places], kind="stable")]:
                if all(abs(y - b) + abs(z - c) + abs(x - d) > 9 for b, c, d in taken):
                    taken.append((y, z, x))
                    a[y - 1, z, x] = lamp
            n += len(taken)


def inspect(s):
    """What is wrong in this Nether, for both versions."""
    wrong = []
    for side, version in enumerate(("recent", "1.8")):
        states = [pair[side] for pair in s.p.pairs]
        a = s.a[:150]
        found = loose(a, states) + floating(a, states) + burning(a, states)
        wrong += [f"Nether, {version}: {place}" for place in found]
        walk = Walk(a, states)
        start = walk.near(0, FLOOR + 2, 1, 1)[0]
        go, back = walk.reach(start), walk.reach(start, True)
        for k in range(5):
            for what, place in (("temple", cell(k, TEMPLE, 0)), ("garden", cell(k + 0.5, GARDEN, 0))):
                nodes = walk.near(place[0], FLOOR + 1, place[1], 3, 1)
                if not any(go[i] >= 0 and back[i] >= 0 for i in nodes):
                    wrong.append(f"Nether, {version}: nobody reaches the {what} {k}")
        there = np.flatnonzero((go >= 0) & (back < 0))
        wrong += [f"Nether, {version}: no way back from {walk.place(int(i))}" for i in there[:5]]
        far = [walk.place(int(i)) for i in np.flatnonzero(go >= 0)[::50]]
        if max(math.hypot(x, z) for x, _, z in far) > 75:
            wrong.append(f"Nether, {version}: it is open")
    return wrong


def biomes():
    return np.zeros((SIDE // 4, SIDE // 4), np.uint8)


def shipped(a):
    """The blocks that are shipped."""
    return a[:, HALF - SIDE // 2 : HALF + SIDE // 2, HALF - SIDE // 2 : HALF + SIDE // 2]


assert N >= SIDE
