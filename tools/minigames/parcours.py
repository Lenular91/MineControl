"""Two more courses for the Jump: a frozen cliff climbed in zigzag, and a giant skeleton out of a black pond.

Both use the rules and the proofs of ``jump.py``; only the way, the pads and the scenery are their own.
"""

import math
import random

from arenas import hsh, noise, pick
from hub import rock
from jump import (
    WAIT,
    WATER,
    Y0,
    Spiral,
    Stop,
    check,
    course,
    gate,
    island,
    lay,
    lodge,
    quarter,
    reach,
    round_cells,
    rules,
    shutter,
    skips,
)
from jump import start as first_start
from pagoda import RED, Draw, roof

TOP = 13  # radius of a summit
LAST = []  # the path drawn last, for the tools that walk it
FLIP = {"facing=east": "facing=west", "facing=west": "facing=east"}


def start(B, dx=0, dz=0, mirror=False):
    """The start of the first course, moved, and maybe turned the other way."""
    T = {}
    first_start(T)
    for (x, y, z), b in T.items():
        if mirror:
            x = -x
            b = next((b.replace(k, v) for k, v in FLIP.items() if k in b), b)
        B[x + dx, y, z + dz] = b


def doors(dx=0, dz=0, mirror=False):
    x1, y1, z1, x2, y2, z2 = shutter()
    s = -1 if mirror else 1
    return x1 * s + dx, y1, z1 + dz, x2 * s + dx, y2, z2 + dz


def repaint(B, colours):
    """Every block whose name is in ``colours`` becomes another one in the same state, or goes away."""
    for k, b in list(B.items()):
        name, bracket, state = b.partition("[")
        if name in colours:
            if colours[name] is None:
                del B[k]
            else:
                B[k] = colours[name] + bracket + state


def hollow(height, low, dress):
    """Ground from ``{(x, z): height}`` down to ``low(x, z)``: only the shell, nobody sees the inside."""
    B = {}
    for (x, z), h in height.items():
        near = [height.get((x + a, z + b)) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        bottom = low(x, z)
        edge = None in near
        skin = min(n for n in [h, *near] if n is not None) - 2
        for y in range(bottom, h + 1):
            if edge or y >= skin or y < bottom + 3:
                B[x, y, z] = dress(x, y, z, h)
    return B


SOFT = ("light[", "poppy", "red_tulip", "dead_bush", "pale_hanging_moss", "water", "iron_chain", "barrier")


def cheats(B, path, low):
    """Pads one could reach from a stage without its first jump, by whatever stands around: must be none."""
    free = lambda *k: B.get(k, "light[").startswith(SOFT)
    stand = {}
    for (x, y, z), b in B.items():
        if not b.startswith(SOFT) and free(x, y + 1, z) and free(x, y + 2, z):
            stand.setdefault((x // 5, z // 5), []).append((x, y + 0.5 * ("fence" in b or "wall" in b), z))
    drop = {k: reach(k / 2) for k in range(-40, 3)}
    owner = {(x, p[2].floor, z): i for i, p in enumerate(path) for x, z in p[2].cells}
    found = []
    for s, floor in enumerate(low):
        first = next((i for i, p in enumerate(path) if i and not p[3] and p[0] == s - 1), 0)
        todo = [(x, path[first][2].floor, z) for x, z in path[first][2].cells]
        seen = set(todo)
        while todo:
            x, y, z = todo.pop()
            for c in (
                c for a in (-1, 0, 1) for b in (-1, 0, 1) for c in stand.get((x // 5 + a, z // 5 + b), ())
            ):
                if c in seen or c[1] + 1 < floor or c[1] - y > 1:
                    continue
                far = math.hypot(max(0, abs(c[0] - x) - 1), max(0, abs(c[2] - z) - 1))
                if far > drop[max(-40, int(2 * (c[1] - y)))]:
                    continue
                if owner.get(c, first) == first:
                    seen.add(c)
                    todo.append(c)
                elif owner[c] > first + 1:
                    found.append((s, (x, y, z), c))
    return found


# The frozen cliff ------------------------------------------------------------------------------------------


def frozen(kind, i, n, size):
    """A pad of the cliff. Nobody ever walks on ice: it would change the jump."""
    B = {}
    long = [(0, 0), (1, 0), (-1, 0)] if n % 2 == 0 else [(0, 0), (0, 1), (0, -1)]
    square = [(0, 0), (1, 0), (0, 1), (1, 1)]
    cells = [(0, 0)] if size in ("one", "thin") else square if i % 2 else long
    post = size == "thin"
    axis = "x" if n % 2 == 0 else "z"
    tops = {
        "floe": ("snow_block", "packed_ice"),
        "fir": (f"stripped_spruce_log[axis={axis}]", "spruce_leaves[persistent=true]"),
        "spring": ("smooth_stone" if i % 3 else "polished_diorite", "dripstone_block"),
        "roof": ("snow_block", "dark_oak_planks"),
        "stone": ("polished_andesite" if i % 2 else "chiseled_stone_bricks", "stone_brick_wall"),
        "ridge": ("polished_deepslate", "deepslate"),
        "storm": (("prismarine_bricks", "calcite", "dark_prismarine", "polished_tuff")[i % 4], "packed_ice"),
    }
    top, under = tops[kind]
    for x, z in cells:
        B[x, 0, z] = ("dark_oak_fence" if kind == "roof" else "spruce_fence") if post else top
        B[x, -1, z] = under
    if kind == "floe":
        for k in range(2, 6):
            B[0, -k, 0] = "blue_ice" if k > 3 else "packed_ice"
    elif kind == "fir":
        for x, z in cells:  # only under the pad: what sticks out of it would be one more foothold
            for k in range(2, 4):
                if hsh(x + i, z + k, 5) < 0.75:
                    B[x, -k, z] = under
        B[0, -1, 0] = B[0, -2, 0] = "spruce_wood"
        B[0, -4, 0] = "lantern[hanging=true]"
    elif kind == "spring":
        for k in range(2, 7):
            B[0, -k, 0] = "dripstone_block" if k < 5 else "tuff"
    elif kind == "roof":
        B[0, -2, 0] = "lantern[hanging=true]"
    elif kind == "stone":
        B[0, -1, 0] = "stone_bricks"
        B[0, -2, 0] = "lantern[hanging=true]"
    elif kind == "ridge":
        for k in range(2, 5):
            B[0, -k, 0] = "deepslate" if k < 4 else "cobbled_deepslate_wall"
    else:
        B[0, -1, 0] = "packed_ice"
        B[0, -2, 0] = "blue_ice"
    return B, cells


ROWS = 10  # between two rows of the zigzag
SIDE = 22  # half length of a row
HIGH = -46  # z of the middle of the summit


class Zigzag(Spiral):
    """Rows one above the other, each one further back; a row is a quarter turn long for ``phi``."""

    sections = [
        ("Le lac gelé", "floe", 0.72, 0.30, 0.0),
        ("Les sapins", "fir", 0.78, 0.40, 0.15),
        ("Les sources chaudes", "spring", 0.80, 0.45, 0.0),
        ("Les toits enneigés", "roof", 0.83, 0.50, 0.15),
        ("Les lanternes de pierre", "stone", 0.85, 0.55, 0.0),
        ("La corniche", "ridge", 0.87, 0.55, 0.2),
        ("La tempête", "storm", 0.89, 0.65, 0.2),
    ]
    start = ((27, 33), [(x, z) for x in range(SIDE, SIDE + 11) for z in range(29, 38)])
    pad = staticmethod(frozen)
    seed = 2000
    seeds = (1, 2, 4, 0, 4, 22, 3)
    rise = 0.8
    ease = 0.9
    strict = True
    far = 100

    def goal(self, s):
        return (s + 1) * math.pi / 2

    def quarter(self, phi):
        return 1

    def heading(self, phi):
        return (1 if round(phi / (math.pi / 2)) % 2 else -1), 0

    def at(self, s, phi, side):
        t = (phi - s * math.pi / 2) / (math.pi / 2)
        z = 33 - ROWS * s
        if s + 1 == len(self.sections):
            z -= 6 * max(0, t - 0.4) / 0.6  # to the summit
        return round((1 if s % 2 else -1) * (2 * t - 1) * SIDE), round(z + side)

    def stages(self, s):
        way = 1 if s % 2 else -1
        for along in (0, 1, -1, 2, -2, 3):
            for side in (0, 1, -1):
                yield way * (SIDE + 4 + along), 33 - ROWS * (s + 1) + side


def fir(B, x, y, z, h, s=0):
    """A fir under the snow, standing on ``y``."""
    for k in range(1, h - 1):
        B[x, y + k, z] = "spruce_log"
    for k in range(2, h + 1):
        r = (h - k) * 0.42 * (1.0 if k % 2 else 0.6) + 0.3
        for a in range(-4, 5):
            for b in range(-4, 5):
                if math.hypot(a, b) <= r and (x + a, y + k, z + b) not in B:
                    snow = (x + a, y + k + 1, z + b) not in B and hsh(x + a + k, z + b, s) < 0.45
                    B[x + a, y + k, z + b] = (
                        "snow_block" if snow and k > 2 else "spruce_leaves[persistent=true]"
                    )
    B[x, y + h, z] = "snow_block"


def hut(B, x, y, z, s):
    """A small house of the hot springs, its roof white, light in its windows."""
    d = Draw(x, z)
    for a in range(-2, 3):
        for k in range(1, 4):
            post = abs(a) == 2
            window = k == 2 and abs(a) == 1
            d.four(
                a,
                y + k,
                2,
                "stripped_spruce_log" if post else "shroomlight" if window else "white_terracotta",
            )
    d.four(0, y + 1, 2, "spruce_trapdoor[open=true,facing=south,half=bottom]")
    d.four(0, y + 2, 2, "spruce_trapdoor[open=true,facing=south,half=bottom]")
    roof(d, 4, 0, y + 3, (0, 0, 1, 2, 3))
    B.update(d.B)
    B.setdefault((x + 3, y + 1, z + 3 if s % 2 else z - 3), "campfire[lit=true]")


def cliff(B, floors, y1):
    """The mountain behind the rows: a terrace under each one, low enough for a fall to be caught."""
    height, shape = {}, {}
    for x in range(-60, 61):
        for z in range(-68, 47):
            a = math.atan2(z + 11, x)
            lim = 1 + 0.10 * (noise(math.cos(a) * 20 + 60, math.sin(a) * 20 + 60, 5, 41) - 0.5)
            e = math.hypot(x / 58, (z + 11) / 56) / lim
            if e > 1:
                continue
            shape[x, z] = e
            row = (33 + ROWS / 2 - z) / ROWS + 0.5 * (noise(x + 90, z + 90, 9, 42) - 0.5)
            k = min(len(floors), max(0, math.floor(row)))
            under = (WATER, WATER, *(f - 9 for f in floors[1:-1]))
            if z < HIGH + 12:  # what carries the summit, and the peaks behind it
                far = math.hypot(x, z - HIGH) - TOP
                peak = max(0.0, min(1.0, far / 14)) if z < HIGH + 2 else 0.0
                wild = noise(x + 150, z + 150, 11, 43) * 0.65 + noise(x + 190, z + 190, 5, 44) * 0.35
                h = y1 - 2 - (3 if far > 0 else 0) + round(peak * (wild * 46 - 6) * (1.15 - e) * 2.2)
                if far > 1 and z > HIGH - 4:
                    h = min(h, y1 - 8)
            else:
                h = under[min(k, len(under) - 1)] - (round(2 * noise(x + 30, z + 30, 6, 45)) if k > 1 else 0)
            out = max(0, abs(x) - 48)  # beside the rows the mountain goes its own way
            if out and k > 1:
                h += round(min(1, out / 8) * (noise(x + 70, z + 70, 9, 46) - 0.35) * 16)
            height[x, z] = max(WATER, h)
    falls = [(-9, 3), (11, 2), (27, 3), (-29, 2)]

    def dress(x, y, z, h):
        lake = h == WATER
        icy = any(abs(x + round(2 * noise(z + 40, y + 40, 6, 47)) - c) <= w for c, w in falls)
        if lake and y >= WATER - 1:
            return (
                "snow_block"
                if noise(x + 20, z + 20, 5, 48) > 0.62
                else "packed_ice"
                if hsh(x, z, 49) < 0.8
                else "blue_ice"
            )
        if y == h:
            return "snow_block"
        if icy and y > WATER and z > HIGH:
            return (
                "sea_lantern"
                if hsh(x, y * 31 + z, 50) < 0.025
                else "blue_ice"
                if (x + y // 3) % 3 == 0
                else "packed_ice"
            )
        if y == h - 1:
            return "snow_block" if hsh(x, z, 51) < 0.6 else "calcite"
        return pick(
            noise(x + y + 200, z - y + 200, 5, 52) * 0.6 + hsh(x + y * 3, z - y, 53) * 0.4,
            ("deepslate", 0.32),
            ("tuff", 0.2),
            ("stone", 0.22),
            ("andesite", 0.18),
            ("calcite", 0.08),
        )

    def low(x, z):
        t = 1 - shape[x, z]
        return WATER - 3 - int(26 * t**0.6 * (0.5 + 0.7 * noise(x + 90, z + 90, 8, 54)))

    B.update(hollow(height, low, dress))
    return height


def temple(B, y, cz, front):
    """The summit of the cliff: a shrine open to the south around a great bell."""
    for x in range(-TOP - 1, TOP + 2):
        for z in range(-TOP - 1, TOP + 2):
            d = math.hypot(x, z)
            if d <= TOP + 0.4:
                B[x, y, z + cz] = (
                    "polished_andesite"
                    if d > TOP - 1 or (abs(x) < 2 and z > 0)
                    else "snow_block"
                    if noise(x + 50, z + 50, 4, 55) > 0.4
                    else "smooth_stone"
                )
                B[x, y - 1, z + cz] = "stone"
    d = Draw(0, cz - 3)
    for a in (-5, -2, 2, 5):
        for b in (-5, 5):
            for k in range(1, 7):
                d.p(a, y + k, b, RED)
                d.p(b, y + k, a, RED)
    for a in range(-5, 6):
        for b in range(-5, 6):
            d.p(a, y, b, "dark_oak_planks" if (a + b) % 2 else "spruce_planks")
            d.p(a, y + 7, b, "dark_oak_planks")
    for x, z in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
        d.p(x, y + 7, z, "ochre_froglight")
    roof(d, 8, 0, y + 7, (0, 0, 1, 2, 3, 5, 7, 9, 11))
    for k in range(3, 7):  # the bell
        r = 1 if k < 6 else 0
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                if (a, b) != (0, 0) or k > 4:
                    d.p(a, y + k, b, "gold_block" if k == 3 else "waxed_cut_copper")
    B.update(d.B)
    for a in range(0, 360, 6):
        t = math.radians(a)
        x, z = round(TOP * math.sin(t)), round(TOP * math.cos(t))
        if math.dist((x, z + cz), front) > 7 and (x, y, z + cz) in B:
            B.setdefault((x, y + 1, z + cz), "stone_brick_wall" if a % 30 == 0 else "spruce_fence")
            if a % 30 == 0:
                B[x, y + 2, z + cz] = "lantern"


WHITE = {
    "moss_block": "snow_block",
    "grass_block": "snow_block",
    "dirt": "calcite",
    "mossy_cobblestone": "andesite",
    "pink_stained_glass": "light_blue_stained_glass",
}


def snowy(B):
    """Snow on the roofs."""
    for (x, y, z), b in list(B.items()):
        if b.startswith("deepslate_tiles") and (x, y + 1, z) not in B and hsh(x, z, 56) < 0.8:
            B[x, y, z] = "snow_block"


def falaise():
    way = Zigzag()
    ground = [(x, z + HIGH) for x, z in round_cells(0, 0, TOP)]
    path, checks, _ = course(way, ground)
    floors = [min(p[2].y for p in path if p[0] == s) - 1 for s in range(len(way.sections))]
    y1 = path[-1][2].y + 1
    end = path[-1][1]
    B = {}
    height = cliff(B, floors, y1)
    temple(B, y1, HIGH, end)
    stages = [p for p in path[1:] if not p[3]]
    for k, (_, (x, z), stop, _) in enumerate(stages):
        island(B, x, stop.y, z, 5)
        side = 1 if x > 0 else -1
        island(B, x + 8 * side, stop.y, z, 3)
        fir(B, x + 9 * side, stop.y, z, 11, k)
        fir(B, x + 6 * side, stop.y, z - 3, 7, k + 9)
        for a, b in ((4, 3), (4, -3)):
            B[x + a * side, stop.y + 1, z + b] = "stone_brick_wall"
            B[x + a * side, stop.y + 2, z + b] = "lantern"
    lots = sorted(height, key=lambda c: hsh(c[0], c[1], 57))
    taken = [(x, z) for _, (x, z), _, _ in stages] + [(0, HIGH)]
    trees = huts = 0
    for x, z in lots:
        h = height[x, z]
        flat = all(abs(height.get((x + a, z + b), 0) - h) < 2 for a in (-2, 0, 2) for b in (-2, 0, 2))
        clear = all(math.dist((x, z), t) > (TOP + 4 if t == (0, HIGH) else 7) for t in taken)
        if not flat or not clear or h <= WATER + 1:
            continue
        inside = abs(x) < 32 and z > HIGH + 8
        row = max(1, math.floor((33 + ROWS / 2 - z) / ROWS))
        if inside and row == 3 and huts < 4:
            h = min(height[x + a, z + b] for a in range(-2, 3) for b in range(-2, 3))
            hut(B, x, h, z, huts)
            huts += 1
            taken += [(x, z)] * 1
        elif inside:
            room = floors[min(row, len(floors)) - 1] - 2 - h  # its top stays under the fall
            if room >= 5 and hsh(x, z, 58) < 0.5:
                fir(B, x, h, z, min(room, 8), trees)
                taken.append((x, z))
                trees += 1
        elif trees < 90:
            fir(B, x, h, z, 6 + int(8 * hsh(x, z, 59)), trees)
            taken.append((x, z))
            trees += 1
    for k, (x, z) in enumerate(((-14, 40), (6, 41), (-40, 30), (44, 22), (-48, 12), (18, 24), (-6, 24))):
        if height.get((x, z)) == WATER:  # lanterns and rocks on the lake
            rock(B, x, WATER + 1, z, 1, k)
            B[x + 3, WATER + 1, z] = "stone_brick_wall"
            B[x + 3, WATER + 2, z] = "lantern"
    lay(B, path, lambda x, z: math.hypot(x, z - HIGH) > TOP + 0.5)
    for k, (_, (x, z), stop, _) in enumerate(stages):
        gate(B, x, stop.y, z, 4, 8, 1)
    start(B, SIDE)
    lodge(B)
    gate(B, end[0], y1, HIGH + round(math.sqrt(TOP**2 - end[0] ** 2)) - 2, 3, 9, 0)
    repaint(B, WHITE)
    snowy(B)
    return dict(
        B=B, way=way, path=path, checks=checks, y1=y1, ground=ground,
        finish=(0, y1 + 1, HIGH, TOP + 2), shutter=doors(SIDE), first=(SIDE, 0, 1),
    )  # fmt: skip


# The giant skeleton ----------------------------------------------------------------------------------------


def cursed(kind, i, n, size):
    B = {}
    long = [(0, 0), (1, 0), (-1, 0)] if n % 2 == 0 else [(0, 0), (0, 1), (0, -1)]
    square = [(0, 0), (1, 0), (0, 1), (1, 1)]
    cells = [(0, 0)] if size in ("one", "thin") else square if i % 2 else long
    post = size == "thin"
    axis = "x" if n % 2 == 0 else "z"
    top, fence, under = {
        "grave": ("polished_blackstone" if i % 3 else "mossy_stone_bricks", "nether_brick_fence", "blackstone"),
        "tomb": ("polished_deepslate" if i % 2 else "mossy_stone_bricks", "nether_brick_fence", "deepslate_bricks"),
        "dead": (f"stripped_pale_oak_log[axis={axis}]", "pale_oak_fence", "pale_oak_wood"),
        "bone": (f"bone_block[axis={axis}]", "pale_oak_fence", "bone_block"),
        "soul": ("gilded_blackstone" if i % 3 == 0 else "polished_blackstone_bricks", "nether_brick_fence", "blackstone"),
        "blood": ("crimson_planks" if i % 2 else "red_nether_bricks", "crimson_fence", "nether_wart_block"),
        "moon": (("red_nether_bricks", "bone_block", "crimson_planks", "polished_blackstone_bricks")[i % 4], "crimson_fence", "blackstone"),
    }[kind]  # fmt: skip
    for x, z in cells:
        B[x, 0, z] = fence if post else top
        B[x, -1, z] = under
    if kind in ("grave", "tomb"):
        for k in range(2, 10 if kind == "grave" else 6):
            B[0, -k, 0] = "cobbled_deepslate_wall" if k % 4 == 3 else "blackstone"
    elif kind == "dead":
        for x, z in cells:
            B[x, -2, z] = "pale_hanging_moss[tip=true]"
        B[0, -2, 0] = "pale_oak_wood"
        B[0, -3, 0] = "soul_lantern[hanging=true]"
    elif kind == "bone":
        for k in range(2, 7):  # a rib, hanging
            B[0, -k, 0] = "bone_block" if k < 6 else "pale_oak_fence"
    elif kind == "soul":
        B[0, -2, 0] = "iron_chain"
        B[0, -3, 0] = "soul_lantern[hanging=true]"
    else:
        B[0, -2, 0] = "nether_wart_block" if kind == "blood" else "iron_chain"
        B[0, -3, 0] = "nether_wart_block" if kind == "blood" else "soul_lantern[hanging=true]"
    return B, cells


ASIDE = (39, -16)  # where the pavilion of the skeleton stands, from the usual place


class Coil(Spiral):
    """The spiral of the first course, tighter and turning the other way."""

    sections = [
        ("Le marais noir", "grave", 0.74, 0.35, 0.0),
        ("Les tombes", "tomb", 0.80, 0.45, 0.15),
        ("Les arbres morts", "dead", 0.83, 0.50, 0.0),
        ("Les côtes", "bone", 0.85, 0.50, 0.15),
        ("Les âmes", "soul", 0.87, 0.55, 0.0),
        ("Le sang", "blood", 0.88, 0.60, 0.2),
        ("La lune rouge", "moon", 0.89, 0.65, 0.2),
    ]
    start = ((-5, 30), [(x, z) for x in range(-10, 1) for z in range(26, 35)])
    pad = staticmethod(cursed)
    radius = 30
    inner = 13
    seed = 3000
    seeds = (0, 2, 4, 6, 0, 1, 80)
    rise = 0.88
    ease = 0.9
    veer = 3
    strict = True
    far = 100

    def ahead(self, s):
        x, z = super().ahead(s)
        return -x, z

    def heading(self, phi):
        x, z = super().heading(phi)
        return -x, z

    def at(self, s, phi, side):
        x, z = super().at(s, phi, side)
        return -x, z

    def stages(self, s):
        return ((-x, z) for x, z in super().stages(s))


def bone(x, y, z):
    return pick(
        noise(x + y + 100, z - y + 100, 4, 61) * 0.5 + hsh(x + y * 5, z - y, 62) * 0.5,
        ("calcite", 0.25),
        ("bone_block", 0.6),
        ("diorite", 0.15),
    )


def limb(B, points, r0, r1, inside=None):
    """A bone along ``points``, thick at its ends."""
    n = sum(max(1, round(math.dist(a, b) * 2)) for a, b in zip(points, points[1:], strict=False))
    k = 0
    for a, b in zip(points, points[1:], strict=False):
        steps = max(1, round(math.dist(a, b) * 2))
        for i in range(steps + 1):
            t = i / steps
            p = [a[j] + (b[j] - a[j]) * t for j in range(3)]
            r = r0 + (r1 - r0) * (k + i) / n
            q = math.ceil(r)
            for u in range(-q, q + 1):
                for v in range(-q, q + 1):
                    for w in range(-q, q + 1):
                        if u * u + v * v + w * w <= r * r + 0.3:
                            c = (round(p[0]) + u, round(p[1]) + v, round(p[2]) + w)
                            if inside is None or inside(*c):
                                B[c] = bone(*c)
        k += steps


def skull(B, y1):
    """An open skull whose flat top is the summit; it looks to +z, its jaw hanging."""
    outline = [13.4] * 7 + [14.6, 15.2, 15.4, 15.4, 15.2, 14.8, 14.2, 13.4, 12.4, 11.2, 10.2, 9.6, 9.2]
    for d in range(1, 29):  # how far under the summit
        for x in range(-16, 17):
            for z in range(-16, 17):
                y, side = y1 - d, abs(x)
                here = (x, y, z)
                if d < 20:
                    wide = outline[d]
                    deep = 13.4 if z > 0 and d > 13 else outline[d]
                    e = math.hypot(x / wide, z / deep)
                    if e > 1:
                        continue
                    inner = math.hypot(x / (wide - 3), z / (deep - 3)) < 1 and 2 < d < 18
                    slant = d + (side - 6) * 0.45  # angry eyes
                    eye = z > 0 and math.hypot((side - 6) / 4.3, (slant - 10.5) / 3.4) < 1
                    nose = z > 5 and 13 <= d <= 16 and side <= (d - 12) * 0.55 and side > 0.3 * (d < 16)
                    temple = side > 12 and 9 < d < 14 and z > 1
                    if temple:
                        continue
                    if eye or nose:
                        if e < 0.62:
                            pupil = eye and math.hypot(side - 6, d - 10.5) < 1.7
                            B[here] = (
                                ("shroomlight" if e < 0.55 else "red_stained_glass")
                                if pupil
                                else "black_concrete"
                            )
                        continue
                    if inner:
                        continue
                    if d > 17 and z > 2 and side < 9:  # the upper teeth
                        B[here] = "smooth_quartz" if x % 3 else "black_concrete"
                    else:
                        B[here] = bone(*here)
                else:  # the lower jaw, held by its two ends
                    bow = math.hypot(x / 10, (z + 1) / 13.5)
                    arch = z > 1 and 0.72 < bow <= 1
                    if 23 <= d <= 27 and arch and bow <= 1 - 0.05 * (d - 23):
                        B[here] = ("smooth_quartz" if x % 3 else "black_concrete") if d == 23 else bone(*here)
                    elif d < 27 and 7 < side <= 9 and -3 < z <= 2:
                        B[here] = bone(*here)
    for x in range(-7, 8):  # what is behind the teeth
        for d in range(19, 27):
            B.setdefault((x, y1 - d, 1), "nether_wart_block" if hsh(x, d, 64) < 0.4 else "black_concrete")


def skeleton(B, y1):
    """Gashadokuro, up to the waist in the pond, turned towards the pavilion; behind it, a red moon."""
    S = {}
    skull(S, y1)
    moon(S, y1 + 2)
    neck = y1 - 21
    for y in range(WATER - 1, neck + 1):  # the spine
        r = 3.2 if y % 4 < 2 else 2.0
        for x in range(-4, 5):
            for z in range(-7, 3):
                if math.hypot(x, z + 3) <= r:
                    S[x, y, z] = bone(x, y, z)
        if y % 4 == 0:
            for k in range(3, 6):
                S[0, y, -3 - k] = bone(0, y, k)
    dry = lambda x, y, z: math.hypot(x, z) < 23
    top = y1 - 31
    for k in range(5):  # the ribs, opening downwards
        y, wide = top - 4 * k, (14, 17, 18, 17, 14)[k]
        if y < WATER + 2:
            break
        for s in (-1, 1):
            arc = [
                (s * wide * math.sin(t), y - 5 * (t / math.pi) ** 1.5, -3 - 9 * math.cos(t) * (1 if t < 1.6 else 1.25))
                for t in (i * (2.65 - 0.14 * k) / 14 for i in range(15))
            ]  # fmt: skip
            limb(S, arc, 1.2, 0.8, dry)
    for a in range(-4, 5):  # the heart still beats
        for b in range(-4, 5):
            for c in range(-4, 5):
                r = math.hypot(a, b, c)
                if r <= 3.4:
                    S[a, top - 6 + b, 3 + c] = (
                        "shroomlight"
                        if r < 2.3
                        else "red_stained_glass"
                        if hsh(a * 7 + b, c, 65) < 0.45
                        else "nether_wart_block"
                    )
    for s in (-1, 1):  # shoulders, arms into the pond, hands out of it
        limb(S, [(s * 3, top + 2, -2), (s * 12, top + 4, 0), (s * 19, top + 2, -3)], 1.6, 2.2, dry)
        limb(S, [(s * 19, top + 2, -3), (s * 21, (top + WATER) // 2, -6), (s * 18, WATER, 5)], 2.0, 1.5, dry)
        hand(S, s * 25, 37, s)
    half = math.sqrt(0.5)
    for x in range(-62, 63):
        for z in range(-62, 63):
            # an eighth of a turn: the front looks to +x and +z
            c = round((x - z) * half), round((x + z) * half)
            for y in range(WATER - 2, y1 + 22):
                b = S.get((c[0], y, c[1]))
                if b:
                    B[x, y, z] = b


def hand(B, x, z, s):
    """A hand as tall as a house, reaching out of the water, a lantern hanging from a finger."""
    limb(B, [(x, WATER - 1, z), (x + s, WATER + 6, z - 1)], 1.8, 1.6)
    palm = (x + s, WATER + 8, z - 1)
    for a in range(-3, 4):
        for k in range(0, 5):
            for c in (0, 1):
                p = (palm[0] + a, palm[1] + k, palm[2] - c)
                if abs(a) < 3 or k > 1:
                    B[p] = bone(*p)
    for i, a in enumerate((-3, -1, 1, 3)):
        long = (7, 9, 10, 8)[i]
        base = (palm[0] + a, palm[1] + 4, palm[2])
        limb(B, [base, (base[0] + a * 0.4, base[1] + long * 0.6, base[2] - 1), (base[0] + a * 0.5, base[1] + long, base[2] - 5)], 0.8, 0.5)  # fmt: skip
    limb(B, [(palm[0] - s * 3, palm[1], palm[2]), (palm[0] - s * 6, palm[1] + 4, palm[2] - 3)], 0.9, 0.6)
    tip = (palm[0], palm[1] + 14, palm[2] - 5)
    limb(B, [(palm[0], palm[1] + 14, palm[2] - 5), (palm[0] + 1, palm[1] + 13, palm[2] - 4)], 0.5, 0.5)
    for k in (1, 2):
        B[tip[0], tip[1] - k, tip[2]] = "iron_chain"
    B[tip[0], tip[1] - 3, tip[2]] = "soul_lantern[hanging=true]"


def dead(B, x, y, z, h, s=0):
    """A tree that died long ago."""
    rnd = random.Random(x * 91 + z * 17 + s)
    wood = "pale_oak_wood"
    px, pz = float(x), float(z)
    lean = rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25)
    for k in range(1, h + 1):
        B[round(px), y + k, round(pz)] = wood
        if k < 3:
            B[round(px) + 1, y + k, round(pz)] = wood
        px, pz = px + lean[0], pz + lean[1]
        if k > h * 0.4 and rnd.random() < 0.6:
            t, long = rnd.uniform(0, math.tau), rnd.randint(2, 4)
            for i in range(1, long + 1):
                c = (round(px + math.cos(t) * i), y + k + i // 2, round(pz + math.sin(t) * i))
                B.setdefault(c, wood)
            if rnd.random() < 0.6:
                B.setdefault((c[0], c[1] - 1, c[2]), rnd.choice(("pale_hanging_moss[tip=true]", "cobweb")))


def tomb(B, x, y, z, s):
    """A grave on the shore."""
    q = hsh(x, z, 66)
    B[x, y + 1, z] = "polished_blackstone_wall" if q < 0.4 else "mossy_stone_bricks"
    if q < 0.7:
        B[x, y + 2, z] = "polished_blackstone_wall" if q < 0.4 else "stone_brick_wall"
    if q < 0.25:
        B[x, y + 3, z] = "soul_lantern"
    B[x, y, z + 1] = "podzol"
    B.setdefault((x, y + 1, z + 1), "red_tulip" if s % 2 else "poppy")


def marsh(B):
    """The black pond, its shore of graves and dead trees, and the rock under it all."""
    edge = 50
    height, shape = {}, {}
    for x in range(-edge - 4, edge + 5):
        for z in range(-edge - 4, edge + 5):
            d, a = math.hypot(x, z), math.atan2(z, x)
            lim = edge + 4 * noise(math.cos(a) * 20 + 60, math.sin(a) * 20 + 60, 5, 67)
            if d > lim:
                continue
            shape[x, z] = d / lim
            shore = d > 43 + 5 * noise(x + 80, z + 80, 7, 68) or (
                d > 36 and noise(x + 30, z + 30, 6, 69) > 0.72
            )
            height[x, z] = WATER if shore else WATER - 2

    def dress(x, y, z, h):
        if y == h:
            if h < WATER:
                return "black_concrete" if hsh(x, z, 70) < 0.7 else "blackstone"
            return pick(noise(x + 60, z + 60, 4, 71) * 0.6 + hsh(x, z, 72) * 0.4, ("podzol", 0.42), ("soul_soil", 0.2), ("pale_moss_block", 0.38))  # fmt: skip
        return pick(noise(x + y + 99, z - y + 99, 5, 73) * 0.6 + hsh(x + y, z - y, 74) * 0.4, ("deepslate", 0.45), ("blackstone", 0.35), ("tuff", 0.2))  # fmt: skip

    def low(x, z):
        t = 1 - shape[x, z]
        return WATER - 5 - int(24 * t**0.6 * (0.5 + 0.7 * noise(x + 90, z + 90, 8, 75)))

    B.update(hollow(height, low, dress))
    for (x, z), h in height.items():
        if h < WATER:
            B[x, WATER - 1, z] = B[x, WATER, z] = "water"
    dry = [c for c, h in height.items() if h == WATER and shape[c] < 0.95]
    taken = [(43, 9), (9, 43)]
    for k, (x, z) in enumerate(sorted(dry, key=lambda c: hsh(c[0], c[1], 76))):
        q = hsh(x, z, 77)
        if q < 0.16 and all(math.dist((x, z), t) > 7 for t in taken) and math.hypot(x, z) > 41:
            dead(B, x, WATER, z, 7 + int(q * 50), k)
            taken.append((x, z))
        elif q < 0.3 and all(math.dist((x, z), t) > 2.5 for t in taken):
            tomb(B, x, WATER, z, k)
            taken.append((x, z))
        elif q < 0.5 and (x, WATER + 1, z) not in B:
            B[x, WATER + 1, z] = pick(hsh(x, z, 78), ("poppy", 0.45), ("red_tulip", 0.3), ("dead_bush", 0.25))
            if B[x, WATER + 1, z] == "dead_bush" or B[x, WATER, z] == "pale_moss_block":
                pass
            elif B[x, WATER, z] == "soul_soil":
                B[x, WATER, z] = "podzol"


def moon(B, y):
    """A red moon behind the skull, lit from the front."""
    cz, r = -60, 17
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            d = math.hypot(a, b)
            if d <= r + 0.3:
                spot = noise(a + 60, b + 60, 5, 79)
                B[a, y + b, cz] = (
                    "red_concrete" if spot < 0.55 else "red_terracotta" if spot < 0.7 else "nether_wart_block"
                )
                if (a + b) % 4 == 0 and a % 4 == 0:
                    B[a, y + b, cz + 1] = "light[level=15]"


BLACK = {
    "lantern": "soul_lantern",
    "cherry_planks": "dark_oak_planks",
    "bamboo_mosaic": "crimson_planks",
    "pink_stained_glass": "red_stained_glass",
    "moss_block": "pale_moss_block",
    "grass_block": "podzol",
    "dirt": "coarse_dirt",
    "ochre_froglight": "shroomlight",
}


def gashadokuro():
    way = Coil()
    ground = round_cells(0, 0, TOP)
    path, checks, phi = course(way, ground)
    y1 = path[-1][2].y + 1
    end = path[-1][1]
    B = {}
    marsh(B)
    skeleton(B, y1)
    for x, z in ground:  # the top of the skull, cracked, with candles
        d = math.hypot(x, z)
        B[x, y1, z] = (
            "bone_block"
            if d > 11
            else "calcite"
            if noise(x + 50, z + 50, 4, 80) > 0.55
            else "bone_block"
            if hsh(x, z, 81) < 0.7
            else "diorite"
        )
    hall = Draw(0, 0)  # a ruined shrine: posts, beams and half a roof
    for a, b, h in ((-4, -4, 6), (4, -4, 6), (-4, 4, 4), (4, 4, 6)):
        for k in range(1, h + 1):
            hall.p(a, y1 + k, b, "stripped_crimson_hyphae")
    roof(hall, 6, 0, y1 + 6, (0, 0, 1, 2, 4, 6, 8))
    for (x, y, z), _ in list(hall.B.items()):
        if y > y1 + 5 and (noise(x + 40, z + 40, 4, 82) > 0.58 or (x < -1 and z > 0)):
            del hall.B[x, y, z]
    B.update(hall.B)
    for k, (x, z) in enumerate(((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1))):
        B[x, y1 + 1, z] = "red_candle[candles=4,lit=true]" if k else "polished_blackstone"
    B[0, y1 + 2, 0] = "wither_skeleton_skull[rotation=0]"
    for a in range(0, 360, 6):
        t = math.radians(a)
        x, z = round(TOP * math.sin(t)), round(TOP * math.cos(t))
        if math.dist((x, z), end) > 8 and (x, y1, z) in B:
            B.setdefault((x, y1 + 1, z), "polished_blackstone_wall" if a % 30 == 0 else "nether_brick_fence")
            if a % 30 == 0:
                B[x, y1 + 2, z] = "soul_lantern"
    stages = [p for p in path[1:] if not p[3]]
    for k, (_, (x, z), stop, _) in enumerate(stages):
        island(B, x, stop.y, z, 5)
        d = math.hypot(x, z)
        tx, tz = round(x * (1 + 8 / d)), round(z * (1 + 8 / d))
        island(B, tx, stop.y, tz, 3)
        dead(B, tx, stop.y, tz, 9, k)
        ex, ez = round(x * (1 + 4 / d)), round(z * (1 + 4 / d))
        B[ex, stop.y + 1, ez] = "polished_blackstone_wall"
        B[ex, stop.y + 2, ez] = "soul_lantern"
    lay(B, path, lambda x, z: math.hypot(x, z) > TOP + 0.5, 7)
    for k, (_, (x, z), stop, _) in enumerate(stages):
        gate(B, x, stop.y, z, 4, 8, k % 2)
    start(B, 0, -3, True)
    T = {}
    lodge(T)
    for (x, y, z), b in T.items():  # beside the axes, where the stages would hide the skull
        B[x + ASIDE[0], y, z + ASIDE[1]] = b
    n = quarter(phi + math.pi / 2)
    out = (math.sin(phi), math.cos(phi))
    gate(B, round(out[0] * 10) if n else end[0], y1, end[1] if n else round(out[1] * 10), 3, 9, n)
    repaint(B, BLACK)
    return dict(
        B=B, way=way, path=path, checks=checks, y1=y1, ground=ground,
        finish=(0, y1 + 1, 0, TOP + 2), shutter=doors(0, -3, True), first=(0, -3, -1), aside=ASIDE,
    )  # fmt: skip


def parcours(g):
    """The blocks; fills ``g`` with what the rules need."""
    r = (falaise if g["level"] == 2 else gashadokuro)()
    B, path, y1, cx = r["B"], r["path"], r["y1"], g["x"]
    LAST[:] = path
    end = Stop([(x, z) for x, z in r["ground"] if (x, y1 + 1, z) not in B], y1)
    hardest = check(B, path, end)
    assert not skips(path, end), skips(path, end)
    assert max(p[2].floor for p in path) < y1
    rules(g, r["way"], path, r["checks"])
    ways = cheats(B, path, [c[4] for c in g["checks"]])
    assert not ways, ways[:5]
    x, y, z, radius = r["finish"]
    g["finish"] = (cx + x, y, z, radius)
    g["shutter"] = tuple(v + cx * (i in (0, 3)) for i, v in enumerate(r["shutter"]))
    dx, dz = r.get("aside", (0, 0))
    g["wait"] = (cx + WAIT[0] + dx, WAIT[1], WAIT[2] + dz)
    dx, dz, s = r["first"]
    g["starts"] = [
        (cx + dx + s * x, Y0 + 1, z + dz, 90 * s) for z in (30, 32, 34, 36) for x in (2, 4, 6, 8, 9)
    ]
    if s < 0:  # it leaves the other way: its sign is behind the gate too
        _, y, z1, x2, _, z2 = g["shutter"]
        g["sign"] = (x2 + 2.5, y + 3.2, (z1 + z2 + 1) / 2)
    x, z = g["wait"][0] - cx, g["wait"][2]
    g["look"] = (round(math.degrees(math.atan2(x, -z))), 0)  # from the pavilion to the middle
    print(
        f"jump {g['level']}: {len(path) - 1} pads, {sum(p[2].thin for p in path)} posts, {y1 - Y0} up, "
        f"hardest {hardest:.0%}"
    )
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


if __name__ == "__main__":
    for level in (2, 3):
        parcours(dict(x=0, level=level))
