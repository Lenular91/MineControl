"""BedWars: an archipelago above the clouds at dusk.

Four isles of the same shape, each under its own guardian: a red pagoda among the maples, a great wave about to
break, a jade dragon in the bamboos, a golden pavilion under the ginkgos. Four islets with crystals between them
and, in the middle, a cherry tree as high as a tower. Drawn around (0, 0); a side is drawn once, looking east.
"""

import math

from arenas import hsh, noise, pick
from decor import (
    AROUND,
    BEAM,
    GARDEN,
    Draw,
    bamboos,
    crown,
    far,
    gate,
    hanging,
    isle,
    lamp,
    limb,
    on,
    paste,
    petals,
    pine,
    post,
    put_tree,
    rocks,
    roof,
    scatter,
    spin,
    tree,
    waiting_room,
)
from pagoda import RED

Y = 100  # ground: players stand one block higher
SIDE = 72  # from the middle to the heart of an isle
CORNER = 46  # the islets, on both axes
LOW = 84  # who falls below is lost
TOP = 126  # nothing is built above
# In a side: what the game needs, the same on the four isles
FORGE = (-10, 0)  # where iron and gold appear
# One pile for each player of a team, by how many they are; around the middle of the forge
PILES = (
    ((0, 0),),
    ((0, -2), (0, 2)),
    ((-2, -2), (-2, 2), (2, 0)),
    ((-2, -2), (-2, 2), (2, -2), (2, 2)),
    ((-2, -2), (-2, 2), (2, -2), (2, 2), (0, 0)),
)
SPAWN = (-5, 0)
SHOP, SMITH = (-3, -7), (-3, 7)  # the two characters
CHEST, SAFE = (-8, -3), (-8, 3)  # of the team, of the player
BED = 7  # its foot; the head is one block further
EMERALDS = ((11, 11), (-11, -11))

palette = lambda turf, soil, rock, deep: dict(GARDEN, turf=turf, soil=soil, rock=rock, deep=deep)
DEEP = (("deepslate", 0.45), ("tuff", 0.25), ("cobbled_deepslate", 0.2), ("smooth_basalt", 0.1))
SOIL = (("dirt", 0.8), ("rooted_dirt", 0.2))
GROUNDS = dict(
    erables=palette(
        (("grass_block", 0.7), ("podzol", 0.16), ("coarse_dirt", 0.14)),
        SOIL,
        (("stone", 0.36), ("granite", 0.28), ("andesite", 0.2), ("mossy_cobblestone", 0.16)),
        DEEP,
    ),
    vagues=palette(
        (("grass_block", 0.8), ("moss_block", 0.2)),
        SOIL,
        (("stone", 0.35), ("andesite", 0.25), ("prismarine", 0.2), ("tuff", 0.2)),
        (("deepslate", 0.4), ("dark_prismarine", 0.3), ("tuff", 0.3)),
    ),
    bambous=palette(
        (("moss_block", 0.55), ("grass_block", 0.3), ("podzol", 0.15)),
        SOIL,
        (("mossy_cobblestone", 0.36), ("stone", 0.32), ("tuff", 0.32)),
        DEEP,
    ),
    ginkgos=palette(
        (("grass_block", 0.85), ("moss_block", 0.15)),
        SOIL,
        (("calcite", 0.3), ("diorite", 0.28), ("andesite", 0.22), ("dripstone_block", 0.2)),
        (("tuff", 0.4), ("deepslate", 0.35), ("dripstone_block", 0.25)),
    ),
)
WAY = (("polished_andesite", 0.4), ("stone_bricks", 0.36), ("mossy_stone_bricks", 0.24))


# ---------------------------------------------------------------------- what the four isles share
def ground(B, kind):
    """The isle and what the game needs on it. Returns the height of its ground."""

    def hill(x, z, t):  # flat where one plays, higher at the back and on the sides
        out = max(0, abs(z) - 9) * 0.45 + max(0, -x - 14) * 0.5
        return round(min(3, out) * min(1, t * 3.2))

    T = isle(
        B, ((0, 0, 15), (-8, 9, 10), (-8, -9, 10)), Y, 22, 411 + len(kind), GROUNDS[kind], hill, rough=0.14
    )
    flat = lambda x, z: [B.pop((x, y, z), None) for y in range(Y + 1, Y + 5)]
    # the quay one leaves from: the same distance to cross everywhere
    for x in range(8, 18):
        for z in range(-3, 4):
            edge = abs(z) == 3 or x == 17
            if not edge or x > 9:
                flat(x, z)
                B[x, Y, z] = "polished_andesite" if edge else pick(hsh(x, z, 421), *WAY)
                if x > 12 and (edge or x % 3 == 0):
                    B.setdefault((x, Y - 1, z), "stone_bricks")
    for x in range(-13, 10):  # the way from the forge to the quay
        for z in range(-2, 3):
            flat(x, z)
            if abs(z) < 2 or hsh(x, z, 422) < 0.55:
                B[x, Y, z] = pick(hsh(x, z, 423), *WAY)
    for z in range(-7, 8):  # and to the two shops
        for x in range(-5, -1):
            flat(x, z)
            if abs(z) > 2:
                B[x, Y, z] = pick(hsh(x, z, 424), *WAY)
    # the bed on its mats, open on every side
    for x in range(BED - 3, BED + 5):
        for z in range(-3, 4):
            flat(x, z)
            edge = x in (BED - 3, BED + 4) or abs(z) == 3
            B[x, Y, z] = (
                "stripped_dark_oak_wood" if edge else "@_concrete" if (x + z) % 2 else "smooth_quartz"
            )
    # the forge: iron, gold, two chests
    fx, fz = FORGE
    for a in range(-2, 3):
        for b in range(-2, 3):
            m = max(abs(a), abs(b))
            B[fx + a, Y, fz + b] = (
                "chiseled_polished_blackstone"
                if m == 0
                else "@_concrete"
                if abs(a) == abs(b)
                else "polished_blackstone_bricks"
            )
    for (x, z), b in ((CHEST, "barrel[facing=up]"), (SAFE, "ender_chest[facing=east]")):
        flat(x, z)
        B[x, Y, z] = "stone_bricks"
        B[x, Y + 1, z] = b
    for (x, z), sign in ((SHOP, -1), (SMITH, 1)):
        stall(B, x, z, sign)
    return T


def stall(B, x, z, sign):
    """A small shop: the character stands behind the counter, a striped canopy in the colour of the team."""
    back = z + sign
    for a in range(-2, 3):
        for b in range(-1, 3):
            for y in range(Y + 1, Y + 6):
                B.pop((x + a, y, z + sign * b), None)
            B[x + a, Y, z + sign * b] = "stripped_dark_oak_wood" if abs(a) == 2 or b == 2 else "spruce_planks"
        for y in range(1, 4):
            B[x + a, Y + y, back + sign] = "birch_planks" if y == 2 else BEAM + "[axis=x]"
        B[x + a, Y + 4, back + sign] = BEAM + "[axis=x]"
        for b in range(-1, 2):  # the canopy goes down towards the client
            B[x + a, Y + 4 + (b > 0), z + sign * b] = "@_concrete" if a % 2 == 0 else "white_wool"
    for s in (-2, 2):
        for y in range(1, 4):
            B[x + s, Y + y, z - sign] = RED
            B[x + s, Y + y, z + sign] = "dark_oak_fence"
        B[x + s, Y + 1, z] = "spruce_trapdoor[facing=%s,half=top,open=false]" % ("east" if s < 0 else "west")
    B[x + 1, Y + 1, back] = "fletching_table" if sign < 0 else "chiseled_copper"
    B[x - 1, Y + 1, back] = "hay_block" if sign < 0 else "chiseled_polished_blackstone"
    for s in (-1, 1):  # on both sides of the head: over it, they would hide the name
        B[x + s, Y + 2, back] = "lantern"


def garden(B, T, s, plants, share, keep=()):
    """Plants away from where one fights; they can all be built over."""
    free = lambda x, z: (abs(z) > 5 or x < -13) and (x, z) not in keep
    scatter(B, T, s, *plants, share=share, keep=free)


def storey(d, r, y, h, wall, posts, window):
    """One floor of a tower: walls between posts, a window on each side."""
    for a in range(-r, r + 1):
        for k in range(1, h):
            corner = abs(a) == r or a == 0 and r > 4
            if corner:
                b = posts
            elif k in (1, h - 1):
                b = BEAM + "[axis=x]"
            else:
                b = window if abs(a) <= r - 2 and k in (2, 3) else wall
            d.four(a, y + k, r, b)
        d.four(a, y + h, r, BEAM + "[axis=x]")


def tower(x, z, y, sizes, wall, posts, window, top="gold_block", over=2):
    """A tower of curved roofs over an open ground floor: sizes = (half width, height) from the bottom."""
    d = Draw(x, z)
    r, h = sizes[0]
    for a in (-r, r):  # open: only its posts
        for k in range(1, h):
            d.four(a, y + k, r, "polished_blackstone" if k == 1 else posts)
    for a in range(-r, r + 1):
        d.four(a, y + h, r, BEAM + "[axis=x]")
        d.four(a, y + h - 1, r, BEAM + "[axis=x]") if abs(a) > r - 2 else None
    for i, (r, h) in enumerate(sizes):
        if i:
            storey(d, r, y, h, wall, posts, window)
        y += h
        last = i == len(sizes) - 1
        rise = (0, 0, 1, 2, 4, 6, 8, 10, 12) if last else (0, 0, 1, 2, 3)
        roof(d, r + over, 0 if last else sizes[i + 1][0], y, rise)
        y += 1
    t = max(b for (a, b, c) in d.B if (a, c) == (x, z))
    for k, b in enumerate((top, top, "lightning_rod[facing=up]")):
        d.p(0, t + 1 + k, 0, b)
    return d.B


# ---------------------------------------------------------------------- the four guardians
def erables(B, T, keep):
    """A red pagoda, its ground floor over the forge, and maples as high as its roofs."""
    white = "white_concrete"
    B.update(tower(*FORGE, Y, ((4, 6), (4, 5), (3, 5), (2, 4)), white, RED, "ochre_froglight"))
    tree(B, -9, 12, T[-9, 12], "erable", "geant", 1, 3, keep)
    tree(B, -13, -11, T[-13, -11], "erable", "ancien", 2, 2, keep)
    tree(B, 3, -11, T[3, -11], "erable", "grand", 3, 1, keep)
    tree(B, 7, 10, T[7, 10], "erable", "moyen", 5, 1, keep)
    for x, z, r in ((-16, 6, 2), (-1, 13, 1), (-4, -14, 1)):
        rocks(B, x, T[x, z], z, r, 431)
    garden(B, T, 432, (("fern", 0.4), ("short_grass", 0.35), ("bush", 0.25)), 0.2)
    for (x, z), y in T.items():
        if on(B, x, y, z) and hsh(x, z, 433) < 0.55 * noise(x + 50, z + 50, 6, 434) + 0.12:
            B[x, y + 1, z] = petals("leaf_litter", x, z)


def pool(
    B, T, x, z, rx, rz, floor, s, edge=(("andesite", 0.4), ("mossy_cobblestone", 0.35), ("stone", 0.25))
):
    """A pond dug in the ground, its rim made of stones. Returns the height of the water and its cells."""
    e = lambda a, c: math.hypot((a - x) / rx, (c - z) / rz) + 0.12 * noise(a + 60, c + 60, 3, s)
    around = [k for k in T if e(*k) < 1.35]
    level = min(T[k] for k in around)
    wet = {k for k in around if e(*k) < 1}
    for a, c in around:
        if (a, c) in wet:
            for y in range(level, T[a, c] + 5):
                B.pop((a, y, c), None)
            B[a, level, c] = "water"
            for k in (1, 2):
                B[a, level - k, c] = pick(hsh(a, c + k, s + 1), *floor)
        elif any((a + i, c + j) in wet for i, j in AROUND) and hsh(a, c, s + 2) < 0.75:
            B[a, T[a, c], c] = pick(hsh(a, c, s + 3), *edge)
    for a, c in wet:
        if hsh(a, c, s + 4) < 0.1:
            B[a, level + 1, c] = "lily_pad"
    return level, wet


# Along the front of a wave: dark water with paler lines, as in the prints
STREAKS = ("blue", "blue", "light_blue", "blue", "cyan", "blue", "light_blue", "cyan")


def wave(B, T, keep):
    """A wave about to break: seen from the side its water turns around a hollow, higher in the middle."""
    white = lambda x, y, z: pick(hsh(x + y * 3, z - y, 441), ("white_concrete", 0.7), ("snow_block", 0.3))
    rnd = lambda a, b, s: hsh(a, b, 442 + s)
    put = lambda c, b: B.__setitem__(c, b) if c not in keep else None
    for z in range(-20, 21):
        a = 1 - (abs(z + 1) / 21.5) ** 2
        size, cx, cy = 4.6 + 4.9 * a, -8.5 - 2.5 * (1 - a), Y + 0.5 + 6.5 * a
        end = 112 - 84 * a**1.2  # where the tip is: 90 is the top, 0 the front
        thick = lambda q: 0.8 + 5.2 * a**0.5 * max(0.0, 1 - q) ** 1.15
        for x in range(-34, 6):
            for y in range(Y - 25, Y + 22):
                dx, dy = x - cx, y - cy
                rho, ang = math.hypot(dx, dy), math.degrees(math.atan2(dy, dx)) % 360
                if ang > 300:
                    ang -= 360
                q = (200 - ang) / (200 - end)
                curl = end <= ang <= 200 and size <= rho <= size + thick(q)
                back = -size - thick(0) - max(0, cy - y) * 0.3
                wall = -math.sqrt(max(0.0, size * size - min(cy - y, size * 0.75) ** 2))
                foot = Y - 24 + 9 * (1 - a) + 5 * noise(x + 90, z + 90, 4, 443)
                rise = dy <= 0 and back <= dx <= wall and y >= foot
                if not (curl or rise) or (x, y, z) in B and y <= T.get((x, z), -99):
                    continue
                q = q if curl else 0
                line = int(
                    z + 40 + 1.4 * math.sin(q * 4 + z * 0.35) + (0 if curl and rho < size + 1.2 else 1)
                )
                b = STREAKS[line % len(STREAKS)] + "_concrete"
                # the foam runs back along some of the lines, like fingers
                if q > 0.93 or q > 0.66 + 0.26 * rnd(line, z, 1) or rise and y < foot + 3 + 3 * rnd(x, z, 2):
                    b = white(x, y, z)
                elif curl and rho < size + 1 and line % 3 == 0 and int(q * 14 + z) % 4 == 0:
                    b = "sea_lantern"  # glints: one sees clearly under the wave
                put((x, y, z), b)
        # the claws of the foam, and the drops they throw
        if a > 0.3:
            tx = cx + math.cos(math.radians(end)) * (size + 0.6)
            ty = cy + math.sin(math.radians(end)) * (size + 0.6)
            turn_ = math.radians(end - 80)
            for k in range(1 + int(5 * rnd(z, 7, 3) * a)):
                c = round(tx + math.cos(turn_) * k * 0.8), round(ty + math.sin(turn_) * k * 0.9), z
                put(c, white(*c))
                turn_ -= 0.16
            for k in range(3):
                c = round(tx + 1 + 7 * rnd(z, k, 4)), round(ty - 5 + 8 * rnd(z, k, 5)), z
                if rnd(z, k, 6) < 0.75 * a and c not in B:
                    put(c, "white_stained_glass" if k else "snow_block")


def boat(B, x, y, z):
    """A long wooden boat on the water y, its lantern at the bow."""
    for a in range(-4, 5):
        B[x + a, y, z] = "dark_oak_planks" if abs(a) < 4 else "dark_oak_slab[type=top]"
        for s in (-1, 1):
            if abs(a) < 4:
                facing = "north" if s < 0 else "south"
                B[x + a, y + 1, z + s] = f"spruce_trapdoor[open=true,facing={facing},half=bottom]"
    for a, f in ((-5, "west"), (5, "east")):
        B[x + a, y + 1, z] = f"dark_oak_stairs[facing={f}]"
        B[x + a + (1 if a > 0 else -1), y + 2, z] = "dark_oak_slab[type=bottom]"
    B[x + 4, y + 1, z] = "dark_oak_fence"
    B[x + 4, y + 2, z] = "lantern"
    B[x - 2, y + 1, z] = "dried_kelp_block"
    B[x, y + 1, z] = "dark_oak_slab[type=bottom]"


def fuji(B, x, z, y, h):
    """The mountain, small and far away, seen under the wave."""
    for k in range(h + 1):
        r = 0.9 + 5.2 * (1 - k / h) ** 1.35
        for a in range(-7, 8):
            for c in range(-7, 8):
                if far(a, c) <= r + 0.25 * hsh(x + a, z + c + k, 444):
                    snow = k > h * 0.52 + 2.2 * hsh(a + 9, c + 9, 445)
                    B[x + a, y + k, z + c] = (
                        "snow_block"
                        if snow
                        else pick(
                            hsh(a + k, c, 446), ("light_blue_terracotta", 0.6), ("cyan_terracotta", 0.4)
                        )
                    )


def vagues(B, T, keep):
    """The great wave, the mountain in its hollow, a boat on the pond."""
    fuji(B, -12, -12, T[-12, -12], 9)
    level, _ = pool(B, T, -8, 13, 8, 5.2, (("prismarine", 0.4), ("sand", 0.6)), 447)
    boat(B, -8, level, 13)
    wave(B, T, keep)
    pine(B, 5, 11, T[5, 11], 8, 1, keep)
    pine(B, 4, -11, T[4, -11], 9, 2, keep)
    for x, z, r in ((9, 8, 1), (10, -8, 1), (0, -13, 1), (2, 15, 1)):
        if (x, z) in T:
            rocks(B, x, T[x, z], z, r, 448)
    garden(B, T, 449, (("short_grass", 0.5), ("fern", 0.3), ("bush", 0.2)), 0.25)


def curve(points, step=0.3):
    """A smooth line through the points: (position, direction, distance from the start)."""
    out, run = [], 0.0
    P = [points[0], *points, points[-1]]
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1 : i + 3]
        n = max(2, int(math.dist(b, c) / step))
        for k in range(n):
            t = k / n
            at = [
                0.5
                * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t**3)
                for p, q, r, s in zip(a, b, c, d)
            ]
            if out:
                run += math.dist(at, out[-1][0])
            out.append((at, run))
    ways = []
    for i, (at, run) in enumerate(out):
        p, q = out[max(0, i - 2)][0], out[min(len(out) - 1, i + 2)][0]
        n = math.dist(p, q) or 1
        ways.append((at, [(v - u) / n for u, v in zip(p, q)], run))
    return ways


def dragon(B, keep):
    """A jade dragon that climbs around the forge and looks at who comes."""
    turns = []
    for i in range(23):  # from the ground on one side, one turn and a half, to the sky
        t = i / 22
        a = math.radians(62 + 505 * t)
        r = 15.5 - 9.5 * t**1.15
        turns.append((-8 + r * math.cos(a), Y + 1.5 + 19 * t**1.12, r * 1.02 * math.sin(a)))
    body = curve(turns[:-1])
    total = body[-1][2]
    near = {}
    for (px, py, pz), (dx, dy, dz), run in body:
        t = run / total
        r = 0.7 + 1.9 * min(1, t * 3.2) ** 0.8 - 0.35 * max(0, t - 0.85) / 0.15
        n = int(r + 2)
        flat = math.hypot(dx, dz) or 1
        for a in range(-n, n + 1):
            for b in range(-n, n + 1):
                for c in range(-n, n + 1):
                    k = round(px) + a, round(py) + b, round(pz) + c
                    v = k[0] - px, k[1] - py, k[2] - pz
                    d = math.sqrt(sum(q * q for q in v))
                    if d <= r + 0.15 and d < near.get(k, (9,))[0]:
                        up = (v[1] * flat - (v[0] * dx + v[2] * dz) * dy / flat) / max(0.6, r)
                        near[k] = d, run, up
        # the crest: a flame every three blocks
        if t > 0.04 and int(run * 10) % 30 < 3:
            for k in range(1, 3):
                c = round(px), round(py + r + k - 0.2), round(pz)
                near[c] = 0, -k, 2
    for c, (_, run, up) in near.items():
        if c in keep:
            continue
        if up == 2:
            b = "gold_block" if run == -1 else "lightning_rod[facing=up]"
        elif up > 0.72:
            b = "raw_gold_block" if int(run) % 2 else "gold_block"
        elif up < -0.55:
            b = "birch_planks" if int(run) % 2 else "bone_block"
        else:
            b = ("dark_prismarine", "prismarine_bricks", "dark_prismarine", "warped_planks")[
                int(run * 0.9 + up * 2 + 40) % 4
            ]
        B[c] = b
    for t in (0.22, 0.36, 0.66, 0.8):  # four paws, each with its claws
        (px, py, pz), (dx, _, dz), _ = body[int(t * len(body))]
        s = 1 if t in (0.22, 0.66) else -1
        ox, oz = -dz * s, dx * s
        for k in range(2, 6):
            c = round(px + ox * k), round(py - 0.3 - (k > 3) - 0.4 * k), round(pz + oz * k)
            if c not in keep:
                B[c] = "dark_prismarine" if k < 5 else "gold_block"
                if k == 5:
                    for i in (-1, 0, 1):
                        q = round(c[0] + dx * i + ox), c[1] - 1, round(c[2] + dz * i + oz)
                        if q not in keep:
                            B[q] = "bone_block"
    return body[-1][0]


def head(B, x, y, z):
    """The head of the dragon, looking to the east; its pearl shines in front of it."""
    P = lambda a, b, c, k: B.__setitem__((x + a, y + b, z + c), k)
    jade, dark, gold, bone = "prismarine_bricks", "dark_prismarine", "gold_block", "bone_block"
    for a in range(-1, 5):  # the skull
        for b in range(0, 4):
            for c in range(-2, 3):
                if not (abs(c) == 2 and b in (0, 3) and a < 3 or a == -1 and (abs(c) == 2 or b == 3)):
                    P(a, b, c, dark if b == 3 or (a + b + c) % 3 == 0 else jade)
    for a in range(5, 10):  # the muzzle, and the jaw below an open mouth
        w = 2 if a in (5, 8) else 1
        for c in range(-w, w + 1):
            P(a, 1, c, jade)
            P(a, 2, c, dark if abs(c) < 2 else jade)
        if a < 9:
            for c in range(-1, 2):
                P(a, -2, c, dark if abs(c) else "birch_planks")
                P(a, -1, c, "red_nether_bricks" if abs(c) == 0 else "bone_block" if a in (6, 8) else "air")
    for a in (6, 9):
        for c in (-1, 1):
            P(a, 0, c, "quartz_pillar")
    for a in range(1, 6):
        for c in range(-1, 2):
            P(a, -1, c, dark if a < 5 else "red_nether_bricks")
    for c in (-1, 1):
        P(9, 3, c, gold)  # nostrils
        P(4, 3, c * 2, "ochre_froglight")  # eyes under golden brows
        P(5, 3, c * 2, "black_concrete")
        P(3, 4, c * 2, gold)
        P(4, 4, c * 2, gold)
        P(5, 4, c * 2, "raw_gold_block")
        for i, (a, b, w) in enumerate(
            ((1, 4, 1), (0, 5, 2), (-1, 6, 2), (-2, 7, 3), (-3, 8, 3), (-2, 9, 3))
        ):  # horns
            P(a, b, c * w, bone)
            if i == 2:
                P(-2, 6, c * 2, bone)
                P(0, 7, c * 3, bone)
                P(1, 8, c * 3, bone)
        for a, b, w in (
            (0, 2, 3),
            (-1, 3, 3),
            (-2, 3, 4),
            (0, 1, 3),
            (-1, 1, 4),
            (-2, 2, 4),
            (-3, 1, 4),
            (0, 0, 3),
            (-1, -1, 3),
            (-2, 0, 4),
            (-3, 4, 3),
        ):
            P(a, b, c * w, gold if (a + b) % 2 else "raw_gold_block")  # the mane
        for i in range(1, 7):  # whiskers
            P(
                8 + min(i, 3),
                2 - max(0, i - 3),
                c * (2 + min(i, 4)),
                "waxed_copper_chain[axis=%s]" % ("z" if i < 4 else "y"),
            )
    for a, b in ((4, -3), (4, -4), (3, -3), (5, -3)):
        P(a, b, 0, "raw_gold_block")
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                if abs(a) + abs(b) + abs(c) < 3:
                    P(
                        15 + a,
                        1 + b,
                        c,
                        "pearlescent_froglight" if abs(a) + abs(b) + abs(c) < 2 else "gold_block",
                    )


def bambous(B, T, keep):
    """A dragon wound around the forge, in the bamboos."""
    end = dragon(B, keep)
    head(B, *map(round, end))
    grove = [
        (x, z)
        for (x, z) in T
        if (abs(z) > 11 or x < -16)
        and x < 6
        and hsh(x, z, 451) < 0.42
        and noise(x + 40, z + 40, 5, 452) > 0.36
    ]
    free = [k for k in grove if all((k[0], y, k[1]) not in B for y in range(T[k] + 1, T[k] + 9))]
    for k in free:
        bamboos(B, [k], T[k], 453, 7, 12)
    level, _ = pool(B, T, 6, -10, 4.4, 3.4, (("mossy_cobblestone", 0.6), ("clay", 0.4)), 454)
    for x, z, r in ((9, 9, 1), (4, 12, 1), (-1, -13, 1), (-17, 4, 1)):
        if (x, z) in T:
            rocks(B, x, T[x, z], z, r, 455)
    garden(B, T, 456, (("fern", 0.5), ("short_grass", 0.3), ("bush", 0.2)), 0.3)


def ginkgos(B, T, keep):
    """A golden pavilion by its pond, under trees of the same colour."""
    x, z = FORGE
    d = Draw(x, z)
    r, y = 5, Y
    gold = lambda a, k: "raw_gold_block" if (a + k) % 5 == 0 else "gold_block"
    for a in (-r, -r + 2, r - 2, r):  # open below: wood and stone
        for k in range(1, 6):
            d.four(a, y + k, r, "polished_blackstone" if k == 1 else "stripped_oak_log")
    for a in range(-r, r + 1):
        d.four(a, y + 6, r, "stripped_oak_log[axis=x]")
        if abs(a) < r and abs(a) not in (r - 2,):
            d.four(a, y + 5, r, "oak_trapdoor[half=top,facing=south]")
    for a in range(-r - 1, r + 2):  # the gallery of the second floor
        for c in range(-r - 1, r + 2):
            d.p(a, y + 7, c, "bamboo_mosaic" if max(abs(a), abs(c)) <= r else "stripped_bamboo_block[axis=x]")
        d.four(a, y + 8, r + 1, "bamboo_fence")
    for a in range(-r + 1, r):
        for k in range(8, 12):
            post_ = abs(a) in (r - 1, 1)
            d.four(
                a,
                y + k,
                r - 1,
                "stripped_bamboo_block"
                if post_
                else "bamboo_trapdoor[open=true,facing=south,half=bottom]"
                if k in (9, 10) and abs(a) in (2, 3)
                else gold(a, k),
            )
        d.four(a, y + 12, r - 1, "gold_block")
    roof(d, r + 3, 3, y + 12, (0, 0, 1, 2, 3, 4))
    for a in range(-3, 4):  # the third floor, its bell windows
        for k in range(15, 19):
            bell = abs(a) == 1 and k in (16, 17)
            d.four(
                a,
                y + k,
                3,
                "stripped_bamboo_block" if abs(a) == 3 else "black_stained_glass" if bell else gold(a, k),
            )
        d.four(a, y + 19, 3, "gold_block")
    for a in range(-4, 5):
        d.four(a, y + 15, 4, "bamboo_fence")
    roof(d, 5, 0, y + 19, (0, 0, 1, 2, 4, 6, 8))
    t = max(b for (a, b, c) in d.B if (a, c) == (x, z))
    for a, b, k in (  # the phoenix, its wings open
        (0, 1, "gold_block"),
        (0, 2, "gold_block"),
        (-1, 2, "bamboo_stairs[facing=west]"),
        (1, 2, "bamboo_stairs[facing=east]"),
        (-2, 3, "bamboo_slab"),
        (2, 3, "bamboo_slab"),
        (0, 3, "lightning_rod[facing=up]"),
    ):
        d.p(0, t + b, a, k)
    for (a, b, c), k in d.B.items():
        if (a, b, c) not in keep:
            B[a, b, c] = k
    B[x, y + 5, z] = "lantern[hanging=true]"
    B[x, y + 6, z] = "iron_chain"
    level, wet = pool(B, T, -7, 13, 9, 5.4, (("gravel", 0.5), ("mossy_cobblestone", 0.5)), 461)
    for a, c in ((-9, 13), (-4, 15)):  # stones and a pine in the water
        rocks(B, a, level, c, 1, 462)
    pine(B, -9, 13, level + 1, 6, 3, keep)
    tree(B, -14, -13, T[-14, -13], "ginkgo", "geant", 2, 3, keep)
    tree(B, 6, -11, T[6, -11], "ginkgo", "moyen", 4, 1, keep)
    tree(B, 7, 10, T[7, 10], "ginkgo", "moyen", 5, 1, keep)
    garden(B, T, 463, (("short_grass", 0.5), ("fern", 0.25), ("bush", 0.25)), 0.2)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, 464) < 0.6 * noise(a + 50, c + 50, 6, 465) + 0.12:
            B[a, h + 1, c] = petals("leaf_litter", a, c)


BASES = dict(erables=erables, vagues=vagues, bambous=bambous, ginkgos=ginkgos)
# Where each isle is, and the quarter turns that make it look at the middle; in the order of the teams
PLACES = (
    ("erables", "red", (-SIDE, 0), 0),
    ("vagues", "blue", (SIDE, 0), 2),
    ("bambous", "lime", (0, SIDE), 3),
    ("ginkgos", "yellow", (0, -SIDE), 1),
)


def zone(x, z):
    """The biome of a place: each isle has the leaves of its season."""
    for kind, _, (a, c), _ in PLACES:
        if max(abs(x - a), abs(z - c)) <= 28:
            return kind
    return None


def side(kind):
    """An isle and its guardian, around its heart; the front looks to the east."""
    B = {}
    T = ground(B, kind)
    # nothing hangs where one walks, builds around the bed or takes the iron
    keep = {(x, y, z) for x in range(-6, 19) for y in range(Y + 1, Y + 9) for z in range(-6, 7)}
    keep |= {(x, y, z) for x in range(-14, -5) for y in range(Y + 1, Y + 6) for z in range(-4, 5)}
    keep |= {(x, y, z) for x in range(-6, 1) for y in range(Y + 1, Y + 6) for z in range(-9, 10)}
    # the drawings that follow leave the shops alone
    T = {(x, z): y for (x, z), y in T.items() if not (-6 <= x <= 0 and abs(z) <= 10)}
    BASES[kind](B, T, keep)
    gate(B, 15, Y + 1, 0, 4, 8, 1)
    for z in (-5, 5):
        if (10, z) in T:
            lamp(B, 10, z, Y)
    return B


# ---------------------------------------------------------------------- the middle
def trunk(B, s, height):
    """The great cherry stands on its roots: one walks under it in the four directions."""
    W = {}
    for k in range(-3, height + 1):
        sway = math.sin(k * 0.16) * 1.3
        r = 2.3 + 3.6 * math.exp(-max(0, k) / 4.2) - 0.05 * k
        for a in range(-9, 10):
            for c in range(-9, 10):
                an = math.atan2(c, a)
                root = 1 + (0.34 * math.exp(-max(0, k) / 3) + 0.05) * math.cos(4 * an + math.pi)
                if far(a - sway, c - sway * 0.6) <= r * root + 0.35 * hsh(a + k, c - k, s):
                    W[a, Y + 1 + k, c] = 1
    way = lambda a, k, c: (abs(a) <= 1 and k < 5 or abs(a) <= 2 and k < 4) and k >= 0
    for a, y, c in list(W):
        if way(a, y - Y - 1, c) or way(c, y - Y - 1, a):
            del W[a, y, c]
    for i in range(12):  # roots that run over the ground, between the ways
        an = math.pi / 4 + (i % 4) * math.pi / 2 + (i // 4 - 1) * 0.36
        n = 9 + 3 * hsh(i, 1, s)
        q = math.cos(an) * n, Y - 0.6, math.sin(an) * n
        limb(W, (math.cos(an) * 4, Y + 3 - i // 4, math.sin(an) * 4), q, 0.8, an + 1.57)
    return W, (math.sin(height * 0.16) * 1.3, Y + 1 + height, math.sin(height * 0.16) * 0.8)


def cherry(B):
    """A cherry tree as high as a tower, lanterns under its branches."""
    W, top = trunk(B, 471, 21)
    L = {}
    tips = [(top, 6)]
    for i in range(11):
        a = 0.4 + i * 2.4
        k = 11 + i * 0.95
        p = math.sin(k * 0.16) * 1.3, Y + 1 + k, math.sin(k * 0.16) * 0.8
        n = 12.5 - 0.45 * i + 2 * hsh(i, 3, 472)
        q = p[0] + math.cos(a) * n, p[1] + 3 + 2.5 * hsh(i, 4, 472), p[2] + math.sin(a) * n
        limb(W, p, q, 1.4, a + 1.57, 1)
        tips += [(q, 5), ((p[0] + (q[0] - p[0]) * 0.6, p[1] + 5, p[2] + (q[2] - p[2]) * 0.6), 4)]
        for s in (-1, 1):  # smaller branches
            e = q[0] + math.cos(a + s * 0.9) * 4.5, q[1] + 0.5, q[2] + math.sin(a + s * 0.9) * 4.5
            limb(W, q, e, 0.4, a)
            tips.append((e, 3))
    rnd = lambda i, j: hsh(i, j, 473)
    for i, ((x, y, z), r) in enumerate(tips):
        x, y, z = round(x), round(y), round(z)
        crown(L, x, y, z, r, 474, 0.7)
        for j in range(r * 5):  # what weeps from the crown
            a = 6.28 * rnd(i, j)
            c = round(x + math.cos(a) * (r - 0.6)), round(z + math.sin(a) * (r - 0.6))
            for k in range(1 + int(5 * rnd(i, j + 50) ** 2)):
                L[c[0], y - 1 - k, c[1]] = 1
        L[x, y + 1, z] = 2
    put_tree(B, W, L, "cherry_wood", (("cherry_leaves", 1.0),), "pearlescent_froglight", 475)
    for a in range(-4, 5):  # a rope of straw around the trunk, its white papers
        for c in range(-4, 5):
            for s in (0, 1):
                k = a, Y + 9, c
                if (a, Y + 9, c) not in W and any((a + i, Y + 9, c + j) in W for i, j in AROUND):
                    B[k] = "hay_block"
                    if (a + c) % 3 == 0:
                        B[a, Y + 8, c] = "white_wool"
    hanging(B, W, 0, 0, Y + 9, 16)
    for a, c in ((0, 0), (0, 2), (0, -2), (2, 0), (-2, 0)):  # light under the roots
        y = next(y for y in range(Y + 1, Y + 12) if (a, y, c) in W)
        B[a, y, c] = "pearlescent_froglight"


def terrace(B, x, z):
    """Where emeralds appear: a round terrace, four pillars and their light."""
    for a in range(-4, 5):
        for c in range(-4, 5):
            d = far(a, c)
            if d > 4.4:
                continue
            for k in (1, 2, 3, 4):
                B.pop((x + a, Y + 1 + k, z + c), None)
            B[x + a, Y, z + c] = "polished_andesite"
            B[x + a, Y + 1, z + c] = (
                (
                    "emerald_block"
                    if d < 0.5
                    else "polished_blackstone"
                    if d < 1.6
                    else "verdant_froglight"
                    if a == 0 or c == 0 and d < 2.5
                    else "polished_deepslate"
                )
                if d < 3.3
                else "polished_andesite_slab"
            )
    for a in (-3, 3):
        for c in (-3, 3):
            B[x + a, Y + 1, z + c] = "chiseled_deepslate"
            for k in (2, 3):
                B[x + a, Y + k, z + c] = "dark_prismarine"
            B[x + a, Y + 4, z + c] = "gold_block"
            B[x + a, Y + 5, z + c] = "lantern"


def middle():
    B = {}

    def hill(x, z, t):  # flat along the ways and around the terraces, higher elsewhere
        flat = min(min(abs(x), abs(z)) - 3, *(far(x - a, z - c) - 6 for a, c in EMERALDS))
        return round(max(0, min(2, flat * 0.4)) * min(1, t * 4))

    lobes = ((0, 0, 19), (11, 11, 9), (-11, -11, 9), (11, -11, 9), (-11, 11, 9))
    T = isle(B, lobes, Y, 27, 481, GARDEN, hill, rough=0.12)
    for x in range(-22, 23):
        for z in range(-22, 23):
            n, far_ = min(abs(x), abs(z)), max(abs(x), abs(z))
            if (x, z) in T and n <= 2 and far_ < 20 and (n < 2 or hsh(x, z, 482) < 0.6):
                B[x, Y, z] = pick(hsh(x, z, 483), *WAY)
    for x, z in EMERALDS:
        terrace(B, x, z)
    for s in (-1, 1):  # two ponds on the other diagonal
        level, _ = pool(B, T, 11 * s, -11 * s, 5, 4.6, (("mossy_cobblestone", 0.5), ("clay", 0.5)), 484)
        rocks(B, 14 * s, level, -9 * s, 1, 485)
        rocks(B, 9 * s, level, -14 * s, 2, 486)
    cherry(B)
    for x, z in ((3, 14), (-3, -14), (14, -3), (-14, 3), (-3, 9), (3, -9), (9, 3), (-9, -3)):
        if (x, Y + 1, z) not in B:
            lamp(B, x, z, T[x, z])
    scatter(B, T, 487, ("short_grass", 0.4), ("fern", 0.3), ("bush", 0.3), share=0.18)
    for (x, z), y in T.items():
        if on(B, x, y, z) and min(abs(x), abs(z)) > 3 and hsh(x, z, 488) < 0.4:
            B[x, y + 1, z] = petals("pink_petals", x, z)
    return B


def crystal(B, x, y, z, h, lean, s):
    """A blue crystal that comes out of the rock."""
    for k in range(-1, h):
        r = 1 if k < h * 0.55 else 0
        for a in range(-r, r + 1):
            for c in range(-r, r + 1):
                if abs(a) + abs(c) <= r:
                    b = pick(
                        hsh(x + a + k, z + c, s),
                        ("diamond_block", 0.4),
                        ("light_blue_stained_glass", 0.4),
                        ("sea_lantern", 0.2),
                    )
                    B[round(x + a + lean[0] * k), y + k, round(z + c + lean[1] * k)] = b


ICE = dict(
    GARDEN,
    rock=(("stone", 0.4), ("andesite", 0.25), ("prismarine", 0.15), ("tuff", 0.2)),
    gem=("light_blue_stained_glass", "sea_lantern", "light_blue_stained_glass_pane"),
)


def islet(n):
    """Where diamonds appear, between two isles: crystals, a gate that looks at the middle. Drawn at (-1, -1)."""
    B = {}
    T = isle(B, ((0, 0, 8), (-3, -3, 6)), Y, 16, 491 + n, ICE, lambda x, z, t: 0, rough=0.16)
    for a in range(-2, 3):
        for c in range(-2, 3):
            d = max(abs(a), abs(c))
            if abs(a) + abs(c) < 4:
                B[a, Y, c] = (
                    "diamond_block" if d == 0 else "polished_andesite" if d == 1 else "polished_deepslate"
                )
    crystal(B, -5, Y + 1, 0, 6, (-0.25, -0.1), 492)
    crystal(B, 0, Y + 1, -5, 5, (0.1, -0.3), 493)
    crystal(B, -6, Y + 1, -5, 3, (-0.2, 0), 494)
    pine(
        B,
        -4,
        -4,
        Y,
        9,
        n,
        frozenset((a, y, c) for a in range(-2, 9) for c in range(-2, 9) for y in range(Y + 1, Y + 6)),
    )
    for x, z in ((4, -3), (-3, 4)):
        lamp(B, x, z, Y)
    scatter(B, T, 495, ("short_grass", 0.5), ("fern", 0.5), share=0.3)
    return B


def beyond(B, x, z, y, r, s, kind):
    """Out of reach, to give depth to the sky."""
    T = isle(B, ((x, z, r), (x + r // 2, z - r // 3, max(2, r - 2))), y, 13, s, GARDEN)
    if kind == "torii":
        gate(B, x, y + 1, z, 2, 5, s % 2)
    elif kind == "lampe":
        post(B, x, z, y)
    else:
        tree(B, x, z, y, "cerisier", "moyen", s, 1)
    for (a, c), h in T.items():
        if on(B, a, h, c) and hsh(a, c, s) < 0.4:
            B[a, h + 1, c] = petals("pink_petals", a, c)


def iles(g):
    B = {}
    cx = g["x"]
    paste(B, middle(), 0, 0)
    for n, (x, z) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        paste(B, spin(islet(n), n), x * CORNER, z * CORNER)
    for spec in (
        (-80, -52, Y + 12, 5, 501, "arbre"),
        (82, -50, Y - 8, 5, 502, "torii"),
        (52, 80, Y + 8, 5, 504, "arbre"),
        (-54, 82, Y - 6, 4, 505, "lampe"),
        (84, 46, Y + 16, 4, 506, "lampe"),
        (-84, 44, Y - 9, 5, 507, "torii"),
        (-48, -84, Y - 4, 4, 508, "arbre"),
        (48, -82, Y + 14, 4, 509, "arbre"),
    ):
        beyond(B, *spec)
    bases, clear = [], []
    for kind, dye, (x, z), n in PLACES:
        paste(B, spin(side(kind), n), x, z, dye)

        def there(a, c, ox=x, oz=z, n=n):  # a column of the isle, where it stands
            for _ in range(n):
                a, c = -c, a
            return cx + ox + a, oz + c

        def box(a, c, r, h, rz=None):
            p, q = there(a - r, c - (rz or r)), there(a + r, c + (rz or r))
            return min(p[0], q[0]), Y + 1, min(p[1], q[1]), max(p[0], q[0]), Y + h, max(p[1], q[1])

        yaw = -90 + 90 * n
        spot = lambda k, h=1: (there(*k)[0], Y + h, there(*k)[1])
        piles = [[spot((FORGE[0] + a, FORGE[1] + c)) for a, c in spots] for spots in PILES]
        sx, _, sz = spot(SPAWN)
        facing = ("east", "south", "west", "north")[n]
        bases.append(
            dict(
                kind=kind,
                spawn=(sx + 0.5, Y + 1, sz + 0.5, yaw),
                bed=(spot((BED, 0)), spot((BED + 1, 0)), facing),
                forge=spot(FORGE),
                piles=piles,
                under={(a, b, c): B[a - cx, b - 1, c] for spots in piles for a, b, c in spots},
                heart=spot((-3, 0)),
                shop=(*spot((SHOP[0], SHOP[1] - 1)), yaw + 90),
                smith=(*spot((SMITH[0], SMITH[1] + 1)), yaw - 90),
                chest=spot(CHEST),
                safe=spot(SAFE),
            )
        )
        clear += [
            box(*SPAWN, 1, 4),
            box(*FORGE, 3, 5),
            box(SHOP[0], -7, 2, 4),
            box(SMITH[0], 7, 2, 4),
        ]
    at = lambda x: cx + x
    around = lambda x, z, y, r: (at(x) - r, y, z - r, at(x) + r, y + 4, z + r)
    g["diamonds"] = [(at(x * CORNER), Y + 1, z * CORNER) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    g["emeralds"] = [(at(x), Y + 2, z) for x, z in EMERALDS]
    clear += [around(x - cx, z, y, 2) for x, y, z in (*g["diamonds"], *g["emeralds"])]
    seats = waiting_room(B, 0, Y + 48, 0, g["glass"])
    g["wait"] = (cx, Y + 49, 1)
    g["starts"] = [(at(x), y, z, yaw) for x, y, z, yaw in seats]
    g["span"] = (-150, 60)
    g["view"] = (cx + 0.5, Y + 34, 40.5, 180, 38)
    g["low"] = LOW
    g["area"] = (at(-98), LOW, -98, at(98), TOP, 98)
    g["bases"] = bases
    g["biomes"] = [(at(x - 28), z - 28, at(x + 28), z + 28, kind) for kind, _, (x, z), _ in PLACES]
    g["duel"] = dict(goal="protège ton lit, casse les autres !", clear=clear)
    return {(at(x), y, z): b for (x, y, z), b in B.items()}
