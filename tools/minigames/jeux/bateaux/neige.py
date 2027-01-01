"""Boat race, second track: a winter night at the foot of Mount Fuji (pistes.py).

A frozen lake where everybody drives as they like, a cave of ice under the mountain, red gates in the snow,
the igloos and the ice castle of a snow festival, hot springs that smoke.
"""

import math

from outils.dessin import maisons
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, lamp, pine, rocks, spin, tree
from outils.dessin.ornements import crane
from outils.dessin.pagoda import Draw, pagoda_shell
from outils.dessin.pagoda import G as PAGODA_G
from outils.dessin.pistes import AROUND, HALF, ROOM, Track, Y, disc_of, lay, sites, soil, within
from outils.dessin.sculpte import ball, stand

LINE = [
    (50, 74), (28, 74), (0, 74), (-28, 74), (-56, 72), (-78, 60), (-84, 36), (-70, 14), (-74, -10),
    (-86, -34), (-76, -62), (-52, -78), (-24, -84), (4, -86), (32, -86), (60, -80), (80, -62), (80, -38),
    (62, -24), (36, -24), (8, -22), (-18, -20), (-38, -14), (-45, 2), (-45, 22), (-34, 38), (-10, 43), (14, 43),
    (36, 34), (46, 14), (64, 6), (82, 18), (84, 42), (72, 66),
]  # fmt: skip
MOUNT = (12, -46, 47, 64)  # x, z, radius, height
LAKE = (4, 40, 34, 16)  # x, z, half sizes
ISLETS = ((-13, 33, 3.2), (20, 31, 3.4), (3, 34, 2.4))
BOOSTS = ((40, 86), (330, 372), (690, 716))
RED_GATES = (244, 292)
CASTLE = (-52, -36)


def lake():
    x0, z0, rx, rz = LAKE
    out = set()
    for x in range(x0 - rx - 3, x0 + rx + 4):
        for z in range(z0 - rz - 3, z0 + rz + 4):
            e = math.hypot((x - x0) / rx, (z - z0) / rz) + 0.16 * (noise(x + 90, z + 90, 7, 601) - 0.5)
            if e < 1 and all(math.dist((x, z), (a, b)) > r + 0.4 for a, b, r in ISLETS):
                out.add((x, z))
    return out


def tunnel(T):
    """The stretch that goes under the mountain."""
    x0, z0, r, _ = MOUNT
    inside = [i for i, (x, z) in enumerate(T.way) if math.dist((x, z), (x0, z0)) < r - 6 and -40 < z < -10]
    return min(inside), max(inside)


def mountain(B, T):
    x0, z0, r, high = MOUNT
    first, last = tunnel(T)
    top = {}
    for x in range(x0 - r - 4, x0 + r + 5):
        for z in range(z0 - r - 4, z0 + r + 5):
            a = math.atan2(z - z0, x - x0)
            ribs = 1 + 0.07 * math.sin(a * 9 + 1) + 0.1 * (noise(x + 90, z + 90, 6, 611) - 0.5)
            t = math.dist((x, z), (x0, z0)) / (r * ribs)
            if t >= 1:
                continue
            h = high * (1 - t) ** 1.55 if t > 0.1 else high * 0.85 - 4 * (0.1 - t) / 0.1
            under = T.far(x, z) < 12 and first - 6 <= T.index(x, z) <= last + 6
            if not under:
                h = min(h, max(0, T.far(x, z) - 2) * 1.5)
            else:  # the portals: thick rock over the way, that ends at once
                i = T.index(x, z)
                h = max(h, 11 + 2 * noise(x + 40, z + 40, 5, 612)) if first <= i <= last else 0
            if h >= 1:
                top[x, z] = int(h)
    for (x, z), h in top.items():
        d = T.far(x, z) + HALF
        near = d < HALF + 7
        low = 1 if near else max(1, min(top.get((x + a, z + b), 0) for a, b in AROUND) - 3)
        for k in range(low, h + 1):
            if d <= HALF + 1.5 and k <= 8 - (d / 4.2) ** 2 * 1.1:
                continue  # the way, round above
            y = Y + k
            q = noise(x + 50, z + k + 50, 5, 613)
            if d <= HALF + 4 and k <= 11 and h - k > 1:  # the cave
                b = pick(
                    hsh(x * 3 + y, z * 5 - y, 614),
                    ("packed_ice", 0.4),
                    ("blue_ice", 0.24),
                    ("light_blue_stained_glass", 0.12),
                    ("snow_block", 0.2),
                    ("sea_lantern", 0.04),
                )
            elif k > 24 + 9 * q or h - k < 2 and q > 0.5:
                b = "snow_block"
            else:
                b = pick(
                    0.6 * q + 0.4 * hsh(x + k, z, 615),
                    ("stone", 0.35),
                    ("tuff", 0.2),
                    ("andesite", 0.25),
                    ("snow_block", 0.2),
                )
            B[x, y, z] = b
    for x, z in top:  # icicles
        d = T.far(x, z) + HALF
        if d < HALF and (x, Y + 9, z) in B or (x, Y + 8, z) in B and d < HALF:
            if hsh(x, z, 616) < 0.16:
                k = next(k for k in range(1, 12) if (x, Y + k, z) in B)
                for n in range(1, 1 + round(2.4 * hsh(z, x, 617))):
                    if k - n >= 6:
                        B[x, Y + k - n, z] = "blue_ice" if n > 1 else "packed_ice"
    return top


def fir(B, x, z, y, h, s, away):
    """A fir under the snow."""
    D = {(x, y + k, z): "spruce_wood" for k in range(1, h)}
    k, r = 3, max(2, round(h / 3.4))
    while k <= h:
        wide = max(0.6, r * (1 - (k - 3) / (h - 1)) + (0.8 if (k - 3) % 3 == 0 else -0.4))
        n = math.ceil(wide)
        for a in range(-n, n + 1):
            for b in range(-n, n + 1):
                if math.hypot(a, b) <= wide + 0.25 * hsh(x + a + k, z + b, s):
                    D.setdefault((x + a, y + k, z + b), "spruce_leaves[persistent=true]")
        k += 1
    D[x, y + h + 1, z] = "spruce_leaves[persistent=true]"
    for (a, k, b), what in list(D.items()):
        if what.startswith("spruce_leaves") and (a, k + 1, b) not in D and hsh(a, b, s + k) < 0.86:
            D[a, k + 1, b] = f"snow[layers={1 + int(3 * hsh(b, a, s))}]"
    if not any(c in away for c in D):
        lay(B, D)


def igloo(B, x, z, r, turn):
    """A kamakura: a dome of snow, a carpet and a light inside."""
    ax, az = AROUND[turn]
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            for k in range(0, r + 1):
                d = math.sqrt(a * a + b * b + (k * 1.05) ** 2)
                ahead, aside = a * ax + b * az, a * az + b * ax
                if d > r + 0.35:
                    continue
                door = ahead > 0 and abs(aside) <= 1 and k in (1, 2)
                if d > r - 1 and k and not door:
                    B[x + a, Y + k, z + b] = "snow_block" if hsh(x + a + k, z + b, 621) < 0.85 else "calcite"
                elif not k and d <= r - 1:
                    B[x + a, Y, z + b] = "spruce_planks"
    B[x, Y + 1, z] = "red_carpet"
    B[x - ax, Y + 1, z - az] = "ochre_froglight"
    for s in (-1, 1):
        c = x + ax * (r + 1) + s * 2 * az, z + az * (r + 1) + s * 2 * ax
        if (c[0], Y + 1, c[1]) not in B and (c[0], Y, c[1]) in B:
            B[c[0], Y + 1, c[1]] = "snow_block"
            B[c[0], Y + 2, c[1]] = "lantern"


def snowman(r):
    """Two balls of snow, as they are made there; it looks to the south."""
    D = {}
    white = lambda x, y, z: "snow_block" if hsh(x * 3 + y, z, 631) < 0.8 else "white_concrete"
    ball(D, 0, r - 1, 0, r, r, r, white)
    up, s = round(r * 2.1), round(r * 0.72)
    ball(D, 0, up, 0, s, s, s, white)
    face = lambda x, y: max((c[2] for c in D if c[0] == x and c[1] == y), default=0)
    for a in (-1, 1):
        for p, q in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = a * (round(s * 0.36) + p), up + 1 + q
            D[x, y, face(x, y)] = "black_concrete"
    for k in range(3):
        D[0, up - 1, face(0, up - 1) + 1 + k * 0] = "orange_concrete"
    nose = face(0, up - 1)
    for k in range(1, max(2, s // 2)):
        D[0, up - 1, nose + k] = "orange_concrete"
    for t in range(200):  # a scarf
        a = t * math.tau / 200
        for k in (0, 1):
            w = s * 0.86 + 0.6
            D[round(w * math.cos(a)), up - round(s * 0.8) + k, round(w * math.sin(a))] = "red_wool"
    for k in range(s):
        D[round(s * 0.5), up - round(s * 0.8) - k, round(s * 0.9)] = "red_wool" if k % 3 else "white_wool"
    for x in range(-s - 1, s + 2):  # a straw hat
        for z in range(-s - 1, s + 2):
            d = math.hypot(x, z)
            if d <= s + 0.9:
                D[x, up + s + max(0, round((s - d) * 0.55)), z] = (
                    "hay_block" if (x + z) % 2 else "bamboo_mosaic"
                )
    return D


def frozen(b):
    """The castle of the festival, cut in ice and lit from the inside."""
    name = b.split("[")[0]
    if "lantern" in name or "froglight" in name:
        return "sea_lantern"
    if name in ("gold_block",):
        return "gold_block"
    if "slab" in name or "stairs" in name or "fence" in name or "wall" in name or "trapdoor" in name:
        return "light_blue_stained_glass" if "slab" not in name else None
    if "deepslate" in name or "blackstone" in name:
        return "blue_ice"
    return "light_blue_stained_glass" if "glass" in name else "packed_ice"


def castle(B, x0, z0, away):
    d = Draw()
    pagoda_shell(d)
    up = Y - PAGODA_G
    for (x, y, z), b in d.B.items():
        b = b and frozen(b)
        if b and y + up > Y and (x0 + x, y + up, z0 + z) not in away:
            B[x0 + x, y + up, z0 + z] = b
    for x in range(-13, 14):  # its square, lit under the snow
        for z in range(-13, 14):
            if max(abs(x), abs(z)) == 13 and (x + z) % 4 == 0 and (x0 + x, Y + 1, z0 + z) not in B:
                B[x0 + x, Y + 1, z0 + z] = "snow_block"
                B[x0 + x, Y + 2, z0 + z] = "sea_lantern"


def spring(B, x, z, s, away):
    """Hot water between the rocks, and its steam."""
    for p in range(-7, 8):
        for q in range(-7, 8):
            r = math.hypot(p, q) * (0.85 + 0.35 * noise(p + 60, q + 60, 5, s))
            c = x + p, z + q
            if r < 4.6:
                B[c[0], Y, c[1]] = "water"
                B[c[0], Y - 1, c[1]] = "magma_block" if hsh(p, q, s) < 0.1 else "smooth_basalt"
            elif r < 6:
                for k in range(1 + (hsh(p, q, s + 1) > 0.45)):
                    B[c[0], Y + k, c[1]] = "stone" if hsh(q, p, s) < 0.6 else "andesite"
    for p, q in ((-6, 1), (4, 5)):
        B[x + p, Y - 1, z + q], B[x + p, Y, z + q] = "hay_block", "campfire[lit=true,signal_fire=true]"
        for k in (1, 2, 3):
            B.pop((x + p, Y + k, z + q), None)


def neige(g):
    """The blocks; fills ``g`` with what the rules need."""
    T = Track(LINE, boosts=BOOSTS, pool=lake(), gates=10)
    B, cells = {}, disc_of(96, 600)
    white = lambda x, z: "calcite" if noise(x + 20, z + 20, 5, 602) > 0.74 else "snow_block"
    soil(B, cells, white, (("stone", 0.5), ("tuff", 0.2), ("andesite", 0.3)))

    def floor(x, z, i, kind):
        if kind == "fast":
            return "blue_ice"
        if (x, z) in T.main and kind == "ice":
            return "packed_ice"
        crack = abs(noise(x + 300, z + 300, 8, 603) - 0.5) < 0.035
        return "ice" if crack else "packed_ice"

    def curb(x, z, i):
        if (x, z) not in T.near or T.near[x, z][0] > HALF + 1.5:
            return "stone", "snow_block"
        if T.turns(i):
            return "stone", "red_concrete" if i // 3 % 2 else "white_concrete"
        return "stone", "sea_lantern" if i % 14 == 0 else "stripped_spruce_wood" if i % 14 in (
            13,
            1,
        ) else "snow_block"

    T.pave(B, floor, curb)
    for x, z in T.ice:  # one sees through the cracks
        if B[x, Y, z] == "ice":
            B[x, Y - 1, z] = "sea_lantern" if hsh(x, z, 604) < 0.12 else "blue_concrete"
    spots = T.gates()
    T.line(B)
    top = mountain(B, T)
    first, last = tunnel(T)
    for i in range(*RED_GATES, 7):
        (x, z), (a, b) = T.way[i], T.heading(i)
        if min(abs(a), abs(b)) < 0.5:
            gate(B, round(x), Y + 1, round(z), 8, 9 + (i // 7) % 2, 1 if abs(a) > abs(b) else 0)
    for i in spots[1:]:
        (x, z), (a, b) = T.way[i], T.heading(i)
        if not within(i, RED_GATES) and not within(i, (first - 5, last + 5)):
            gate(B, round(x), Y + 1, round(z), 8, 9, 1 if abs(a) > abs(b) else 0)
    over = T.over()
    for n, (x, z, _) in enumerate(ISLETS):
        D = {}
        rocks(D, x, Y + 1, z, 2, n)
        B.update({c: b for c, b in D.items() if (c[0], c[2]) not in T.ice})
        if n % 2:
            lamp(B, x, z, Y + 2)
        else:
            pine(B, x, z, Y + 2, 7, n, over)
    castle(B, *CASTLE, over)
    taken = [(*CASTLE, 15), (*MOUNT[:3],), (ROOM[0], 88, 12)]
    free = lambda seed, r, **more: sites(T, B, cells, seed, r, taken, **more)
    for x, z in free(641, 9, most=1, where=lambda x, z: abs(x) < 60 and z > 0):
        stand(B, snowman(8), x, Y + 1, z, 0 if z < 40 else 180, over)
    for n, (x, z) in enumerate(free(642, 8, most=3)):
        spring(B, x, z, 650 + n, over)
    snowy = ("snow_block", "snow[layers=4]")
    for n, (x, z) in enumerate(free(643, 7, most=7)):
        hut = maisons.house(5, 4, 1 + n % 2, ("bookshelf", "hay_block"), n, tile=snowy, wall="calcite")
        turn = max(
            range(4), key=lambda k: -T.far(x - 9 * (k == 1) + 9 * (k == 3), z + 9 * (k == 0) - 9 * (k == 2))
        )
        lay(
            B,
            {
                (x + a, Y + b - maisons.Y, z + c): k
                for (a, b, c), k in spin(hut, turn).items()
                if k and b > maisons.Y
            },
            over,
        )
    for n, (x, z) in enumerate(free(644, 5, most=14)):
        igloo(B, x, z, 4 - n % 2, n % 4)
    for n, (x, z) in enumerate(free(645, 4, most=5)):
        stand(B, snowman(3), x, Y + 1, z, 72 * n, over)
    ice = lambda edge: {c: "blue_ice" if b == edge else "packed_ice" for c, b in crane(8, edge).items()}
    for n, (x, z) in enumerate(free(646, 5, most=5)):
        for k in range(1, 4):
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    B[x + a, Y + k, z + b] = (
                        "snow_block" if k < 3 else "sea_lantern" if not a and not b else "packed_ice"
                    )
        stand(B, ice("pink_concrete"), x, Y + 5, z, 90 * n, over)
    for side in (-1, 1):
        for i, x, z in T.along((0, T.long - 8), 19, 8.4, side):
            clear = all((x + a, Y + 1, z + b) not in B for a in (-1, 0, 1) for b in (-1, 0, 1))
            if (x, z) in cells and T.far(x, z) > 2 and clear:
                lamp(B, x, z, Y)
    for x, z in free(647, 3, most=9, gap=5):
        tree(B, x, z, Y, "cerisier", "moyen", z, 1, over)
    for n, (x, z) in enumerate(free(648, 2, most=170, gap=0.6)):
        fir(B, x, z, Y, 7 + int(8 * hsh(x, z, 649)), n, over)
    for (x, z), h in top.items():  # the forest climbs the slopes
        if 4 < h < 24 and T.far(x, z) > 7 and hsh(x, z, 651) < 0.018:
            fir(B, x, z, Y + h, 5 + int(4 * hsh(z, x, 652)), x, over)
    for x, z in cells:
        if B.get((x, Y, z)) in ("snow_block", "calcite") and (x, Y + 1, z) not in B:
            q = noise(x + 30, z + 30, 6, 653)
            if q > 0.45:
                B[x, Y + 1, z] = f"snow[layers={1 + int(6 * (q - 0.45))}]"
    return T.finish(B, g, spots)


if __name__ == "__main__":
    neige(dict(x=0, map="Mont Fuji", glass="light_blue_stained_glass"))
