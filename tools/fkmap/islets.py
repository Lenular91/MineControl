"""The five islets: the hill of the foxes, the castle, the harbour, the great pagoda and the mountain."""

import itertools
import math

from grid import HALF, SEA, TURN, cell, world
from houses import ashlar, castle, hokora, house, pagoda, ship, shrine, storehouse
from kit import (
    AIR2,
    ASH,
    BLACK,
    BRICK,
    DARK,
    GLOW,
    HUNG,
    NIGHT,
    RED,
    SPRUCE,
    TILE,
    WHITE,
    door,
    fence,
    lane,
    level_of,
    line_cells,
    log,
    mix,
    red_bridge,
    sign,
    stone_lantern,
    strongbox,
    terrace,
    torii,
)
from land import CLIMB, FUJI, FUJI_AT, HILL, ISLET, KEEP, LANDING, PAGODA, mountain_way, torii_way
from scene import Frame, hsh, spin

NAMES = ("Colline des renards", "Château en ruine", "Port des jonques", "Grande pagode", "Mont Fuji")


class Islets:
    def __init__(self, ground):
        self.g, self.s = ground, ground.s
        self.bridges()
        for k in range(5):
            self.exit(k)
            self.vault(k)
        self.foxes()
        self.keep()
        self.port()
        self.tower()
        self.mountain()

    def on_ground(self, k, u, v, look):
        x, z = cell(k, u, v)
        return Frame(self.s, x, level_of(self.g, x, z), z, spin(k, u, v, *look))

    def lit(self, k, spots, tall=1):
        for u, v in spots:
            x, z = cell(k, u, v)
            y = level_of(self.g, x, z)
            if self.g.land.land[z + HALF, x + HALF] and self.s.free(x, y + 1, z):
                stone_lantern(self.s, x, y, z, tall)

    # ----------------------------------------------------------------------------------- access
    def bridges(self):
        """Two red bridges for each islet, one from each neighbour."""
        g = self.g
        for k in range(5):
            for side in (-1, 1):
                garden, v = (k, 146) if side < 0 else ((k + 1) % 5, -146)
                p = world(garden, 373, v)
                q = world(k + 0.5, LANDING, side * (53 if k == FUJI else 46))
                n = math.dist(p, q)
                at = lambda t, p=p, q=q, n=n: (p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n)
                high = lambda t, at=at: level_of(g, *(round(c) for c in at(t)))
                a = max(t for t in range(-6, 14) if all(high(i) > SEA + 2 for i in range(-6, t + 1))) - 1.0
                b = (
                    min(
                        t
                        for t in range(round(n) - 14, round(n) + 8)
                        if all(high(i) > SEA + 1 for i in range(t, round(n) + 8))
                    )
                    + 1.0
                )
                red_bridge(self.s, at(a), at(b), high(round(a)), high(round(b)), half=2.2, rise=4.5, lamps=9)
                x, z = (round(c) for c in at(a - 3))
                f = Frame(self.s, x, level_of(g, x, z), z, spin(garden, 373, v, 373, v * 0.6))
                torii(f, 4, 8)
                lane(g, [at(a - 6), at(a)], 1.6)
                lane(g, [at(b), at(n + 3)], 1.6)

    def exit(self, k):
        """The rail around the stairs that come up from the caves."""
        s, g = self.s, self.g
        x, y, z = g.ways.exits[k]
        inwards = (k + 0.5) * TURN + math.pi / 2
        rail = {}
        for a in range(-8, 9):
            for b in range(-8, 9):
                r = math.hypot(a, b)
                if not 6.2 < r < 7.3:
                    continue
                off = abs((math.atan2(b, a) - inwards + math.pi) % (2 * math.pi) - math.pi)
                h = level_of(g, x + a, z + b)
                for up in range(1, 4):
                    s.put(x + a, max(h, y) + up, z + b, *AIR2)
                for low in range(h, y + 1):
                    s.put(x + a, low, z + b, *BRICK.full)
                if off > 0.42:
                    s.put(x + a, max(h, y) + 1, z + b, *fence("dark_oak"))
                    rail[x + a, z + b] = (off, max(h, y) + 1)
                g.paved[z + b + HALF, x + a + HALF] = True
        for want in (0.5, 1.7, 2.9):
            for side in (-1, 1):
                near = [
                    c
                    for c in rail
                    if ((math.atan2(c[1] - z, c[0] - x) - inwards + math.pi) % (2 * math.pi) - math.pi) * side
                    > 0
                ]
                c = min(near, key=lambda c: abs(rail[c][0] - want))
                h = rail[c][1]
                s.put(c[0], h + 1, c[1], *fence("dark_oak"))
                s.put(c[0], h + 2, c[1], *GLOW)
        stone_lantern(s, x, y, z, 2)
        u, v = CLIMB[k]
        a, b = cell(k + 0.5, u - 9, v + 3)
        look = spin(k + 0.5, u - 9, v, 0, 0)
        h = level_of(g, a, b)
        if s.free(a, h + 1, b):
            sign(s, a, h + 1, b, (4 * look + 8) % 16, "", "Grottes de", NAMES[k], "")

    def vault(self, k):
        """An altar in the cave under the islet."""
        s = self.s
        far = FUJI_AT if k == FUJI else ISLET
        x, z = cell(k + 0.5, far + 6, 0)
        y = g_floor(self.g.ways, x, z)
        f = Frame(s, x, y, z, spin(k + 0.5, far, 0, 0, 0))
        for a in range(-3, 4):
            for b in range(-3, 4):
                for h in range(1, 7):
                    if not s.free(*f.at(a, h, b)):
                        f.put(a, h, b, *AIR2)
                f.put(
                    a,
                    0,
                    b,
                    *(
                        ASH.full
                        if max(abs(a), abs(b)) == 3
                        else mix(hsh(a, b, 601), (BRICK.full, 3), (("mossy_stone_bricks", None), 1))
                    ),
                )
        hokora(f, f"Sous : {NAMES[k]}")
        for a, b in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
            f.put(a, 1, b, *BLACK)
            f.put(a, 2, b, *GLOW)

    # ------------------------------------------------------------------------------- the foxes
    def foxes(self):
        """A hill whose path runs under a hundred red gates."""
        s, g = self.s, self.g
        f, _, flights = torii_way()
        n = 0
        for (x0, z0), (x1, z1) in itertools.pairwise(flights):
            along_x = abs(x1 - x0) > abs(z1 - z0)
            long = round(math.dist((x0, z0), (x1, z1)))
            for i in range(2, long - 1, 2):
                x, z = round(x0 + (x1 - x0) * i / long), round(z0 + (z1 - z0) * i / long)
                gate = Frame(s, x, level_of(g, x, z), z, 1 if along_x else 0)
                for a in (-2, 2):
                    for h in range(1, 5):
                        gate.put(a, h, 0, *(BLACK if h == 1 else RED))
                    for h in range(0, -4, -1):
                        if s.free(*gate.at(a, h, 0)):
                            gate.put(a, h, 0, *BLACK)
                for a in range(-3, 4):
                    gate.put(a, 5, 0, *RED)
                    gate.put(a, 6, 0, *NIGHT.slab())
                for a in (-1, 0, 1):
                    for h in range(1, 5):
                        if not s.free(*gate.at(a, h, 0)) and "slab" not in s.name(*gate.at(a, h, 0)):
                            gate.put(a, h, 0, *AIR2)
                if n % 3 == 1:
                    gate.put(0, 4, 0, *HUNG)
                n += 1
        x, z = f.at(0, 0, 6)[::2]
        y = max(level_of(g, x + a, z + b) for a in range(-3, 4) for b in range(-3, 4))
        top = Frame(s, x, y, z, f.t)
        terrace(g, top, 7, 7, 12)
        c = shrine(top, 3, 3, 4)
        strongbox(top, *c, "Sanctuaire des renards")
        for a in (-3, 3):  # two white foxes
            for h, block in ((1, ASH.full), (2, WHITE), (3, WHITE)):
                top.put(a, h, -6, *block)
            top.put(a, 4, -6, "red_carpet")
        lane(g, [f.at(0, 0, -4)[::2], top.at(0, 0, -7)[::2]], 1.4)
        self.lit(0.5, [(HILL[0] + a, b) for a, b in ((-26, 14), (-26, -14), (10, 24), (10, -24), (22, 0))])
        for u, v, kind in (
            (HILL[0] + 12, 26, "erable_feu"),
            (HILL[0] + 20, -16, "pin"),
            (HILL[0] - 6, -36, "erable"),
            (HILL[0] - 6, 34, "pin"),
            (HILL[0] + 26, 10, "erable_feu"),
        ):
            g.forest.plant(kind, *cell(0.5, u, v), seed=2)

    # ------------------------------------------------------------------------------ the castle
    def keep(self):
        s, g = self.s, self.g
        f = self.on_ground(1.5, *KEEP, (0, 0))
        c = castle(f)
        strongbox(f, *c, "Donjon du château")
        cx, cz = f.x, f.z
        for a in range(-27, 28):  # what is left of its walls
            for b in range(-27, 28):
                m = max(abs(a), abs(b))
                x, z = cx + a, cz + b
                if m not in (22, 23) or not g.land.islet[z + HALF, x + HALF] or g.paved[z + HALF, x + HALF]:
                    continue
                ex, _, ez = g.ways.exits[1]
                high = 5.2 * hsh((x + z) // 5, 611) + 1.5 * hsh(x // 2, z // 2, 612) - 1.2
                if math.hypot(x - ex, z - ez) < 10 or g.land.walk[z + HALF, x + HALF] < 3.5:
                    continue
                y = level_of(g, x, z)
                for h in range(1, round(high) + 1):
                    s.put(x, y + h, z, *ashlar(x, y + h, z))
        for u, v, kind in (
            (KEEP[0] + 8, 31, "erable_grand"),
            (KEEP[0] - 22, 30, "erable"),
            (KEEP[0] + 4, -32, "erable_grand"),
            (KEEP[0] - 26, -28, "erable_feu"),
            (KEEP[0] + 27, 8, "erable"),
        ):
            g.forest.plant(kind, *cell(1.5, u, v), seed=1)
        self.lit(1.5, ((KEEP[0] - 20, 8), (KEEP[0] - 20, -8), (KEEP[0] - 34, 14), (KEEP[0] - 34, -12)), 2)

    # ----------------------------------------------------------------------------- the harbour
    def port(self):
        """Warehouses, piers and a junk ready to leave."""
        s, g = self.s, self.g
        k = 2.5
        y = SEA + 2
        far = max(u for u in range(ISLET, 460) if level_of(g, *cell(k, u, 0)) > SEA + 1)
        for u0, u1, v, half in ((far - 6, far + 36, 0, 2.2), (far - 12, far + 14, -25, 1.7)):
            cells, _ = line_cells(world(k, u0, v), world(k, u1, v), half)
            for a, b, t, d in cells:
                if level_of(g, a, b) >= y:
                    continue
                s.put(a, y, b, *(DARK.full if abs(d) > half - 0.8 else SPRUCE.full))
                for h in range(1, 5):
                    s.put(a, y + h, b, *AIR2)
                if abs(d) > half - 0.8 and round(t) % 6 == 0:
                    for h in range(y - 1, 25, -1):
                        if s.name(a, h, b).split("[")[0] not in ("air", "water"):
                            break
                        s.put(a, h, b, *log("dark_oak"))
                    s.put(a, y + 1, b, *fence("dark_oak"))
                    if round(t) % 12 == 0:
                        s.put(a, y + 2, b, *GLOW)
        x, z = cell(k, far + 20, 10)
        junk = Frame(s, x, SEA, z, spin(k, far + 20, 10, 0, 10))
        c = ship(junk)
        strongbox(junk, *c, "Cale de la jonque")
        for a, b, _, _ in line_cells(world(k, far + 18, 2), world(k, far + 18, 7), 1.0)[0]:  # the gangplank
            s.put(a, y, b, *SPRUCE.full)
            for h in (1, 2, 3):
                s.put(a, y + h, b, *AIR2)
        # a light at the end of the pier
        x, z = cell(k, far + 35, 0)
        f = Frame(s, x, y, z)
        for h in range(1, 12):
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if h < 9:
                        f.put(a, h, b, *(BRICK.full if h < 3 else WHITE if h % 3 else RED))
                    elif h == 9:
                        f.put(
                            a,
                            h,
                            b,
                            *("sea_lantern", None)
                            if (a, b) != (0, 0) and abs(a) + abs(b) == 1
                            else DARK.full,
                        )
                    elif h == 10:
                        f.put(a, h, b, *TILE.slab())
        f.put(0, 10, 0, *TILE.full)
        f.put(0, 11, 0, *TILE.slab())
        for u, v in ((ISLET + 12, -22), (ISLET + 12, 22)):
            f = self.on_ground(k, u, v, (ISLET + 12, 0))
            terrace(g, f, 5, 6, 14)
            storehouse(f, 4, 5, 6)
            f.put(0, 2, 4, "barrel[facing=up]", "spruce_planks")
            lane(g, [door(f, 5), world(k, u, 0)], 1.6)
        lane(
            g,
            [
                world(k, CLIMB[2][0] - 8, 10),
                world(k, ISLET + 2, 10),
                world(k, ISLET + 10, 0),
                world(k, far - 2, 0),
            ],
            2.0,
        )
        lane(g, [world(k, ISLET + 14, 0), world(k, far - 10, -25)], 1.6)
        for i, (u, v) in enumerate(
            (
                (ISLET + 24, 9),
                (ISLET + 25, 10),
                (ISLET + 24, 11),
                (ISLET + 30, -9),
                (ISLET + 31, -8),
                (ISLET + 2, -14),
                (ISLET + 3, 15),
                (ISLET + 26, 9),
            )
        ):
            x, z = cell(k, u, v)
            h = level_of(g, x, z)
            if h > SEA and s.free(x, h + 1, z):
                s.put(
                    x,
                    h + 1,
                    z,
                    *mix(
                        hsh(i, 621),
                        (("barrel[facing=up]", "spruce_planks"), 2),
                        (("spruce_planks", None), 1),
                        (("oak_planks", None), 1),
                    ),
                )
                if i % 3 == 0:
                    s.put(x, h + 2, z, *GLOW)
        self.lit(k, ((ISLET - 6, -28), (ISLET - 6, 28), (ISLET + 4, -8), (ISLET + 4, 9)), 2)
        for u, v in ((ISLET - 14, -30), (ISLET - 16, 30), (ISLET - 2, 34), (ISLET - 32, 8)):
            g.forest.plant("pin", *cell(k, u, v), seed=round(v) % 4)

    # ------------------------------------------------------------------------------ the pagoda
    def tower(self):
        g = self.g
        f = self.on_ground(3.5, *PAGODA, (0, 0))
        terrace(g, f, 13, 13, 6)
        c = pagoda(f)
        strongbox(f, *c, "Sommet de la grande pagode")
        self.lit(3.5, [(PAGODA[0] + a, b) for a, b in ((-18, -9), (-18, 9), (0, 20), (0, -20), (18, 0))], 2)
        for u, v, kind in (
            (PAGODA[0] + 6, 32, "ginkgo_grand"),
            (PAGODA[0] - 18, 30, "ginkgo"),
            (PAGODA[0] + 4, -32, "ginkgo_grand"),
            (PAGODA[0] - 20, -30, "ginkgo"),
            (PAGODA[0] + 28, 14, "ginkgo"),
            (PAGODA[0] + 28, -14, "ginkgo_petit"),
        ):
            g.forest.plant(kind, *cell(3.5, u, v), seed=1)

    # ---------------------------------------------------------------------------- the mountain
    def mountain(self):
        """Hot springs at its foot, a shrine in its crater."""
        s, g = self.s, self.g
        k = FUJI + 0.5
        cx, cz = cell(k, FUJI_AT, 0)
        low = level_of(g, cx, cz)
        for a in range(-7, 8):
            for b in range(-7, 8):
                x, z = cx + a, cz + b
                if math.hypot(a, b) + 0.8 * hsh(a, b, 631) < 6.6 and not g.paved[z + HALF, x + HALF]:
                    y = level_of(g, x, z)
                    s.put(
                        x,
                        y,
                        z,
                        *mix(
                            hsh(a, b, 633),
                            (("blackstone", "black_terracotta"), 3),
                            (("magma_block", "netherrack"), 1.3),
                            (("smooth_basalt", "cyan_terracotta"), 2),
                        ),
                    )
        out = mountain_way()[-1]
        f = Frame(s, cx, low, cz, face_to(out[0] - cx, out[1] - cz))
        hokora(f, "Cratère du mont Fuji")
        for i, (x, z) in enumerate(mountain_way()[1:-3]):  # small lanterns along the climb
            if i % 2:
                continue
            a = math.atan2(z - cz, x - cx)
            c = (round(x + math.cos(a) * 2.4), round(z + math.sin(a) * 2.4))
            y = level_of(g, *c)
            if s.free(c[0], y + 1, c[1]):
                s.put(c[0], y + 1, c[1], *fence("dark_oak"))
                s.put(c[0], y + 2, c[1], *GLOW)
        # the springs and their bath house
        f = self.on_ground(k, 366, 33, (366, 0))
        terrace(g, f, 8, 8, 12, ("stone", None))
        for a in range(-8, 9):
            for b in range(-8, 9):
                q = hsh(a, b, 632)
                d = (
                    min(
                        math.hypot(a + 3, b + 2) - 4.2,
                        math.hypot(a - 4, b - 1) - 3.4,
                        math.hypot(a, b - 5) - 2.6,
                    )
                    + 0.7 * q
                )
                if d < 0:
                    f.put(a, 0, b, "water")
                    f.put(
                        a,
                        -1,
                        b,
                        *mix(q, (("smooth_basalt", "cyan_terracotta"), 2), (("calcite", "diorite"), 2)),
                    )
                elif d < 1.3:
                    f.put(
                        a,
                        0,
                        b,
                        *mix(
                            q,
                            (("smooth_basalt", "cyan_terracotta"), 2),
                            (("andesite", None), 2),
                            (("calcite", "diorite"), 1),
                        ),
                    )
                    if q > 0.8:
                        f.put(
                            a,
                            1,
                            b,
                            *mix(
                                hsh(b, a),
                                (("andesite_slab[type=bottom]", "cobblestone_slab[type=bottom]"), 1),
                                (("andesite", None), 0.6),
                            ),
                        )
                else:
                    f.put(
                        a, 0, b, *mix(q, (("gravel", None), 2), (("andesite", None), 2), (("stone", None), 1))
                    )
        for a, b in ((-8, -8), (8, -8), (-8, 8), (8, 8)):
            stone_lantern(s, *f.at(a, 0, b))
        f = self.on_ground(k, 366, -33, (366, 0))
        terrace(g, f, 9, 7, 14)
        house(
            f,
            6,
            4,
            along=True,
            rooms=(
                (-5, 3, ("crafting_table", None)),
                (-4, 3, ("furnace[facing=north]", None)),
                (4, 1, ("water_cauldron[level=3]", None)),
                (4, 2, ("water_cauldron[level=3]", None)),
            ),
        )
        lane(g, [door(f, 4), world(k, 366, -10)])
        for u, v, kind in (
            (372, 47, "glycine"),
            (352, 24, "glycine_rose"),
            (352, -26, "glycine"),
            (378, -46, "glycine_rose"),
        ):
            g.forest.plant(kind, *cell(k, u, v), seed=1)


def face_to(x, z):
    """Quarter turns so that the front of a building looks along (x, z)."""
    if abs(x) > abs(z):
        return 1 if x > 0 else 3
    return 2 if z > 0 else 0


def g_floor(ways, x, z):
    return ways.floor_near(x, z, 16)
