"""Every block of the map exists twice: what recent versions show, and its Minecraft 1.8 counterpart.

Both sides are written with the modern names (``spruce_stairs[facing=east]``). ``legacy`` turns the
second one into the number and data value of Minecraft 1.8, and refuses what 1.8 does not have.
"""

import re

COLOURS = [
    "white",
    "orange",
    "magenta",
    "light_blue",
    "yellow",
    "lime",
    "pink",
    "gray",
    "light_gray",
    "cyan",
    "purple",
    "blue",
    "brown",
    "green",
    "red",
    "black",
]
WOODS = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak"]

# Names without any property that matters: (number, data)
PLAIN = {
    "air": (0, 0), "stone": (1, 0), "granite": (1, 1), "polished_granite": (1, 2), "diorite": (1, 3),
    "polished_diorite": (1, 4), "andesite": (1, 5), "polished_andesite": (1, 6), "grass_block": (2, 0),
    "dirt": (3, 0), "coarse_dirt": (3, 1), "podzol": (3, 2), "cobblestone": (4, 0), "bedrock": (7, 0),
    "sand": (12, 0), "red_sand": (12, 1), "gravel": (13, 0), "gold_ore": (14, 0), "iron_ore": (15, 0),
    "coal_ore": (16, 0), "glass": (20, 0), "lapis_ore": (21, 0), "lapis_block": (22, 0),
    "sandstone": (24, 0), "chiseled_sandstone": (24, 1), "cut_sandstone": (24, 2), "cobweb": (30, 0),
    "grass": (31, 1), "fern": (31, 2), "dead_bush": (32, 0), "grassy_bush": (31, 0), "dandelion": (37, 0), "poppy": (38, 0),
    "blue_orchid": (38, 1), "allium": (38, 2), "azure_bluet": (38, 3), "red_tulip": (38, 4),
    "orange_tulip": (38, 5), "white_tulip": (38, 6), "pink_tulip": (38, 7), "oxeye_daisy": (38, 8),
    "brown_mushroom": (39, 0), "red_mushroom": (40, 0), "gold_block": (41, 0), "iron_block": (42, 0),
    "bricks": (45, 0), "bookshelf": (47, 0), "mossy_cobblestone": (48, 0), "obsidian": (49, 0),
    "diamond_ore": (56, 0), "diamond_block": (57, 0), "crafting_table": (58, 0), "redstone_ore": (73, 0),
    "ice": (79, 0), "snow_block": (80, 0), "clay": (82, 0), "sugar_cane": (83, 0), "netherrack": (87, 0),
    "soul_sand": (88, 0), "nether_quartz_ore": (153, 0), "glowstone": (89, 0), "stone_bricks": (98, 0), "mossy_stone_bricks": (98, 1),
    "cracked_stone_bricks": (98, 2), "chiseled_stone_bricks": (98, 3), "iron_bars": (101, 0),
    "glass_pane": (102, 0), "melon": (103, 0), "mycelium": (110, 0), "lily_pad": (111, 0),
    "nether_bricks": (112, 0), "nether_brick_fence": (113, 0), "end_portal": (119, 0), "end_stone": (121, 0),
    "emerald_ore": (129, 0), "emerald_block": (133, 0), "redstone_block": (152, 0), "quartz_block": (155, 0),
    "chiseled_quartz_block": (155, 1), "prismarine": (168, 0), "prismarine_bricks": (168, 1),
    "dark_prismarine": (168, 2), "sea_lantern": (169, 0), "terracotta": (172, 0), "coal_block": (173, 0),
    "packed_ice": (174, 0), "red_sandstone": (179, 0), "chiseled_red_sandstone": (179, 1),
    "cut_red_sandstone": (179, 2), "cobblestone_wall": (139, 0), "mossy_cobblestone_wall": (139, 1),
    "enchanting_table": (116, 0), "stone_pressure_plate": (70, 0), "oak_pressure_plate": (72, 0),
}  # fmt: skip
STAIRS = {
    "oak": 53, "cobblestone": 67, "brick": 108, "stone_brick": 109, "nether_brick": 114, "sandstone": 128,
    "spruce": 134, "birch": 135, "jungle": 136, "quartz": 156, "acacia": 163, "dark_oak": 164,
    "red_sandstone": 180,
}  # fmt: skip
SLABS = {
    "smooth_stone": 0, "sandstone": 1, "cobblestone": 3, "brick": 4, "stone_brick": 5, "nether_brick": 6,
    "quartz": 7,
}  # fmt: skip
FACING = {"east": 0, "west": 1, "south": 2, "north": 3}
WALL = {"north": 2, "south": 3, "west": 4, "east": 5}


def parse(state):
    name, _, rest = state.partition("[")
    return name, dict(p.split("=") for p in rest.rstrip("]").split(",") if p)


def legacy(state):
    """Number and data of a block in Minecraft 1.8."""
    n, p = parse(state)
    if n in PLAIN:
        return PLAIN[n]
    for i, c in enumerate(COLOURS):
        if n.startswith(c + "_"):
            kind = n[len(c) + 1 :]
            number = {
                "wool": 35,
                "stained_glass": 95,
                "terracotta": 159,
                "stained_glass_pane": 160,
                "carpet": 171,
            }.get(kind)
            if number:
                return number, i
            if kind == "banner":
                return 176, int(p.get("rotation", 0))
            if kind == "wall_banner":
                return 177, WALL[p["facing"]]
    for i, w in enumerate(WOODS):
        if not n.startswith(w + "_") and n != "stripped_" + w:
            continue
        kind = n[len(w) + 1 :]
        if kind == "planks":
            return 5, i
        if kind in ("log", "wood"):
            axis = 12 if kind == "wood" else {"y": 0, "x": 4, "z": 8}[p.get("axis", "y")]
            return (17, i + axis) if i < 4 else (162, i - 4 + axis)
        if kind == "leaves":  # +4: never decays
            return (18, i + 4) if i < 4 else (161, i - 4 + 4)
        if kind == "slab":
            t = p.get("type", "bottom")
            return (125, i) if t == "double" else (126, i + 8 * (t == "top"))
        if kind == "fence":
            return (85 if i == 0 else 187 + i if i < 4 else {4: 192, 5: 191}[i]), 0
        if kind == "fence_gate":
            d = {"south": 0, "west": 1, "north": 2, "east": 3}[p.get("facing", "south")]
            number = {0: 107, 1: 183, 2: 184, 3: 185, 4: 187, 5: 186}[i]
            return number, d + 4 * (p.get("open") == "true")
        if kind == "door":
            number = {0: 64, 1: 193, 2: 194, 3: 195, 4: 196, 5: 197}[i]
            if p.get("half") == "upper":
                return number, 8 + (p.get("hinge") == "right")
            d = {"east": 0, "south": 1, "west": 2, "north": 3}[p["facing"]]
            return number, d + 4 * (p.get("open") == "true")
    if n.endswith("_stairs") and n[:-7] in STAIRS:
        return STAIRS[n[:-7]], FACING[p.get("facing", "east")] + 4 * (p.get("half") == "top")
    if n.endswith("_slab") and n[:-5] in SLABS:
        t = p.get("type", "bottom")
        d = SLABS[n[:-5]]
        return (43, d) if t == "double" else (44, d + 8 * (t == "top"))
    if n == "red_sandstone_slab":
        t = p.get("type", "bottom")
        return (181, 0) if t == "double" else (182, 8 * (t == "top"))
    if n == "water":
        level = int(p.get("level", 0))
        return 9, level
    if n == "lava":
        level = int(p.get("level", 0))
        return 11, level
    if n == "snow":
        return 78, int(p.get("layers", 1)) - 1
    if n == "torch":
        return 50, 5
    if n == "wall_torch":
        return 50, {"east": 1, "west": 2, "south": 3, "north": 4}[p["facing"]]
    if n in ("chest", "ladder", "furnace"):
        return {"chest": 54, "ladder": 65, "furnace": 61}[n], WALL[p.get("facing", "north")]
    if n == "wheat":
        return 59, int(p.get("age", 7))
    if n == "nether_wart":
        return 115, int(p.get("age", 3))
    if n in ("carrots", "potatoes"):
        return {"carrots": 141, "potatoes": 142}[n], int(p.get("age", 7))
    if n in ("pumpkin_stem", "melon_stem"):
        return {"pumpkin_stem": 104, "melon_stem": 105}[n], int(p.get("age", 7))
    if n == "farmland":
        return 60, int(p.get("moisture", 7))
    if n in ("carved_pumpkin", "pumpkin", "jack_o_lantern"):
        d = {"south": 0, "west": 1, "north": 2, "east": 3}[p.get("facing", "south")]
        return (91 if n == "jack_o_lantern" else 86), d
    if n == "hay_block":
        return 170, {"y": 0, "x": 4, "z": 8}[p.get("axis", "y")]
    if n == "quartz_pillar":
        return 155, {"y": 2, "x": 3, "z": 4}[p.get("axis", "y")]
    if n == "vine":
        return 106, sum(
            b for f, b in (("south", 1), ("west", 2), ("north", 4), ("east", 8)) if p.get(f) == "true"
        )
    if n in ("oak_trapdoor", "iron_trapdoor"):
        d = {"north": 0, "south": 1, "west": 2, "east": 3}[p.get("facing", "north")]
        d += 4 * (p.get("open") == "true") + 8 * (p.get("half") == "top")
        return (96 if n == "oak_trapdoor" else 167), d
    if n in ("rail", "powered_rail"):
        return {"rail": 66, "powered_rail": 27}[n], {"north_south": 0, "east_west": 1}[
            p.get("shape", "north_south")
        ]
    if n in ("sunflower", "lilac", "tall_grass", "large_fern", "rose_bush", "peony"):
        kind = ("sunflower", "lilac", "tall_grass", "large_fern", "rose_bush", "peony").index(n)
        return 175, 8 if p.get("half") == "upper" else kind
    if n == "nether_portal":
        return 90, {"x": 1, "z": 2}[p.get("axis", "x")]
    if n == "end_portal_frame":
        d = {"south": 0, "west": 1, "north": 2, "east": 3}[p.get("facing", "north")]
        return 120, d + 4 * (p.get("eye") == "true")
    if n == "spawner":
        return 52, 0
    if n == "cauldron":
        return 118, 0
    if n == "water_cauldron":
        return 118, int(p.get("level", 3))
    if n in ("oak_sign", "oak_wall_sign"):
        return (63, int(p.get("rotation", 0))) if n == "oak_sign" else (68, WALL[p["facing"]])
    if n == "flower_pot":
        return 140, 0
    if n == "anvil":
        return 145, {"north": 0, "east": 1, "south": 2, "west": 3}[p.get("facing", "north")]
    if n == "note_block":
        return 25, 0
    if n in ("lit_redstone_lamp", "redstone_lamp"):
        return 123, 0
    raise KeyError(f"not in Minecraft 1.8: {state}")


# What stands in for a recent block when the drawing does not say it.
OLD = {
    # rock
    "deepslate": "stone", "cobbled_deepslate": "cobblestone", "polished_deepslate": "stone_bricks",
    "deepslate_bricks": "stone_bricks", "deepslate_tiles": "stone_bricks", "tuff": "andesite", "calcite": "diorite",
    "dripstone_block": "granite", "smooth_basalt": "cyan_terracotta", "basalt": "cyan_terracotta",
    "blackstone": "black_terracotta", "polished_blackstone": "nether_bricks", "polished_basalt": "cyan_terracotta",
    "polished_blackstone_bricks": "nether_bricks", "moss_block": "grass_block", "rooted_dirt": "coarse_dirt",
    "mud": "coarse_dirt", "packed_mud": "terracotta", "mud_bricks": "brown_terracotta", "magma_block": "netherrack",
    "smooth_stone": "stone_slab_double", "amethyst_block": "purple_stained_glass", "blue_ice": "packed_ice",
    "crying_obsidian": "obsidian", "smooth_quartz": "quartz_block", "quartz_bricks": "quartz_block",
    "smooth_sandstone": "cut_sandstone",
    # ground
    "dirt_path": "gravel", "snow_powder": "snow_block", "suspicious_gravel": "gravel",
    # plants
    "azalea_leaves": "oak_leaves", "flowering_azalea_leaves": "oak_leaves", "mangrove_leaves": "jungle_leaves",
    "cherry_leaves": "pink_wool", "azalea": "grass", "flowering_azalea": "allium", "cornflower": "blue_orchid",
    "lily_of_the_valley": "azure_bluet", "moss_carpet": "green_carpet", "short_grass": "grass",
    "nether_wart_block": "red_wool", "shroomlight": "glowstone", "ochre_froglight": "glowstone",
    "verdant_froglight": "sea_lantern", "pearlescent_froglight": "sea_lantern", "honeycomb_block": "yellow_terracotta",
    # objects
    "barrel": "bookshelf", "composter": "cauldron", "smoker": "furnace", "blast_furnace": "furnace",
    "cartography_table": "crafting_table", "loom": "crafting_table", "smithing_table": "crafting_table",
    "fletching_table": "crafting_table", "lectern": "crafting_table", "stonecutter": "smooth_stone_slab",
    "campfire": "netherrack", "bell": "gold_block", "chain": "iron_bars", "decorated_pot": "flower_pot",
}  # fmt: skip
WOOD_OLD = {
    "cherry": "acacia",
    "mangrove": "acacia",
    "bamboo": "birch",
    "crimson": "acacia",
    "warped": "spruce",
}
FAMILY_OLD = {
    "deepslate_tile": "stone_brick", "deepslate_brick": "stone_brick", "cobbled_deepslate": "cobblestone",
    "polished_deepslate": "stone_brick", "polished_blackstone_brick": "nether_brick", "blackstone": "nether_brick",
    "polished_blackstone": "nether_brick", "dark_prismarine": "nether_brick", "prismarine_brick": "stone_brick",
    "prismarine": "stone_brick", "andesite": "stone_brick", "polished_andesite": "stone_brick", "stone": "cobblestone",
    "mossy_cobblestone": "cobblestone", "mossy_stone_brick": "stone_brick", "mud_brick": "brick",
    "smooth_quartz": "quartz", "smooth_sandstone": "sandstone", "cut_sandstone": "sandstone",
    "red_nether_brick": "nether_brick", "diorite": "quartz", "granite": "brick", "waxed_weathered_cut_copper": "nether_brick",
    "waxed_oxidized_cut_copper": "nether_brick",
}  # fmt: skip


def old(state):
    """The 1.8 block to use when the drawing gives none."""
    try:
        legacy(state)
        return state
    except KeyError:
        pass
    n, p = parse(state)
    tail = "[" + ",".join(f"{k}={v}" for k, v in p.items()) + "]" if p else ""
    if n in OLD:
        return "smooth_stone_slab[type=double]" if OLD[n] == "stone_slab_double" else OLD[n]
    if n.endswith("_ore") and n.startswith("deepslate_"):
        return n[10:]
    for c in COLOURS:
        if n.startswith(c + "_"):
            kind = n[len(c) + 1 :]
            if kind in ("concrete", "glazed_terracotta"):
                return c + "_terracotta"
            if kind in ("concrete_powder", "bed", "shulker_box", "candle"):
                return c + ("_wool" if kind == "concrete_powder" else "_carpet")
    n = n.removeprefix("stripped_")
    for new, was in WOOD_OLD.items():
        if n.startswith(new + "_"):
            return old(was + n[len(new) :] + tail)
    if n.endswith("_trapdoor"):
        return "oak_trapdoor" + tail
    if n.endswith(("_wall_sign", "_wall_hanging_sign")):
        return "oak_wall_sign" + tail
    if n.endswith("_wall"):
        return "mossy_cobblestone_wall" if "mossy" in n else "cobblestone_wall"
    for kind in ("_stairs", "_slab"):
        if n.endswith(kind):
            family = n[: -len(kind)]
            if family in FAMILY_OLD:
                return FAMILY_OLD[family] + kind + tail
    if n in ("lantern", "soul_lantern"):
        return "glowstone" if n == "lantern" else "sea_lantern"
    if n.startswith("potted_"):
        return "flower_pot"
    raise KeyError(f"give a 1.8 block for {state}")


class Palette:
    """Numbers used in the drawing, in the order the blocks are first asked for."""

    def __init__(self):
        self.pairs = []
        self.ids = {}
        self("air")

    def __call__(self, new, was=None):
        key = (new, was if was is not None else old(new))
        if key not in self.ids:
            legacy(key[1])
            if not re.fullmatch(r"[a-z0-9_]+(\[[a-z0-9_=,]+\])?", new):
                raise ValueError(new)
            self.ids[key] = len(self.pairs)
            self.pairs.append(key)
        return self.ids[key]

    def __len__(self):
        return len(self.pairs)
