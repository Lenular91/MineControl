"""Broad daylight under the trees. Where Minecraft has no leaves of the right colour their crowns are made of wool,
and wool stops the sun: monsters would come out at noon. A few columns of glass let the day through, not the lamps."""

import re

import numpy as np

from blocks import parse
from check import shape
from light import both, dims
from scene import hsh

DAY = 8  # monsters appear in a weaker light
LOW, HIGH = 56, 150  # heights where trees grow
APART = 5  # two columns of glass are not closer: light loses one for each block
FEW = 500  # places against the trunks and in the hollows of the crowns, one here and there
CROWN = ("nether_wart_block", "amethyst_block", "honeycomb_block")
TINTED = re.compile(r"(.+)_(wool|terracotta|stained_glass)$")


def of_tree(state):
    """Wood, leaves, and what replaces them."""
    name = parse(state)[0]
    return name in CROWN or name.endswith(("_wood", "_leaves")) or bool(TINTED.match(name))


def glass(new, was):
    """The same leaf as glass, for both versions, or None."""
    name, tint = parse(new)[0], TINTED.match(parse(was)[0])
    if tint is None or not of_tree(new) or name.endswith("_wood"):
        return None
    clear = f"{tint[1]}_stained_glass"
    return (new if name.endswith("_leaves") else clear), clear


def gloomy(a, states, light, old):
    """Places [y][z][x] with nothing but trees above them, where a monster could appear in broad daylight."""
    block, sky = light
    soft = np.array([not any(shape(s)) and parse(s)[0] not in ("water", "lava") for s in states])
    firm = np.array([shape(s)[1] and dims(s, old) == 15 for s in states], bool)
    solid = np.array([dims(s, old) > 3 for s in states])
    other = solid & ~np.array([of_tree(s) for s in states])
    # recent versions want no light at all from the lamps, and a weak one from the sky
    dark = np.maximum(block, sky) < DAY if old else (block == 0) & (sky < DAY)
    dark[0] = dark[-1] = False
    dark[1:-1] &= soft[a[1:-1]] & soft[a[2:]] & firm[a[:-2]]
    roof, tree = np.zeros(a.shape[1:], bool), np.zeros(a.shape[1:], bool)
    for y in range(a.shape[0] - 1, -1, -1):
        dark[y] &= tree & ~roof
        roof |= other[a[y]]
        tree |= solid[a[y]]
    return dark


def openings(a, dark, clear, solid):
    """Columns to turn into glass, far from each other: (z, x, lowest dark place), the thinnest crowns first."""
    foot = np.where(dark.any(0), dark.argmax(0), 255)
    above = np.arange(a.shape[0])[:, None, None] > foot
    stop, cost = (above & (solid & ~clear)[a]).any(0), (above & (solid & clear)[a]).sum(0)
    zz, xx = np.nonzero((foot < 255) & ~stop & (cost > 0))
    chosen = {}
    for z, x in sorted(zip(zz.tolist(), xx.tolist(), strict=True), key=lambda c: (cost[c], hsh(*c, 951))):
        box = z // APART, x // APART
        near = (chosen.get((box[0] + i, box[1] + j)) for i in (-1, 0, 1) for j in (-1, 0, 1))
        if box not in chosen and all(q is None or abs(q[0] - z) + abs(q[1] - x) >= APART for q in near):
            chosen[box] = (z, x, int(foot[z, x]))
    return list(chosen.values())


def let_in(s):
    """Open the crowns until monsters find no shade there by day. Returns what is wrong with the map."""
    a = s.a[LOW:HIGH]
    for _ in range(5):
        twins = [glass(*pair) for pair in list(s.p.pairs)]
        twin = np.array([s.p(*pair) if pair else 0 for pair in twins], np.uint16)
        clear = np.concatenate([twin > 0, np.ones(len(s.p.pairs) - len(twin), bool)])
        dark, solid = np.zeros(a.shape, bool), np.zeros(len(s.p.pairs), bool)
        for old, light in enumerate(both(a, s.p.pairs)):
            states = [pair[old] for pair in s.p.pairs]
            dark |= gloomy(a, states, light, old)
            solid |= np.array([dims(state, old) > 3 for state in states])
        left, made = int(dark.sum()), openings(a, dark, clear, solid)
        print("  shade by day:", left, "places,", len(made), "columns to open", flush=True)
        if left < FEW:
            return []
        for z, x, y in made:
            column = a[y:, z, x]
            tinted = clear[column] & solid[column]
            column[tinted] = twin[column[tinted]]
    return [f"monsters would find {left} places in the shade of the trees by day"]
