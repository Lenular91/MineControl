"""The boat race: a loop of ice around a garden under the moon, drawn around (0, 0).

The line of the track is a closed curve through ``LINE``; everything is placed from it, by the number
of blocks from the start of the curve (pistes.py).
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import (
    bamboos,
    gate,
    hipped,
    lamp,
    petals,
    pine,
    rocks,
    scatter,
    tree,
)
from outils.dessin.pagoda import RED, Draw, pagoda_shell
from outils.dessin.pagoda import G as PAGODA_G
from outils.dessin.pistes import HALF, ROOM, Track, Y, soil, within

WATER = Y - 2
LINE = [
    (50, 74), (28, 74), (0, 74), (-28, 74), (-56, 70), (-75, 54), (-75, 32), (-56, 20), (-36, 30),
    (-18, 48), (4, 46), (14, 28), (2, 12), (-20, 6), (-46, 2), (-70, -10), (-80, -32), (-66, -50),
    (-44, -48), (-26, -32), (-8, -24), (6, -36), (6, -56), (20, -74), (44, -78), (68, -72), (80, -54),
    (70, -36), (48, -30), (36, -14), (46, 2), (68, 8), (82, 26), (82, 50), (72, 68),
]  # fmt: skip
BRIDGE = (556, 594)  # blocks from the start of the curve: no curb, and the lake on both sides
TORIIS = (316, 358)
HALL = (-67, -45)  # x: the track goes through a temple
HILL = (6, -47, 12, 9)  # x, z, half width, half length: and under a hill
BOOSTS = ((44, 88), (322, 352), (738, 768))  # a strip of blue ice, twice as fast
BAMBOO = (192, 244)
MAPLES = (612, 712)
ISLET = (50, 38)  # the pagoda, in its pond
SAND = (-46, -23, 13, 9)  # the dry garden: x, z, half sizes


TRACK = Track(LINE, bare=(BRIDGE,), boosts=BOOSTS)
WAY, LONG, NEAR, ICE = TRACK.way, TRACK.long, TRACK.near, TRACK.ice
heading, along = TRACK.heading, TRACK.along
bridge = lambda c: c in NEAR and within(NEAR[c][1], BRIDGE)


def lake(x, z):
    """Water around the bridge, and around the pagoda."""
    north = math.hypot((x - 43) / 31, (z + 74) / 19) + 0.22 * (noise(x + 90, z + 90, 9, 401) - 0.5)
    r = math.hypot(x - ISLET[0], z - ISLET[1]) + 5 * (noise(x + 90, z + 90, 8, 402) - 0.5)
    return north < 1 or 18.5 < r < 24.5


def enclosed(x, z):
    """Inside the loop of the track."""
    odd = False
    for (a, b), (c, d) in zip(WAY, [*WAY[1:], WAY[0]]):
        if (b > z) != (d > z) and x < a + (z - b) * (c - a) / (d - b):
            odd = not odd
    return odd


def land():
    """(ground, water) cells of the island."""
    out, wet = set(), set()
    for x in range(-99, 100):
        for z in range(-99, 100):
            d = NEAR.get((x, z), (99, 0))[0]
            inside = math.hypot(max(0, abs(x) - 58), max(0, abs(z) - 58)) < 26 or d > 12 and enclosed(x, z)
            room = max(abs(x - ROOM[0]) - 13, abs(z - 88) - 9) <= 0
            if (
                not (inside or room or d < 13 + 5 * noise(x + 200, z + 200, 9, 400))
                or max(abs(x), abs(z)) > 98
            ):
                continue
            out.add((x, z))
    for x, z in out:
        d, i = NEAR.get((x, z), (99, 0))
        edge = any((x + a, z + b) not in out for a in (-3, 0, 3) for b in (-3, 0, 3))
        if lake(x, z) and not edge and (d > HALF + 3 or within(i, BRIDGE)):
            wet.add((x, z))
    return out, wet


def ground(B, cells, wet):
    soil(
        B,
        cells,
        lambda x, z: "moss_block" if noise(x + 20, z + 20, 6, 404) > 0.48 else "grass_block",
        (("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2)),
    )
    for x, z in wet:
        for y in range(WATER - 1, Y + 1):
            B.pop((x, y, z), None)
        B[x, WATER, z] = B[x, WATER - 1, z] = "water"
        B[x, WATER - 2, z] = (
            "sea_lantern"
            if hsh(x, z, 406) < 0.02
            else pick(
                hsh(x, z, 407), ("gravel", 0.4), ("sand", 0.3), ("clay", 0.15), ("mossy_cobblestone", 0.15)
            )
        )
    for x, z in cells - wet:  # the shore
        if (x, z) not in ICE and any((x + a, z + b) in wet for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            for y in range(WATER - 1, Y + 1):
                B[x, y, z] = pick(
                    hsh(x + y, z, 408), ("mossy_cobblestone", 0.4), ("andesite", 0.35), ("stone", 0.25)
                )


def curb(x, z, i):
    if TRACK.turns(i):
        return "polished_andesite", "red_concrete" if i // 3 % 2 else "white_concrete"
    lit = {0: "ochre_froglight", 1: "polished_blackstone", 13: "polished_blackstone"}
    return "polished_andesite", lit.get(i % 14, "stripped_mangrove_wood")


def track(B):
    """The ice, its curbs, and what carries it over the lake."""
    TRACK.pave(B, lambda x, z, i, kind: "blue_ice" if kind == "fast" else "packed_ice", curb)
    for x, z in ICE:
        d, i = NEAR[x, z]
        if within(i, BRIDGE):
            B[x, Y - 1, z] = "dark_oak_planks" if (x + z) % 3 else BEAM_
            if d > HALF - 1 and i % 7 == 0:
                for y in range(WATER - 1, Y - 1):
                    B[x, y, z] = "stripped_mangrove_log"


BEAM_ = "stripped_dark_oak_wood"


def temple(B):
    """A long hall over the track, open at both ends."""
    x1, x2 = HALL
    cx, long = (x1 + x2) // 2, (x2 - x1) // 2
    z0 = round(
        sum(z for x, z in WAY if x1 <= x <= x2 and z < -40)
        / sum(1 for x, z in WAY if x1 <= x <= x2 and z < -40)
    )
    d = Draw()
    for a in range(-long, long + 1):
        for s in (-1, 1):
            tall = 8
            for k in range(1, tall + 1):
                pillar = a % 5 == 0
                d.p(a, Y + k, 10 * s, ("polished_blackstone" if k == 1 else RED) if pillar else None)
                if not pillar and k in (1, 2):
                    d.p(a, Y + k, 10 * s, "stripped_dark_oak_wood" if k == 2 else "white_concrete")
                if not pillar and k == 7:
                    d.p(a, Y + k, 10 * s, "dark_oak_fence")
            d.p(a, Y + 8, 10 * s, "stripped_mangrove_log[axis=x]")
        if a % 5 == 0:
            for c in range(-9, 10):
                d.p(a, Y + 8, c, "stripped_dark_oak_log[axis=z]")
            for c in (-6, 0, 6):
                d.p(a, Y + 7, c, "lantern[hanging=true]")
    hipped(d, long + 3, 13, Y + 9, (0, 0, 1, 2, 3, 4, 6, 8, 10, 12, 14, 15, 16, 16))
    for (a, y, c), b in d.B.items():
        B[cx + a, y, z0 + c] = b


def hill(B):
    """The track under a rock: a cave with crystals."""
    x0, z0, rx, rz = HILL
    for a in range(-rx - 4, rx + 5):
        for c in range(-rz - 1, rz + 2):
            x, z = x0 + a, z0 + c
            e = (abs(a) / (rx + 2.5)) ** 2.4 + (abs(c) / (rz + 0.6)) ** 6
            top = (
                int(13 * max(0.0, 1 - e) ** 0.45 + 2.5 * (noise(x + 60, z + 60, 5, 410) - 0.5))
                if e < 1
                else 0
            )
            d = NEAR.get((x, z), (99, 0))[0]
            for k in range(1, top + 1):
                if d <= HALF + 1.5 and k <= 7 - (d / 4.2) ** 2 * 1.1:
                    continue  # the way, round above
                y = Y + k
                skin = d <= HALF + 3.6 and k <= 9 and abs(c) < rz - 1  # the crystals are inside
                r = hsh(x * 3 + y, z * 5 - y, 411)
                B[x, y, z] = (
                    ("moss_block" if k == top else "stone")
                    if not skin
                    else pick(
                        r,
                        ("amethyst_block", 0.3),
                        ("calcite", 0.2),
                        ("tuff", 0.3),
                        ("smooth_basalt", 0.16),
                        ("pearlescent_froglight", 0.04),
                    )
                )
            if top and (x, Y + 1, z) in B and (x, Y, z) in B and B[x, Y, z] in ("grass_block", "moss_block"):
                B[x, Y, z] = "stone"


def toriis(B):
    """A row of gates so close that one drives under a roof of red wood."""
    for i in range(TORIIS[0], TORIIS[1] + 1, 6):
        x, z = WAY[i]
        gate(B, round(x), Y + 1, round(z), 8, 9 + (i // 6) % 2, 1)


def dry_garden(B, cells):
    """Raked sand around three rocks."""
    x0, z0, rx, rz = SAND
    stones = ((-6, 1, 2), (4, -3, 1), (7, 4, 1))
    for a in range(-rx - 1, rx + 2):
        for c in range(-rz - 1, rz + 2):
            x, z = x0 + a, z0 + c
            if (x, z) not in cells or NEAR.get((x, z), (99, 0))[0] < HALF + 3:
                continue
            if max(abs(a) - rx, abs(c) - rz) > 0:
                B[x, Y, z] = "polished_andesite"
                continue
            ring = min(math.hypot(a - p, c - q) - r for p, q, r in stones)
            B[x, Y, z] = "smooth_sandstone" if (round(ring) if ring < 5 else c) % 2 else "birch_planks"
    for p, q, r in stones:
        rocks(B, x0 + p, Y + 1, z0 + q, r, p)


def islet(B):
    """The pagoda of the garden, in the middle of its pond, and the bridge that leads there."""
    x0, z0 = ISLET
    up, d = Y - PAGODA_G, Draw()
    pagoda_shell(d)
    for (x, y, z), b in d.B.items():
        if y + up >= Y:
            B[x0 + x, y + up, z0 + z] = b
    for z in range(z0 - 27, z0 - 16):
        for a in (-1, 0, 1):
            B[x0 + a, Y, z] = "cherry_planks" if a == 0 else "stripped_mangrove_log[axis=z]"
        for a in (-2, 2):
            if z % 4 == 0:
                B[x0 + a, Y, z] = "polished_blackstone"
                B[x0 + a, Y + 1, z] = "stripped_mangrove_log"
                B[x0 + a, Y + 2, z] = "lantern"


def planted(B, cells, wet, over):
    taken = []

    def free(x, z, near, wide):
        return (
            (x, z) in cells
            and (x, z) not in wet
            and NEAR.get((x, z), (99, 0))[0] > HALF + 2.5
            and (x, Y + 1, z) not in B
            and B.get((x, Y, z)) in ("grass_block", "moss_block")
            and all(math.dist((x, z), t) > near for t in taken)
            and all((x + a, z + b) in cells for a in (-wide, wide) for b in (-wide, wide))
        )

    def put(kind, size, x, z, near=8):
        if free(x, z, near, 3):
            if kind == "pin":
                pine(B, x, z, Y, 9, x, over)
            else:
                tree(B, x, z, Y, kind, size, z, 1, over)
            taken.append((x, z))

    for side in (-1, 1):
        for i, x, z in along((60, 190), 11, 11, side):
            put("cerisier", "grand" if i % 2 else "moyen", x, z)
        for i, x, z in along(MAPLES, 9, 11, side):
            put("erable", "moyen" if i % 2 else "grand", x, z, 7)
        for i, x, z in along((376, 470), 12, 13, side):
            put("pin" if i % 3 else "cerisier", "moyen", x, z)
        for i, x, z in along((715, 812), 12, 12, side):
            put("cerisier", "pleureur" if i % 2 else "moyen", x, z)
        for i, x, z in along((262, 312), 12, 11, side):
            put("ginkgo", "moyen", x, z)
    lots = sorted(((x, z) for x in range(-95, 96, 2) for z in range(-95, 96, 2)), key=lambda c: hsh(*c, 420))
    for n, (x, z) in enumerate(lots):
        if NEAR.get((x, z), (99, 0))[0] > 11:
            put(("cerisier", "pin", "cerisier", "erable")[n % 4], "moyen" if n % 3 else "grand", x, z, 13)
    canes = [
        c
        for c, (d, i) in NEAR.items()
        if within(i, BAMBOO) and HALF + 2.2 < d < 12.5 and hsh(*c, 421) < 0.62 and c in cells and c not in wet
    ]
    bamboos(B, [c for c in canes if B.get((c[0], Y, c[1])) in ("grass_block", "moss_block")], Y, 3, 8, 13)
    for side in (-1, 1):
        for i, x, z in along((0, LONG - 8), 17, 8.4, side):
            if (
                free(x, z, 0, 1)
                and not within(i, BAMBOO)
                and all(
                    (x + a, Y + k, z + b) not in B for a in (-1, 0, 1) for b in (-1, 0, 1) for k in (1, 2, 3)
                )
            ):
                lamp(B, x, z, Y)
    T = {c: Y for c in cells - wet if c not in ICE}
    for x, z in cells - wet:
        if (
            hsh(x, z, 422) < 0.13
            and noise(x, z, 9, 423) > 0.4
            and B.get((x, Y, z)) in ("grass_block", "moss_block")
            and (x, Y + 1, z) not in B
        ):
            B[x, Y + 1, z] = petals("pink_petals", x, z)
    scatter(
        B,
        T,
        424,
        ("short_grass", 0.5),
        ("fern", 0.2),
        ("azalea", 0.08),
        ("flowering_azalea", 0.08),
        ("moss_carpet", 0.14),
        share=0.35,
    )
    for x, z in wet:
        if hsh(x, z, 425) < 0.03 and (x, Y - 1, z) not in B and not bridge((x, z)):
            B[x, WATER + 1, z] = "lily_pad"


def circuit(g):
    """The blocks; fills ``g`` with what the rules need (bateaux.py)."""
    B = {}
    cells, wet = land()
    ground(B, cells, wet)
    dry_garden(B, cells)
    islet(B)
    track(B)
    hill(B)
    temple(B)
    toriis(B)
    spots = TRACK.gates()
    TRACK.line(B)
    for i in spots[1:]:
        (x, z), (a, b) = WAY[i], heading(i)
        x, z = round(x), round(z)
        roofed = (
            within(i, TORIIS)
            or HALL[0] - 6 <= x <= HALL[1] + 6
            and z < -40
            or math.dist((x, z), HILL[:2]) < 18
        )
        if not roofed:
            gate(B, x, Y + 1, z, 8, 9, 1 if abs(a) > abs(b) else 0)
    planted(B, cells, wet, TRACK.over())
    return TRACK.finish(B, g, spots)


if __name__ == "__main__":
    circuit(dict(x=0, map="Jardin de glace", glass="cyan_stained_glass"))
