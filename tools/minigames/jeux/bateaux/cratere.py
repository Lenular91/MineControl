"""Boat race, fourth track: the crater of the oni, black rock over a lake of fire (pistes.py).

The way goes through the mouth of a demon as high as a tower; clubs of iron, skulls and burnt trees stand
beside it. Who leaves the ice falls towards the lava, and is brought back before touching it.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate, tree
from outils.dessin.formes import line
from outils.dessin.pistes import AROUND, ROOM, Track, Y, disc_of, far_edge, lay, sites, soil, within
from outils.dessin.sculpte import ball, stand

LINE = [
    (50, 74), (28, 74), (0, 74), (-28, 74), (-56, 73), (-79, 60), (-82, 36), (-68, 14), (-72, -8),
    (-85, -30), (-78, -56), (-56, -66), (-40, -48), (-43, -22), (-46, 2), (-38, 26), (-20, 42), (4, 44),
    (20, 30), (14, 8), (2, -10), (0, -34), (0, -56), (3, -76), (22, -86), (48, -82), (60, -62), (47, -42),
    (44, -20), (60, -6), (80, 4), (86, 26), (84, 50), (72, 68),
]  # fmt: skip
FIRE = Y - 4  # the lava, well under who falls
BARE = ((200, 222), (340, 376), (696, 716))
BOOSTS = ((38, 86), (384, 412), (506, 566))
HEAD = (0, -48)
ROCK = (("blackstone", 0.36), ("basalt", 0.22), ("smooth_basalt", 0.24), ("deepslate", 0.18))
SKIN = (("red_concrete", 0.62), ("red_terracotta", 0.24), ("red_wool", 0.14))


def molten(T, cells):
    """Where the lake is: between the ways, and right beside them where there is no curb."""
    deep = far_edge(cells)
    out = set()
    for x, z in cells:
        d, i = T.far(x, z), T.index(x, z)
        bare = d < 20 and any(within(i, (a, b)) for a, b in BARE)
        if deep[x, z] < 6 or math.dist((x, z), HEAD) < 27 or max(abs(x - ROOM[0]) - 14, abs(z - 88) - 10) < 0:
            continue
        if bare or d > 4.5 and noise(x + 120, z + 120, 13, 801) > 0.44:
            out.add((x, z))
    return out


def pour(B, cells, fire):
    for x, z in fire:
        for y in range(FIRE + 1, Y + 1):
            B.pop((x, y, z), None)
        B[x, FIRE, z] = B[x, FIRE - 1, z] = "lava"
    for x, z in cells - fire:
        if any((x + a, z + b) in fire for a, b in AROUND):
            for y in range(FIRE - 2, Y + 1):
                hot = y <= FIRE + 1 and hsh(x + y, z, 802) < 0.35
                B[x, y, z] = "magma_block" if hot else pick(hsh(x - y, z, 803), *ROCK)
    for x, z in fire:  # islets that cool down
        if noise(x + 60, z + 60, 5, 804) > 0.76 and B.get((x, FIRE + 1, z)) is None:
            B[x, FIRE + 1, z] = "magma_block" if hsh(x, z, 805) < 0.25 else "basalt"


def cliffs(B, T, cells, fire):
    """The wall of the crater, all around, and what runs down from it."""
    deep, top = far_edge(cells), {}
    for (x, z), e in deep.items():
        d = T.far(x, z)
        if e > 11 or d < 3.5 or max(abs(x - ROOM[0]) - 15, abs(z - 88) - 12) < 0:
            continue
        a = math.atan2(z, x)
        crest = 9 + 19 * noise(60 + 30 * math.cos(a), 60 + 30 * math.sin(a), 4, 811)
        h = min(crest - 0.12 * (e - 4) ** 2, (d - 2.5) * 3.2) + 5 * (noise(x + 90, z + 90, 3, 812) - 0.5)
        if h >= 1:
            top[x, z] = int(h)
    for (x, z), h in top.items():
        a = math.atan2(z, x)
        runs = noise(60 + 90 * math.cos(a), 60 + 90 * math.sin(a), 3, 813) > 0.78
        for k in range(1, h + 1):
            q = 0.6 * noise(x + 50, z + k * 2 + 50, 5, 814) + 0.4 * hsh(x + k, z, 815)
            B[x, Y + k, z] = pick(q, *ROCK)
        if runs:
            for k in range(max(1, h - 5), h + 1):
                r = hsh(x + k, z + k, 816)
                B[x, Y + k, z] = (
                    "shroomlight" if r < 0.3 else "magma_block" if r < 0.7 else "orange_terracotta"
                )
    return top


def oni():
    """Its head, looking to the south; the way goes in by the mouth and out by the neck."""
    D = {}
    skin = lambda x, y, z: pick(
        0.5 * noise(x + 60, y + z + 60, 4, 821) + 0.5 * hsh(x * 3 + y, z - y, 822), *SKIN
    )
    dark = lambda x, y, z: "black_wool" if hsh(x + y, z, 823) < 0.7 else "blackstone"
    ball(D, 0, 22, 0, 21, 22, 17, skin)
    ball(D, 0, 9, 1, 17, 12, 17, skin)  # jaws
    for s in (-1, 1):
        ball(D, s * 13, 16, 9, 7, 8, 8, skin)  # cheeks
        ball(D, s * 22, 24, -1, 3, 7, 4, skin)  # ears
        ball(D, s * 8.5, 27, 13, 5, 4.4, 4, "ochre_froglight")
        ball(D, s * 8, 26.5, 16.2, 1.9, 2.4, 1.6, "black_concrete")
        for k in range(12):  # brows of flame, frowning
            for t in (0, 1, 2):
                D[s * (3 + k), 30 + k // 2 + t, 16 - k // 4] = (
                    "orange_concrete" if t < 2 else "yellow_concrete"
                )
                D[s * (3 + k), 30 + k // 2 + t, 15 - k // 4] = "orange_concrete"
        for k in range(30):  # horns
            r = 3.4 * (1 - k / 32)
            ball(
                D, s * (11 + 9 * math.sin(k / 13)), 40 + k * 0.86, 1 + 0.012 * k * k, r, 1.2, r,
                "bone_block" if k % 6 else "gold_block",
            )  # fmt: skip
    ball(D, 0, 21, 17, 4.6, 3.8, 3.4, skin)  # nose
    for s in (-1, 1):
        D[s * 2, 19, 20] = D[s * 3, 19, 19] = "black_concrete"
    ball(D, 0, 36, 10, 1.8, 2.8, 5, "gold_block")  # what he wears on his brow
    ball(D, 0, 36, 14.6, 1.2, 1.8, 1.2, "shroomlight")
    ball(D, 0, 27, -7, 21, 20, 13, dark, cut=lambda x, y, z: z < -1 or y > 41)
    for i in range(60):  # his mane
        a, k = math.tau * hsh(i, 1, 824), 8 + int(9 * hsh(i, 2, 824))
        for n in range(k):
            y = 27 + (17 + n * 0.5) * math.sin(a)
            if y > 1:
                D[round((19 + n * 0.55) * math.cos(a)), round(y), round(-9 - n * 0.8)] = dark(n, i, 0)
    lips = lambda u, k: "gold_block" if (u + k) % 5 == 0 else "crimson_planks"
    for u in range(-12, 13):  # the edge of the mouth
        for k in range(1, 15):
            e = math.hypot(u / 11, (k - 1) / 12)
            if 0.86 < e < 1.1:
                for v in range(15, 20):
                    D[u, k, v] = lips(u, k)
            elif e <= 0.86:
                for v in range(-20, 22):
                    D.pop((u, k, v), None)
    for u in range(-7, 8):  # teeth above, clear of the boats
        long = 4 if abs(u) in (6, 7) else 2 if u % 2 == 0 else 1
        for k in range(long):
            D[u, 11 - abs(u) // 4 - k, 17] = D[u, 11 - abs(u) // 4 - k, 18] = "quartz_block"
    for s in (-1, 1):  # and two fangs from below
        for k in range(1, 9):
            for p in range(3 if k < 4 else 2 if k < 7 else 1):
                for v in (18, 19, 20):
                    D[s * (8 + p), k, v] = "quartz_block"
    return {c: b for c, b in D.items() if c[1] > 0}


def club(B, x, z, s, away):
    """A kanabo, the iron club of the oni, stuck in the rock."""
    a = math.tau * hsh(x, z, 831)
    lean = lambda k: (x + 0.28 * k * math.cos(a), Y - 2 + k, z + 0.28 * k * math.sin(a))
    D = {}
    line(D, lean(0), lean(9), 0.9, "stripped_dark_oak_wood")
    ball(D, *lean(9), 1.9, 1, 1.9, "gold_block")
    line(D, lean(10), lean(24), 2.1, lambda t: "iron_block" if t < 0.93 else "gold_block")
    for k in range(11, 25, 3):
        c = lean(k)
        for n in range(6):
            t = n * math.tau / 6 + k
            D[round(c[0] + 2.9 * math.cos(t)), round(c[1]), round(c[2] + 2.9 * math.sin(t))] = (
                "polished_blackstone"
            )
    lay(B, D, away)


def skull(r):
    """What is left of the last racers; it looks to the south."""
    D = {}
    bone = lambda x, y, z: "bone_block" if hsh(x + y * 3, z, 841) < 0.7 else "calcite"
    ball(D, 0, r + 1, 0, r, r * 0.92, r, bone)
    ball(D, 0, round(r * 0.4), round(r * 0.45), r * 0.6, r * 0.42, r * 0.62, bone)
    for s in (-1, 1):
        ball(D, s * r * 0.42, r * 1.05, r * 0.86, r * 0.3, r * 0.3, r * 0.5, "black_concrete")
        D[round(s * r * 0.42), round(r * 1.05), round(r * 0.9)] = "shroomlight"
    for u in range(-round(r * 0.5), round(r * 0.5) + 1):
        if u % 2 == 0:
            D[u, 1, round(r * 1.05)] = D[u, 2, round(r * 1.05)] = "quartz_block"
        else:
            D[u, 2, round(r)] = "black_concrete"
    return D


def burnt(B, x, z, s, away):
    """A tree of charcoal whose leaves are embers."""
    D = {(x + a, Y, z + b): "blackstone" for a in range(-3, 4) for b in range(-3, 4)}
    tree(D, x, z, Y, "erable", ("moyen", "grand")[s % 2], s, 0, away)
    ember = (("red_wool", 0.4), ("orange_wool", 0.32), ("yellow_wool", 0.12), ("shroomlight", 0.16))
    out = {}
    for c, b in D.items():
        if "leaves" in b or "froglight" in b:
            if hsh(c[0] + c[1] * 5, c[2], s) < 0.72:
                out[c] = pick(hsh(c[0], c[2] + c[1] * 3, s), *ember)
        elif "wood" in b and c[1] > Y:
            out[c] = "polished_basalt" if hsh(c[0], c[1], s) < 0.3 else "blackstone"
    lay(B, out, away)


def spire(B, x, z, h, s, away):
    """A needle of basalt, with fire in its cracks."""
    D = {}
    for k in range(h):
        r = 3.4 * (1 - k / h) ** 0.8 * (0.8 + 0.4 * noise(k + 40, s * 7 + 40, 4, s))
        n = math.ceil(r)
        for a in range(-n, n + 1):
            for b in range(-n, n + 1):
                if math.hypot(a, b) <= r + 0.2:
                    crack = noise(x + a + k + 90, z + b + 90, 3, 851) > 0.8
                    D[x + a, Y + 1 + k, z + b] = "magma_block" if crack else pick(hsh(a + k, b, s), *ROCK)
    lay(B, D, away)


def embers(B, over):
    """Rocks thrown by the volcano, still in the air."""
    for n in range(36):
        x, z = 184 * hsh(n, 1, 861) - 92, 184 * hsh(n, 2, 861) - 92
        y, r = Y + 26 + 50 * hsh(n, 3, 861), 1.4 + 3 * hsh(n, 4, 861) ** 2
        D = {}
        ball(D, x, y, z, r, r * 0.8, r, lambda a, b, c: pick(hsh(a + b, c, n), *ROCK, ("magma_block", 0.4)))
        for k in range(1, round(4 * r)):  # their trail
            D.setdefault(
                (round(x + k * 0.5), round(y + k), round(z)),
                "orange_stained_glass" if k % 3 else "shroomlight",
            )
        lay(B, D, over)


def cratere(g):
    """The blocks; fills ``g`` with what the rules need."""
    T = Track(LINE, boosts=BOOSTS, bare=BARE)
    B, cells = {}, disc_of(97, 800)
    ash = lambda x, z: pick(
        0.6 * noise(x + 20, z + 20, 6, 806) + 0.4 * hsh(x, z, 807), *ROCK, ("magma_block", 0.03)
    )
    soil(B, cells, ash, (("blackstone", 0.5), ("deepslate", 0.5)), under="basalt")
    fire = T.open = molten(T, cells)
    pour(B, cells, fire)
    cracked = lambda x, z: abs(noise(x + 300, z + 300, 9, 808) - 0.5) < 0.045

    def curb(x, z, i):
        if T.turns(i):
            return "blackstone", "red_concrete" if i // 3 % 2 else "black_concrete"
        return "blackstone", {0: "shroomlight", 1: "gold_block", 13: "gold_block"}.get(
            i % 14, "polished_blackstone"
        )

    T.pave(
        B,
        lambda x, z, i, kind: "blue_ice" if kind == "fast" else "ice" if cracked(x, z) else "packed_ice",
        curb,
    )
    for x, z in T.ice:  # the fire shows through the cracks
        glow = cracked(x, z)
        if (x, z) in fire or glow:
            B[x, Y - 1, z] = (
                "shroomlight" if glow and hsh(x, z, 809) < 0.3 else "magma_block" if glow else "blackstone"
            )
        if (x, z) in fire and T.index(x, z) % 9 == 0 and T.far(x, z) > -1:
            for y in range(FIRE - 1, Y - 1):
                B[x, y, z] = "polished_basalt"
    spots = T.gates()
    T.line(B)
    over = T.over()
    throat = {(x, Y + k, z) for (x, z), d in T.edge.items() if d <= 1.6 for k in range(1, 9)}
    stand(B, oni(), HEAD[0], Y, HEAD[1], 0, throat)
    for i in spots[1:]:
        (x, z), (a, b) = T.way[i], T.heading(i)
        if math.dist((x, z), HEAD) > 26:
            gate(B, round(x), Y + 1, round(z), 8, 9, 1 if abs(a) > abs(b) else 0)
    top = cliffs(B, T, cells, fire)
    taken = [(*HEAD, 22), (ROOM[0], 88, 12)]
    dry = cells - fire - set(top)
    free = lambda seed, r, **more: sites(T, B, dry, seed, r, taken, **more)
    for n, (x, z) in enumerate(free(871, 5, most=6, gap=8)):
        i = min(range(0, T.long, 3), key=lambda i: math.dist(T.way[i], (x, z)))
        a, b = T.way[(i - 12) % T.long]
        stand(B, skull(4 + n % 3), x, Y, z, math.degrees(math.atan2(-(a - x), b - z)), over)
    for n, (x, z) in enumerate(free(872, 3, most=14, gap=7)):
        burnt(B, x, z, n, over)
    for x, z in free(873, 2, most=9, gap=9):
        club(B, x, z, x, over)
    for n, (x, z) in enumerate(free(874, 3, most=26, gap=3)):
        spire(B, x, z, 7 + int(17 * hsh(x, z, 875)), n, over)
    for side in (-1, 1):  # braziers
        for i, x, z in T.along((4, T.long - 8), 17, 8.4, side):
            if (x, z) in dry and T.far(x, z) > 1.6 and (x, Y + 1, z) not in B:
                B[x, Y + 1, z], B[x, Y + 2, z] = "polished_blackstone", "polished_blackstone_wall"
                B[x, Y + 3, z] = "shroomlight"
                for a, b, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
                    B.setdefault((x + a, Y + 3, z + b), f"dark_oak_trapdoor[open=true,facing={f}]")
    embers(B, over)
    return T.finish(B, g, spots)


if __name__ == "__main__":
    cratere(dict(x=0, map="Cratère de l'oni", glass="light_blue_stained_glass"))
