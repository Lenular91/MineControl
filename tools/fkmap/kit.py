"""What all the gardens share: materials for both versions, lanterns, torii, roofs, bridges, winding ways.

Nothing here may give an advantage: no gold, iron, diamond, lapis, emerald or redstone block, no
bookshelf, no obsidian. A golden ornament is made of yellow terracotta.
"""

import itertools
import math

from grid import HALF
from scene import hsh

AIR2 = ("air", "air")


class Mat:
    """A building material: its full block, its stairs and slabs, each with its 1.8 counterpart."""

    def __init__(self, new, old, family=None, old_family=None):
        self.full = (new, old)
        self.family, self.old = family, old_family

    def stairs(self, facing, top=False):
        tail = f"_stairs[facing={facing},half={'top' if top else 'bottom'}]"
        return self.family + tail, self.old + tail

    def slab(self, top=False):
        tail = f"_slab[type={'top' if top else 'bottom'}]"
        return self.family + tail, self.old + tail


def wood(new, old=None):
    old = old or new
    return Mat(new + "_planks", old + "_planks", new, old)


TILE = Mat("deepslate_tiles", "stone_bricks", "deepslate_tile", "stone_brick")
NIGHT = Mat("polished_blackstone_bricks", "nether_bricks", "polished_blackstone_brick", "nether_brick")
JADE = Mat("dark_prismarine", "stone_bricks", "dark_prismarine", "stone_brick")
BRICK = Mat("stone_bricks", "stone_bricks", "stone_brick", "stone_brick")
MOSSY = Mat("mossy_stone_bricks", "mossy_stone_bricks", "mossy_stone_brick", "stone_brick")
SAND = Mat("cut_sandstone", "cut_sandstone", "cut_sandstone", "sandstone")
RUST = Mat("polished_granite", "polished_granite", "polished_granite", "brick")
ASH = Mat("polished_andesite", "polished_andesite", "polished_andesite", "stone_brick")
COBBLE = Mat("cobblestone", "cobblestone", "cobblestone", "cobblestone")
QUARTZ = Mat("smooth_quartz", "quartz_block", "smooth_quartz", "quartz")
SPRUCE, DARK, OAK, BIRCH = wood("spruce"), wood("dark_oak"), wood("oak"), wood("birch")
JUNGLE, ACACIA = wood("jungle"), wood("acacia")

RED = ("red_concrete", "red_terracotta")
BLACK = ("polished_blackstone", "nether_bricks")
GILT = ("yellow_terracotta", "yellow_terracotta")
PLASTER = ("smooth_quartz", "quartz_block")
WHITE = ("calcite", "quartz_block")
PAPER = ("white_stained_glass_pane", "white_stained_glass_pane")
GLOW = ("lantern[hanging=false]", "glowstone")
HUNG = ("lantern[hanging=true]", "glowstone")
CHAIN = ("chain[axis=y]", "iron_bars")
TIP = ("polished_blackstone_wall", "nether_brick_fence")
CORNER = (
    "lantern[hanging=true]",
    "dark_oak_fence",
)  # under the corners of a roof: a cube of light is too heavy there
TRAP = "spruce_trapdoor", "oak_trapdoor"

TEAM = ("blue", "red", "green", "yellow", "purple")  # the camp of each garden
SIDES = ((0, -1, "north"), (1, 0, "east"), (0, 1, "south"), (-1, 0, "west"))
BACK = {"north": "south", "south": "north", "east": "west", "west": "east"}


def beam(axis="y", kind="dark_oak"):
    return f"stripped_{kind}_log[axis={axis}]", f"{kind}_log[axis={axis}]"


def log(kind="dark_oak", axis="y", old=None):
    return f"{kind}_log[axis={axis}]", f"{old or kind}_log[axis={axis}]"


def fence(kind="dark_oak", old=None):
    return kind + "_fence", (old or kind) + "_fence"


def trap(facing, half="bottom", open_=True):
    tail = f"_trapdoor[facing={facing},half={half},open={'true' if open_ else 'false'}]"
    return TRAP[0][:-9] + tail, "oak" + tail


def mix(q, *choices):
    """Choose a (new, old) pair among ((new, old), share) entries."""
    total = sum(c[1] for c in choices)
    for block, share in choices:
        q -= share / total
        if q < 0:
            return block
    return choices[-1][0]


# ------------------------------------------------------------------------------------------ lanterns
def stone_lantern(s, x, y, z, tall=1):
    """A toro on the ground y: a foot, a shaft, a light box, a hat."""
    s.put(x, y + 1, z, *ASH.full)
    for k in range(tall):
        s.put(x, y + 2 + k, z, "andesite_wall", "cobblestone_wall")
    h = y + 2 + tall
    s.put(x, h, z, "ochre_froglight", "glowstone")
    s.put(x, h + 1, z, *TILE.slab())
    for a, b, f in SIDES:
        if s.free(x + a, h, z + b):
            s.put(x + a, h, z + b, *trap(f))


def lamp_post(s, x, y, z, kind="dark_oak", h=3):
    """A plain post with its lantern, for paths and caves."""
    for k in range(1, h + 1):
        s.put(x, y + k, z, *fence(kind))
    s.put(x, y + h + 1, z, *GLOW)


# --------------------------------------------------------------------------------------------- torii
def torii(f, w, h, thick=0, red=RED, lamps=True, b=0):
    """A gate across the way: posts at a = -w and w, feet at height 1, a beam that rises at its ends."""
    span = range(-thick, thick + 1)
    for side in (-1, 1):
        for i in span:
            for j in span:
                a = side * w + i
                f.put(a, 1, b + j, *BLACK)
                f.put(a, 2, b + j, *BLACK)
                for k in range(3, h):
                    f.put(a, k, b + j, *red)
        if not thick:
            for j, face in ((1, "north"), (-1, "south")):
                f.put(side * w, 1, b + j, *NIGHT.stairs(face))
    for j in span:
        for a in range(-w - 1 - thick, w + 2 + thick):  # the tie beam
            for k in range(thick + 1):
                f.put(a, h - 3 - thick + k, b + j, *red)
        for a in range(-w - 3 - 2 * thick, w + 4 + 2 * thick):  # the lintel and its tiles
            gain = max(0, abs(a) - (w - 1))  # half blocks gained towards the ends
            up = gain // 3
            for k in range(thick + 1):
                f.put(a, h + up + k, b + j, *red)
            top = h + up + thick + 1
            f.put(a, top, b + j, *(TILE.full if gain % 3 == 2 or gain and thick else TILE.slab()))
    for k in range(h - 2, h):
        f.put(0, k, b, *BLACK)
    if lamps:
        for a in (-w + 1 + thick, w - 1 - thick):
            f.put(a, h - 4 - thick, b, *HUNG)


# --------------------------------------------------------------------------------------------- roofs
def tiled(f, a, b, half, k, tile, edge=None):
    """One column of a roof whose top is ``half`` half blocks high; k: rings from the edge."""
    if half % 2:
        y = (half - 1) // 2
        f.put(a, y, b, *tile.slab())
        f.put(a, y - 1, b, *(tile.full if k else edge or DARK.slab(True)))
        return y - 1
    y = half // 2 - 1
    f.put(a, y, b, *tile.full)
    return y


def hipped(
    f, ra, rb, base, rise, tile=TILE, inner=(0, 0), horns=True, lamps=True, ridge=BLACK, under=(DARK, SPRUCE)
):
    """A curved roof over a rectangle, its corners lifted. ``rise``: half blocks of each ring from the edge."""
    for a in range(-ra, ra + 1):
        for b in range(-rb, rb + 1):
            if abs(a) < inner[0] and abs(b) < inner[1]:
                continue
            p, q = ra - abs(a), rb - abs(b)
            k, corner = min(p, q), abs(p - q)
            lift = max(0, (4 - corner) * (1 - k / 5)) if k < 5 else 0
            half = base * 2 + 2 + rise[min(k, len(rise) - 1)] + round(lift)
            y = tiled(f, a, b, half, k, tile, under[0].slab(True))
            if k:
                f.put(a, y - 1, b, *under[0 if (a if q == k else b) % 2 else 1].full)
            if corner == 0 and k < len(rise) - 1:
                f.put(a, (half + 1) // 2 - half % 2, b, *(NIGHT.slab() if half % 2 == 0 else ridge))
    if not horns:
        return
    for a in (-ra, ra):
        for b in (-rb, rb):
            ys = [h for h in range(base - 1, base + 9) if f.get(a, h, b)]
            f.put(a, max(ys), b, *ridge)
            if min(ra, rb) > 6:
                f.put(a, max(ys) + 1, b, *TIP)
            if lamps:
                f.put(a, min(ys) - 1, b, *CORNER)


def gabled(f, ra, rb, base, rise, tile=TILE, wall=PLASTER, skirt=0, ridge=BLACK, end=None):
    """A curved roof with its ridge along b. With a skirt, a hip runs around below the gables.

    Returns the height of the ridge."""
    for a in range(-ra, ra + 1):
        for b in range(-rb, rb + 1):
            p, q = ra - abs(a), rb - abs(b)
            low = q < skirt
            k = min(p, q) if low else p
            m, corner = min(p, q), abs(p - q)
            lift = max(0, (4 - corner) * (1 - m / 5)) if m < 5 and low else 0
            half = base * 2 + 2 + rise[min(k, len(rise) - 1)] + round(lift)
            y = tiled(f, a, b, half, k, tile)
            if k:
                f.put(a, y - 1, b, *(DARK.full if (a if q == k else b) % 2 else SPRUCE.full))
            if corner == 0 and low:
                f.put(a, (half + 1) // 2 - half % 2, b, *(NIGHT.slab() if half % 2 == 0 else ridge))
            if q == skirt and p >= skirt:  # the edge of the gable, its wall one block behind
                f.put(a, y - 1, b, *(DARK.full if a else GILT))
                f.put(a, (half + 1) // 2 - half % 2, b, *(NIGHT.slab() if half % 2 == 0 else ridge))
                for h in range(base + 1 + rise[max(skirt - 1, 0)] // 2, y):
                    if p > skirt:
                        f.put(a, h, b - (1 if b > 0 else -1), *(wall if a else beam()))
    top = base + 1 + rise[min(ra, len(rise) - 1)] // 2
    for b in range(skirt - rb, rb - skirt + 1):
        f.put(0, top, b, *ridge)
    for side in (-1, 1):
        f.put(0, top + 1, side * (rb - skirt), *(end or TIP))
        if skirt:
            for a in (-ra, ra):
                b = side * rb
                ys = [h for h in range(base - 1, base + 9) if f.get(a, h, b)]
                f.put(a, max(ys), b, *ridge)
                f.put(a, min(ys) - 1, b, *CORNER)
    return top


def pavilion(
    f, r, h, tile=TILE, post=RED, floor=SPRUCE, over=2, rise=(0, 0, 1, 2, 4, 6, 8, 10, 12), step=True
):
    """An open square pavilion, its floor at height 0."""
    for a in range(-r, r + 1):
        for b in range(-r, r + 1):
            edge = max(abs(a), abs(b)) == r
            f.put(a, 0, b, *(beam("x" if abs(b) == r else "z") if edge else floor.full))
            for k in range(1, h):
                if not (abs(a) == r and abs(b) == r):
                    f.put(a, k, b, *AIR2)
    for a in (-r, r):
        for b in (-r, r):
            for k in range(1, h):
                f.put(a, k, b, *(BLACK if k == 1 else post))
    for i in range(-r, r + 1):
        for side in (-r, r):
            f.put(i, h, side, *beam("x"))
            f.put(side, h, i, *beam("z"))
    hipped(f, r + over, r + over, h, rise, tile)
    top = max(k for k in range(h, h + 14) if f.get(0, k, 0))
    f.put(0, top, 0, *BLACK)
    f.put(0, top + 1, 0, "lightning_rod[facing=up]", "nether_brick_fence")
    return top


# ------------------------------------------------------------------------------------------- bridges
def line_cells(p, q, half):
    """Columns within ``half`` of the segment p-q: (x, z, distance along, signed distance across)."""
    (x0, z0), (x1, z1) = p, q
    length = math.hypot(x1 - x0, z1 - z0)
    ux, uz = (x1 - x0) / length, (z1 - z0) / length
    m = half + 1.5
    out = []
    for x in range(math.floor(min(x0, x1) - m), math.ceil(max(x0, x1) + m) + 1):
        for z in range(math.floor(min(z0, z1) - m), math.ceil(max(z0, z1) + m) + 1):
            t = (x - x0) * ux + (z - z0) * uz
            d = -(x - x0) * uz + (z - z0) * ux
            if -0.5 <= t <= length + 0.5 and abs(d) <= half:
                out.append((x, z, t, d))
    return out, length


def red_bridge(
    s,
    p,
    q,
    y0,
    y1,
    half=2.4,
    rise=4.0,
    deck=SPRUCE,
    rail=("mangrove_fence", "acacia_fence"),
    lamps=10,
    piers=True,
):
    """An arched bridge between two points of the world; y0 and y1: height of the ground at its ends."""
    cells, length = line_cells(p, q, half)
    floor = {}
    for x, z, t, d in cells:
        k = min(1, max(0, t / length))
        e = y0 + 1 + (y1 - y0) * k + rise * math.sin(math.pi * k)
        floor[x, z] = (round(e * 2) / 2, t, d)
    edge = set()
    for (x, z), (_, t, d) in floor.items():
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                c = (x + a, z + b)
                if c not in floor and 0.6 < t < length - 0.6:
                    edge.add(c)
    for (x, z), (e, _, _) in floor.items():
        y = math.floor(e)
        for k in range(1 if e > y else 0, 5):
            s.put(x, y + k, z, *AIR2)
        if e > y:
            s.put(x, y, z, *deck.slab())
            s.put(x, y - 1, z, *deck.full)
        else:
            s.put(x, y - 1, z, *deck.full)
        if s.free(x, y - 2, z):
            s.put(x, y - 2, z, *DARK.slab(True))
    ux, uz = (q[0] - p[0]) / length, (q[1] - p[1]) / length
    posts = {}
    for x, z in edge:
        near = [floor[c] for c in ((x + a, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)) if c in floor]
        e = max(n[0] for n in near)
        t = (x - p[0]) * ux + (z - p[1]) * uz
        d = -(x - p[0]) * uz + (z - p[1]) * ux
        if t < -0.4 or t > length + 0.4:
            continue
        y = math.ceil(e)
        for k in range(1, 5):
            s.put(x, y + k, z, *AIR2)
        s.put(x, y - 1, z, *RED)
        s.put(x, y - 2, z, *RED)
        s.put(x, y, z, *rail)
        posts[x, z] = (t, d, y)
    spots = max(2, round(length / lamps))
    for i in range(spots + 1):
        want = 1.0 + (length - 2.0) * i / spots
        for side in (-1, 1):
            best = [(abs(t - want), c, y) for c, (t, d, y) in posts.items() if d * side > 0]
            if not best:
                continue
            _, (x, z), y = min(best)
            for k in range(3):
                s.put(x, y + k, z, *RED)
            s.put(x, y + 3, z, "ochre_froglight", "glowstone")
            s.put(x, y + 4, z, *TILE.slab())
            if piers:
                for k in range(3, 40):
                    if s.name(x, y - k, z).split("[")[0] not in ("air", "water", "seagrass", "lily_pad"):
                        break
                    s.put(x, y - k, z, *(RED if y - k > 63 else log("dark_oak")))
    return floor


# ----------------------------------------------------------------------------------------- winding ways
def winding(s, cx, cz, inner, outer, high, low, start, turns, deck, under, way=1, landing=0.45, thick=2, taper=0.0,
            head=5, rail=None, gaps=(), lamp=0, keep=None):  # fmt: skip
    """A ramp around a point, half a block up for each block forward.

    ``high`` and ``low``: height of the feet at both ends; ``start``: angle of the upper end (atan2(z, x));
    ``landing``: flat piece before it; ``deck``: Mat of the steps; ``under``: what carries them; ``rail``:
    fence on the inner edge, except in the ``gaps`` (pairs of angles from the start). Returns its cells."""
    total = turns * 2 * math.pi
    reach = math.ceil(outer) + 1
    cells = []
    for dx in range(-reach, reach + 1):
        for dz in range(-reach, reach + 1):
            r = math.hypot(dx, dz)
            if not inner <= r <= outer:
                continue
            first = (way * (math.atan2(dz, dx) - start)) % (2 * math.pi)
            if first > 2 * math.pi - landing:
                first -= 2 * math.pi
            while first <= total:
                e = high - (high - low) * min(1, max(0, first / total))
                cells.append((round(cx) + dx, round(cz) + dz, r, first, round(e * 2) / 2))
                first += 2 * math.pi
    s.ramps.append([(x, z, round(t * 7), e) for x, z, r, t, e in cells if inner + 1 <= r <= outer - 0.5])
    for x, z, _, _, e in cells:
        y = math.floor(e)
        for k in range(1 if e > y else 0, head):
            if not s.free(x, y + k, z) and (keep is None or not keep(x, y + k, z)):
                s.put(x, y + k, z, *AIR2)
    step = lamp / max(1e-6, inner) if lamp else 0
    for x, z, r, t, e in cells:
        y = math.floor(e)
        kerb = rail is not None and r < inner + 1.0 and t > -0.05
        depth = thick + int((r - inner) * taper)
        if e > y:
            s.put(x, y, z, *(deck.full if kerb else deck.slab()))
        s.put(x, y - 1, z, *deck.full)
        for k in range(2, depth + 1):
            if s.free(x, y - k, z):
                s.put(x, y - k, z, *(under(x, y - k, z) if callable(under) else under))
        if kerb and not any(a <= t <= b for a, b in gaps):
            s.put(x, math.ceil(e), z, *rail)
    if lamp:
        t = 0.0
        while t <= total:
            near = [c for c in cells if c[2] < inner + 1.0 and abs(c[3] - t) < 0.12]
            if near:
                x, z, _, _, e = min(near, key=lambda c: abs(c[3] - t))
                y = math.ceil(e)
                s.put(x, y, z, *(rail or fence()))
                s.put(x, y + 1, z, *(rail or fence()))
                s.put(x, y + 2, z, *GLOW)
            t += step
    return cells


def ladder(f, low, high, wall=None, wide=1, landings=9):
    """A square shaft with one straight ladder: heights of its floor and of the ground above, in the frame of f.

    The ladder hangs on the far side (b = wide + 1). A floor every ``landings`` blocks stops the falls."""
    w = wide
    side = wall or SPRUCE.full
    for h in range(low + 1, high + 4):
        for a in range(-w, w + 1):
            for b in range(-w, w + 1):
                f.put(a, h, b, *AIR2)
    for h in range(low + 1, high + 1):
        if not f.get(0, h, w + 1):
            f.put(0, h, w + 1, *side)
        f.put(0, h, w, "ladder[facing=north]")
    f.put(0, high + 1, w + 1, *side)
    f.put(0, high + 1, w, "ladder[facing=north]")
    for h in range(low + landings, high - 4, landings):
        for a in range(-w, w + 1):
            for b in range(-w, w + 1):
                if (a, b) != (0, w):
                    f.put(a, h, b, *SPRUCE.slab(True))
        f.put(w, h + 1, -w, *GLOW)


def sign(s, x, y, z, rotation, *lines, wall=None):
    """A sign on the ground (rotation 0 to 15, 0 = read from the south) or on a wall."""
    s.put(x, y, z, f"oak_wall_sign[facing={wall}]" if wall else f"oak_sign[rotation={rotation}]")
    s.tile(x, y, z, kind="sign", lines=[*lines, "", "", "", ""][:4])


def chest(s, x, y, z, facing="north", spot=None):
    """A place for a lock chest. The chest is already there, empty: the master only has to look at it."""
    s.put(x, y, z, f"chest[facing={facing}]")
    s.tile(x, y, z, kind="chest")
    if spot:
        s.spots.append((spot, int(x), int(y), int(z)))


def strongbox(f, a, h, b, spot):
    """The same inside a building, its lid towards the front."""
    chest(f.s, *f.at(a, h, b), f.turn("x[facing=north]")[9:-1], spot)


# ------------------------------------------------------------------------------------- on the ground
PATH = (
    (("dirt_path", "gravel"), 3),
    (("gravel", None), 2),
    (("coarse_dirt", None), 1.2),
    (("cobblestone", None), 0.7),
)
SOIL = ("grass_block", "dirt", "coarse_dirt", "podzol", "moss_block", "snow_block", "sand", "rooted_dirt", "mycelium", "gravel",
        "stone", "andesite", "cobblestone", "mossy_cobblestone", "tuff", "smooth_basalt")  # fmt: skip
RUBBLE = (
    (("stone", None), 2),
    (("andesite", None), 2),
    (("cobblestone", None), 2),
    (("mossy_cobblestone", None), 1.6),
    (("mossy_stone_bricks", None), 1),
)
SOFT = ("air", "water", "grass", "fern", "snow")


def level_of(g, x, z):
    return int(g.top[int(z) + HALF, int(x) + HALF])


def terrace(g, f, ra, rb, high=14, turf=("grass_block[snowy=false]", "grass_block")):
    """Level the ground under a building: what sticks out goes, what is missing is filled, water gets a foundation."""
    s = g.s
    for a in range(-ra, ra + 1):
        for b in range(-rb, rb + 1):
            x, y, z = f.at(a, 0, b)
            wet = g.land.water[z + HALF, x + HALF] or not g.land.land[z + HALF, x + HALF]
            for h in range(1, high):
                if not s.free(x, y + h, z):
                    s.put(x, y + h, z, *AIR2)
            h = y - 1
            while h > y - 16 and s.name(x, h, z).split("[")[0] in SOFT:
                s.put(x, h, z, *(BRICK.full if wet else mix(hsh(x, h, z, 13), *RUBBLE)))
                h -= 1
            s.put(x, y, z, *(BRICK.full if wet else turf))
            g.top[z + HALF, x + HALF] = y


def lane(g, points, half=1.2, kinds=PATH):
    """A path on the ground from point to point, where the soil is bare."""
    s = g.s
    for p, q in itertools.pairwise(points):
        if math.dist(p, q) < 0.5:
            continue
        for x, z, _, _ in line_cells(p, q, half)[0]:
            y = level_of(g, x, z)
            if (
                g.land.water[z + HALF, x + HALF]
                or not s.free(x, y + 1, z)
                or s.name(x, y, z).split("[")[0] not in SOIL
            ):
                continue
            s.put(x, y, z, *mix(hsh(x, z, 12), *kinds))
            g.paved[z + HALF, x + HALF] = True


def door(f, rb, out=0):
    """The point of the world in front of a building."""
    return f.at(0, 0, -rb - 2 - out)[::2]
