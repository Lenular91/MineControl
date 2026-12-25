"""Takes away what was left hanging in the air: pebbles of the caves, pieces of lanterns."""

import numpy as np

from grid import HALF, H, N

LIGHT = (
    "air",
    "water",
    "lava",
    "lily_pad",
    "seagrass",
    "tall_seagrass",
    "kelp",
    "kelp_plant",
)  # they hold nothing
LITTER = (
    "stone", "andesite", "diorite", "granite", "tuff", "calcite", "smooth_basalt", "blackstone", "cobblestone", "mossy_cobblestone",
    "sandstone", "dirt", "coarse_dirt", "rooted_dirt", "podzol", "grass_block", "moss_block", "packed_mud", "snow_block", "packed_ice",
    "blue_ice", "red_terracotta", "yellow_terracotta", "purple_terracotta", "pink_terracotta", "terracotta", "honeycomb_block",
    "amethyst_block", "magma_block", "sea_lantern", "shroomlight", "glowstone", "ochre_froglight", "verdant_froglight",
    "pearlescent_froglight", "lantern", "chain", "pointed_dripstone", "spruce_trapdoor", "coal_ore", "iron_ore", "gold_ore",
    "redstone_ore", "lapis_ore", "diamond_ore", "emerald_ore", "snow", "grass", "gravel", "sand", "brown_mushroom", "red_mushroom", "fern", "moss_carpet",
)  # fmt: skip


def apart(full):
    """Blocks linked to the ground by no face, as {(z, x, y): number of their group}; ``full`` is [z][x][y]."""
    start = full.copy()
    start[:, :, 1:] &= ~full[:, :, :-1]
    run = (
        np.cumsum(start.reshape(-1), dtype=np.int32).reshape(full.shape) - 1
    )  # each pile of blocks has its number
    links = []
    for p, q in ((np.s_[:-1], np.s_[1:]), (np.s_[:, :-1], np.s_[:, 1:])):
        both = full[p] & full[q]
        both[:, :, 1:] &= ~both[:, :, :-1] | start[p][:, :, 1:] | start[q][:, :, 1:]  # once for each contact
        links.append(np.stack([run[p][both], run[q][both]], 1))
    links = np.concatenate(links)
    label = np.arange(int(run[-1, -1, -1]) + 1, dtype=np.int32)
    while True:
        u, v = label[links[:, 0]], label[links[:, 1]]
        keep = u != v
        if not keep.any():
            break
        links, low, high = links[keep], np.minimum(u, v)[keep], np.maximum(u, v)[keep]
        order = np.argsort(-low, kind="stable")
        label[high[order]] = low[order]  # the smallest number wins
        while (label[label] != label).any():
            label = label[label]
    loose = full & (label[run] != 0)  # the first pile stands on the bedrock
    return dict(
        zip(
            zip(*(c.tolist() for c in np.nonzero(loose)), strict=True),
            label[run[loose]].tolist(),
            strict=True,
        )
    )


def tidy(s):
    """Removes the litter, and returns the place of whatever else touches nothing, even by a corner."""
    names = [pair[0].split("[")[0] for pair in s.p.pairs]
    full = (~np.isin(names, LIGHT)[s.a]).transpose(1, 2, 0)
    groups, cells = {}, apart(full)
    for cell, number in cells.items():
        groups.setdefault(number, []).append(cell)
    removed, near = 0, {}
    for number, group in groups.items():
        if len(group) < 250 and all(names[s.a[y, z, x]] in LITTER for z, x, y in group):
            for z, x, y in group:
                s.a[y, z, x], full[z, x, y] = 0, False
                s.tiles.pop((x - HALF, y, z - HALF), None)
            removed += len(group)
            continue
        around = {
            (z + i, x + j, y + h)
            for z, x, y in group
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            for h in (-1, 0, 1)
        }
        near[number] = {
            cells.get(c) for c in around if min(c) >= 0 and max(c[:2]) < N and c[2] < H and full[c]
        }
    held = {None}  # the ground, then what touches it by a corner, and so on
    while more := {number for number, others in near.items() if number not in held and others & held}:
        held |= more
    adrift = []
    for number in near.keys() - held:
        z, x, y = min(groups[number])
        what = sorted({names[s.a[c[2], c[0], c[1]]] for c in groups[number]})
        adrift.append(
            f"{len(groups[number])} blocks of {', '.join(what)} float at {x - HALF}, {y}, {z - HALF}"
        )
    return removed, adrift
