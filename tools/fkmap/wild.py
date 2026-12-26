"""The natural caves: halls and galleries on several storeys under the whole island, the same for the five gardens.

They are cut out of smooth noise, like the caves of the great Fallen Kingdom maps: rooms at every height that meet
by slopes. ``Cascades`` then walks through them and leaves nobody at the bottom of a hole."""

import math

import numpy as np

from caves import HEART, LAVA, POOL
from check import Walk
from grid import TURN, N, R, U, V, X, Z, cell, fair, sample, shifted, smooth
from land import BASE, CELLAR, GROUND, PIT
from scene import hsh
from ways import AROUND

LOW, HIGH = 6, 62  # lowest and highest air
STOREY = 18  # blocks between two floors
FIRST = 11  # middle of the lowest rooms
OPEN = 0.36  # share of the rock taken away, before the margins and the widening
SIZE = 256  # the noise repeats, but each garden adds five different pieces of it


def rooms(across, high, seed):
    """Noise in a box [y][z][x], wider than high."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfftn(rng.standard_normal((96, SIZE, SIZE), dtype=np.float32))
    fy, fz = np.fft.fftfreq(96)[:, None, None], np.fft.fftfreq(SIZE)[None, :, None]
    fx = np.fft.rfftfreq(SIZE)[None, None, :]
    f *= np.exp(-((fx * fx + fz * fz) * (across * 2.2) ** 2 + (fy * high * 2.2) ** 2))
    out = np.fft.irfftn(f, (96, SIZE, SIZE)).astype(np.float32)
    return (out - out.mean()) / out.std()


def around(mask, times=1):
    for _ in range(times):
        out = mask.copy()
        for dz, dx in AROUND:
            out |= shifted(mask, dz, dx, False)
        mask = out
    return mask


class Wild:
    def __init__(self, land, caves):
        shape = rooms(14.5, 6.2, 901) + 0.12 * rooms(4.5, 3, 902)
        turns = [(math.cos(k * TURN), math.sin(k * TURN)) for k in range(5)]
        spots = [(t[0] * X - t[1] * Z + 311, t[1] * X + t[0] * Z + 97) for t in turns]
        drift = 3.6 * fair(24, 903)  # the storeys go up and down
        far = smooth(land.offshore, 4, 26) * 3 + smooth(R, 452, 480) * 4
        roof = land.top.astype(np.float32)
        for _ in range(5):
            m = roof
            for dz, dx in AROUND:
                m = np.minimum(m, shifted(roof, dz, dx, 0))
            roof = m
        wet = ~land.land | land.water
        roof = np.minimum(roof - np.where(wet, 8, 9), np.where(land.islet, 56, HIGH))
        camp = np.maximum(np.abs(U - BASE), np.abs(V))
        roof = np.where(camp < 23, np.minimum(roof, CELLAR), roof)
        # a little more under the camps: each team digs down to its caves
        under = 0.12 * smooth(30 - camp, 0, 12)
        self.open = np.zeros((HIGH + 4, N, N), bool)
        level = np.zeros((HIGH + 4, N, N), np.float32)
        for y in range(LOW, HIGH + 1):
            noise = sum(sample(shape[y], *spot) for spot in spots) / math.sqrt(5)
            storey = np.cos(2 * math.pi * (y - FIRST - drift) / STOREY)
            ends = 1.6 * max(0, LOW + 2 - y)
            # the storey of the diamonds, wide enough to run through
            deep = 0.25 * max(0.0, 1 - abs(y - 13) / 6)
            level[y] = (
                noise
                + deep
                + 0.34 * storey
                + (under if y < CELLAR else 0)
                - far
                - ends
                - 0.35 * smooth(roof - y, 4, 0)
            )
        inside = np.where(land.land, 1, 0).astype(bool)
        limit = np.quantile(level[LOW + 2 : 54][:, inside][:, ::37], 1 - OPEN)
        for y in range(LOW, HIGH + 1):
            allowed = (y <= roof) & ~self.kept(y, caves)
            self.open[y] = around(level[y] > limit, 2) & allowed  # wider by two blocks: no narrow passage
        self.clean()

    @staticmethod
    def kept(y, caves):
        """What must stay rock: the floors of the great halls, around their lakes."""
        no = (R < HEART + 8) | ((R < 86) & (y > 44))
        for floor, ok in zip(caves.floor, caves.open2, strict=True):
            f = np.where(ok, floor, 999).astype(np.int16)
            for dz, dx in (*AROUND, *AROUND):
                f = np.minimum(f, shifted(f, dz, dx, 999))
            no |= (f < 900) & (y <= f + 1) & (y > f - 5)
        if y <= POOL + 2:
            no |= np.hypot(U - PIT[0], V - PIT[1]) < 24
            no |= around(caves.great & (caves.floor[0] < POOL + 1), 4)
        if y <= LAVA + 5:
            no |= np.hypot(U - 374, V - 2) < 68
        return no

    def clean(self):
        """Fill the cracks where nobody stands."""
        o = self.open
        run = np.zeros((N, N), np.int16)
        for y in range(HIGH + 3, -1, -1):
            low = ~o[y] & (run > 0) & (run < 4)
            for h in (1, 2, 3):
                here = low & (run >= h)
                o[min(y + h, HIGH + 3)][here] = False
            run = np.where(o[y], run + 1, 0)
        for y in range(LOW, HIGH + 1):
            for _ in range(3):
                o[y] &= sum(shifted(o[y], dz, dx, False).astype(np.int8) for dz, dx in AROUND) > 1


class Cascades:
    """Water that falls from a ledge, for those who fell: they swim up. A step is enough for two or three blocks."""

    def __init__(self, ground):
        self.g, self.s = ground, ground.s
        self.a = ground.s.a
        p = ground.p
        self.source, self.edge, self.fall = p("water"), p("water[level=1]"), p("water[level=8]")
        self.step = p("stone")
        self.falls = self.steps = 0
        for turn in range(9):
            walk, ok, stuck = self.survey()
            print("  caves, turn", turn, ": places in", int(ok.sum()), "stuck", int(stuck.sum()), flush=True)
            if stuck.sum() < 60 or not self.help(walk, ok, stuck):
                break
        self.remember(walk, ok)
        print("cascades", self.falls, "steps", self.steps, flush=True)

    def survey(self):
        states = [new for new, _ in self.s.p.pairs]
        walk = Walk(self.a, states)
        x, z = cell(0, BASE, 0)
        start = walk.near(x, GROUND + 1, z)[0]
        there = walk.reach(start) >= 0
        back = walk.reach(start, True) >= 0
        return walk, there & back, there & ~back

    def help(self, walk, ok, stuck):
        """One way up for each hole, the closest to ten blocks high."""
        group = np.arange(walk.n)
        both = stuck[walk.src] & stuck[walk.dst]
        s, d = walk.src[both], walk.dst[both]
        while True:
            low = np.minimum(group[s], group[d])
            new = group.copy()
            np.minimum.at(new, s, low)
            np.minimum.at(new, d, low)
            new = new[new]
            if np.array_equal(new, group):
                break
            group = new
        plane = N * N
        a, solid = self.a, walk.occ
        found = {}
        ledge = np.flatnonzero(ok & walk.stand & (walk.key // plane % 2 == 0))
        y, z, x = walk.key[ledge] // plane // 2, walk.key[ledge] // N % N, walk.key[ledge] % N
        good = (y > 4) & (y < 66) & (x > 3) & (x < N - 4) & (z > 3) & (z < N - 4)
        ledge, y, z, x = ledge[good], y[good], z[good], x[good]
        full = np.array([self.firm(new) for new, _ in self.s.p.pairs])
        for dz, dx in AROUND:
            i, j = z + dz, x + dx
            clear = (a[y - 1, i, j] == 0) & (a[y, i, j] == 0) & (a[y + 1, i, j] == 0)
            holds = full[a[y - 1, z, x]] & full[a[y - 2, z, x]] & full[a[y - 1, z - dz, x - dx]]
            holds &= full[a[y - 1, z + dx, x + dz]] & full[a[y - 1, z - dx, x - dz]]
            for q in np.flatnonzero(clear):
                b = int(y[q]) - 2
                while a[b, i[q], j[q]] == 0:
                    b -= 1
                at = np.searchsorted(walk.key, 2 * (b + 1) * plane + i[q] * N + j[q])
                if at >= walk.n or walk.key[at] != 2 * (b + 1) * plane + i[q] * N + j[q] or not stuck[at]:
                    continue
                drop = int(y[q]) - b - 1
                c = (int(i[q]), int(j[q]))
                if drop > 3 and not (
                    holds[q]
                    and full[a[b, c[0], c[1]]]
                    and full[a[b - 1, c[0], c[1]]]
                    and all(full[a[b, c[0] + m, c[1] + n]] for m, n in AROUND)
                ):
                    continue
                cost = drop - 2 if drop < 4 else abs(drop - 9) + 2 + 3 * hsh(c[0], c[1], drop, 911)
                key = int(group[at])
                found.setdefault(key, []).append((cost, int(y[q]), int(z[q]), int(x[q]), *c, b, drop))
        del solid
        size = np.bincount(group[stuck], minlength=walk.n)
        done = 0
        for key, ways in found.items():
            chosen = []
            for way in sorted(ways):  # one for each hole, more when it is wide
                if len(chosen) > size[key] // 900:
                    break
                if all(abs(way[4] - c[4]) + abs(way[5] - c[5]) > 34 for c in chosen):
                    chosen.append(way)
                    self.build(*way[1:])
                    done += 1
        return done

    @staticmethod
    def firm(state):
        n = state.split("[")[0]
        return n in ("stone", "andesite", "diorite", "granite", "dirt", "tuff", "calcite", "smooth_basalt", "cobblestone",
            "mossy_cobblestone", "terracotta", "packed_ice", "snow_block", "moss_block", "coarse_dirt", "rooted_dirt", "blue_ice",
            "sandstone", "amethyst_block", "honeycomb_block", "packed_mud") or n.endswith("_terracotta")  # fmt: skip

    def build(self, y, z, x, i, j, b, drop):
        a = self.a
        if drop < 4:  # up to one block under the ledge; the next turn deals with what is left
            a[b + 1 : y - 1, i, j] = self.step
            self.steps += 1
            return
        a[y - 1, z, x] = self.source
        a[y - 1, i, j] = self.edge
        a[b + 1 : y - 1, i, j] = self.fall
        a[b, i, j] = self.source
        self.falls += 1

    def remember(self, walk, ok):
        """Places where a player can stand in the caves and go home, for the ores."""
        plane = N * N
        key = walk.key[ok & walk.stand]
        y = (key // plane + 1) // 2
        low = y < 80
        self.g.walked = np.zeros((80, N, N), bool)
        self.g.walked[y[low], key[low] // N % N, key[low] % N] = True
