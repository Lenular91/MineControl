"""Boat race, third track: the streets of a town on the night of its festival (pistes.py).

Houses on both sides, lanterns across the street, stalls, drum towers, a gate with its great red lantern,
bridges over the track, a canal without a curb, a cat that brings luck and fireworks that have stopped in the sky.
"""

import math

from outils.dessin import fete, maisons
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, hipped, lamp, pavilion, spin, tree
from outils.dessin.ornements import streamers
from outils.dessin.pagoda import RED, Draw
from outils.dessin.pistes import (
    AROUND,
    HALF,
    ROOM,
    SOUTH,
    START,
    Track,
    Y,
    disc_of,
    lay,
    moved,
    sites,
    soil,
    within,
)
from outils.dessin.sculpte import ball, stand

LINE = [
    (50, 74), (28, 74), (0, 74), (-28, 74), (-56, 74), (-78, 64), (-82, 40), (-80, 14), (-64, 0), (-40, 0),
    (-22, 8), (-16, 28), (-2, 44), (22, 46), (42, 36), (46, 14), (42, -8), (24, -20), (0, -20), (-26, -22),
    (-52, -26), (-76, -34), (-84, -54), (-70, -74), (-44, -80), (-16, -78), (4, -64), (18, -48), (40, -46),
    (52, -62), (68, -78), (84, -66), (84, -40), (76, -14), (76, 14), (84, 40), (72, 66),
]  # fmt: skip
WATER = Y - 2
CANAL = (598, 634)  # the track has no curb there: it goes over the water
BOOSTS = ((38, 90), (352, 402), (756, 800))
BRIDGES = (150, 430, 860)  # where a bridge passes over the street
TILES = (
    ("deepslate_tiles", "deepslate_tile_slab"),
    ("dark_prismarine", "dark_prismarine_slab"),
    ("polished_blackstone_bricks", "polished_blackstone_brick_slab"),
    ("mangrove_planks", "mangrove_slab"),
)
WALLS = ("calcite", "white_concrete", "birch_planks", "bamboo_planks", "smooth_sandstone")
SPARKS = (
    ("red_stained_glass", "ochre_froglight"),
    ("magenta_stained_glass", "pearlescent_froglight"),
    ("lime_stained_glass", "verdant_froglight"),
    ("light_blue_stained_glass", "sea_lantern"),
    ("yellow_stained_glass", "ochre_froglight"),
    ("pink_stained_glass", "pearlescent_froglight"),
)


def canal(x, z):
    """A canal across the north of the town, and the pond in the middle of it."""
    if abs(x + 5 + 5 * math.sin(z / 17)) < 7.5 and z < -26:
        return True
    return math.hypot((x - 13) / 17, (z - 14) / 13) + 0.12 * (noise(x + 90, z + 90, 6, 701) - 0.5) < 1


def dig(B, cells, T):
    wet = {
        (x, z)
        for x, z in cells
        if canal(x, z)
        and (T.far(x, z) > 2.5 or within(T.index(x, z), CANAL) and T.far(x, z) < 20)
        and all((x + a, z + b) in cells for a in (-3, 0, 3) for b in (-3, 0, 3))
    }
    for x, z in wet:
        for y in (Y, Y - 1):
            B.pop((x, y, z), None)
        B[x, WATER, z] = B[x, WATER - 1, z] = "water"
        B[x, WATER - 2, z] = "sea_lantern" if hsh(x, z, 702) < 0.05 else "gravel"
    for x, z in cells - wet:
        if any((x + a, z + b) in wet for a, b in AROUND):
            for y in range(WATER - 2, Y + 1):
                B[x, y, z] = "stone_bricks" if hsh(x + y, z, 703) < 0.6 else "polished_andesite"
    return wet


def toward(T, x, z, r):
    """How many quarter turns make a house look at the street."""
    ahead = ((0, 1), (-1, 0), (0, -1), (1, 0))
    return min(range(4), key=lambda k: T.far(x + ahead[k][0] * r, z + ahead[k][1] * r))


def street(B, T, cells, taken, away):
    """Houses that stand side by side along the street, each a little different."""
    n = 0
    for hw, hd in ((5, 4), (4, 3), (3, 3)):
        for side in (-1, 1):
            for i, x, z in T.along((0, T.long - 1), 3, HALF + hd + 4.6, side):
                turn = toward(T, x, z, hd + 3)
                w, d = (hw + 2, hd + 2) if turn % 2 == 0 else (hd + 2, hw + 2)
                spots = [(x + a, z + b) for a in range(-w, w + 1) for b in range(-d, d + 1)]
                if any(
                    c not in cells or T.far(*c) < 2 or (c[0], Y + 1, c[1]) in B or (c[0], Y, c[1]) not in B
                    for c in spots
                ) or any(math.dist((x, z), (p, q)) < r + 4 for p, q, r in taken):
                    continue
                kind = int(5 * hsh(x, z, 711))
                up = (1, 2, 2, 1, 0)[kind]
                hut = maisons.house(
                    hw,
                    hd,
                    up,
                    ("bookshelf", "hay_block"),
                    n,
                    tile=TILES[int(4 * hsh(z, x, 712))],
                    wall=WALLS[kind],
                )
                D = {c: b for c, b in moved(spin(hut, turn), x, Y - maisons.Y, z).items() if b and c[1] > Y}
                lay(B, D, away)
                n += 1
    assert n > 15, n
    return n


def stall(n):
    """One of the festival, its counter to the south (estrade.py)."""
    D = {}
    fete.stall(D, 0, 0, n)
    lit = {
        "smoker": "bookshelf",
        "campfire": "pumpkin",
        "barrel": "spruce_planks",
        "note_block": "melon",
        "jukebox": "hay_block",
    }
    lit |= {"cake": "honeycomb_block", "water_cauldron": "blue_wool", "tube_coral_block": "orange_wool"}
    out = {}
    for (x, y, z), b in D.items():
        out[x, y - fete.HALL, z + fete.FAR - 1] = lit.get(b.split("[")[0], b)
    return out


def drums():
    D = {}
    fete.tower(D, 1, 1)
    c = fete.FAR - 4
    return moved(D, -c, -fete.HALL, -c)


def kaminari(B, i, T, away):
    """The great gate over the street, and the lantern of the god of thunder."""
    (x, z), (a, _) = T.way[i], T.heading(i)
    x, z = round(x), round(z)
    d = Draw()
    for s in (-1, 1):
        for p in (-3, 3):
            for q in (8, 12):
                for k in range(1, 17):
                    d.p(s * q, Y + k, p, "polished_blackstone" if k == 1 else RED)
        for q in range(8, 13):
            for p in range(-3, 4):
                for k in (9, 16):
                    d.p(s * q, Y + k, p, "stripped_dark_oak_wood" if abs(p) == 3 else "dark_oak_planks")
                if abs(p) < 3:
                    for k in range(1, 9):
                        if q == 12 or p == 0:
                            d.p(s * q, Y + k, p, "red_concrete" if k % 4 else "gold_block")
    for q in range(-12, 13):
        for p in range(-3, 4):
            d.p(q, Y + 17, p, RED if abs(p) == 3 else "dark_oak_planks")
            if abs(p) == 3:
                d.p(q, Y + 18, p, "gold_block" if q % 4 == 0 else "stripped_mangrove_wood")
    hipped(d, 15, 7, Y + 19, (0, 0, 1, 2, 4, 6, 8, 10))
    L = {}
    fete.great_lantern(L, 0)
    small = {(p, round(k * 0.72), q): b for (p, k, q), b in L.items() if abs(p) < 5 and abs(q) < 4}
    for (p, k, q), b in small.items():
        d.p(p, Y + 13 + k, q, b)
    D = spin(d.B, 1 if abs(a) > 0.7 else 0)
    lay(B, moved(D, x, 0, z), {(p, k, q) for p, k, q in away if k <= Y + 7}, over=True)


def arch(B, i, T, over):
    """A bridge of red wood from one side of the street to the other, high over the boats."""
    (x, z), (a, _) = T.way[i], T.heading(i)
    x, z = round(x), round(z)
    along = abs(a) > 0.7  # the street goes along x
    D = {}
    for q in range(-13, 14):
        h = 10 - round(9 * max(0, (abs(q) - 7.5) / 6) ** 1.2) if abs(q) > 7 else 10
        for p in range(-2, 3):
            D[p, h, q] = "mangrove_planks" if abs(p) < 2 else "stripped_mangrove_log"
            if abs(q) > 8:
                for k in range(1, h):
                    if abs(p) == 2 and abs(q) in (9, 13) or k == h - 1:
                        D[p, k, q] = "stripped_mangrove_wood"
            if abs(p) == 2:
                D[p, h + 1, q] = "mangrove_fence"
                if q % 4 == 0:
                    D[p, h + 1, q], D[p, h + 2, q] = RED, "lantern"
    if not along:
        D = spin(D, 1)
    lay(B, moved(D, x, Y, z), {c for c in over if c[1] < Y + 8})


def cat():
    """The cat that calls luck, one paw up; it looks to the south."""
    D = {}
    fur = lambda x, y, z: "white_concrete" if hsh(x + y * 3, z, 721) < 0.85 else "snow_block"
    spot = lambda x, y, z: "orange_concrete" if noise(x + 60, y * 2 + z + 60, 6, 722) > 0.6 else fur(x, y, z)
    ball(D, 0, 9, 0, 9, 10, 8, spot)
    ball(D, 0, 24, 0, 9, 8, 7.4, spot)
    for s in (-1, 1):
        ball(D, s * 5, 1.5, 6, 3.4, 2.4, 4, fur)  # its feet
        for k in range(6):  # ears
            for p in range(-3 + k // 2, 4 - k // 2):
                for q in (-1, 0, 1):
                    D[s * 6 + p, 29 + k, q] = (
                        "pink_concrete" if q == 1 and abs(p) < 2 - k // 3 else "white_concrete"
                    )
        for p, k in ((2, 25), (3, 26), (4, 26), (5, 25)):  # eyes that smile
            D[s * p, k, 7 if p < 4 else 6] = "black_concrete"
        for k in range(4):  # whiskers
            D[s * (6 + k), 22 + (k % 2), 6 - k // 2] = "black_concrete"
    ball(D, -9, 17, 3, 2.6, 7, 2.8, fur)  # the raised paw
    ball(D, -9, 25, 4, 3.2, 3.2, 3.2, fur)
    ball(D, 8, 9, 5, 2.6, 5, 3, fur)
    for t in range(240):  # collar and bell
        a = t * math.tau / 240
        for k in (0, 1):
            D[round(8 * math.cos(a)), 16 + k, round(7.2 * math.sin(a))] = "red_concrete"
    ball(D, 0, 14.5, 8, 2, 2, 2, "gold_block")
    D[0, 13, 10] = "black_concrete"
    D[0, 23, 8] = D[-1, 23, 8] = D[1, 23, 8] = "pink_concrete"
    ball(D, 5, 8, 9, 4, 5.4, 1.2, "gold_block")  # the coin it holds
    for k in range(-3, 4):
        D[5, 8 + k, 11] = "raw_gold_block"
    return D


def fireworks(B):
    """Flowers of light over the roofs."""
    for n in range(17):
        x, z = 180 * hsh(n, 1, 731) - 90, 180 * hsh(n, 2, 731) - 90
        y, r = Y + 58 + 34 * hsh(n, 3, 731), 9 + 8 * hsh(n, 4, 731)
        glass, light = SPARKS[n % 6]
        for i in range(110):  # evenly over a ball
            up = 1 - 2 * (i + 0.5) / 110
            a, w = i * 2.39996, math.sqrt(1 - up * up)
            d = w * math.cos(a), up, w * math.sin(a)
            for k in range(3 if i % 2 else 5, 11):
                t = k / 10
                c = tuple(round(p + r * t * q) for p, q in zip((x, y - 2.4 * t * t, z), d))
                if k % 2 == 0 or k == 10:
                    B.setdefault(c, light if k == 10 else glass)


def matsuri(g):
    """The blocks; fills ``g`` with what the rules need."""
    T = Track(LINE, boosts=BOOSTS, bare=(CANAL,))
    B, cells = {}, disc_of(96, 700)
    paved = lambda x, z: pick(
        0.6 * noise(x + 30, z + 30, 5, 704) + 0.4 * hsh(x, z, 705),
        ("polished_andesite", 0.4),
        ("stone_bricks", 0.35),
        ("cobbled_deepslate", 0.25),
    )
    soil(B, cells, paved, (("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2)))
    wet = T.open = dig(B, cells, T)  # no curb over the water

    def curb(x, z, i):
        if T.turns(i):
            return "polished_blackstone", "red_concrete" if i // 3 % 2 else "white_concrete"
        return "polished_blackstone", {0: "ochre_froglight", 1: RED, 13: RED}.get(
            i % 14, "stripped_dark_oak_wood"
        )

    T.pave(B, lambda x, z, i, kind: "blue_ice" if kind == "fast" else "packed_ice", curb)
    for x, z in T.ice:
        if (x, z) in wet or within(T.index(x, z), CANAL):
            B[x, Y - 1, z] = "dark_oak_planks" if (x + z) % 3 else "stripped_dark_oak_wood"
    spots = T.gates()
    T.line(B)
    over = T.over()
    thunder = spots[2]
    kaminari(B, thunder, T, over)
    for i in spots[1:]:
        (x, z), (a, b) = T.way[i], T.heading(i)
        if i != thunder:
            gate(B, round(x), Y + 1, round(z), 8, 9, 1 if abs(a) > abs(b) else 0)
    for i in BRIDGES:
        if min(map(abs, T.heading(i))) < 0.35 and all(
            min(abs(i - s), T.long - abs(i - s)) > 14 for s in spots
        ):
            arch(B, i, T, over)
    taken = [(ROOM[0], 88, 13), (START + 12, SOUTH, 16)]
    dry = cells - wet
    free = lambda seed, r, **more: sites(T, B, dry, seed, r, taken, **more)
    for x, z in free(741, 10, most=1, where=lambda x, z: abs(x) < 70 and abs(z) < 66):
        a, b = T.way[min(range(T.long), key=lambda i: math.dist(T.way[i], (x, z)))]
        stand(B, cat(), x, Y + 1, z, math.degrees(math.atan2(-(a - x), b - z)), over)
    for x, z in free(742, 6, most=3):
        lay(B, moved(drums(), x, Y, z), over)
    for x, z in free(743, 6, most=2):
        lay(B, moved(pavilion(0, 5, 6, over=2).B, x, Y + 1, z), over)
    street(B, T, dry, taken, over)
    rows = 0
    for side in (-1, 1):  # stalls wherever a gap is left
        for i, x, z in T.along((0, T.long - 1), 4, HALF + 7, side):
            turn = toward(T, x, z, 4)
            D = moved(spin(stall(rows), turn), x, Y, z)
            if all(
                (c[0], c[2]) in dry
                and T.far(c[0], c[2]) > 2
                and (c[0], Y + 1, c[2]) not in B
                and c not in over
                for c in D
            ):
                lay(B, D)
                rows += 1
    print("stalls:", rows)
    for i in range(8, T.long, 13):  # lanterns from one side of the street to the other
        (x, z), (a, b) = T.way[i], T.heading(i)
        ends = [(x - b * 9 * s, Y + 13, z + a * 9 * s) for s in (-1, 1)]
        if within(i, (thunder - 16, thunder + 16)) or any(
            (round(p), round(q)) not in cells for p, _, q in ends
        ):
            continue
        for p, _, q in ends:
            c = round(p), round(q)
            if T.far(*c) > 2 and (c[0], Y + 1, c[1]) not in B and B.get((c[0], Y, c[1]), "water") != "water":
                for k in range(1, 14):
                    B.setdefault(
                        (c[0], Y + k, c[1]), "polished_blackstone" if k == 1 else "stripped_dark_oak_log"
                    )
        fete.garland(B, *ends, 2.2, i)
    for n, (x, z) in enumerate(free(744, 3, most=16, gap=3)):
        tree(B, x, z, Y, "cerisier", "moyen" if n % 3 else "grand", n, 2, over)
    for x, z in free(745, 2, most=4, gap=9):
        streamers(B, x, z, Y, x, over)
    for x, z in free(746, 1, most=60, gap=4):
        lamp(B, x, z, Y)
    for x, z in wet:  # small lights that drift
        r = hsh(x, z, 747)
        if (x, WATER + 1, z) not in B and r < 0.07 and T.far(x, z) > 2:
            B[x, WATER + 1, z] = "lily_pad" if r < 0.035 else "ochre_froglight"
            if r >= 0.035:
                B[x, WATER + 2, z] = ("orange", "pink", "white")[int(r * 900) % 3] + "_stained_glass"
    for x, z in dry:
        if (
            (x, Y + 1, z) not in B
            and T.far(x, z) > 1.5
            and noise(x, z, 9, 748) > 0.6
            and hsh(x, z, 749) < 0.1
        ):  # paper on the paving: petals would not hold on it
            B[x, Y + 1, z] = ("pink_carpet", "white_carpet", "yellow_carpet")[int(3 * hsh(z, x, 750))]
    fireworks(B)
    return T.finish(B, g, spots)


if __name__ == "__main__":
    matsuri(dict(x=0, map="Nuit des lanternes", glass="light_blue_stained_glass"))
