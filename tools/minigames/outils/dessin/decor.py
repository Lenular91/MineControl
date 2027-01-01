"""Drawing tools for the maps of the duels: floating isles, trees, pavilions, lanterns, a room to wait in.

Everything is drawn in a dictionary {(x, y, z): block}. In a template, « @ » stands for the colour of the team.
"""

import math
import random

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.jardin import torii
from outils.dessin.pagoda import RED, Draw, roof, turn

AROUND = ((1, 0), (-1, 0), (0, 1), (0, -1))
BEAM = "stripped_dark_oak_log"
# What an isle is made of, from the top down: turf, soil, rock, depths
GARDEN = dict(
    turf=(("grass_block", 0.72), ("moss_block", 0.28)),
    soil=(("dirt", 0.8), ("rooted_dirt", 0.2)),
    rock=(("stone", 0.42), ("andesite", 0.2), ("tuff", 0.2), ("mossy_cobblestone", 0.18)),
    deep=(("deepslate", 0.45), ("tuff", 0.22), ("cobbled_deepslate", 0.23), ("smooth_basalt", 0.1)),
    vine="cave_vines",
    gem=("amethyst_block", "pearlescent_froglight", "amethyst_cluster[facing=down]"),
)


def far(x, z):
    return math.hypot(x, z)


def isle(B, lobes, top, depth, s=0, pal=GARDEN, hill=None, rough=0.18):
    """A floating isle; lobes: (x, z, radius). Returns the height of its ground, by column.

    ``hill(x, z, t)`` raises the ground; t goes from 0 at the edge to 1 in the middle."""
    R = max(r for _, _, r in lobes) + 6
    xs, zs = [c[0] for c in lobes], [c[1] for c in lobes]
    T = {}
    for x in range(min(xs) - R, max(xs) + R + 1):
        for z in range(min(zs) - R, max(zs) + R + 1):
            t = -1.0
            for cx, cz, r in lobes:
                a = math.atan2(z - cz, x - cx)
                edge = (
                    1
                    - rough / 2
                    + rough * noise(math.cos(a) * 30 + 50 + cx, math.sin(a) * 30 + 50 + cz, 8, s)
                )
                t = max(t, 1 - math.hypot(x - cx, z - cz) / (r * edge))
            if t > 0:
                T[x, z] = (top + (hill(x, z, t) if hill else 0), t)
    if hill:  # no step higher than a block
        for _ in range(14):
            for (x, z), (y, t) in list(T.items()):
                m = min(T.get((x + a, z + b), (y, 0))[0] for a, b in AROUND)
                if y > m + 1:
                    T[x, z] = (m + 1, t)
    for (x, z), (y0, t) in list(T.items()):
        T[x, z] = y0
        spike = noise(x, z, 3.2, s + 9)
        low = (
            2
            + depth * (t**0.62) * (0.35 + 0.8 * noise(x, z, 9, s + 1))
            + (depth * 0.4 * (spike - 0.72) / 0.28 if spike > 0.72 else 0) * min(1, t * 4)
        )
        bottom = int(top - low)
        thick = 2 + int(2 * hsh(x, z, s + 30))
        for y in range(y0, bottom - 1, -1):
            r = hsh(x + y * 7, z - y * 13, s + 3)
            if y == y0:
                q = noise(x, z, 7, s + 6) * 0.75 + r * 0.25
                b = pick(q, *pal["turf"])
            elif y > y0 - thick:
                b = pick(r, *pal["soil"])
            else:
                q = noise(x + y, z - y, 4, s + 7) * 0.6 + r * 0.4
                b = pick(q, *pal["rock" if y > top - depth * 0.45 - 2 * hsh(x, z, s + 31) else "deep"])
            B[x, y, z] = b
        hang(B, x, bottom - 1, z, t, s, pal)
    return T


def hang(B, x, y, z, t, s, pal):
    """Under an isle: vines, crystals and roots."""
    q = hsh(x, z, s + 20)
    if q < 0.045 and t > 0.03 and pal.get("vine"):
        n = 2 + int(7 * hsh(x, z, s + 21))
        for k in range(n):
            B[x, y - k, z] = (
                "cave_vines_plant[berries=%s]" % ("true" if (k + x) % 2 else "false")
                if k < n - 1
                else "cave_vines[berries=true]"
            )
    elif q < 0.07 and t > 0.25 and pal.get("gem"):
        body, lit, tip = pal["gem"]
        n = 2 + int(4 * hsh(x, z, s + 22))
        for k in range(n):
            B[x, y - k, z] = body if hsh(x + k, z, s + 23) < 0.7 else lit
        B[x, y - n, z] = tip
    elif q < 0.115:
        B[x, y, z] = "hanging_roots"


# ---------------------------------------------------------------------- trees
SIZES = {
    "petit": dict(h=5, r=3, b=2, th=0, lean=1.2),
    "moyen": dict(h=7, r=4, b=3, th=0, lean=2),
    "grand": dict(h=10, r=4, b=5, th=1, lean=2.5),
    "ancien": dict(h=12, r=5, b=6, th=1, lean=3),
    "penche": dict(h=7, r=4, b=3, th=0, lean=6),
    "geant": dict(h=15, r=6, b=9, th=2, lean=3),
    "pleureur": dict(h=9, r=4, b=4, th=1, lean=1, weep=6),
}
# wood, leaves (with their share), light hidden in the leaves
KINDS = {
    "cerisier": ("cherry_wood", (("cherry_leaves", 1.0),), "pearlescent_froglight"),
    "erable": ("dark_oak_wood", (("oak_leaves", 0.8), ("mangrove_leaves", 0.2)), "ochre_froglight"),
    "ginkgo": ("pale_oak_wood", (("oak_leaves", 0.85), ("acacia_leaves", 0.15)), "ochre_froglight"),
    "saule": ("mangrove_wood", (("mangrove_leaves", 0.7), ("oak_leaves", 0.3)), "verdant_froglight"),
}


def limb(W, p, q, bend, side, r=0):
    """Wood from p to q without a diagonal gap, bent towards the angle « side »."""
    n = int(math.dist(p, q) * 2.2) + 1
    last = None
    for i in range(n + 1):
        t = i / n
        k = math.sin(t * math.pi) * bend
        c = (
            p[0] + (q[0] - p[0]) * t + math.cos(side) * k,
            p[1] + (q[1] - p[1]) * t,
            p[2] + (q[2] - p[2]) * t + math.sin(side) * k,
        )
        g = tuple(map(round, c))
        if last and sum(abs(g[j] - last[j]) for j in range(3)) > 1:
            w = list(last)
            for j in (1, 0, 2):
                if sum(abs(g[e] - w[e]) for e in range(3)) > 1:
                    w[j] = g[j]
                    W[tuple(w)] = 1
        W[g] = 1
        if r and t < 0.55:
            for a in range(r + 1):
                for b in range(r + 1):
                    W[g[0] + a, g[1], g[2] + b] = 1
        last = g


def crown(L, x, y, z, r, s, flat=0.62):
    for a in range(-r - 1, r + 2):
        for c in range(-r - 1, r + 2):
            for b in range(-1, r):
                e = (a * a + c * c) / ((r + 0.4) ** 2) + (b / (r * flat + 0.2) if b > 0 else b * 1.2) ** 2
                if e < 1 - 0.38 * hsh(x + a + b * 31, z + c, s):
                    L[x + a, y + b, z + c] = 1


def tree(B, x, z, y, kind="cerisier", size="moyen", s=0, lamps=1, away=frozenset()):
    """A tree on the ground y. « away »: cells that must stay free of leaves and branches."""
    wood, leaves, glow = KINDS[kind]
    m = SIZES[size]
    rnd = random.Random(x * 911 + z * 37 + s)
    h, an = m["h"], rnd.random() * 6.28
    W, L = {}, {}
    side = an + 1.6
    top = (x + math.cos(an) * m["lean"], y + h, z + math.sin(an) * m["lean"])
    limb(W, (x, y, z), top, m["lean"] * 0.45, side, m["th"])
    for i in range(3 + 2 * m["th"]):  # roots
        a = an + i * 6.28 / (3 + 2 * m["th"]) + rnd.random() * 0.5
        for k in range(1, 3 + m["th"]):
            c = (
                round(x + 0.5 * m["th"] + math.cos(a) * (k + m["th"] * 0.6)),
                round(z + 0.5 * m["th"] + math.sin(a) * (k + m["th"] * 0.6)),
            )
            if (c[0], y, c[1]) in B and (c[0], y + 1, c[1]) not in B:
                W[c[0], y + (k == 1), c[1]] = 1
                W[c[0], y, c[1]] = 1
    tips = [(top, m["r"])]
    for i in range(m["b"]):
        a = an + 0.7 + i * 2.4
        t = 0.5 + 0.4 * i / m["b"]
        k = math.sin(t * 3.14) * m["lean"] * 0.45
        p = (
            x + (top[0] - x) * t + math.cos(side) * k,
            y + h * t,
            z + (top[2] - z) * t + math.sin(side) * k,
        )
        n = m["r"] * (0.95 + 0.4 * rnd.random())
        q = (p[0] + math.cos(a) * n, p[1] + 1 + 2 * rnd.random(), p[2] + math.sin(a) * n)
        limb(W, p, q, 0.5, side)
        tips.append((q, max(2, m["r"] - 1)))
    for (tx, ty, tz), r in tips:
        tx, ty, tz = round(tx), round(ty), round(tz)
        crown(L, tx, ty, tz, r, s)
        for _ in range(r * (5 if m.get("weep") else 3)):  # what hangs from the crown
            a = rnd.random() * 6.28
            ex, ez = round(tx + math.cos(a) * (r - 0.7)), round(tz + math.sin(a) * (r - 0.7))
            for k in range(rnd.randint(1, m.get("weep", 2)) + 1):
                if ty - 1 - k > y + 2:
                    L[ex, ty - 1 - k, ez] = 1
        L[tx, ty + 1, tz] = 2
    put_tree(B, W, L, wood, leaves, glow, s, away)
    hanging(B, W, x, z, y + 4, lamps, away)


def put_tree(B, W, L, wood, leaves, glow, s, away=frozenset()):
    for c in L:
        if c not in away and c not in W:
            leaf = pick(hsh(c[0] * 3 + c[1] * 7, c[2] - c[1] * 5, s + 70), *leaves)
            B.setdefault(c, glow if L[c] != 1 else f"{leaf}[persistent=true]" if "leaves" in leaf else leaf)
    for c in W:
        if c not in away:
            B[c] = wood


def hanging(B, W, x, z, low, lamps, away=frozenset()):
    """Lanterns under the branches."""
    n = 0
    for a, b, c in sorted(W, key=lambda k: (k[1], hsh(k[0], k[2], 3))):
        free = all((a, b - k, c) not in B and (a, b - k, c) not in away for k in (1, 2, 3))
        if n < lamps and b > low and free and math.hypot(a - x, c - z) > 2:
            B[a, b - 1, c] = "iron_chain"
            B[a, b - 2, c] = "lantern[hanging=true]"
            n += 1


def pine(B, x, z, y, h=8, s=0, away=frozenset(), leaf="spruce_leaves"):
    """A garden pine, bent by the wind, its branches cut into flat clouds."""
    rnd = random.Random(x * 523 + z * 91 + s)
    W, L = {}, {}
    an = rnd.random() * 6.28
    p = (x, y, z)
    for i in range(4):  # the trunk goes from side to side
        a = an + (i % 2) * 2.6 + rnd.random() * 0.6
        q = (p[0] + math.cos(a) * 1.8, p[1] + h / 4, p[2] + math.sin(a) * 1.8)
        limb(W, p, q, 0.4, a)
        if i:
            b = a + math.pi + rnd.random() - 0.5
            n = 2.4 + (3 - i) * 0.9
            e = (q[0] + math.cos(b) * n, q[1] + 0.5, q[2] + math.sin(b) * n)
            limb(W, q, e, 0.2, b)
            cloud(L, e, 2 + (i < 3), s + i)
        p = q
    cloud(L, (p[0], p[1] + 1, p[2]), 3, s + 9)
    put_tree(B, W, L, "spruce_wood", ((leaf, 1.0),), leaf, s, away)


def cloud(L, c, r, s):
    x, y, z = map(round, c)
    for a in range(-r - 1, r + 2):
        for b in range(-r - 1, r + 2):
            d = math.hypot(a, b) + 0.7 * hsh(x + a, z + b, s)
            if d < r + 0.5:
                L[x + a, y, z + b] = 1
            if d < r - 0.7:
                L[x + a, y + 1, z + b] = 1


def bamboos(B, spots, y, s=0, low=7, high=13):
    """Canes that stand close: spots are (x, z) on the ground y."""
    for x, z in spots:
        if (x, y, z) not in B or (x, y + 1, z) in B:
            continue
        h = low + int((high - low) * hsh(x, z, s + 40))
        B[x, y, z] = "podzol" if hsh(x, z, s + 41) < 0.6 else "moss_block"
        for k in range(1, h + 1):
            leaves = "large" if k > h - 2 else "small" if k > h - 5 else "none"
            B[x, y + k, z] = f"bamboo[age=1,leaves={leaves}]"


# ---------------------------------------------------------------------- ground
def on(B, x, y, z):
    """Free ground: turf with nothing on it."""
    ground = B.get((x, y, z), "").split("[")[0]
    return ground in ("grass_block", "moss_block", "podzol", "coarse_dirt") and (x, y + 1, z) not in B


def scatter(B, T, s, *plants, share=0.3, keep=lambda x, z: True):
    """Small plants over an isle, in patches: plants are (block, weight)."""
    for (x, z), y in T.items():
        if on(B, x, y, z) and keep(x, z) and hsh(x, z, s) < share * 1.7 * noise(x + 70, z + 30, 5, s + 1):
            B[x, y + 1, z] = pick(hsh(x * 5, z * 3, s + 2), *plants)


def petals(block, x, z, s=0):
    """One to four petals, turned any way: pink_petals, wildflowers and leaf_litter share these states."""
    n = 1 + int(4 * hsh(x, z, s + 80))
    f = ("north", "south", "east", "west")[int(4 * hsh(x, z, s + 81))]
    count = "segment_amount" if block == "leaf_litter" else "flower_amount"
    return f"{block}[facing={f},{count}={min(n, 4)}]"


def lamp(B, x, z, y):
    """Stone lantern on the ground y."""
    B[x, y + 1, z] = "polished_andesite"
    B[x, y + 2, z] = "andesite_wall"
    B[x, y + 3, z] = "ochre_froglight"
    B[x, y + 4, z] = "deepslate_tile_slab"
    for a, b, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
        B.setdefault((x + a, y + 3, z + b), f"dark_oak_trapdoor[open=true,facing={f}]")


def post(B, x, z, y, ew=False, wood="dark_oak"):
    """A wooden post with two paper lanterns."""
    B[x, y + 1, z] = "polished_blackstone"
    for k in (2, 3, 4):
        B[x, y + k, z] = f"{wood}_fence"
    B[x, y + 5, z] = "stripped_mangrove_log"
    B[x, y + 6, z] = "deepslate_tile_slab"
    for s in (-1, 1):
        a, b = (x, z + s) if ew else (x + s, z)
        B[a, y + 5, b] = "stripped_dark_oak_log[axis=%s]" % ("z" if ew else "x")
        B[a, y + 4, b] = "lantern[hanging=true]"


def flag(B, x, y, z, s):
    """A tall standard on the ground y, in the colour of the team; s: the side of its cloth."""
    B[x, y + 1, z] = "polished_blackstone"
    for k in range(2, 9):
        B[x, y + k, z] = "dark_oak_fence"
    B[x, y + 9, z] = "gold_block"
    for k in range(2, 9):
        B[x + s, y + k, z] = "white_concrete" if k == 7 else "@_concrete"


def rocks(
    B,
    x,
    y,
    z,
    r,
    s=0,
    kinds=(("andesite", 0.35), ("stone", 0.3), ("mossy_cobblestone", 0.22), ("tuff", 0.13)),
):
    for a in range(-r - 1, r + 2):
        for b in range(-r, r + 1):
            for c in range(-r - 1, r + 2):
                e = (a / (r + 0.6)) ** 2 + (b / (r * 0.8 + 0.3)) ** 2 + (c / (r + 0.2)) ** 2
                if e < 1 - 0.35 * hsh(x + a + b * 9, z + c, s):
                    B[x + a, y + b, z + c] = pick(hsh(a + x, c + z + b * 5, s + 1), *kinds)


def haze(B, x, y, z, long, wide, s):
    """A bank of mist as the painted screens draw them: long, flat, its ends round, one bank on another."""
    for a in range(-long, long + 1):
        for c in range(-wide, wide + 1):
            t = (
                1
                - (abs(a) / (long + 0.5)) ** 2.6
                - (abs(c) / (wide + 0.5)) ** 2
                - 0.5 * (noise(a + 70, c + 70, 6, s) - 0.5)
            )
            if t <= 0:
                continue
            here = (x + a, y, z + c)
            if here not in B:
                B[here] = "white_stained_glass" if t < 0.16 else "snow_block"
            if t > 0.55 and (x + a, y + 1, z + c) not in B:
                B[x + a, y + 1, z + c] = "snow_block" if t > 0.66 else "white_stained_glass"


# ---------------------------------------------------------------------- buildings
def spin(B, n):
    """The same drawing after n quarter turns around (0, 0)."""
    out = {}
    for (x, y, z), b in B.items():
        for _ in range(n % 4):
            x, z = -z, x
        out[x, y, z] = turn(b, n)
    return out


def paste(B, D, x, z, dye=None, y=0):
    """Puts a drawing down; « @ » becomes the colour of the team."""
    for (a, b, c), k in D.items():
        B[a + x, b + y, c + z] = k.replace("@", dye) if dye else k


def gate(B, x, y, z, w, h, n=0):
    """A torii standing on the ground y - 1; n quarter turns."""
    d = Draw()
    torii(d, w, h, 0, y)
    for (a, b, c), k in d.B.items():
        for _ in range(n):
            a, c = -c, a
        B[x + a, b, z + c] = turn(k, n)


def pavilion(y, r, h, post=RED, floor="spruce_planks", over=2, rise=(0, 0, 1, 2, 4, 6, 8, 10, 12), rim=None):
    """An open square pavilion around (0, 0): its floor at y, 2r + 1 blocks wide."""
    d = Draw()
    for a in range(-r, r + 1):
        for c in range(-r, r + 1):
            edge = max(abs(a), abs(c)) == r
            d.p(a, y, c, (rim or "stripped_dark_oak_wood") if edge else floor)
    for a in (-r, r):
        for k in range(1, h):
            d.four(a, y + k, r, "polished_blackstone" if k == 1 else post)
    for a in range(-r, r + 1):
        d.four(a, y + h, r, f"{BEAM}[axis=x]")
        if abs(a) in (r - 1, r - 2):
            d.four(
                a,
                y + h - 1,
                r,
                "mangrove_planks"
                if abs(a) == r - 1
                else "dark_oak_stairs[facing=%s,half=top]" % ("west" if a > 0 else "east"),
            )
    roof(d, r + over, 0, y + h, rise)
    t = max(q for (a, q, c) in d.B if (a, c) == (0, 0))
    d.p(0, t, 0, "polished_blackstone")  # a whole block, so that the gold does not float on a slab
    d.p(0, t + 1, 0, "gold_block")
    return d


def tiled(d, x, z, half, k):
    """A piece of roof whose top is « half » half blocks high; k: rings from the edge."""
    if half % 2:
        y = (half - 1) // 2
        d.p(x, y, z, "deepslate_tile_slab")
        d.p(x, y - 1, z, "deepslate_tiles" if k else "dark_oak_slab[type=top]")
        y -= 1
    else:
        y = half // 2 - 1
        d.p(x, y, z, "deepslate_tiles")
    return y


def hipped(d, rx, rz, base, H, inner=(0, 0)):
    """A curved roof over a rectangle, its corners lifted; H: half blocks for each ring from the edge."""
    for x in range(-rx, rx + 1):
        for z in range(-rz, rz + 1):
            if abs(x) < inner[0] and abs(z) < inner[1]:
                continue
            p, q = rx - abs(x), rz - abs(z)
            k, corner = min(p, q), abs(p - q)
            lift = max(0, (4 - corner) * (1 - k / 5)) if k < 5 else 0
            half = base * 2 + 2 + H[min(k, len(H) - 1)] + round(lift)
            y = tiled(d, x, z, half, k)
            if k:
                d.p(x, y - 1, z, "dark_oak_planks" if (x if q == k else z) % 2 else "stripped_dark_oak_wood")
            if corner == 0 and k < len(H) - 1:
                d.p(
                    x,
                    (half + 1) // 2 - half % 2,
                    z,
                    "polished_blackstone_slab" if half % 2 == 0 else "polished_blackstone",
                )
    for x in (-rx, rx):
        for z in (-rz, rz):
            ys = [y for y in range(base - 1, base + 9) if d.has(x, y, z)]
            d.p(x, max(ys), z, "polished_blackstone")
            d.p(x, max(ys) + 1, z, "polished_blackstone_wall")
            d.p(x, min(ys) - 1, z, "iron_chain")
            d.p(x, min(ys) - 2, z, "lantern[hanging=true]")


def waiting_room(B, cx, y, z, glass, floor="bamboo_mosaic"):
    """Where players wait and watch, open to the north: returns the place of each of the twenty players."""
    d = Draw()
    w, deep = 9, 5
    for a in range(-w, w + 1):
        for c in range(-deep, deep + 1):
            edge = abs(a) == w or abs(c) == deep
            d.p(
                a,
                y,
                c,
                "stripped_dark_oak_wood" if edge else floor if a % 4 else "stripped_bamboo_block[axis=z]",
            )
            under = 1.5 + 5 * (1 - max(abs(a) / (w + 1), abs(c) / (deep + 1))) + 2 * hsh(a + 9, c + 9, 5)
            for k in range(1, int(under) + 1):
                d.p(
                    a,
                    y - k,
                    c,
                    "dark_oak_planks"
                    if k == 1
                    else pick(hsh(a + k, c, 6), ("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2)),
                )
            d.p(a, y + 6, c, "birch_planks" if (a + c) % 3 else "stripped_birch_wood")
            if edge and c != -deep:
                for k in range(1, 6):
                    b = (
                        "calcite"
                        if k in (1, 5)
                        else "birch_trapdoor[open=true,facing=%s,half=bottom]"
                        % ("north" if c == deep else "east" if a < 0 else "west")
                    )
                    d.p(
                        a,
                        y + k,
                        c,
                        BEAM
                        if a % 6 == 3 or abs(a) == w and abs(c) in (0, deep)
                        else "stripped_birch_wood"
                        if k in (1, 5)
                        else "white_stained_glass"
                        if k == 3
                        else b.replace("calcite", "white_concrete"),
                    )
        d.p(a, y + 1, -deep, glass)
        for k in range(2, 6):
            d.p(a, y + k, -deep, "barrier")
    for a in (-w, -3, 3, w):
        for k in range(1, 6):
            d.p(a, y + k, -deep, RED)
    for a in range(-w - 2, w + 3):  # a long roof, its ridge along x
        for c in range(-deep - 3, deep + 4):
            k = deep + 3 - abs(c)
            half = (0, 0, 1, 2, 3, 4, 5, 6, 6)[k] + (1 if abs(a) >= w + 1 else 0)
            top = y + 7 + half // 2
            tile = "deepslate_tiles" if half % 2 else "deepslate_tile_slab"
            d.p(a, top, c, tile if abs(a) < w + 2 else "polished_blackstone")
            if k > 1:
                d.p(a, top - 1, c, "dark_oak_planks")
    for a in (-6, 0, 6):
        d.p(a, y + 5, 0, "lantern[hanging=true]")
    for a in range(-w + 1, w):
        d.p(a, y + 1, deep - 1, "pink_carpet" if a % 2 else "white_carpet")
    for (a, b, c), k in d.B.items():
        B[cx + a, b, z + c] = k
    seats = [(cx + a, y + 1, z + c) for c in (-1, 1, 3) for a in (-7, -5, -2, 0, 2, 5, 7)]
    return [(a, b, c, 180.0) for a, b, c in seats[:20]]


def ring(r, thick=0.9):
    """Cells (a, b) of a standing circle."""
    n = int(r + 2)
    return [(a, b) for a in range(-n, n + 1) for b in range(-n, n + 1) if abs(math.hypot(a, b) - r) <= thick]
