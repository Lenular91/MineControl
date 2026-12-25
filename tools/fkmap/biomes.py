"""One biome for each garden, for the centre with its islets, and for the sea: colour of the grass, of the water, of the sky.

Animals of the farm and monsters of the night appear in every one of them."""

import numpy as np

from grid import PHI, TURN, R, fair

KINDS = (  # recent name, number in Minecraft 1.8
    ("lukewarm_ocean", 0),
    ("cherry_grove", 1),  # plains
    (
        "meadow",
        5,
    ),  # Yuki. Not the taiga: in a flat world, recent versions find it so cold that its cascades freeze
    ("dark_forest", 29),  # Momiji
    ("jungle", 21),  # Take
    ("savanna", 35),  # Ichō
    ("flower_forest", 132),  # Fuji
)
CENTRE = 104  # the lake, its shores and the great tree
COAST = 5  # the garden goes on a little into the water


def biomes(land):
    """Number of the kind for each cell of 4 by 4 columns, as recent versions store it: [z][x]."""
    shift = 5 * fair(9, 601)
    garden = np.round((PHI + shift / np.maximum(R, 40)) / TURN).astype(int) % 5
    kind = garden + 2
    kind[CENTRE > R + shift] = 1
    kind[land.offshore > COAST] = 0
    kind[land.islet | ((land.offshore <= COAST + 8) & (R > 330) & ~land.main & near_islet(land))] = 1
    return kind[2::4, 2::4].astype(np.uint8)


def near_islet(land):
    """Columns whose nearest shore is the one of an islet."""
    ring = land.islet.copy()
    for _ in range(COAST + 8):
        ring[1:] |= ring[:-1]
        ring[:-1] |= ring[1:]
        ring[:, 1:] |= ring[:, :-1]
        ring[:, :-1] |= ring[:, 1:]
    return ring
