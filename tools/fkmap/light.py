"""The light of the finished map. Minecraft 1.8 needs it in the files; it is also used to check the caves."""

import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np

from blocks import parse

TILE = 256  # columns worked out together
FAR = 16  # light goes no further
SHINE = {
    "lantern": 15, "soul_lantern": 10, "sea_lantern": 15, "glowstone": 15, "shroomlight": 15, "lava": 15,
    "torch": 14, "wall_torch": 14, "end_rod": 14, "jack_o_lantern": 15, "ochre_froglight": 15,
    "verdant_froglight": 15, "pearlescent_froglight": 15, "campfire": 15, "nether_portal": 11, "end_portal": 15,
    "crying_obsidian": 10, "magma_block": 3, "glow_lichen": 7, "amethyst_cluster": 5, "beacon": 15,
}  # fmt: skip
CLEAR = ["air", "glass", "pane", "fence", "wall", "slab", "stairs", "carpet", "torch", "lantern", "rail", "ladder", "vine", "grass", "fern", "flower", "tulip", "orchid", "allium", "bluet", "daisy", "dandelion", "poppy", "sapling", "petals", "lichen", "cluster", "bars", "chain", "rod", "sign", "banner", "door", "trapdoor", "portal", "chest", "candle", "button", "plate", "lever", "snow", "wheat", "carrots", "potatoes", "cane", "bush", "azalea", "dripleaf", "roots", "blossom", "campfire", "pot", "cobweb", "lily_pad", "mushroom", "spawner", "enchanting_table", "cauldron", "anvil", "sunflower", "lilac", "peony", "cornflower", "valley", "kelp", "seagrass", "coral", "pickle", "bamboo", "cocoa", "farmland", "lectern", "bell", "decorated", "moss_carpet", "dirt_path", "composter", "scaffolding", "nether_wart"]  # fmt: skip


def shines(state):
    n, p = parse(state)
    if n.endswith("candle"):
        return 3 * int(p.get("candles", 1)) if p.get("lit") == "true" else 0
    if n.startswith("cave_vines"):
        return 14 if p.get("berries") == "true" else 0
    if n == "campfire" and p.get("lit") == "false":
        return 0
    return SHINE.get(n, 0)


def dims(state, old=False):
    """How much light a block takes: 0 for air, 15 for rock. In 1.8 a slab, a stair or a field stops it all."""
    n, _ = parse(state)
    if old and (n.endswith(("_slab", "_stairs")) or n == "farmland"):
        return 15
    if n in ("snow_block", "melon", "pumpkin", "bamboo_block", "mushroom_stem", "lantern_block"):
        return 15
    if n.endswith("leaves"):
        return 1
    if n in ("water", "ice"):
        return 3
    if n == "cobweb":
        return 1
    if n.endswith(("_slab", "_stairs")):  # rock for the light, unless it is a thin plate
        return 0
    if n in ("sea_lantern", "bookshelf", "crafting_table"):
        return 15
    if n.endswith(
        ("_wood", "_log", "_planks", "_bricks", "_ore", "_block", "_wool", "_terracotta", "_concrete")
    ):
        return 15
    return 0 if any(k in n for k in CLEAR) else 15


def flood(level, dim):
    """Spread the light one block at a time; ``level`` holds what each block emits or receives."""
    cost = np.maximum(dim, 1)
    for _ in range(14):
        best = level.copy()
        for axis in range(3):
            for d in (1, -1):
                cut = [slice(None)] * 3
                src = [slice(None)] * 3
                cut[axis] = slice(1, None) if d == 1 else slice(None, -1)
                src[axis] = slice(None, -1) if d == 1 else slice(1, None)
                np.maximum(best[tuple(cut)], level[tuple(src)], out=best[tuple(cut)])
        spread = np.where(best > cost, best - cost, 0).astype(np.uint8)
        new = np.maximum(level, spread)
        if np.array_equal(new, level):
            break
        level = new
    return level


def lights(a, states, old=False):
    """Light of the blocks and of the sky for a piece of the world, as two arrays."""
    glow = np.array([shines(s) for s in states], np.uint8)
    dim = np.array([dims(s, old) for s in states], np.uint8)[a]
    block = flood(glow[a], dim)
    sky = np.zeros(a.shape, np.uint8)
    ray = np.full(a.shape[1:], 15, np.int16)
    for y in range(a.shape[0] - 1, -1, -1):
        ray = np.maximum(ray - dim[y], 0)
        sky[y] = ray
    return block, flood(sky, dim)


def _tile(job):
    path, z, x, states, old = job
    a = np.load(path, mmap_mode="r")
    _, depth, width = a.shape
    z0, x0 = max(0, z - FAR), max(0, x - FAR)
    part = np.ascontiguousarray(a[:, z0 : min(depth, z + TILE + FAR), x0 : min(width, x + TILE + FAR)])
    inside = (slice(None), slice(z - z0, z - z0 + TILE), slice(x - x0, x - x0 + TILE))
    return z, x, *(light[inside] for light in lights(part, states, old))


def whole(a, states, old=True):
    """The light of the whole map, by default in Minecraft 1.8, worked out by pieces on several processors."""
    block, sky = np.zeros(a.shape, np.uint8), np.zeros(a.shape, np.uint8)
    with tempfile.TemporaryDirectory() as folder, ProcessPoolExecutor(6) as pool:
        path = f"{folder}/a.npy"
        np.save(path, a)
        jobs = [
            (path, z, x, states, old) for z in range(0, a.shape[1], TILE) for x in range(0, a.shape[2], TILE)
        ]
        for z, x, b, k in pool.map(_tile, jobs):
            block[:, z : z + TILE, x : x + TILE] = b
            sky[:, z : z + TILE, x : x + TILE] = k
    return block, sky


def both(a, pairs):
    """The light of recent versions, then of Minecraft 1.8, worked out at the same time."""
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(lambda old: whole(a, [pair[old] for pair in pairs], old), (False, True)))
