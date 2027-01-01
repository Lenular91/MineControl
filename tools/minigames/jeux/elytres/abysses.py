"""What fills the sea of the dragon (dragon.py) between its landmarks: a swell with white crests, a drowned town
whose lanterns still burn, a white serpent that arches through the water, arches of rock, shrines on the reefs,
waterfalls from the rocks of the sky, sky lanterns, ruins that float, and the wall of the storm all around.

Nothing of it stands in the way: « clear » stays empty."""

import math

from outils.dessin import maisons
from outils.dessin.batisses import tower
from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.decor import gate as torii
from outils.dessin.decor import lamp, paste, pavilion, pine
from outils.dessin.pagoda import pagoda as great_tower
from outils.dessin.plane import angle, polar
from outils.dessin.sculpte import ball, bend, body, stand

WAVES = (("blue_concrete", 0.5), ("cyan_terracotta", 0.2), ("cyan_concrete", 0.3))
FOAM = (("snow_block", 0.7), ("white_concrete", 0.3))


def swell(B, sea, edge, clear):
    """Long waves that come from the south west, broken in pieces, each with its crest of foam."""
    height = {}
    for x in range(-edge, edge + 1):
        for z in range(-edge, edge + 1):
            r = math.hypot(x, z)
            if r > edge * 0.94 or B.get((x, sea, z)) != "water" or (x, sea + 1, z) in B:
                continue
            along = x * 0.62 - z * 0.78 + 26 * noise(x + 500, z + 500, 40, 501)
            ridge = max(0.0, math.sin(along / 7.5)) ** 2.2
            piece = noise(x + 700, z + 700, 26, 502)  # where the sea is calm, and where it rises
            h = ridge * max(0.0, piece - 0.36) * 11 * min(1, (r - 30) / 30)
            if h > 0.6:
                height[x, z] = h, math.cos(along / 7.5)
            elif piece > 0.52 and noise(x * 1.7 + 90, z * 1.7 + 90, 5, 503) > 0.7:
                B[x, sea, z] = "light_blue_stained_glass" if hsh(x, z, 504) < 0.6 else "white_stained_glass"
    for (x, z), (h, front) in height.items():
        top = sea + round(h)
        for y in range(sea, top + 1):
            if (x, y, z) in clear:
                continue
            crest = y == top and h > 2.1 and front < 0.45 or h > 3.4 and y >= top - 1 and front < 0
            q = noise(x + 90, z + y * 2 + 90, 6, 505) * 0.7 + 0.3 * hsh(x, z + y, 506)
            B[x, y, z] = pick(q, *(FOAM if crest else WAVES))
        if h > 3 and front < 0.2 and hsh(x, z, 507) < 0.16:  # spray
            for k in range(1, 2 + int(3 * hsh(z, x, 507))):
                if (x, top + k, z) not in clear:
                    B.setdefault((x, top + k, z), "white_stained_glass")


def reefs(B, sea, edge):
    """Corals that glow under the water."""
    kinds = ("tube", "brain", "bubble", "fire", "horn")
    for x in range(-edge, edge + 1):
        for z in range(-edge, edge + 1):
            if B.get((x, sea, z)) == B.get((x, sea - 1, z)) == "water":
                q = noise(x + 900, z + 900, 13, 511)
                if q > 0.66 and hsh(x, z, 512) < 0.75:
                    kind = kinds[int(5 * noise(x + 40, z + 40, 9, 513)) % 5]
                    B[x, sea - 2, z] = "sea_lantern" if hsh(z, x, 514) < 0.22 else f"{kind}_coral_block"
                    if hsh(x, z, 515) < 0.3:
                        B[x, sea - 1, z] = f"{kind}_coral_block"


def free(B, clear, cells):
    return not any(c in clear or c in B for c in cells)


def lean(D, sea, cx, cz, turn, tilt, down):
    """The same drawing turned, leaning to one side and sunk: {place: block}. Drawn around (0, 0), its floor at 0."""
    a, t = math.radians(turn), math.radians(tilt)
    far = max(math.hypot(x, z) for x, _, z in D)
    high = max(y for _, y, _ in D)
    n = math.ceil(far + high * abs(math.sin(t))) + 1
    out = {}
    for p in range(-n, n + 1):  # each place asks the drawing what stands there: no holes
        for q in range(-n, n + 1):
            for k in range(0, high + 3):
                u, v = p * math.cos(a) + q * math.sin(a), -p * math.sin(a) + q * math.cos(a)
                y = k + down
                u, y = u * math.cos(t) + y * math.sin(t), -u * math.sin(t) + y * math.cos(t)
                b = D.get((round(u), round(y), round(v)))
                if b:
                    out[cx + p, sea + k, cz + q] = b
    return out


def solid(b):
    """A block of a house that may lean: no door, no ladder, nothing that hangs."""
    name = b.split("[")[0]
    if name in ("lantern", "ochre_froglight"):
        return "ochre_froglight"
    if name.endswith("glass"):
        return "orange_stained_glass"
    if name.endswith(("_slab", "_stairs")):
        return "deepslate_tiles" if "tile" in name else "dark_oak_planks"
    soft = ("ladder", "banner", "carpet", "door", "button", "sign", "pot", "chain", "torch", "wall", "fence")
    return None if any(s in name for s in soft) else name


def simple(D, y0):
    out = {}
    for (x, y, z), b in D.items():
        b = b and solid(b)
        if b and y >= y0:
            out[x, y - y0, z] = b
    return out


def town(B, sea, clear):
    """A town that the sea took: roofs, a leaning tower, gates and rows of lanterns, still lit."""
    homes = [
        simple(maisons.house(5, 4, up, ("barrel", "bookshelf"), k), maisons.Y)
        for k, up in enumerate((0, 1, 2))
    ]
    tall = {p: b for p, b in simple(great_tower(), 100).items() if math.hypot(p[0], p[2]) < 19}
    tower = lean(tall, sea, *spot(196, 92), 20, 11, 7)
    place(B, tower, clear)
    n = 0
    for i in range(420):
        a, far = 96 + 142 * hsh(i, 1, 521), 52 + 92 * math.sqrt(hsh(i, 2, 521))
        x, z = spot(a, far)
        near = [
            (x + p, sea + k, z + q) for p in range(-9, 10, 3) for q in range(-9, 10, 3) for k in (2, 5, 9)
        ]
        if not free(B, clear, near):
            continue
        k = int(3 * hsh(i, 3, 521))
        turned = 90 * int(4 * hsh(i, 4, 521)) + 16 * hsh(i, 5, 521) - 8
        place(
            B,
            lean(
                homes[k], sea, x, z, turned, 13 * hsh(i, 6, 521) - 6.5, (3, 4, 6)[k] - int(3 * hsh(i, 7, 521))
            ),
            clear,
        )
        n += 1
        if n > 30:
            break
    for k, far in enumerate(range(58, 138, 13)):  # the gates of its drowned avenue
        x, z = spot(160, far)
        if free(B, clear, [(x + p, sea + q, z + r) for p in (-5, 0, 5) for q in (3, 8) for r in (-5, 0, 5)]):
            torii(B, x, sea - 1 - k % 3, z, 4, 9)
    for i in range(130):  # lanterns set on the water, for those who left
        x, z = spot(92 + 150 * hsh(i, 1, 522), 46 + 100 * hsh(i, 2, 522))
        if B.get((x, sea, z)) == "water" and free(B, clear, [(x, sea + 1, z), (x, sea + 2, z)]):
            B[x, sea, z] = "dark_oak_planks"
            B[x, sea + 1, z] = "ochre_froglight" if i % 3 else "shroomlight"
            B[x, sea + 2, z] = "dark_oak_slab"
    return n


def spot(a, far):
    x, _, z = polar(a, far, 0)
    return round(x), round(z)


def place(B, D, clear):
    for c, b in D.items():
        if c not in clear:
            B[c] = b


def coils(sea):
    """The line of the serpent, from its tail: (x, y, z, radius)."""
    points = []
    for k in range(61):
        t = k / 60
        x, _, z = polar(257 - 44 * t, 151 - 34 * math.sin(t * math.pi) - 26 * t, 0)
        points.append(
            (x, sea - 5 + 17 * math.sin(t * math.pi * 4.5) * (0.65 + 0.35 * t), z, 1.4 + 3.6 * min(1, 3 * t))
        )
    return points


def serpent(B, sea, clear):
    """A white serpent, as long as a street: it goes in and out of the water, and looks at who flies by."""
    points = coils(sea)
    x, y, z, _ = points[-1]
    dx, dz = x - points[-4][0], z - points[-4][2]
    m = math.hypot(dx, dz)
    dx, dz = dx / m, dz / m
    points += [
        (x + dx * 5, y + 7, z + dz * 5, 5),
        (x + dx * 7, y + 15, z + dz * 7, 4.8),
        (x + dx * 6, y + 23, z + dz * 6, 4.4),
    ]
    skin = lambda c, t, up: (
        "pink_terracotta"
        if up < -0.5
        else "red_concrete"
        if up > 0.86 and (c[0] + c[2]) % 5 < 2
        else pick(
            hsh(c[0] * 3 + c[1], c[2] - c[1], 531),
            ("white_concrete", 0.55),
            ("bone_block", 0.25),
            ("quartz_block", 0.2),
        )
    )
    D = {}
    body(D, bend(points), skin, clear)
    place(B, {c: b for c, b in D.items() if c[1] >= sea - 1}, clear)
    H = {}
    white = lambda x, y, z: "white_concrete" if hsh(x + y, z, 532) < 0.7 else "bone_block"
    ball(H, 0, 0, 0, 6.5, 5, 7, white)
    ball(H, 0, -0.5, 8, 5, 3, 7, white)
    ball(H, 0, -5.5, 6, 4.2, 1.6, 7, white)
    ball(H, 0, -4.2, 6, 3, 0.8, 6, "red_concrete")
    for s in (-1, 1):
        ball(H, s * 5, 2, 5, 1.8, 1.8, 1.8, "red_concrete")
        ball(H, s * 5.7, 2, 6, 1, 1, 1, "shroomlight")
        for k in range(5):
            H[s * 3, -3 - k, 13 - k // 3] = "quartz_block"
        for k in range(9):  # the two ends of his tongue
            H[s * (k // 4), -4 - k // 3, 13 + k] = "red_concrete"
    x, y, z, _ = points[-1]
    tx, _, tz = polar(222, 190, 0)
    stand(B, H, x, y + 3, z, angle((x, 0, z), (tx, 0, tz)), clear)


def arch(B, at, yaw, sea, clear, s):
    """A rock that the waves have pierced; « at »: the middle of its hole. Moss and lanterns hang from it."""
    x, y, z = at
    a = math.radians(yaw)
    sx, sz = math.cos(a), math.sin(a)
    inner, D, under = 15.0, {}, {}
    for i in range(0, 181, 2):
        t = math.radians(i)
        r = inner + 5
        line = x + sx * r * math.cos(t), y - 2 + r * math.sin(t), z + sz * r * math.cos(t)
        thick = 4.6 + 2.6 * noise(i / 6 + 40, s * 8 + 40, 3, 541)
        blob(D, *line, thick, s, clear)
        if i % 14 == 0 and 30 < i < 150:
            under[round(line[0]), round(line[2])] = round(line[1] - thick)
    for side in (-1, 1):  # its feet, wider at the bottom
        for h in range(sea - 1, round(y) - 1, 2):
            t = (y - h) / (y - sea)
            blob(
                D,
                x + sx * side * (inner + 5 + 3 * t),
                h,
                z + sz * side * (inner + 5 + 3 * t),
                5 + 4.5 * t,
                s,
                clear,
            )
    top = {}
    for cx, cy, cz in D:
        top[cx, cz] = max(cy, top.get((cx, cz), 0))
    for (cx, cz), h in top.items():
        if h > y + 5:
            D[cx, h, cz] = "moss_block" if hsh(cx, cz, 542) < 0.7 else "grass_block"
    place(B, D, clear)
    cx, cz = max(top, key=lambda c: top[c])
    pine(B, cx, cz, top[cx, cz], 9, s, clear)
    for (cx, cz), h in under.items():
        for q in range(1, 7):
            c = cx, h - q, cz
            if c in clear or c in B:
                break
            last = q == 6 or (cx, h - q - 1, cz) in clear
            B[c] = "lantern[hanging=true]" if last else "iron_chain"
            if last:
                break


ROCK = (("deepslate", 0.4), ("smooth_basalt", 0.22), ("cobbled_deepslate", 0.2), ("tuff", 0.18))


def blob(D, x, y, z, r, s, clear):
    n = math.ceil(r + 1)
    for p in range(-n, n + 1):
        for k in range(-n, n + 1):
            for q in range(-n, n + 1):
                c = round(x) + p, round(y) + k, round(z) + q
                if (
                    c not in D
                    and c not in clear
                    and p * p + k * k + q * q <= (r * (0.8 + 0.4 * hsh(*c[:2], s + c[2]))) ** 2
                ):
                    grain = noise(c[0] + c[2] + 90, c[1] * 2 + 90, 5, s + 543)
                    D[c] = pick(grain * 0.6 + 0.4 * hsh(c[0] + c[1], c[2], 544), *ROCK)


def shrines(B, rocks, sea, clear):
    """Small shrines on the rocks of the sea, each with its gate, its bell or its lanterns."""
    n = 0
    for x, z, r in rocks:
        ys = [y for y in range(sea + 4, sea + 70) if (x, y, z) in B and (x, y + 1, z) not in B]
        if not ys:
            continue
        y = ys[0]
        around = [(x + p, y + k, z + q) for p in (-6, 0, 6) for q in (-6, 0, 6) for k in (4, 9, 14)]
        if any(c in clear for c in around):
            continue
        for p in range(-5, 6):  # a terrace of stone, whatever the rock looks like under it
            for q in range(-5, 6):
                if max(abs(p), abs(q)) + min(abs(p), abs(q)) / 2 <= 6:
                    rim = max(abs(p), abs(q)) == 5
                    B[x + p, y, z + q] = "polished_andesite" if rim else "stone_bricks"
                    for k in range(1, 12):
                        B.pop((x + p, y + k, z + q), None)
                    for k in range(1, 9):
                        if (x + p, y - k, z + q) in B:
                            break
                        B[x + p, y - k, z + q] = "cobbled_deepslate"
        if n % 3 == 0:
            paste(B, pavilion(0, 3, 6, over=2).B, x, z, y=y)
            B[x, y + 5, z] = "iron_chain"
            for p, q in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):  # its bell
                B[x + p, y + 4, z + q] = B[x + p, y + 3, z + q] = "gold_block"
        elif n % 3 == 1:
            torii(B, x, y + 1, z, 3, 7, n % 2)
        else:
            sizes = ((3, 4), (2, 4), (2, 4))
            small = tower(x, z, y, sizes, "white_terracotta", "red_concrete", "ochre_froglight")
            place(B, small, clear)
        for p, q in ((-4, -4), (4, 4), (-4, 4), (4, -4)):
            if hsh(x + p, z + q, 551) < 0.7:
                lamp(B, x + p, z + q, y)
        n += 1
    return n


def falls(B, skies, sea, clear):
    """Water that runs down from the rocks of the sky and comes apart before the sea."""
    n = 0
    for i, (x, y, z, r) in enumerate(skies):
        if r < 7:
            continue
        a = math.tau * hsh(i, 1, 561)
        ex, ez = x + (r + 0.5) * math.cos(a), z + (r + 0.5) * math.sin(a)
        for w in range(-2, 3):
            long = 34 + int(26 * hsh(i, w, 562))
            cx, cz = round(ex - w * math.sin(a)), round(ez + w * math.cos(a))
            for k in range(-1, long):
                c = cx + round(0.02 * k * math.cos(a)), y - k, cz + round(0.02 * k * math.sin(a))
                if c in clear or c[1] <= sea:
                    break
                if k > long * 0.55 and hsh(cx, y - k, cz) < (k / long - 0.55) * 1.8:
                    continue
                B.setdefault(
                    c,
                    "white_stained_glass"
                    if hsh(k // 2, w, i + 563) < 0.35 or k < 1
                    else "light_blue_stained_glass"
                    if w % 2
                    else "light_blue_concrete",
                )
        n += 1
    return n


def lanterns(B, way, clear):
    """Hundreds of paper lanterns that rise in the storm, along the way."""
    n = 0
    for i in range(900):
        k = int(len(way) * hsh(i, 1, 571))
        a, far = math.tau * hsh(i, 2, 571), 14 + 34 * hsh(i, 3, 571) ** 1.4
        x, y, z = (
            round(way[k][0] + far * math.cos(a)),
            round(way[k][1] - 8 + 34 * hsh(i, 4, 571)),
            round(way[k][2] + far * math.sin(a)),
        )
        r = 1 if i % 4 else 2
        cells = [
            (x + p, y + q, z + c)
            for p in range(-r, r + 1)
            for q in range(-1, 2 * r + 1)
            for c in range(-r, r + 1)
        ]
        if y < 100 or y > 300 or not free(B, clear, cells):
            continue
        paper = ("orange_stained_glass", "yellow_stained_glass", "red_stained_glass")[i % 3]
        for p in range(-r, r + 1):
            for q in range(2 * r + 1):
                for c in range(-r, r + 1):
                    side = max(abs(p), abs(c)) == r
                    if side and abs(p) == abs(c) == r:
                        continue
                    if side or q == 2 * r:
                        B[x + p, y + q, z + c] = paper
        B[x, y, z] = "shroomlight"
        n += 1
        if n > 330:
            break
    return n


def ruins(B, way, clear):
    """Pieces of a temple torn away by the wind: gates, stairs, bells, a part of a roof."""
    n = 0
    for i in range(260):
        k = int(len(way) * (0.03 + 0.72 * hsh(i, 1, 581)))
        a, far = math.tau * hsh(i, 2, 581), 24 + 22 * hsh(i, 3, 581)
        x, y, z = (
            round(way[k][0] + far * math.cos(a)),
            round(way[k][1] - 10 + 26 * hsh(i, 4, 581)),
            round(way[k][2] + far * math.sin(a)),
        )
        box = [
            (x + p, y + q, z + c)
            for p in range(-9, 10, 3)
            for q in range(-5, 13, 3)
            for c in range(-9, 10, 3)
        ]
        if y < 122 or y > 280 or not free(B, clear, box):
            continue
        D, kind = {}, n % 4
        for p in range(-5, 6):  # the piece of ground each of them stands on
            for c in range(-5, 6):
                r = math.hypot(p, c) + 1.6 * hsh(p + i, c, 582)
                for q in range(max(0, round(5 - r)) if r < 5.4 else 0):
                    D[p, -q, c] = (
                        "polished_andesite"
                        if q == 0 and hsh(p, c, i) < 0.6
                        else "stone_bricks"
                        if q < 2
                        else "tuff"
                    )
        if kind == 0:
            for s in (-1, 1):
                for q in range(1, 8 if s > 0 else 5):  # a gate that has lost a post
                    D[3 * s, q, 0] = "red_concrete"
            for p in range(-2, 7):
                D[p, 8, 0], D[p, 9, 0] = "red_concrete", "deepslate_tiles"
        elif kind == 1:
            for q in range(9):  # steps that go nowhere
                for c in (-2, -1, 0, 1, 2):
                    for d in range(2):
                        D[q - 4, 1 + q - d, c] = "stone_bricks" if abs(c) < 2 else "polished_blackstone"
        elif kind == 2:
            for p in range(-4, 5):  # the corner of a roof
                for c in range(-4, 5):
                    q = 7 - max(abs(p), abs(c)) + (max(abs(p), abs(c)) == 4 and abs(p) == abs(c))
                    if hsh(p + i, c, 583) < 0.86:
                        D[p, q, c] = "deepslate_tiles"
            for p, c in ((-3, -3), (3, 3), (-3, 3)):
                for q in range(1, 4):
                    D[p, q, c] = "stripped_mangrove_wood"
            D[0, 1, 0] = "gold_block"
            D[0, 2, 0] = "ochre_froglight"
        else:
            for p in range(-2, 3):  # a great stone lantern
                for c in range(-2, 3):
                    r = max(abs(p), abs(c))
                    D[p, 1, c] = "polished_andesite"
                    if r < 2:
                        D[p, 5, c] = "ochre_froglight" if r == 0 or (p == 0 or c == 0) else "andesite"
                        D[p, 6, c] = D[p, 5, c]
                    D[p, 7, c] = "deepslate_tiles"
            for q in (2, 3, 4):
                D[0, q, 0] = "andesite"
            D[0, 8, 0] = "deepslate_tiles"
        stand(B, D, x, y, z, 360 * hsh(i, 5, 581), clear)
        n += 1
        if n > 26:
            break
    return n


def settle(B):
    """What the game would take away: a coral that the water left, a lantern under another."""
    around = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    for (x, y, z), block in list(B.items()):
        if block.endswith("_coral_block"):
            if all(B.get((x + a, y + b, z + c)) != "water" for a, b, c in around):
                B[x, y, z] = "prismarine"
        elif block == "lantern[hanging=true]" and B.get((x, y - 1, z)) == block:
            B[x, y, z] = "iron_chain"


def rim(B, sea, edge, clear):
    """The storm stands all around the sea as a wall of cloud, lit from the inside by its own flashes."""
    D, inside = {}, set()
    n = 118
    for i in range(n):
        a = 360 * i / n + 2 * hsh(i, 1, 591)
        tall = sea + 10 + 74 * noise(i / 4 + 60, 40, 3, 592) + 20 * hsh(i, 2, 591)
        y, k = sea - 6, 0
        while y < tall:
            r = 7 + 6 * hsh(i, k, 593) + 3 * math.sin(k * 1.4)
            cx, _, cz = polar(a + 3 * hsh(k, i, 594), edge - 1 + 5 * hsh(i, k, 595), 0)
            puff(D, inside, cx, y, cz, r, k, i)
            y, k = y + r * 0.95, k + 1
    for c, b in D.items():
        # nobody sees its other side
        if c not in clear and c not in inside and c[1] > sea - 12 and math.hypot(c[0], c[2]) < edge + 3:
            B.setdefault(c, b)


def puff(D, inside, x, y, z, r, k, i):
    """The skin of a ball of cloud, darker below, sometimes lit by a flash."""
    n = math.ceil(r)
    flash = hsh(i, k, 596) < 0.13
    x, y, z = round(x), round(y), round(z)
    for p in range(-n, n + 1):
        for q in range(-n, n + 1):
            for c in range(-n, n + 1):
                d = math.sqrt(p * p + (q * 1.15) ** 2 + c * c)
                here = x + p, y + q, z + c
                if d <= r - 1.7:
                    inside.add(here)
                if not r - 1.7 < d <= r:
                    continue
                grain = q / r + 0.5 * (noise(here[0] + 300, here[2] + here[1] + 300, 5, 597) - 0.5)
                D[here] = (
                    ("light_blue_terracotta" if hsh(*here[:2], here[2]) < 0.7 else "pearlescent_froglight")
                    if flash and grain < 0.2
                    else "light_gray_wool"
                    if grain > 0.5
                    else "gray_wool"
                    if grain > -0.25
                    else "cyan_terracotta"
                )


def maelstrom(B, sea):
    """The water turns around the dragon that comes out of it."""
    for x in range(-64, 65):
        for z in range(-64, 65):
            r = math.hypot(x, z)
            if 16 < r < 64 and B.get((x, sea, z)) == "water":
                turn = (math.degrees(math.atan2(z, x)) + 210 * math.log(r)) % 60
                wide = 17 * (1 - r / 80) + 5 * noise(x + 90, z + 90, 5, 598)
                if turn < wide:
                    B[x, sea, z] = "white_stained_glass" if turn < wide * 0.55 else "light_blue_stained_glass"
