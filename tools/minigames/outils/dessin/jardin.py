"""Gardens: trees, rocks, flower beds, gates and the tea house. First drawn for the lobby."""

from pagoda import Draw
from outils.dessin.bruit import G
from pagoda import RED
from outils.dessin.bruit import hsh
import math
from outils.dessin.bruit import pick
from pagoda import place
import random
from pagoda import roof

# The corners, each behind a corner of the square
PAG = (-62, -66)
TEA = (63, -63)
FLOW = ("pink_tulip", "allium", "white_tulip", "azure_bluet", "lily_of_the_valley")


def rock(B, x, y, z, r, s=0):
    for a in range(-r - 1, r + 2):
        for b in range(-r, r + 1):
            for c in range(-r - 1, r + 2):
                if (a / (r + 0.6)) ** 2 + (b / (r * 0.8 + 0.3)) ** 2 + (c / (r + 0.2)) ** 2 < 1 - 0.35 * hsh(
                    x + a + b * 9, z + c, s
                ):
                    B[x + a, y + b, z + c] = pick(
                        hsh(a + x, c + z + b * 5, s + 1),
                        ("andesite", 0.35),
                        ("stone", 0.3),
                        ("mossy_cobblestone", 0.22),
                        ("tuff", 0.13),
                    )


LOW = set()
LEAF = "cherry_leaves[persistent=true]"
WOOD = "cherry_wood"
PALE = "pale_oak_leaves[persistent=true]"
TREES = {
    "petit": dict(h=5, r=3, b=2, th=0, lean=1.2),
    "moyen": dict(h=7, r=4, b=3, th=0, lean=2),
    "grand": dict(h=10, r=4, b=5, th=1, lean=2.5),
    "ancien": dict(h=12, r=5, b=6, th=1, lean=3),
    "penche": dict(h=7, r=4, b=3, th=0, lean=6),
    "pleureur": dict(h=9, r=4, b=4, th=1, lean=1, weep=6),
}


def cherry(B, x, z, y, kind, s=0, lamps=1, away=frozenset(), pale=False):
    """A cherry tree. Its branches are cut where they would enter the places « away »."""
    m = TREES[kind]
    rnd = random.Random(x * 911 + z * 37 + s)
    h = m["h"]
    an = rnd.random() * 6.28
    W = {}
    L = {}

    def wood(px, py, pz, r=0):
        c = (round(px), round(py), round(pz))
        W[c] = 1
        if r:
            for a, b in ((1, 0), (0, 1), (1, 1)):
                W[c[0] + a, c[1], c[2] + b] = 1

    def limb(p, q, bend, r=0):
        n = int(math.dist(p, q) * 2.2) + 1
        last = None
        for i in range(n + 1):
            t = i / n
            k = math.sin(t * math.pi) * bend
            c = (
                p[0] + (q[0] - p[0]) * t + math.cos(an + 1.6) * k,
                p[1] + (q[1] - p[1]) * t,
                p[2] + (q[2] - p[2]) * t + math.sin(an + 1.6) * k,
            )
            g = tuple(map(round, c))
            if last and sum(abs(g[j] - last[j]) for j in range(3)) > 1:  # no diagonal gaps
                w = list(last)
                for j in (1, 0, 2):
                    if sum(abs(g[e] - w[e]) for e in range(3)) > 1:
                        w[j] = g[j]
                        W[tuple(w)] = 1
            wood(*c, r if t < 0.55 else 0)
            last = g

    top = (x + math.cos(an) * m["lean"], y + h, z + math.sin(an) * m["lean"])
    limb((x, y, z), top, m["lean"] * 0.45, m["th"])
    for i in range(3 + 2 * m["th"]):  # roots
        a = an + i * 6.28 / (3 + 2 * m["th"]) + rnd.random() * 0.5
        for k in range(1, 3 + m["th"]):
            c = (
                round(x + 0.5 * m["th"] + math.cos(a) * (k + m["th"] * 0.6)),
                round(z + 0.5 * m["th"] + math.sin(a) * (k + m["th"] * 0.6)),
            )
            yy = y + 1 if k == 1 else y
            if B.get((c[0], y, c[1])) in ("grass_block", "moss_block", "dirt"):
                W[c[0], yy, c[1]] = 1
                W[c[0], y, c[1]] = 1
    tips = [(top, m["r"])]
    for i in range(m["b"]):
        a = an + 0.7 + i * 2.4
        t = 0.5 + 0.4 * i / m["b"]
        p = (
            x + (top[0] - x) * t + math.cos(an + 1.6) * math.sin(t * 3.14) * m["lean"] * 0.45,
            y + h * t,
            z + (top[2] - z) * t + math.sin(an + 1.6) * math.sin(t * 3.14) * m["lean"] * 0.45,
        )
        L_ = m["r"] * (0.95 + 0.4 * rnd.random())
        q = (p[0] + math.cos(a) * L_, p[1] + 1 + 2 * rnd.random(), p[2] + math.sin(a) * L_)
        limb(p, q, 0.5)
        tips.append((q, max(2, m["r"] - 1)))
    for (tx, ty, tz), r in tips:
        tx, ty, tz = round(tx), round(ty), round(tz)
        for a in range(-r - 1, r + 2):
            for c in range(-r - 1, r + 2):
                for b in range(-1, r):
                    e = (a * a + c * c) / ((r + 0.4) ** 2) + (b / (r * 0.62 + 0.2) if b > 0 else b * 1.2) ** 2
                    if e < 1 - 0.38 * hsh(tx + a + b * 31, tz + c, s):
                        L[tx + a, ty + b, tz + c] = 1
        for _ in range(r * (5 if m.get("weep") else 3)):  # hanging petals
            a = rnd.random() * 6.28
            ex, ez = round(tx + math.cos(a) * (r - 0.7)), round(tz + math.sin(a) * (r - 0.7))
            n = rnd.randint(1, m.get("weep", 2))
            for k in range(n + 1):
                if ty - 1 - k > y + 2:
                    L[ex, ty - 1 - k, ez] = 1
        L[tx, ty + 1, tz] = 2
    W = {c: 1 for c in W if c not in away}
    for c in L:
        if (
            c in away
            or any(abs(c[0] - a) <= r and abs(c[2] - b) <= r for a, b, r in ((*PAG, 16), (*TEA, 10)))
            or c[1] < G + (8 if (c[0], c[2]) in LOW else 0)
        ):
            continue
        B.setdefault(c, PALE if pale else LEAF if L[c] == 1 else "pearlescent_froglight")
    for c in W:
        B[c] = "pale_oak_wood" if pale else WOOD
    n = 0
    for a, b, c in sorted(W, key=lambda k: (k[1], hsh(k[0], k[2], 3))):  # lanterns under the branches
        if (
            n < lamps
            and b > y + 4
            and all((a, b - k, c) not in B for k in (1, 2, 3))
            and math.hypot(a - x, c - z) > 2
        ):
            B[a, b - 1, c] = "iron_chain"
            B[a, b - 2, c] = "soul_lantern[hanging=true]" if pale else "lantern[hanging=true]"
            n += 1


def torii(d, w, h, z=0, y=G):
    """Slender gate: thin posts on stone feet, a beam that rises towards its ends, a rope and lanterns."""
    for s in (-1, 1):
        d.p(s * w, y, z, "polished_blackstone")
        d.p(s * w, y + 1, z, "polished_blackstone")
        for q, f in ((1, "north"), (-1, "south")):
            d.p(s * w, y + 1, z + q, f"polished_blackstone_stairs[facing={f}]")
        d.p(s * (w + 1), y + 1, z, "polished_blackstone_stairs[facing=%s]" % ("west" if s > 0 else "east"))
        for k in range(2, h):
            d.p(s * w, y + k, z, RED)
        d.p(s * (w + 1), y + h - 2, z, "mangrove_stairs[facing=%s,half=top]" % ("west" if s > 0 else "east"))
    for a in range(-w + 1, w):
        d.p(a, y + h - 2, z, "stripped_mangrove_log[axis=x]")
    d.p(0, y + h - 1, z, "gold_block")
    for a in range(-w - 3, w + 4):
        k = abs(a) - (w - 1)  # half blocks gained towards the ends
        if k <= 0:
            d.p(a, y + h, z, "stripped_mangrove_log[axis=x]")
            d.p(a, y + h + 1, z, "deepslate_tile_slab")
        elif k <= 2:
            d.p(a, y + h, z, "stripped_mangrove_log[axis=x]")
            d.p(a, y + h + 1, z, "deepslate_tiles")
        else:
            d.p(a, y + h + (k > 2), z, "stripped_mangrove_log[axis=x]")
            d.p(a, y + h + 1 + (k > 2), z, "deepslate_tile_slab" if k == 3 else "deepslate_tiles")
            (
                d.p(a, y + h, z, "mangrove_stairs[facing=%s,half=top]" % ("west" if a > 0 else "east"))
                if k == 3
                else None
            )
    for a in range(-w + 1, w):
        d.p(a, y + h - 3, z, "iron_chain[axis=x]") if abs(a) > 1 and abs(a) < w - 1 else None
    for a in (-w + 1, w - 1):
        d.p(a, y + h - 3, z, "lantern[hanging=true]")


def bed(B, x, z, y, r, s):
    """Composed flower bed: a bush in the middle, rings of one flower each, moss around."""
    f = FLOW[s % 5]
    h = FLOW[(s + 2) % 5]
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            e = math.hypot(a, b) + 0.5 * hsh(a + x, b + z, s)
            c = (x + a, y, z + b)
            if e > r + 0.2 or B.get(c) not in ("grass_block", "moss_block") or (x + a, y + 1, z + b) in B:
                continue
            B[c] = "moss_block"
            B[x + a, y + 1, z + b] = (
                "flowering_azalea"
                if e < 0.9
                else "azalea"
                if e < 1.5
                else f
                if e < 2.4
                else h
                if e < r - 0.4
                else "moss_carpet"
            )


def teahouse(B, cx, cz):
    d = Draw()
    for x in range(-8, 9):
        for z in range(-8, 9):
            m = max(abs(x), abs(z))
            if m == 8 and min(abs(x), abs(z)) == 8:
                continue
            d.p(x, G, z, "stone_bricks")
            if m <= 7:
                d.p(
                    x,
                    G + 1,
                    z,
                    "stripped_spruce_log[axis=%s]" % ("x" if abs(z) == 7 else "z")
                    if m == 7
                    else "dark_oak_planks"
                    if m == 6
                    else "bamboo_mosaic"
                    if x % 3 and z % 3
                    else "stripped_bamboo_block[axis=x]",
                )
    F = G + 1
    for a in (-6, -2, 2, 6):
        for k in range(1, 6):
            d.four(a, F + k, 6, RED if k > 1 else "polished_blackstone")
        if abs(a) == 2:
            d.four(a, F + 5, 7, "dark_oak_stairs[facing=north,half=top]")
    for a in range(-6, 7):
        d.four(a, F + 6, 6, "stripped_dark_oak_log[axis=x]")
        if abs(a) not in (2, 6):
            d.four(a, F + 5, 6, "mangrove_planks" if abs(a) > 2 else "dark_oak_fence")
        if abs(a) > 2 and abs(a) < 6:
            d.four(a, F + 1, 6, "mangrove_fence")
    for a in range(-1, 2):
        d.four(a, G + 1, 8, "stone_brick_stairs[facing=north]")
        d.four(a, G, 8, "stone_bricks")
    roof(d, 9, 4, F + 6, (0, 0, 1, 2, 4, 6))
    for x in range(-5, 6):
        for z in range(-5, 6):
            if max(abs(x), abs(z)) <= 5:
                if x % 5 == 0 or z % 5 == 0:
                    d.p(x, F + 6, z, "stripped_dark_oak_log[axis=%s]" % ("z" if x % 5 == 0 else "x"))
                if max(abs(x), abs(z)) <= 4:
                    d.p(x, F + 7, z, "birch_planks" if abs(x) != 2 or abs(z) != 2 else "ochre_froglight")
    for a in range(-4, 5):  # clerestory and top roof
        for k in (8, 9):
            d.four(
                a,
                F + k,
                4,
                "stripped_dark_oak_log" if a in (-4, 0, 4) else "birch_trapdoor[open=true,facing=south]",
            )
    e = Draw()
    roof(e, 7, 0, F + 10, (0, 0, 1, 2, 4, 6, 8, 9))
    for k, b in e.B.items():
        d.B[k] = b
    t = max(y for (x, y, z) in e.B if (x, z) == (0, 0))
    d.p(0, t + 1, 0, "gold_block")
    d.p(0, t + 2, 0, "lightning_rod")
    # hearth, with its kettle
    for x in range(-1, 2):
        for z in range(-1, 2):
            d.p(x, F, z, "polished_blackstone" if (x, z) != (0, 0) else "campfire[lit=true]")
    d.p(0, G, 0, "hay_block" if 0 else "stone")
    d.p(0, F + 5, 0, "iron_chain")
    d.p(0, F + 4, 0, "iron_chain")
    d.p(0, F + 3, 0, "cauldron" if 0 else "lantern[hanging=true]")
    for a in (-1, 0, 1):
        d.four(a, F + 1, 2, "red_carpet" if a else "orange_carpet")
    for sx in (-4, 4):
        for sz in (-4, 4):
            d.p(sx, F + 1, sz, "spruce_slab[type=top]")
            d.p(sx + (1 if sx < 0 else -1), F + 1, sz, "spruce_slab[type=top]")
            d.p(sx, F + 2, sz, "flower_pot" if sx * sz > 0 else "potted_cherry_sapling")
            d.p(sx + (1 if sx < 0 else -1), F + 2, sz, "candle[candles=3,lit=true]")
            for dz in (-1, 1):
                for dx in (0, 1 if sx < 0 else -1):
                    d.p(sx + dx, F + 1, sz + dz, "pink_carpet")
            d.p(sx + (1 if sx > 0 else -1), F + 5, sz, "iron_chain")
            d.p(sx + (1 if sx > 0 else -1), F + 4, sz, "lantern[hanging=true]")
    for z in (-1, 0, 1):
        d.p(5, F + 1, z, "barrel[facing=west]")
        d.p(5, F + 2, z, ("decorated_pot", "brewing_stand", "potted_bamboo")[z + 1])
        d.p(5, F + 4, z, "dark_oak_shelf[facing=west]")
    place(B, d.B, cx, cz, 9)
