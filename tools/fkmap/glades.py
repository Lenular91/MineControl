"""One monument in each garden, the mouth of its mine, and the great gate that stands in the sea."""

import math

from grid import SEA, cell, world
from houses import golden, hokora, house, shrine
from kit import (
    AIR2,
    ASH,
    BLACK,
    BRICK,
    DARK,
    GLOW,
    HUNG,
    JADE,
    NIGHT,
    RED,
    SPRUCE,
    beam,
    door,
    fence,
    lane,
    level_of,
    line_cells,
    log,
    mix,
    pavilion,
    stone_lantern,
    strongbox,
    terrace,
    torii,
)
from land import GLADE, GROUND
from scene import Frame, hsh, spin
from trees import LILAC, VIOLET
from ways import NAMES, POSTS

STONES = (
    (("stone", None), 3),
    (("andesite", None), 2),
    (("cobblestone", None), 1.4),
    (("mossy_cobblestone", None), 1.2),
)


class Glades:
    def __init__(self, ground):
        self.g, self.s = ground, ground.s
        for k, build in enumerate((self.ice, self.temple, self.tea, self.gold, self.wisteria)):
            x, z = cell(k, *GLADE)
            f = Frame(self.s, x, GROUND, z, spin(k, *GLADE, GLADE[0] + 4, 60))
            build(f)
            lane(self.g, [door(f, 9), world(k, 326, 74)], 1.4)
            self.mouth(k)
            self.harbour(k)

    def disc(self, f, r, paint, seed):
        """Columns of an irregular pond: calls paint(a, b, distance to the edge)."""
        m = math.ceil(r) + 1
        for a in range(-m, m + 1):
            for b in range(-m, m + 1):
                d = r + 0.9 * math.sin(3 * math.atan2(b, a) + seed) - math.hypot(a, b)
                if d > -1.2:
                    paint(a, b, d)

    def lit(self, f, spots, tall=1):
        for a, b in spots:
            x, _, z = f.at(a, 0, b)
            y = level_of(self.g, x, z)
            if self.s.free(x, y + 1, z):
                stone_lantern(self.s, x, y, z, tall)

    # --------------------------------------------------------------------------- the monuments
    def ice(self, f):
        """Yuki: a pavilion on a frozen pond."""
        terrace(self.g, f, 11, 11, 10)

        def paint(a, b, d):
            q = hsh(a, b, 501)
            if d > 0:
                f.put(a, 0, b, *mix(q, (("packed_ice", None), 6), (("blue_ice", "packed_ice"), 2)))
                f.put(a, -1, b, "packed_ice")
            elif q < 0.7:
                f.put(a, 0, b, *mix(q / 0.7, *STONES))

        self.disc(f, 9.4, paint, 1)
        for b in range(-11, -3):
            for a in (-1, 0, 1):
                f.put(a, 0, b, *(ASH.full if hsh(a, b, 502) < 0.8 else BRICK.full))
        pavilion(f, 3, 5, tile=JADE)
        f.put(0, 5, 0, *beam("x"))
        for a in (-2, -1, 1, 2):
            f.put(a, 5, 0, *beam("x"))
        f.put(0, 4, 0, *HUNG)
        f.put(0, 1, 2, *BLACK)
        strongbox(f, 0, 2, 2, "Pavillon de glace (Yuki)")
        for a, b, h in ((-7, 6, 7), (-8, 3, 4), (7, 7, 6), (8, 4, 3), (0, 9, 5), (3, 9, 3)):  # needles of ice
            for y in range(1, h + 1):
                f.put(a, y, b, "packed_ice")
                if y < h * 0.6:
                    for da, db in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                        if hsh(a + da, y, b + db) < 1.1 - y / h:
                            f.put(
                                a + da,
                                y,
                                b + db,
                                *mix(
                                    hsh(a, y, db), (("packed_ice", None), 2), (("blue_ice", "packed_ice"), 1)
                                ),
                            )
        self.lit(f, ((-3, -10), (3, -10), (-8, -6), (8, -6)))

    def temple(self, f):
        """Momiji: a red temple behind its gate."""
        terrace(self.g, f, 9, 10, 10)
        for b in range(-11, -7):
            for a in (-1, 0, 1):
                f.put(a, 0, b, *(ASH.full if hsh(a, b, 503) < 0.7 else BRICK.full))
        c = shrine(f, 4, 4, 5, post=RED)
        strongbox(f, *c, "Temple des érables (Momiji)")
        torii(f, 3, 7, b=-10)
        self.lit(f, ((-3, -8), (3, -8), (-8, -8), (8, -8), (-8, 8), (8, 8)), 2)

    def tea(self, f):
        """Take: a tea house behind a bamboo hedge."""
        s = self.s
        terrace(self.g, f, 10, 10, 10, ("moss_block", "grass_block"))
        g = Frame(s, *f.at(0, 0, 2), f.t)
        house(
            g,
            5,
            4,
            4,
            tile=NIGHT,
            kind="spruce",
            wall=("bamboo_mosaic", "birch_planks"),
            rooms=(
                (-4, 0, ("lime_carpet", None)),
                (-4, 1, ("lime_carpet", None)),
                (4, 0, ("lime_carpet", None)),
                (3, 1, ("spruce_slab[type=top]", None)),
            ),
        )
        g.put(0, 2, 3, *BLACK)
        strongbox(g, 0, 3, 3, "Maison de thé (Take)")
        for a in range(-10, 11):
            for b in range(-10, 11):
                if max(abs(a), abs(b)) == 10 and not (b == -10 and abs(a) < 2):
                    f.put(a, 1, b, "bamboo_fence", "birch_fence")
                    if (a + b) % 5 == 0:
                        f.put(a, 2, b, "bamboo_fence", "birch_fence")
        for i in range(5):  # stepping stones
            f.put((-1) ** i if i % 3 else 0, 0, -9 + i, *ASH.full)
            f.put(0, 0, -9 + i, *mix(hsh(i, 504), *STONES))
        f.put(5, 1, -6, "water_cauldron[level=3]")
        f.put(6, 1, -6, *fence("jungle"))
        f.put(6, 2, -6, "bamboo_slab[type=bottom]", "birch_slab[type=bottom]")
        self.lit(f, ((-5, -7), (3, -8), (8, 7), (-8, 8)))
        for a, b in ((-13, -4), (13, 3), (-12, 9), (11, 13), (0, 14)):
            x, _, z = f.at(a, 0, b)
            self.g.forest.plant("bambou", x, z, seed=abs(a) % 3)

    def gold(self, f):
        """Ichō: the golden pavilion, over its pond."""
        terrace(self.g, f, 12, 12, 10)

        def paint(a, b, d):
            q = hsh(a, b, 505)
            if d > 0:
                f.put(a, 0, b, "water")  # level with the ground: whoever falls in can climb out
                f.put(a, -1, b, *(("water", None) if d > 1.6 else ("clay", None)))
                f.put(a, -2, b, *mix(q, (("clay", None), 2), (("sand", None), 2)))
            elif q < 0.75:
                f.put(a, 0, b, *mix(q / 0.75, *STONES))

        self.disc(f, 10.6, paint, 4)
        c = golden(f)
        strongbox(f, *c, "Pavillon d'or (Ichō)")
        for a in (-1, 0, 1):  # its bridge
            for b in range(-13, -6):
                f.put(a, 0, b, *SPRUCE.full)
                for h in (1, 2, 3):
                    f.put(a, h, b, *AIR2)
        for a in (-2, 2):
            for b in range(-12, -6):
                f.put(a, 0, b, *DARK.full)
                f.put(a, 1, b, *fence("dark_oak"))
            for b in (-12, -7):
                f.put(a, 2, b, *GLOW)
        for a, b in ((9, 3), (-9, -4), (8, -7), (-8, 6), (3, 10)):  # lily pads
            if self.s.name(*f.at(a, 0, b)) == "water":
                f.put(a, 1, b, "lily_pad")
        self.lit(f, ((-4, -12), (4, -12)))

    def wisteria(self, f):
        """Fuji: a pergola covered with wisteria, a small shrine at its end."""
        terrace(self.g, f, 7, 12, 10)
        h = 5
        for b in range(-12, 4, 5):
            for a in (-3, 3):
                for y in range(1, h):
                    f.put(a, y, b, *(BLACK if y == 1 else beam("y")))
        for b in range(-13, 5):
            for a in range(-4, 5):
                q = hsh(a, b, 506)
                if abs(a) == 3 or (b + 12) % 5 == 0:
                    f.put(a, h, b, *(beam("z") if abs(a) == 3 else beam("x")))
                if q < 0.86:
                    f.put(a, h + 1, b, *mix(hsh(a, b, 507), *VIOLET))
                if abs(a) in (1, 2, 4) and q > 0.45 and (abs(a) != 4 or b % 3):
                    for y in range(h, h - 1 - int(3.2 * hsh(a, b, 508) * (1.3 if abs(a) == 4 else 0.7)), -1):
                        if self.s.free(*f.at(a, y, b)):
                            f.put(a, y, b, *mix(hsh(a, y, b), *LILAC))
            for a in (-1, 0, 1):
                f.put(
                    a,
                    0,
                    b,
                    *mix(
                        hsh(a, b, 509),
                        (ASH.full, 3),
                        (("stone_bricks", None), 2),
                        (("mossy_cobblestone", None), 1),
                    ),
                )
        for b in (-10, -5, 0):
            f.put(0, h - 1, b, *HUNG)
        g = Frame(self.s, *f.at(0, 0, 8), f.t)
        c = shrine(g, 2, 2, 3, tile=NIGHT)
        strongbox(g, *c, "Treille des glycines (Fuji)")
        self.lit(f, ((-5, -12), (5, -12), (-6, 5), (6, 5)))

    # ----------------------------------------------------------------------- the mouth of the mine
    def mouth(self, k):
        """A timber gate in the hillside, a cart track, a heap of rubble."""
        s, g, kind = self.s, self.g, POSTS[k]
        x, z = cell(k, 342, -84)
        f = Frame(s, x, 0, z, spin(k, 342, -84, 343, -60))
        y = min(
            (h for h in range(60, 78) if not s.free(x, h, z) and s.free(x, h + 1, z) and s.free(x, h + 2, z)),
            default=69,
        )
        f.y = y
        for b in (0, 3):
            for a in (-4, 4):
                for h in range(-2, 6):
                    f.put(a, h, b, *log(kind))
            for a in range(-5, 6):
                f.put(a, 6, b, *beam("x", kind))
                if b == 0:
                    f.put(a, 7, b, *(beam("x", kind) if abs(a) < 5 else AIR2))
            for a in range(-3, 4):
                for h in range(1, 6):
                    f.put(a, h, b, *AIR2)
            for a in (-3, 3):
                f.put(a, 5, b, f"{kind}_stairs[facing={'west' if a < 0 else 'east'},half=top]")
        for a in (-2, 2):
            f.put(a, 5, 0, *HUNG)
        for a in range(-2, 3):
            f.put(a, 7, -1, *AIR2)
        f.put(0, 6, -1, "oak_wall_sign[facing=north]")
        s.tile(*f.at(0, 6, -1), kind="sign", lines=["", "Mine de", NAMES[k], ""])
        for a, b in ((-6, -2), (6, -1)):  # barrels and lamps beside the gate
            x, _, z = f.at(a, 0, b)
            h = level_of(g, x, z)
            if s.free(x, h + 1, z):
                s.put(x, h + 1, z, "barrel[facing=up]", "spruce_planks")
                s.put(x, h + 2, z, *GLOW)

    # ------------------------------------------------------------------------- the gate in the sea
    def harbour(self, k):
        """Where a cherry petal is cleft: a jetty, and a great gate with its feet in the water."""
        s, g = self.s, self.g
        x, z = cell(k, 434, 0)
        f = Frame(s, x, SEA - 1, z, spin(k, 434, 0, 300, 0))
        torii(f, 8, 21, 1)
        for side in (-8, 8):
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for h in range(0, -30, -1):
                        if s.name(*f.at(side + i, h, j)) != "water":
                            break
                        f.put(side + i, h, j, *BLACK)
        cells, _ = line_cells(world(k, 392, 0), world(k, 426, 0), 1.6)
        deck = {}
        for a, b, t, _ in cells:
            if level_of(g, a, b) <= SEA:
                deck[a, b] = t
        a0, b0 = cell(k, 426, 0)
        for a in range(-3, 4):
            for b in range(-3, 4):
                deck[a0 + a, b0 + b] = 99 if max(abs(a), abs(b)) == 3 else 50
        for (a, b), t in deck.items():
            s.put(a, SEA + 1, b, *(DARK.full if t == 99 else SPRUCE.full))
            for h in (2, 3, 4):
                s.put(a, SEA + h, b, *AIR2)
            post = (
                t == 99
                and (a - a0, b - b0) in ((3, 3), (-3, 3), (3, -3), (-3, -3))
                or t < 50
                and round(t) % 8 == 0
                and hsh(a, b) < 0.45
            )
            if post:
                for h in range(SEA, 30, -1):
                    if s.name(a, h, b) != "water":
                        break
                    s.put(a, h, b, *log("dark_oak"))
        for a in (-3, 3):
            for b in (-3, 3):
                s.put(a0 + a, SEA + 2, b0 + b, *fence("dark_oak"))
                s.put(a0 + a, SEA + 3, b0 + b, *GLOW)
        hokora(Frame(s, a0, SEA + 1, b0, spin(k, 426, 0, 300, 0)), f"Torii de la mer ({NAMES[k]})")
        lane(g, [world(k, 372, 0), world(k, 410, 0)], 1.6)
