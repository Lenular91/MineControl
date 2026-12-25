"""Last pass: what depends on the neighbours. Fences, walls and panes join, stairs turn at the corners, grass is snowy.

Minecraft 1.8 works this out by itself when it draws the world. Recent versions read it in the files."""

import numpy as np

from blocks import parse
from grid import N
from light import CLEAR
from scene import AIR

SIDES = (("north", -1, 0), ("east", 0, 1), ("south", 1, 0), ("west", 0, -1))  # name, z, x
LEFT = {"north": "west", "west": "south", "south": "east", "east": "north"}
BACK = {"north": "south", "south": "north", "east": "west", "west": "east"}
STEP = {n: (z, x) for n, z, x in SIDES}
THIN = ("melon", "pumpkin", "carved_pumpkin", "jack_o_lantern", "barrier")  # full, but nothing joins them
FULL_ANYWAY = ("snow_block", "bamboo_block", "stripped_bamboo_block", "mushroom_stem", "campfire_block")


def is_full(name):
    if name in FULL_ANYWAY:
        return True
    if name in ("air", "water", "lava", "farmland", "dirt_path") or name.endswith("leaves"):
        return False
    if name.endswith(
        (
            "_wood",
            "_log",
            "_planks",
            "_bricks",
            "_ore",
            "_block",
            "_wool",
            "_terracotta",
            "_concrete",
            "_glass",
            "terracotta",
        )
    ):
        return True
    return not any(k in name for k in CLEAR)


def kind(name):
    if name.endswith("_wall"):
        return "wall"
    if name.endswith("glass_pane") or name == "iron_bars":
        return "pane"
    if name == "nether_brick_fence":
        return "nether"
    if name.endswith("_fence"):
        return "fence"
    if name.endswith("_stairs"):
        return "stairs"
    return ""


def settle(s):
    """Sand and gravel over a void would fall at the first touch: stone takes their place."""
    p, a = s.p, s.a
    names = [(parse(new)[0], parse(old)[0]) for new, old in p.pairs]
    falls = np.array(
        [
            any(n in ("sand", "red_sand", "gravel") or n.endswith("concrete_powder") for n in pair)
            for pair in names
        ]
    )
    gravel = np.array([new == "gravel" for new, _ in names])
    hollow = np.array(
        [
            any(k in new for k in CLEAR) and not is_full(new) or new in ("air", "water", "lava")
            for new, _ in names
        ]
    )
    done = 0
    for y in range(1, a.shape[0]):
        hang = falls[a[y]] & hollow[a[y - 1]]
        if hang.any():
            a[y][hang] = np.where(gravel[a[y][hang]], p("andesite"), p("sandstone"))
            done += int(hang.sum())
    return done


def links(s):
    """Rewrite in place the numbers of the blocks that look at their neighbours."""
    p, a = s.p, s.a
    states = [parse(new) for new, _ in p.pairs]
    kinds = np.array([kind(n) for n, _ in states])
    solid = np.array([is_full(n) and n not in THIN and not n.endswith("shulker_box") for n, _ in states])
    snow = np.array([n in ("snow", "snow_block", "powder_snow") for n, _ in states])
    gate = np.array([n.endswith("_fence_gate") for n, _ in states])
    count = 0

    def around(y, z, x):
        for name, dz, dx in SIDES:
            i, j = z + dz, x + dx
            yield name, int(a[y, i, j]) if 0 <= i < N and 0 <= j < N else AIR

    def joins(me, n, side):
        if kinds[n] == "stairs":  # its back is a full face
            return states[n][1].get("facing") == BACK[side]
        if solid[n] or gate[n]:
            return True
        if me in ("fence", "nether"):
            return kinds[n] == me
        return kinds[n] in ("pane", "wall")

    # what is above decides the post of a wall
    ys, zs, xs = np.nonzero(np.isin(a, np.nonzero(np.isin(kinds, ["wall", "pane", "fence", "nether"]))[0]))
    for y, z, x in sorted(zip(ys.tolist(), zs.tolist(), xs.tolist(), strict=True), reverse=True):
        old = int(a[y, z, x])
        me = kinds[old] if old < len(kinds) else kind(parse(p.pairs[old][0])[0])
        to = {
            side: n < len(kinds) and joins(me, n, side) or n >= len(kinds) and joined(p, n, me)
            for side, n in around(y, z, x)
        }
        name = parse(p.pairs[old][0])[0]
        if me == "wall":
            up = int(a[y + 1, z, x])
            above = parse(p.pairs[up][0])
            covered = (
                up != AIR
                and is_full(above[0])
                or above[0].endswith("_slab")
                and above[1].get("type") != "top"
            )
            straight = to["north"] == to["south"] and to["east"] == to["west"] and to["north"] != to["east"]
            post = (
                not straight
                or above[0].endswith("_wall")
                and above[1].get("up", "true") == "true"
                or covered
                or kind(above[0]) != ""
                or "lantern" in above[0]
            )
            tail = ",".join(
                f"{side}={('tall' if covered else 'low') if on else 'none'}" for side, on in to.items()
            )
            state = f"{name}[{tail},up={'true' if post else 'false'}]"
        else:
            state = f"{name}[{','.join(f'{side}={str(bool(on)).lower()}' for side, on in to.items())}]"
        a[y, z, x] = p(state, p.pairs[old][1])
        count += 1

    ys, zs, xs = np.nonzero(np.isin(a, np.nonzero(kinds == "stairs")[0]))
    before = {}
    for c in zip(ys.tolist(), zs.tolist(), xs.tolist(), strict=True):
        before[c] = states[int(a[c])][1]

    def stair(y, z, x, side):
        return before.get((y, z + STEP[side][0], x + STEP[side][1]))

    for (y, z, x), q in before.items():
        f, half = q.get("facing", "north"), q.get("half", "bottom")

        def free(side, f=f, half=half, c=(y, z, x)):
            n = stair(*c, side)
            return n is None or n.get("facing", "north") != f or n.get("half", "bottom") != half

        shape = "straight"
        n = stair(y, z, x, f)
        if (
            n
            and n.get("half", "bottom") == half
            and n["facing"] not in (f, BACK[f])
            and free(BACK[n["facing"]])
        ):
            shape = "outer_left" if n["facing"] == LEFT[f] else "outer_right"
        else:
            n = stair(y, z, x, BACK[f])
            if (
                n
                and n.get("half", "bottom") == half
                and n["facing"] not in (f, BACK[f])
                and free(n["facing"])
            ):
                shape = "inner_left" if n["facing"] == LEFT[f] else "inner_right"
        if shape != "straight":
            old = int(a[y, z, x])
            name = states[old][0]
            a[y, z, x] = p(f"{name}[facing={f},half={half},shape={shape}]", p.pairs[old][1])
            count += 1

    # grass, podzol and mycelium under the snow
    snow = np.append(snow, np.zeros(len(p.pairs) - len(snow), bool))
    for i, (n, _) in enumerate(states):
        if n not in ("grass_block", "podzol", "mycelium"):
            continue
        was = p.pairs[i][1]
        white, plain = p(f"{n}[snowy=true]", was), p(f"{n}[snowy=false]", was)
        snow = np.append(snow, np.zeros(len(p.pairs) - len(snow), bool))
        for y in range(40, a.shape[0] - 1):
            here = a[y] == i
            if here.any():
                a[y][here] = np.where(snow[a[y + 1][here]], white, plain)
    return count


def joined(p, n, me):
    """The same for a block that was already rewritten."""
    k = kind(parse(p.pairs[n][0])[0])
    return k == me if me in ("fence", "nether") else k in ("pane", "wall")
