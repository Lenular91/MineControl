"""Ways down to the caves and back up. Players cannot place blocks out there: every descent has its climb."""

import itertools
import math

import numpy as np

from caves import DEEP, DESCENT, LAVA, PIT_R, POOL, RAMP_DROP, RAMP_FROM, RAMP_IN, RAMP_TURN, UPPER
from grid import BU, HALF, SEA, TURN, N, U, V, cell, curve, shifted, world
from kit import (
    AIR2,
    ASH,
    BRICK,
    COBBLE,
    GLOW,
    HUNG,
    MOSSY,
    NIGHT,
    RUST,
    SAND,
    SPRUCE,
    beam,
    chest,
    fence,
    ladder,
    lamp_post,
    line_cells,
    log,
    mix,
    sign,
    winding,
)
from land import BASE, CLIMB, FUJI, FUJI_AT, GROUND, ISLET, LAKE, PIT, RING
from scene import Frame, hsh, spin

STEPS = (BRICK, RUST, MOSSY, SAND, ASH)  # the ramp of each chasm
POSTS = ("spruce", "dark_oak", "jungle", "birch", "dark_oak")  # wood of each garden
NAMES = ("Yuki", "Momiji", "Take", "Ichō", "Fuji")
AROUND = ((1, 0), (-1, 0), (0, 1), (0, -1))
SOFT = ("air", "grass", "fern", "moss_carpet", "azalea", "snow")  # what grows on a floor is not the floor
# paths on the floor of the great cavern, in the frame of a petal
TRAILS = (
    ((229, 41), (236, 50), (238, 62)),
    ((229, 41), (220, 28), (220, 6), (221, -16), (222, -34), (232, -50), (240, -58)),
    ((220, 6), (206, 10), (186, 4), (172, 2), (158, 0)),
    ((238, 62), (232, 71), (222, 79)),
    ((240, -58), (232, -70), (222, -79)),
)
WELLS = ((232, -66), (384, -24))
HAMLET_WELL = (183, 9)
HAMLETS = ("du Givre", "des Braises", "de l'Ambre", "des Lilas", "des Neiges")  # between two gardens


def dilate(mask):
    out = mask.copy()
    for dz, dx in AROUND:
        out |= shifted(mask, dz, dx, False)
    return out


class Ways:
    def __init__(self, ground):
        self.g, self.s, self.p = ground, ground.s, ground.p
        self.land, self.caves = ground.land, ground.caves
        self.lit = []  # cells of the main ways, that must be bright
        self.way = np.zeros((N, N), bool)  # columns where the trails run: nothing grows there
        self.falls()
        for k in range(5):
            self.chasm(k)
            self.trails(k)
            self.mine(k)
            self.crucible(k)
            self.wells(k)
            self.islet(k)
        self.roots()

    # ----------------------------------------------------------------------------- the chasm
    def chasm(self, k):
        s = self.s
        cx, cz = cell(k, *PIT)
        start = k * TURN - math.pi / 2 + RAMP_FROM
        rock = lambda x, y, z: mix(
            hsh(x, y, z, 5), (("stone", None), 5), (("andesite", None), 2), (("cobblestone", None), 1.2), (("mossy_cobblestone", None), 0.8)
        )  # fmt: skip
        q = math.pi / 2
        gaps = [(q * 0.92 + n * q, q * 1.08 + n * q) for n in range(4)]  # to jump in the pool from
        cells = winding(
            s, cx, cz, RAMP_IN, PIT_R + 1.2, GROUND + 1, DEEP + 1, start, RAMP_TURN / (2 * math.pi), STEPS[k], rock,
            taper=0.55, rail=fence(POSTS[k]), gaps=gaps, lamp=7.0, landing=0.5,
        )  # fmt: skip
        self.lit += [(x, math.floor(e), z) for x, z, r, _, e in cells if 15 < r < 18]
        self.rim(k, cx, cz, start)
        # a cell behind the waterfall
        turned = (math.pi / 2 - RAMP_FROM) / RAMP_TURN
        y = math.floor(GROUND + 1 - RAMP_DROP * turned) - 1  # floor
        f = Frame(s, *self.at(k, PIT[0], PIT[1] + PIT_R + 5, y), spin(k, PIT[0], PIT[1] + PIT_R + 5, *PIT))
        for a in range(-4, 5):
            for b in range(-5, 5):
                for h in range(5):
                    inside = abs(a) < 4 and -5 < b < 4 and h in (1, 2, 3)
                    door = abs(a) < 2 and b <= -4 and h in (1, 2, 3)
                    if inside or door:
                        f.put(a, h, b, *AIR2)
                    elif b > -5:
                        f.put(a, h, b, *(STEPS[k].full if h == 0 else rock(a + k, h, b)))
        f.put(0, 1, 2, *STEPS[k].full)
        chest(
            s,
            *f.at(0, 2, 2),
            facing=f.turn("x[facing=north]")[9:-1],
            spot=f"Derrière la cascade ({NAMES[k]})",
        )
        for a in (-3, 3):
            f.put(a, 1, 3, *fence(POSTS[k]))
            f.put(a, 2, 3, *GLOW)

    def at(self, k, u, v, y):
        x, z = cell(k, u, v)
        return x, y, z

    def rim(self, k, cx, cz, start):
        """A paved ring around the chasm and a fence, open where the ramp starts and at the waterfall."""
        s = self.s
        fall = k * TURN  # world angle of the waterfall
        ring = {}
        for dx in range(-25, 26):
            for dz in range(-25, 26):
                r = math.hypot(dx, dz)
                if not PIT_R + 1.2 < r < 24.2:
                    continue
                x, z = cx + dx, cz + dz
                a = math.atan2(dz, dx)
                near_fall = abs((a - fall + math.pi) % (2 * math.pi) - math.pi) < 0.17
                gate = abs((a - start + 0.12 + math.pi) % (2 * math.pi) - math.pi) < 0.2
                if near_fall or s.name(x, GROUND, z).startswith(("air", "water")):
                    continue
                if r < 23.4 or hsh(x, z, 9) < 0.5:
                    s.put(
                        x,
                        GROUND,
                        z,
                        *mix(
                            hsh(x, z, 7),
                            (STEPS[k].full, 5),
                            (("cobblestone", None), 1.6),
                            (("gravel", None), 1.4),
                            (("andesite", None), 1),
                        ),
                    )
                if r < PIT_R + 2.2 and not gate:
                    ring[x, z] = a
        for (x, z), a in ring.items():
            s.put(x, GROUND + 1, z, *fence(POSTS[k]))
        for n in range(8):
            want = start + 0.32 + n * (2 * math.pi - 0.4) / 7
            x, z = min(ring, key=lambda c: abs((ring[c] - want + math.pi) % (2 * math.pi) - math.pi))
            lamp_post(s, x, GROUND, z, POSTS[k], 2)

    def falls(self):
        """The five waterfalls at once: a pond, its channel, a spout above the chasm, the pool below."""
        s, p, g = self.s, self.p, self.g
        du, dv = U - PIT[0], V - PIT[1]
        r = np.hypot(du, dv)
        a = s.a
        water, bed = p("water"), p("stone_bricks")
        mossy = p("mossy_stone_bricks")
        # the pool under the chasm, wide enough to jump in from anywhere
        pool = (r < 12.6) & (U > 150)
        for y in range(DEEP - 5, POOL + 1):
            here = pool & (y > DEEP - 5 + np.clip((r - 9) * 1.2, 0, 4))
            a[y][here] = water
            g.open[y] |= here
        for y in range(POOL + 1, POOL + 6):
            a[y][pool] = 0
            g.open[y] |= pool
        a[DEEP - 5][pool] = p("sand")
        # pond and channel at the surface
        pond = np.hypot(du * 0.92, dv - 35)
        wet = pond < 7.2
        bank = (pond < 9.5) & ~wet
        for y in range(GROUND + 1, GROUND + 8):
            a[y][pond < 11] = 0
        a[GROUND][bank] = p("grass_block[snowy=false]", "grass_block")
        for y in range(GROUND - 6, GROUND):
            a[y][bank & (a[y] == 0)] = p("dirt")
        g.top[pond < 9.5] = GROUND
        for d in range(5):  # its water is level with the ground: a swimmer can climb out
            here = wet & (pond < 8.6 - d * 1.5)
            a[GROUND - d][here] = water
            a[GROUND - d - 1][here] = p("clay") if d % 2 else p("sand")
        g.top[wet] = GROUND - 2
        lane = (np.abs(du) <= 1.5) & (dv >= 12.8) & (dv < 30)
        walls = (np.abs(du) <= 2.7) & (dv >= 12.8) & (dv < 28.6) & ~lane
        a[GROUND - 1][lane | walls] = bed
        spout = (r < PIT_R + 1) & (lane | walls)
        a[GROUND - 2][spout & (dv > 15)] = mossy
        a[GROUND][lane] = water
        a[GROUND + 1][lane] = 0
        a[GROUND][walls] = bed
        a[GROUND + 1][walls] = p("stone_brick_slab[type=bottom]")
        g.top[lane] = GROUND - 2
        end = lane & (dv < 14.2)
        fall = dilate(end) & ~lane & (dv < 12.8)
        a[GROUND][fall] = p("water[level=1]")
        for y in range(POOL + 1, GROUND):
            here = fall & (a[y] == 0)
            a[y][here] = p("water[level=8]")
        self.fall_mask = fall
        # where the streams reach the sea
        flow = self.land.stream & (a[LAKE] == water)
        edge = dilate(flow) & ~flow & (a[LAKE] == 0) & (BU > 190)
        a[LAKE][edge] = p("water[level=1]")
        for y in range(SEA + 1, LAKE):
            a[y][edge & (a[y] == 0)] = p("water[level=8]")

    # ------------------------------------------------------------------------ trails and lamps
    def floor_of(self, x, z, y0, up=9, down=9):
        """Floor of the cave around height y0 in a column: the block to stand on."""
        for d in range(max(up, down) + 1):
            for y in (y0 - d, y0 + d):
                room = 2 < y < 90 and self.soft(x, y + 1, z) and self.soft(x, y + 2, z)
                if room and not self.soft(x, y, z) and not self.s.name(x, y, z).startswith(("water", "lava")):
                    return y
        return None

    def soft(self, x, y, z):
        return self.s.free(x, y, z) or self.s.name(x, y, z).split("[")[0] in SOFT

    def floor_near(self, x, z, y0, reach=7):
        """The same in the closest open column."""
        spots = sorted(
            (math.hypot(a, b), a, b) for a in range(-reach, reach + 1) for b in range(-reach, reach + 1)
        )
        for _, a, b in spots:
            y = self.floor_of(x + a, z + b, y0)
            if y is not None:
                return y
        raise ValueError(f"no cave around {x}, {y0}, {z}")

    def trail(self, k, points, y0, half=1.6, lamps=9.0, off=0.0, bay=False):
        """A gravel way on the floor of a cave, with a lantern on each side in turn."""
        s = self.s
        line = [world(k, *q[:2]) for q in curve([(*q, 0) for q in points])]
        seen, last, side, y = 0.0, None, 1, y0
        places = []
        s.trails.append((f"the path {points[0]} to {points[-1]} of garden {k}", places))
        for (x0, z0), (x1, z1) in itertools.pairwise(line):
            n = math.dist((x0, z0), (x1, z1))
            for i in range(max(1, round(n))):
                t = i / max(1, round(n))
                x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
                new = self.floor_of(round(x), round(z), y)
                if new is None:
                    continue
                y = new
                places.append((round(x), y + 1, round(z)))
                for a in range(-2, 3):
                    for b in range(-2, 3):
                        if math.hypot(a, b) <= half:
                            c = (round(x) + a, round(z) + b)
                            h = self.floor_of(*c, y, 2, 2)
                            if (
                                h is None
                                or "planks" in s.name(c[0], h, c[1])
                                or "slab" in s.name(c[0], h, c[1])
                            ):
                                continue
                            s.put(
                                c[0],
                                h,
                                c[1],
                                *mix(
                                    hsh(*c, 11),
                                    (("dirt_path", "gravel"), 3),
                                    (("gravel", None), 2.4),
                                    (("coarse_dirt", None), 1),
                                    (("cobblestone", None), 0.6),
                                ),
                            )
                            self.lit.append((c[0], h + 1, c[1]))
                            self.way[c[1] + HALF, c[0] + HALF] = True
                seen += 1
                if last is None or seen - last >= lamps:
                    ux, uz = (x1 - x0) / (n or 1), (z1 - z0) / (n or 1)
                    c = (round(x - uz * side * 2.7), round(z + ux * side * 2.7))
                    h = self.floor_of(*c, y, 3, 3)
                    if h is not None and s.free(c[0], h + 4, c[1]):
                        lamp_post(s, c[0], h, c[1], POSTS[int(k) % 5], 2)
                        side, last = -side, seen
        return y

    def trails(self, k):
        for points in TRAILS:
            self.trail(k, points, DEEP + 1)
        # around the camp, to the lava hall
        self.trail(k, ((238, 62), (262, 74), (300, 77), (336, 68), (358, 44)), 18)
        self.trail(k, ((240, -58), (262, -72), (300, -76), (330, -64), (352, -40), (345, -22)), 18)
        self.trail(k, ((158, 0), (128, 5), (96, -4), (66, 2), (46, 0), (20, 0)), 18)
        # the ring under the hamlets, and out to the islets
        b = k + 0.5
        self.trail(b, ((226, -66), (212, -44), (204, -22), (202, 0), (204, 22), (212, 44), (226, 66)), 18)
        far = FUJI_AT if k == FUJI else ISLET
        self.trail(b, ((202, 0), (250, -7), (300, 6), (345, 0), (far - 12, 0)), 16)

    # ------------------------------------------------------------------------------- the mine
    def brace(self, x, y, z, dx, dz, half, kind):
        """A wooden frame across a tunnel, with a lantern under its beam."""
        s = self.s
        ew = abs(dx) > abs(dz)  # the way it goes: along x
        place = lambda i: (x, z + i) if ew else (x + i, z)
        roof = y + 1
        while roof < y + 9 and s.free(x, roof, z):
            roof += 1
        roof = min(roof, y + 6)
        for i in (-half, half):
            a, b = place(i)
            for h in range(y - 2, roof):
                if h > y or s.free(a, h, b):
                    s.put(a, h, b, *log(kind))
        for i in range(-half - 1, half + 2):
            a, b = place(i)
            s.put(a, roof, b, *beam("z" if ew else "x", kind))
        s.put(x, roof - 1, z, *HUNG)
        for i in (-half + 1, half - 1):
            a, b = place(i)
            face = ("south" if i < 0 else "north") if ew else ("east" if i < 0 else "west")
            back = {"south": "north", "north": "south", "east": "west", "west": "east"}[face]
            if s.free(a, roof - 1, b):
                s.put(a, roof - 1, b, f"{kind}_stairs[facing={back},half=top]")

    def gallery(self, k, points, half, kind, every=8, rails=True, y0=None):
        """Frames, lanterns and rails along a tunnel of the mine."""
        line = curve(points, 10)
        places = []
        self.s.trails.append((f"the gallery {points[0]} to {points[-1]} of garden {k}", places))
        walked, last = 0.0, -99.0
        y = round(points[0][2] if y0 is None else y0)
        for p, q in itertools.pairwise(line):
            (x0, z0), (x1, z1) = world(k, *p[:2]), world(k, *q[:2])
            n = max(1, round(math.dist((x0, z0), (x1, z1))))
            for i in range(n):
                t = i / n
                x, z = round(x0 + (x1 - x0) * t), round(z0 + (z1 - z0) * t)
                h = self.floor_of(x, z, round(p[2] + (q[2] - p[2]) * t), 5, 5)
                walked += 1
                if h is None:
                    continue
                y = h
                places.append((x, y + 1, z))
                self.lit.append((x, y + 1, z))
                if walked - last >= every:
                    self.brace(x, y, z, x1 - x0, z1 - z0, half, kind)
                    last = walked
        return y

    def mine(self, k):
        s, kind = self.s, POSTS[k]
        # its mouth, in the hill
        self.gallery(k, [(338, -90, 66.5), (322, -99, 58.5), (302, -99, 49.5), (289, -96, 45)], 3, kind)
        self.gallery(k, [(268, -82, 44), (252, -72, 44), (240, -64, 44)], 3, kind)
        self.gallery(k, [(284, -81, 42.5), *DESCENT[1:]], 3, kind)
        # the hall: what miners leave behind
        x, z = cell(k, 276, -90)
        y = self.floor_of(x, z, UPPER) or UPPER
        for i, (u, v) in enumerate(((270, -98), (283, -97), (268, -84), (286, -88))):
            a, b = cell(k, u, v)
            h = self.floor_of(a, b, y, 4, 4)
            if h is None:
                continue
            lamp_post(s, a, h, b, kind, 2)
            for c, (da, db) in enumerate(((1, 0), (0, 1), (1, 1))):
                if s.free(a + da, h + 1, b + db) and hsh(i, c, 21) < 0.75:
                    s.put(
                        a + da,
                        h + 1,
                        b + db,
                        *mix(
                            hsh(i, c, 22),
                            (("barrel[facing=up]", "spruce_planks"), 2),
                            (("crafting_table", None), 0.7),
                            (("furnace[facing=north]", None), 0.7),
                            (("cauldron", None), 0.5),
                            ((f"{kind}_planks", None), 1),
                        ),
                    )
        self.lost_gallery(k, y, kind)
        # the natural bridge across the cavern: a rail of posts and lanterns
        line = self.caves.span_line
        for i in range(3, len(line) - 2, 4):
            (x0, z0), (x1, z1) = world(k, *line[i][:2]), world(k, *line[i + 1][:2])
            n = math.dist((x0, z0), (x1, z1)) or 1
            for side in (-1, 1):
                a, b = round(x0 - (z1 - z0) / n * side * 2.2), round(z0 + (x1 - x0) / n * side * 2.2)
                h = self.floor_of(a, b, round(line[i][2]), 2, 2)
                if h is None or not s.free(a, h + 3, b):
                    continue
                if (i // 4 + side) % 4 in (1, 2):
                    lamp_post(s, a, h, b, kind, 1 if (i // 4 + side) % 2 else 2)
                else:
                    s.put(a, h + 1, b, *fence(kind))
        self.lit += [
            (round(a), round(h) + 1, round(b)) for (a, b), h in ((world(k, *q[:2]), q[2]) for q in line)
        ]

    def lost_gallery(self, k, y, kind):
        """Behind the hall, a narrow tunnel that ends on a small room and its chest."""
        s = self.s
        start, end = cell(k, 276, -100), cell(k, 276, -121)
        cells, long = line_cells(start, end, 1.6)
        room = [
            (end[0] + a, end[1] + b, long, 0)
            for a in range(-3, 4)
            for b in range(-3, 4)
            if math.hypot(a, b) < 3.6
        ]
        for x, z, t, _ in (*cells, *room):
            for h in range(1, 5 if t >= long else 4):
                s.put(x, y + h, z, *AIR2)
            s.put(
                x,
                y,
                z,
                *mix(
                    hsh(x, z, 67),
                    (("coarse_dirt", None), 2),
                    (("gravel", None), 2),
                    (("stone", None), 2),
                    ((f"{kind}_planks", None), 0.8),
                ),
            )
            self.lit.append((x, y + 1, z))
        for t in (6, 13):
            x, z = (round(a + (b - a) * t / long) for a, b in zip(start, end, strict=True))
            self.brace(x, y, z, end[0] - start[0], end[1] - start[1], 2, kind)
        x, z = cell(k, 276, -123)
        s.put(x, y + 1, z, f"{kind}_planks")
        face = Frame(s, x, y, z, spin(k, 276, -123, 276, -100)).turn("x[facing=north]")[9:-1]
        chest(s, x, y + 2, z, facing=face, spot=f"Fond de la mine ({NAMES[k]})")
        for v in (-2, 2):
            a, b = cell(k, 276 + v, -122)
            s.put(a, y + 1, b, *GLOW)

    def crucible(self, k):
        """The lava hall: a bridge of dark bricks to the island, that carries a small altar."""
        s = self.s
        for y in range(LAVA - 6, LAVA + 3):  # the island itself
            for a in range(-7, 8):
                for b in range(-7, 8):
                    d = math.hypot(a, b) + 0.9 * hsh(a, b, 61) + max(0, y - LAVA) * 0.9
                    if d < 6.2:
                        x, z = cell(k, 374, 2)
                        s.put(
                            x + a,
                            y,
                            z + b,
                            *mix(
                                hsh(a, y, b, 62),
                                (("stone", None), 3),
                                (("blackstone", "black_terracotta"), 2),
                                (("smooth_basalt", "cyan_terracotta"), 2),
                            ),
                        )
        x, z = cell(k, 374, 2)
        for y in range(LAVA + 3, LAVA + 9):
            for a in range(-6, 7):
                for b in range(-6, 7):
                    if math.hypot(a, b) < 5.5 and not s.free(x + a, y, z + b):
                        s.put(x + a, y, z + b, *AIR2)
        start = cell(k, 347, -21)
        y0 = self.floor_near(*start, LAVA + 4)
        end = cell(k, 370, -1)
        cells, length = line_cells(start, end, 2.6)
        for a, b, t, d in cells:
            y = round(y0 + (LAVA + 2 - y0) * min(1, max(0, t / length)))
            side = abs(d) > 1.6
            for h in range(1, 5):
                s.put(a, y + h, b, *AIR2)
            s.put(
                a,
                y,
                b,
                *(NIGHT.full if side else mix(hsh(a, b, 63), (NIGHT.full, 3), (("stone_bricks", None), 2))),
            )
            if s.name(a, y - 1, b).startswith(("lava", "air")):
                s.put(a, y - 1, b, *NIGHT.full)
            if side and 2 < t < length - 2:
                s.put(a, y + 1, b, "nether_brick_fence")
                if round(t) % 7 == 3:
                    s.put(a, y + 2, b, *GLOW)
            elif not side:
                self.lit.append((a, y + 1, b))
        for a in range(-1, 2):
            for b in range(-1, 2):
                s.put(x + a, LAVA + 3, z + b, *(NIGHT.full if (a, b) == (0, 0) else NIGHT.slab()))
        chest(s, x, LAVA + 4, z, spot=f"Île de lave ({NAMES[k]})")
        for a, b in ((-2, -2), (2, 2), (-2, 2), (2, -2)):
            s.put(x + a, LAVA + 3, z + b, "nether_brick_fence")
            s.put(x + a, LAVA + 4, z + b, *GLOW)

    # ------------------------------------------------------------------------------ the shafts
    def wells(self, k):
        for i, (u, v) in enumerate(WELLS):
            low = self.floor_near(*cell(k, u, v), DEEP + 1 if i == 0 else 14)
            self.shaft(k, u, v, low, (BASE, 0), POSTS[k], "Jardin " + NAMES[k])
        self.hamlet_well(k + 0.5)

    def hamlet_well(self, k):
        """From the middle of a hamlet to the tunnel that links two gardens, by a short gallery."""
        s = self.s
        u, v = HAMLET_WELL
        start, end = cell(k, u, v), cell(k, 204, v + 2)
        low = self.floor_near(*end, 17)
        cells, _ = line_cells(start, end, 1.7)
        for x, z, t, _ in cells:
            for h in range(1, 5):
                s.put(x, low + h, z, *AIR2)
            if s.free(x, low, z) or t < 18:
                s.put(
                    x,
                    low,
                    z,
                    *mix(
                        hsh(x, z, 66), (("cobblestone", None), 2), (("gravel", None), 2), (("stone", None), 2)
                    ),
                )
            self.lit.append((x, low + 1, z))
        self.shaft(k, u, v, low, (RING, v), "spruce", "Hameau " + HAMLETS[int(k)])
        for t in (6, 14):
            x, z = (round(a + (b - a) * t / 21) for a, b in zip(start, end, strict=True))
            if s.free(x, low + 4, z):
                s.put(x, low + 4, z, *HUNG)

    def shaft(self, k, u, v, low, look, wood, name):
        """A ladder from the surface to a cave whose floor is at ``low``, under a small roof."""
        s, g = self.s, self.g
        x, z = cell(k, u, v)
        top = int(g.top[z + HALF, x + HALF])
        f = Frame(s, x, 0, z, spin(k, u, v, *look))
        ladder(f, low, top, (f"{wood}_log[axis=y]", None))
        for a in range(-2, 3):  # its kerb, open at the front, and a small roof
            for b in range(-2, 3):
                edge = max(abs(a), abs(b)) == 2
                for h in range(top - 3, top + 1):
                    if edge:
                        f.put(a, h, b, *BRICK.full)
                for h in range(top + 1, top + 7):
                    if h == top + 1 and a == 0 and b in (1, 2):
                        continue
                    f.put(a, h, b, *AIR2)
                if edge and not (b == -2 and abs(a) < 2) and (a, b) != (0, 2):
                    f.put(a, top + 1, b, *(COBBLE.full if hsh(a, b, x) < 0.5 else BRICK.full))
        for a, b in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
            for h in range(top + 1, top + 5):
                f.put(a, h, b, *(BRICK.full if h == top + 1 else fence(wood)))
        for a in range(-3, 4):
            for b in range(-3, 4):
                m = max(abs(a), abs(b))
                f.put(
                    a,
                    top + 5 + (m < 2),
                    b,
                    *(SPRUCE.slab() if m in (3, 1) else SPRUCE.full if m == 2 else BRICK.full),
                )
        f.put(0, top + 5, 0, *HUNG)
        f.put(0, top + 6, 0, *SPRUCE.full)
        sign(s, *f.at(0, top + 1, -3), (4 * f.t + 8) % 16, "", "Puits de mine", name, "")
        self.lit += [f.at(0, h, 1) for h in range(low + 1, top)]

    # ------------------------------------------------------------------- under the islets, and the roots
    def islet(self, k):
        s, g = self.s, self.g
        bu, bv = CLIMB[k]
        x, z = cell(k + 0.5, bu, bv)
        top = int(g.top[z + HALF, x + HALF])
        low = self.floor_near(x, z, 16)
        start = (k + 0.5) * TURN - math.pi / 2 + math.pi  # leaves towards the middle of the map
        rock = lambda a, b, c: mix(
            hsh(a, b, c, 6),
            (("stone", None), 4),
            (("stone_bricks", None), 2),
            (("mossy_stone_bricks", None), 1),
        )
        drop = top - low
        cells = winding(s, x, z, 2.0, 6.2, top + 1, low + 1, start, drop / 15.0, BRICK, rock, head=5, thick=3)
        core = [(a, b) for a in range(-2, 3) for b in range(-2, 3) if math.hypot(a, b) < 2.0]
        for y in range(low, top + 2):
            for a, b in core:
                s.put(
                    x + a,
                    y,
                    z + b,
                    *(
                        rock(a, y, b)
                        if (y - low) % 7 or abs(a) + abs(b) != 1
                        else ("ochre_froglight", "glowstone")
                    ),
                )
        for a, b in core:  # what stands on it at the surface
            s.put(x + a, top + 1, z + b, *AIR2)
        self.lit += [(a, math.floor(e), b) for a, b, r, _, e in cells if 3 < r < 5]
        self.exits = getattr(self, "exits", {})
        self.exits[k] = (x, top, z)

    def roots(self):
        """Around the great root, from the trunk of the cherry tree to the End portal."""
        s = self.s
        self.trunk = 72  # ground inside the trunk
        low = 17
        bark = lambda x, y, z: mix(
            hsh(x, y, z, 8),
            (("cherry_wood", "dark_oak_wood"), 5),
            (("dark_oak_wood", None), 2),
            (("mangrove_roots", "dark_oak_wood"), 1),
        )
        cells = winding(
            s,
            0,
            0,
            4.7,
            8.7,
            self.trunk + 1,
            low + 1,
            -math.pi / 2,
            3.1,
            SPRUCE,
            bark,
            head=6,
            thick=2,
            taper=0.4,
        )
        for x, z, r, t, e in cells:  # above the void of the cavern, a rail and its lanterns
            y = math.floor(e)
            if r > 7.7 and y < 52 and t < 3.1 * 2 * math.pi - 0.5:
                if e > y:
                    s.put(x, y, z, *SPRUCE.full)
                s.put(x, math.ceil(e), z, *fence("dark_oak"))
                if hsh(round(t * 1.45), 64) < 2 and abs(t * 1.45 - round(t * 1.45)) < 0.06:
                    s.put(x, math.ceil(e) + 1, z, *GLOW)
        for y in range(4, self.trunk + 1):
            for x in range(-5, 6):
                for z in range(-5, 6):
                    r = math.hypot(x, z)
                    if r < 4.7 and not (low < y < low + 7 and r < 4.0):
                        s.put(x, y, z, *bark(x, y, z))
                    elif r < 4.0:
                        s.put(x, y, z, *AIR2)
                    if 3.7 < r < 4.7 and y > low + 8 and hsh(x, y, z, 65) < 0.035:
                        s.put(x, y, z, "ochre_froglight", "glowstone")
        self.root_cells = cells
        self.lit += [(x, math.floor(e), z) for x, z, r, _, e in cells if 5.5 < r < 8]
