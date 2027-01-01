"""Loup-garou: a Japanese hamlet at night, drawn around (0, 0).

Twenty cottages, one for each player, around a fire where they sit to talk and vote; a shrine in the bamboo
where the wolves meet. ``check`` stops the build when a cottage or the shrine is closed, or a corner is dark.
"""

import math

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.jardin import bed, rock
from outils.dessin.maisons import (
    AZAL,
    BAMB,
    BOOK,
    BUSH,
    COMP,
    CUSH,
    HAY,
    JACK,
    KELP,
    LAMPION,
    LANT,
    LOG,
    OPEN,
    STONE,
    WAIT,
    WOOL,
    brighten,
    cells,
    far,
    gable,
    holds,
    lamp,
    light,
    paving,
    spin,
)
from outils.dessin.pagoda import RED, Draw
from outils.dessin.pavillon import cherry, gate, lodge

Y = 84  # ground
EDGE = 43  # invisible wall
SEATS, AROUND = 20, 8.5  # cushions, and how far from the fire
SHRINE = (-30, -30)
POND = (31, 31)
GRAVES = (32, -32)
# A side of the hamlet: along it, away from the fire. The other sides are the same, turned.
SIDE = [(-18, 29), (-9, 25), (0, 28), (9, 25), (18, 29)]
WALLS = ("calcite", "mushroom_stem", "white_terracotta", "smooth_sandstone")
TILES = [
    ("deepslate_tiles", "deepslate_tile_slab"),
    ("mud_bricks", "mud_brick_slab"),
    ("dark_prismarine", "dark_prismarine_slab"),
]
THEMES = [
    (BOOK, LANT, CUSH, BOOK),
    (HAY, COMP, LOG, LANT),
    (WOOL, CUSH, LAMPION, WOOL),
    (KELP, BAMB, LANT, LOG),
    (JACK, LAMPION, STONE, BOOK),
]
BEAM = "stripped_dark_oak_log"


def height(x, z):
    d = far(x, z)
    return Y if d < 38 else Y + int((d - 38) * 0.9 + 2.5 * noise(x + 30, z + 90, 6, 3))


def water(x, z):
    return math.hypot((x - POND[0]) / 1.2, z - POND[1]) < 3.6 + 1.0 * noise(x + 9, z + 9, 4, 12)


def land(B):
    for x in range(-52, 53):
        for z in range(-52, 53):
            d = far(x, z)
            lim = 47 + 4 * noise(x + 60, z + 60, 7, 31)
            if d > lim:
                continue
            top = height(x, z)
            low = Y - 4 - int(17 * (1 - d / lim) ** 0.6 * (0.6 + 0.6 * noise(x + 90, z + 90, 8, 32)))
            for y in range(low, top + 1):
                B[x, y, z] = (
                    ("moss_block" if noise(x + 40, z + 40, 5, 34) > 0.5 else "grass_block")
                    if y == top
                    else "dirt"
                    if y > top - 3
                    else pick(hsh(x + y * 3, z - y, 35), ("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2))
                )
            if water(x, z):
                for y in range(Y + 1, top + 1):
                    B.pop((x, y, z), None)
                B[x, Y - 2, z] = "gravel" if hsh(x, z, 36) < 0.5 else "sand"
                B[x, Y - 1, z] = B[x, Y, z] = "water"
            elif any(water(x + a, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                for y in range(Y + 1, top + 1):
                    B.pop((x, y, z), None)
                B[x, Y, z] = "mossy_cobblestone" if hsh(x, z, 37) < 0.5 else "moss_block"
            if EDGE <= d < EDGE + 1.8:
                for y in range(Y + 1, Y + 30):
                    B.setdefault((x, y, z), "barrier")


def cottages():
    """Middle, quarter turns: the doors face the fire."""
    out = []
    for n in range(4):
        for u, d in SIDE:
            x, z = u, -d
            for _ in range(n):
                x, z = -z, x
            out.append((x, z, n))
    return out


def cottage(i):
    """Five blocks wide, seven deep, its door to the south."""
    hw, hd = 2, 3
    d = Draw()
    wall, tile, theme = WALLS[i % 4], TILES[i * 7 % 3], THEMES[i % 5]
    base = Y + 5
    for x in range(-hw, hw + 1):
        for z in range(-hd, hd + 1):
            d.p(x, Y, z, "bamboo_mosaic" if (x + z) % 3 else "stripped_bamboo_block[axis=x]")
            edge = abs(x) == hw or abs(z) == hd
            for y in range(Y + 1, base + 1):
                if not edge:
                    d.p(x, y, z, None)
                    continue
                post = abs(x) == hw and abs(z) == hd
                paper = abs(x) == hw and abs(z) == 1 and y in (Y + 2, Y + 3)
                d.p(
                    x,
                    y,
                    z,
                    RED
                    if post
                    else f"{BEAM}[axis={'z' if abs(x) == hw else 'x'}]"
                    if y == base
                    else "dark_oak_planks"
                    if y == Y + 1
                    else "white_stained_glass"
                    if paper
                    else wall,
                )
    for y in (Y + 1, Y + 2, Y + 3):
        d.p(0, y, hd, None)
    d.p(0, Y + 4, hd, f"{BEAM}[axis=x]")
    d.p(0, Y + 4, hd + 1, "red_wall_banner[facing=south]")
    gable(d, hw, hd, base, tile)
    d.p(0, base, 0, f"{BEAM}[axis=x]")
    d.p(-1, base, 0, f"{BEAM}[axis=x]")
    d.p(1, base, 0, f"{BEAM}[axis=x]")
    d.p(0, base - 1, 0, "lantern[hanging=true]")
    # a futon along the back wall, and two things of the owner
    d.p(-1, Y + 1, -2, "white_wool")
    d.p(0, Y + 1, -2, "red_carpet")
    d.p(1, Y + 1, -2, "red_carpet")
    d.p(-1, Y + 1, 2, theme[0])
    d.p(1, Y + 1, 2, theme[1])
    if theme[0] != LANT and i % 2:
        d.p(-1, Y + 2, 2, theme[2] if theme[2] != theme[0] else LANT)
    return d.B


INSIDE = set()  # the air of the cottages: no tree grows there


def houses(B):
    for i, (x, z, n) in enumerate(cottages()):
        for (a, y, b), k in spin(cottage(i), n).items():
            B[x + a, y, z + b] = k
        for a in range(-3, 4):
            for b in range(-3, 4):
                for y in range(Y + 1, Y + 9):
                    if (x + a, y, z + b) not in B:
                        INSIDE.add((x + a, y, z + b))


def ways(B):
    """The paved ring around the fire, and a path to every door."""
    path = {}
    for x, z, _ in cottages():
        r = math.hypot(x, z)
        for k in range(int(r * 2)):
            t = k / 2 / r
            a, b = x * t, z * t
            for p in range(-1, 2):
                for q in range(-1, 2):
                    if math.hypot(p, q) < 1.2 + 0.5 * noise(a + 50, b + 50, 3, 41):
                        path[round(a + p), round(b + q)] = 1
    for sx, sz in (
        (SHRINE[0] + 5, SHRINE[1] + 5),
        (GRAVES[0] - 3, GRAVES[1] + 3),
        (POND[0] - 6, POND[1] - 5),
    ):
        for k in range(60):
            t = 0.25 + 0.75 * k / 59
            a, b = sx * t + 1.5 * math.sin(k / 6), sz * t
            for p, q in ((0, 0), (1, 0), (0, 1), (1, 1)):
                path[round(a + p), round(b + q)] = 1
    for x in range(-13, 14):
        for z in range(-13, 14):
            if math.hypot(x, z) < 12.3:
                path[x, z] = 1
    for x, z in path:
        if B.get((x, Y, z)) in ("grass_block", "moss_block"):
            r = math.hypot(x, z)
            B[x, Y, z] = (
                paving(x, z)
                if r < 12.3
                else pick(hsh(x, z, 42), ("coarse_dirt", 0.4), ("rooted_dirt", 0.3), ("gravel", 0.3))
            )


def seats():
    """Middle of each cushion and the way it faces, in the order they fill: far from each other first."""
    order, left = [0], set(range(1, SEATS))
    while left:
        gap = lambda k: min(min((k - o) % SEATS, (o - k) % SEATS) for o in order)
        k = max(sorted(left), key=gap)
        order.append(k)
        left.remove(k)
    out = []
    for k in order:
        a = 2 * math.pi * k / SEATS
        x, z = round(AROUND * math.sin(a)), round(-AROUND * math.cos(a))
        out.append((x, z, round(math.degrees(math.atan2(x, -z)), 1)))
    return out


def fire(B):
    for x in range(-3, 4):
        for z in range(-3, 4):
            r = math.hypot(x, z)
            if r < 3.4:
                B[x, Y, z] = "polished_blackstone" if r > 2.3 else "blackstone"
            if 2.3 < r < 3.4:
                B[x, Y + 1, z] = "polished_blackstone_slab" if (x + z) % 2 else "blackstone_slab"
            elif r <= 2.3:
                B[x, Y + 1, z] = "campfire" if r > 0.5 else "magma_block"
    B[0, Y + 2, 0] = "campfire[signal_fire=true]"
    for x, z, _ in seats():
        B[x, Y + 1, z] = "mangrove_slab"
    for k in range(10):  # lanterns behind the cushions
        a = 2 * math.pi * (k + 0.5) / 10
        x, z = round(11.6 * math.sin(a)), round(11.6 * math.cos(a))
        if (x, Y + 1, z) not in B:
            lamp(B, x, z, Y)


def shrine(B):
    """A red pavilion in the bamboo: the wolves meet here."""
    cx, cz = SHRINE
    for x in range(-6, 7):
        for z in range(-6, 7):
            top = height(cx + x, cz + z)
            if max(abs(x), abs(z)) <= 5:
                for y in range(Y + 1, max(top, Y) + 8):
                    B.pop((cx + x, y, cz + z), None)
                B[cx + x, Y, cz + z] = paving(x, z) if max(abs(x), abs(z)) == 5 else "polished_andesite"
                B[cx + x, Y - 1, cz + z] = "stone"
            if max(abs(x), abs(z)) == 4 and min(abs(x), abs(z)) == 4:
                for y in range(Y + 1, Y + 5):
                    B[cx + x, y, cz + z] = RED
    for x in range(-6, 7):
        for z in range(-6, 7):
            m = max(abs(x), abs(z))
            if m <= 4:
                B[cx + x, Y + 5, cz + z] = f"{BEAM}[axis=x]" if m == 4 else "dark_oak_planks"
            if m == 6:
                B[cx + x, Y + 5, cz + z] = "deepslate_tile_slab"
            elif m == 5:
                B[cx + x, Y + 5, cz + z] = "deepslate_tiles"
            elif m >= 3:
                B[cx + x, Y + 6, cz + z] = "deepslate_tiles"
            else:
                B[cx + x, Y + 7, cz + z] = "deepslate_tiles" if m else RED
                B[cx + x, Y + 6, cz + z] = "dark_oak_planks"
            if m == 6:  # the hill was cut: a stone wall holds it
                for y in range(Y + 1, height(cx + x, cz + z) + 1):
                    if B.get((cx + x, y, cz + z)) in ("dirt", "stone", "tuff", "andesite"):
                        B[cx + x, y, cz + z] = (
                            "stone_bricks" if hsh(x + y, z, 46) < 0.7 else "mossy_stone_bricks"
                        )
    B[cx, Y + 8, cz] = "polished_blackstone_wall"
    for a in (-3, 3):
        for b in (-3, 3):
            B[cx + a, Y + 4, cz + b] = "lantern[hanging=true]"
    # the altar, away from the path
    for a in (-1, 0, 1):
        B[cx - 3, Y + 1, cz + a] = "polished_blackstone"
    B[cx - 3, Y + 2, cz] = JACK
    B[cx - 3, Y + 2, cz - 1] = B[cx - 3, Y + 2, cz + 1] = LANT


def bamboo(B):
    """Thick around the shrine, with a way through it."""
    for x in range(-42, -14):
        for z in range(-42, -14):
            y = height(x, z)
            if (
                far(x, z) > EDGE - 1
                or math.dist((x, z), SHRINE) < 8
                or B.get((x, y, z)) not in ("grass_block", "moss_block")
                or any(
                    (x + a, Y + k, z + b) in INSIDE for a in (-2, 0, 2) for b in (-2, 0, 2) for k in (1, 5)
                )
                or (x, y + 1, z) in B
                or max(x, z) > -17
            ):
                continue
            B[x, y, z] = "podzol" if hsh(x, z, 43) < 0.7 else "coarse_dirt"
            if hsh(x, z, 44) < 0.42:
                top = 8 + int(6 * hsh(x, z, 45))
                if any((x, y + k, z) in B for k in range(1, top + 1)):
                    continue
                for k in range(1, top + 1):
                    leaf = "large" if k > top - 2 else "small" if k > top - 4 else "none"
                    B[x, y + k, z] = f"bamboo[leaves={leaf}]"


def graves(B):
    cx, cz = GRAVES
    for i in range(4):
        for j in range(3):
            x, z = cx - 5 + 3 * i, cz - 4 + 4 * j
            y = height(x, z)
            if far(x, z) > EDGE - 1 or (x, y + 1, z) in B:
                continue
            B[x, y + 1, z] = "polished_andesite" if (i + j) % 2 else "mossy_stone_bricks"
            B[x, y + 2, z] = "andesite_wall" if (i + j) % 2 else "stone_brick_wall"
            if B.get((x, y + 3, z)) is None:
                B[x, y + 3, z] = LANT if (i * 3 + j) % 4 == 0 else "stone_brick_slab"
            if B.get((x, height(x, z + 1), z + 1)) in ("grass_block", "moss_block"):
                B[x, height(x, z + 1) + 1, z + 1] = "pink_petals[flower_amount=4]"


GROWN = []


def trees(B):
    spots = [
        (-14, -14, "moyen"),
        (14, -15, "petit"),
        (15, 14, "moyen"),
        (-15, 15, "petit"),
        (38, 25, "moyen"),
        (-30, 31, "moyen"),
        (-24, 36, "petit"),
        (-36, 24, "petit"),
        (25, -36, "petit"),
        (38, -25, "moyen"),
    ]
    for i, (x, z, kind) in enumerate(spots):
        y = height(x, z)
        if (x, y + 1, z) not in B:
            GROWN.append((x, z))
            cherry(B, x, z, y, kind, i)
    n = 0
    for x, z in sorted(((x, z) for x in range(-50, 51) for z in range(-50, 51)), key=lambda c: hsh(*c, 60)):
        y, d = height(x, z), far(x, z)
        if d < 39 or B.get((x, y, z)) not in ("grass_block", "moss_block") or (x, y + 1, z) in B:
            continue
        k = hsh(z, x, 61)
        if (
            n < 24
            and d < 47
            and all(math.dist((x, z), t) > 9 for t in GROWN)
            and math.dist((x, z), SHRINE) > 12
        ):
            GROWN.append((x, z))
            cherry(B, x, z, y, "petit" if k < 0.6 else "moyen", n)
            n += 1
        elif k < 0.012:
            rock(B, x, y + 1, z, 1, int(k * 9999))
        elif k < 0.05:
            B[x, y + 1, z] = AZAL if k < 0.03 else BUSH
        elif k < 0.2:
            B[x, y + 1, z] = "fern" if k < 0.1 else "short_grass"


def ground(B):
    """Petals and grass below the trees."""
    for x in range(-46, 47):
        for z in range(-46, 47):
            y = height(x, z)
            if B.get((x, y, z)) in ("grass_block", "moss_block") and (x, y + 1, z) not in B:
                under = any(B.get((x, y + k, z), "").startswith("cherry_leaves") for k in range(3, 14))
                r = hsh(x, z, 62)
                if r < (0.3 if under else 0.02):
                    B[x, y + 1, z] = f"pink_petals[flower_amount={1 + int(4 * hsh(z, x, 63))}]"
                elif r > 0.93:
                    B[x, y + 1, z] = "short_grass" if r < 0.97 else "fern"


START = (0, Y + 1, 11)


def hameau(g):
    GROWN.clear()
    INSIDE.clear()
    B = {}
    land(B)
    houses(B)
    ways(B)
    fire(B)
    shrine(B)
    gate(B, SHRINE[0] + 9, Y, SHRINE[1] + 9, 3, 7, 0)
    bamboo(B)
    graves(B)
    trees(B)
    for c in INSIDE:
        B.pop(c, None)
    ground(B)
    for i, (x, z) in enumerate(((-14, 5), (14, -5), (5, -15), (-5, 16), (-33, 36), (22, 22))):
        bed(B, x, z, height(x, z), 2, i)
    for x, z in (
        (-21, -4),
        (21, 4),
        (-22, 13),
        (22, -13),
        (-13, 22),
        (13, 22),
        (13, -21),
        (24, 31),
        (-28, 26),
    ):
        lamp(B, x, z, height(x, z))
    seen = cells(B, START)
    hidden = brighten(B, seen)
    lodge(B)
    check(B, seen)
    cx = g["x"]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    ring = lambda r: sorted(
        ((x, z) for x in range(-12, 13) for z in range(-12, 13) if (x, Y + 1, z) in seen),
        key=lambda c: (abs(math.hypot(*c) - r), math.atan2(*c)),
    )
    g["starts"] = [(cx + x, Y + 1, z) for x, z in ring(5.5) if (x + z) % 2 == 0][:20]
    g["seats"] = [(cx + x + 0.5, Y + 1.5, z + 0.5, yaw) for x, z, yaw in seats()]
    # at night, on the floor of the cottage, looking at its door
    g["homes"] = [(cx + x + 0.5, Y + 1, z + 0.5, (0, 90, 180, 270)[n]) for x, z, n in cottages()]
    sx, sz = SHRINE
    g["den"] = [
        (cx + sx + a + 0.5, Y + 1, sz + b + 0.5, yaw)
        for a, b, yaw in ((2, 0, 90), (0, -3, 0), (0, 3, 180), (2, -3, 45), (2, 3, 135))
    ]
    print(f"hameau: {len(seen)} places to stand, {hidden} hidden lights")
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def check(B, seen):
    assert cells(B, START) == seen, "the lights changed the ways"
    for x, y, z in seen:
        assert far(x, z) < EDGE + 0.1, ("outside", x, y, z)
        assert B.get((x, y - 1, z)) != "barrier", ("on the invisible wall", x, y, z)
    for x, z, _ in cottages():
        inside = [c for c in seen if abs(c[0] - x) < 2 and abs(c[2] - z) < 2 and c[1] == Y + 1]
        assert (x, Y + 1, z) in seen and len(inside) >= 6, ("closed", x, z, len(inside))
    sx, sz = SHRINE
    for a, b in ((2, 0), (0, -3), (0, 3), (2, -3), (2, 3)):
        assert (sx + a, Y + 1, sz + b) in seen, ("shrine", a, b)
    places = {(x, z) for x, z, _ in seats()}
    assert len(places) == SEATS, "two cushions at the same place"
    for x, z in places:
        assert B[x, Y + 1, z] == "mangrove_slab"
        assert all((x, y, z) not in B or B[x, y, z].startswith(OPEN) for y in (Y + 2, Y + 3)), ("low", x, z)
    L = light(B)
    dark = [c for c in seen if B.get(c) != "water" and max(L.get(c, 0), L.get((c[0], c[1] + 1, c[2]), 0)) < 7]
    assert len(dark) < 5, ("dark", len(dark), dark[:5])
    holds(B)


if __name__ == "__main__":
    hameau(dict(x=0))
