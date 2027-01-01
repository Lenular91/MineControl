"""What the drawings and the rules must both know about blocks."""

import json
from pathlib import Path

# Those that fill their whole cube: what one cannot see through, and what a lantern can lean on
FULL = set(json.loads(Path(__file__).with_name("solid.json").read_text()))
WHOLE = ("cauldron", "composter")  # hollow, but nothing goes through them
TEAM_DYES = ("red", "blue", "lime", "yellow")  # of the teams that fight (regles/duels.py)
# What players place in a fight, and so what they can break. The maps never use these blocks, but for the bridge.
PLACED = [
    *(f"{dye}_{kind}" for kind in ("wool", "terracotta", "stained_glass") for dye in TEAM_DYES),
    "end_stone",
    "oak_planks",
    "obsidian",
    "ladder",
    "sandstone",
    "cut_sandstone",
    "chiseled_sandstone",
    "smooth_sandstone",
    "tnt",
]
# Blocks that a player replaces when placing another one: they are drawn again before each game
SOFT = {
    "water", "lava", "light", "short_grass", "tall_grass", "fern", "large_fern", "bush", "dead_bush",
    "short_dry_grass", "tall_dry_grass", "vine", "glow_lichen", "leaf_litter", "hanging_roots", "snow",
    "seagrass", "tall_seagrass", "fire", "soul_fire", "nether_sprouts", "warped_roots", "crimson_roots",
}  # fmt: skip
MOVED = ("_trapdoor", "candle", "_fence_gate", "decorated_pot")  # and those that a click changes


def redrawn(blocks, builds=True):
    """What is drawn again before each fight; builds: whether its players place blocks."""
    name = lambda b: b.split("[")[0]
    return {
        k: b
        for k, b in blocks.items()
        if builds and name(b) in SOFT or name(b).endswith(MOVED) or "berries=true" in b
    }
