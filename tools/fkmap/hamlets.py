"""The five hamlets, between the gardens. They are the same, to the last carrot: only their place changes."""

import math

import numpy as np

from grid import HALF, cell, world
from houses import house, stall, storehouse
from kit import (
    AIR2,
    DARK,
    GLOW,
    NIGHT,
    PLASTER,
    SPRUCE,
    beam,
    door,
    fence,
    lane,
    level_of,
    red_bridge,
    sign,
    stone_lantern,
    strongbox,
    terrace,
)
from land import GROUND, RING
from scene import Frame, spin
from ways import HAMLETS

SITES = {  # (u, v, radius kept clear), in the frame of a bay
    "house": (173, 27, 10),
    "inn": (173, -27, 11),
    "cottage": (147, -38, 9),
    "store": (156, 38, 7),
    "mill": (161, -9, 8),
    "wheat": (142, 22, 7),
    "roots": (141, -15, 7),
    "melons": (157, 18, 5),
    "cows": (166, -48, 7),
    "sheep": (167, 49, 7),
    "well": (183, 9, 5),
}
ROOM = (  # inside of a house
    (-4, 3, ("crafting_table", None)),
    (-3, 3, ("furnace[facing=north]", None)),
    (-2, 3, ("cauldron", None)),
    (4, 3, ("barrel[facing=up]", "spruce_planks")),
    (4, 2, ("flower_pot", None)),
    (2, 1, ("spruce_slab[type=top]", None)),
    (2, 2, ("red_carpet", None)),
    (3, 1, ("red_carpet", None)),
)


def brook(u):
    """Middle of the stream of a bay, as in ``Land.lake_shape``."""
    return 5.0 * math.sin(u / 17.0) * (1 if u < 175 else max(0.0, min(1.0, (215 - u) / 40)))


class Hamlets:
    def __init__(self, ground):
        self.g, self.s = ground, ground.s
        for k in range(5):
            self.hamlet(k + 0.5)

    def frame(self, name, look):
        u, v, _ = SITES[name]
        x, z = cell(self.k, u, v)
        return Frame(self.s, x, GROUND, z, spin(self.k, u, v, *look))

    def hamlet(self, k):
        s, g = self.s, self.g
        self.k = k
        name = HAMLETS[int(k)]
        w = lambda u, v: world(k, u, v)
        crossing = brook(RING)
        # houses
        f = self.frame("house", (RING, 27))
        terrace(g, f, 7, 6)
        house(f, 5, 4, rooms=ROOM)
        lane(g, [door(f, 4), w(187, 27)])
        f = self.frame("inn", (RING, -27))
        terrace(g, f, 8, 7)
        house(f, 6, 5, tile=NIGHT, rooms=[(a, b, c) for a, b, c in ROOM if a > 0], back=True)
        lane(g, [door(f, 5), w(187, -27)])
        f = self.frame("cottage", (150, 0))
        terrace(g, f, 6, 6)
        house(
            f,
            4,
            4,
            along=False,
            kind="spruce",
            rooms=((-3, 3, ("crafting_table", None)), (3, 3, ("furnace[facing=north]", None))),
        )
        lane(g, [door(f, 4), w(152, -24)])
        f = self.frame("store", (170, 38))
        terrace(g, f, 4, 6)
        storehouse(f)
        strongbox(f, 0, 2, 3, f"Réserve du hameau {name}")
        lane(g, [door(f, 4), w(161, 28), w(186, 16)])
        self.mill()
        # fields and animals
        self.field("wheat", (160, 10), lambda a, b: "wheat[age=7]")
        self.field("roots", (156, -24), lambda a, b: "carrots[age=7]" if a < 0 else "potatoes[age=7]")
        self.melons()
        self.pen("cows", (186, -40), (("cow", 3), ("pig", 2)))
        self.pen("sheep", (186, 40), (("sheep", 3), ("chicken", 4)))
        self.canes()
        # paths, bridges, stalls
        lane(g, [w(188, 14), w(168, 9), w(152, 8.5), w(149, 16)], 1.4)
        lane(g, [w(188, -13), w(174, -16.5), w(168, -21), w(152, -24), w(148, -22)], 1.4)
        lane(g, [w(152, -4), w(151, -24)], 1.2)
        lane(g, [w(152, 8.5), w(152, 5)], 1.2)
        red_bridge(
            s,
            w(152, brook(152) - 5),
            w(152, brook(152) + 5),
            GROUND,
            GROUND,
            half=1.3,
            rise=1.6,
            lamps=30,
            piers=False,
        )
        a = 7.5 / RING
        p, q = (w(RING * math.cos(t), RING * math.sin(t)) for t in (crossing / RING - a, crossing / RING + a))
        red_bridge(
            s,
            p,
            q,
            level_of(g, round(p[0]), round(p[1])),
            level_of(g, round(q[0]), round(q[1])),
            half=2.3,
            rise=1.8,
            lamps=15,
        )
        for u, v, look, cloth in ((180, -15, (RING, -15), "red"), (171, 12, (171, 0), "blue")):
            x, z = cell(k, u, v)
            f = Frame(s, x, level_of(g, x, z), z, spin(k, u, v, *look))
            terrace(g, f, 2, 2, 6)
            stall(f, cloth)
        for u, v in ((183, -21), (183, 19), (164, 25), (152, -30), (148, 11), (166, -19), (163, 7)):
            x, z = cell(k, u, v)
            if s.free(x, level_of(g, x, z) + 1, z):
                stone_lantern(s, x, level_of(g, x, z), z)
        for u, v, kind in (
            (184, -34, "sakura"),
            (164, 21, "sakura_petit"),
            (150, 30, "sakura"),
            (156, -32, "sakura_petit"),
            (184, 36, "sakura"),
        ):
            g.forest.plant(kind, *cell(k, u, v), seed=1)
        x, z = cell(k, 185.5, 4)
        look = spin(k, 185, 4, 230, 4)
        sign(s, x, level_of(g, x, z) + 1, z, (4 * look + 8) % 16, "", "Hameau", name, "")

    def mill(self):
        """A water mill, its wheel in the stream."""
        g = self.g
        u, v, _ = SITES["mill"]
        f = self.frame("mill", (u, v - 40))
        terrace(g, f, 5, 4)
        house(
            f,
            4,
            3,
            5,
            tile=NIGHT,
            wall=PLASTER,
            kind="spruce",
            along=False,
            rooms=((-3, 2, ("crafting_table", None)), (3, 2, ("barrel[facing=up]", "spruce_planks"))),
        )
        wet = [b for b in range(5, 18) if g.land.water[f.at(0, 0, b)[2] + HALF, f.at(0, 0, b)[0] + HALF]]
        mid = round(sum(wet) / len(wet))
        for a in range(-5, 6):
            for h in range(-4, 7):
                r = math.hypot(a, h - 1)
                if r > 4.6:
                    continue
                paddle = r > 3.7 and (a in (0, 1, -1) or h in (0, 1, 2) or abs(abs(a) - abs(h - 1)) < 1)
                block = (
                    DARK.full
                    if 2.6 < r <= 3.7
                    else SPRUCE.full
                    if paddle
                    else beam("z")
                    if r < 0.5
                    else fence("spruce")
                    if a == 0 or h == 1
                    else None
                )
                if block:
                    f.put(a, h, mid, *block)
        for b in range(5, mid + 2):
            f.put(0, 1, b, *beam("z"))
        lane(g, [door(f, 3), world(self.k, 161, -22)])

    def field(self, name, look, crop):
        """A field of 40 plants around its channel."""
        g = self.g
        f = self.frame(name, look)
        terrace(g, f, 6, 4, 8)
        for a in range(-5, 6):
            for b in range(-3, 4):
                if abs(a) == 5 or abs(b) == 3:
                    f.put(a, 0, b, *beam("z" if abs(a) == 5 else "x", "spruce"))
                elif a == 0:
                    f.put(a, -1, b, "clay")
                    f.put(a, 0, b, "water")
                else:
                    f.put(a, 0, b, "farmland[moisture=7]")
                    f.put(a, 1, b, crop(a, b))
        for a in (-5, 5):
            f.put(a, 1, 3, *fence("spruce"))
            f.put(a, 2, 3, *GLOW)
        # a scarecrow
        f.put(5, 1, -3, *fence("spruce"))
        f.put(5, 2, -3, "white_wool")
        f.put(5, 3, -3, "carved_pumpkin[facing=north]")
        for h, b in ((2, -4), (2, -2)):
            f.put(5, h, b, *fence("spruce"))

    def melons(self):
        g = self.g
        f = self.frame("melons", (176, 14))
        terrace(g, f, 4, 3, 8)
        for a in range(-3, 4):
            for b in range(-2, 3):
                f.put(
                    a,
                    0,
                    b,
                    *(
                        ("water", None)
                        if (a, b) == (0, 0)
                        else ("farmland[moisture=7]", None)
                        if b in (-1, 1)
                        else ("dirt", None)
                    ),
                )
        f.put(0, -1, 0, "clay")
        for a, b in ((-3, -1), (-1, -1), (1, -1), (3, -1), (-3, 1), (-1, 1), (1, 1), (3, 1)):
            f.put(a, 1, b, ("melon" if b < 0 else "pumpkin") + "_stem[age=7]")
        for a, b in ((-3, -2), (1, -2), (-1, 0), (3, 0)):
            f.put(a, 1, b, *(("melon", None) if b == -2 else ("pumpkin", "pumpkin[facing=north]")))

    def pen(self, name, look, animals):
        """A fenced meadow with its trough."""
        s, g = self.s, self.g
        f = self.frame(name, look)
        terrace(g, f, 5, 5, 9)
        for a in range(-4, 5):
            for b in range(-4, 5):
                if abs(a) == 4 or abs(b) == 4:
                    f.put(
                        a,
                        1,
                        b,
                        *(
                            ("spruce_fence_gate[facing=north,open=false]", None)
                            if (a, b) == (0, -4)
                            else fence("spruce")
                        ),
                    )
        for a, b in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
            f.put(a, 2, b, *GLOW)
        f.put(3, 1, 3, "water_cauldron[level=3]")
        n = 0
        for kind, count in animals:
            for _ in range(count):
                a, b = (-2, 0, 2)[n % 3], (-2, 0, 2)[n // 3]
                x, y, z = f.at(a, 1, b)
                s.beasts.append((kind, x, y, z))
                n += 1
        lane(g, [door(f, 3), world(self.k, *look)], 1.1)

    def canes(self):
        """Twelve sugar canes on the banks of the stream."""
        s, g, n = self.s, self.g, 0
        for u in np.arange(136.5, 149, 0.5):
            for side in (-1, 1):
                x, z = cell(self.k, u, brook(u) + side * 3.5)
                i, j = z + HALF, x + HALF
                water = g.land.water
                if (
                    n == 12
                    or water[i, j]
                    or not (water[i + 1, j] or water[i - 1, j] or water[i, j + 1] or water[i, j - 1])
                ):
                    continue
                if s.name(x, 67, z) == "sand" and s.name(x, 68, z) == "sugar_cane":
                    continue
                s.put(x, 67, z, "sand")
                for h in (68, 69, 70):
                    s.put(x, h, z, "sugar_cane")
                for h in (71, 72):
                    s.put(x, h, z, *AIR2)
                g.top[i, j] = 67
                n += 1
        if n != 12:
            raise ValueError(f"hamlet {self.k}: {n} sugar canes")
