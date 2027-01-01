"""The air over the chapters of Kamikakushi: how dark, how far one sees, and what one hears."""

from moteur.ciel import FALLING, SCHOOL, air, biome

# Kamikakushi: the same black, colder. On the way of the flight, something red behind the trees.
OURS = lambda name: {"sound_id": f"minijeux:kami.{name}"}  # a sound of the players' pack (sons.py)
FOREST = SCHOOL | {
    "visual/fog_color": "#05070b",
    "visual/fog_start_distance": 2.0,
    "visual/fog_end_distance": 25.0,
    "visual/sky_fog_end_distance": 25.0,
    "visual/sky_light_color": "#8296c8",
    "visual/sky_light_factor": 0.13,
    "audio/ambient_sounds": {
        "loop": OURS("foret"),
        "additions": {"sound": "minecraft:entity.creaking.ambient", "tick_chance": 0.0015},
    },
    FALLING: air("pale_oak_leaves", 0.003),
}
CARRIAGE = FOREST | {
    "visual/fog_color": "#030406",
    "audio/ambient_sounds": {"loop": "minecraft:ambient.nether_wastes.loop"},
    FALLING: air("white_ash", 0.002),
}
FLEEING = FOREST | {
    "visual/fog_color": "#120407",
    "visual/fog_end_distance": 28.0,
    "visual/sky_light_color": "#c88282",
    "audio/ambient_sounds": {"loop": "minecraft:ambient.crimson_forest.loop"},
    FALLING: air("ash", 0.02),
}
RIDING = CARRIAGE | {"audio/ambient_sounds": {"loop": OURS("route")}}
BURROW = FOREST | {  # under the glade: a few steps of earth, and a heart in the walls
    "visual/fog_color": "#070302",
    "visual/fog_start_distance": 1.0,
    "visual/fog_end_distance": 14.0,
    "visual/sky_light_factor": 0.02,
    "audio/ambient_sounds": {
        "loop": OURS("terrier"),
        "additions": {"sound": OURS("rampe"), "tick_chance": 0.0008},
    },
    FALLING: air("white_ash", 0.002),
}
HAMLET = FOREST | {  # chapters 3 to 5: warm windows and nobody, a corridor, seven lanterns under a tree
    "visual/fog_color": "#0a0708",
    "visual/fog_end_distance": 28.0,
    "visual/sky_light_factor": 0.16,
    "audio/ambient_sounds": {"loop": OURS("bourg")},
    FALLING: air("white_ash", 0.003),
}
WARD = FOREST | {
    "visual/fog_color": "#050807",
    "visual/fog_start_distance": 1.0,
    "visual/fog_end_distance": 18.0,
    "visual/sky_light_factor": 0.03,
    "audio/ambient_sounds": {"loop": OURS("clinique")},
    FALLING: air("white_ash", 0.002),
}
CROWN = FOREST | {
    "visual/fog_end_distance": 28.0,
    "visual/sky_light_factor": 0.08,
    "audio/ambient_sounds": {"loop": OURS("arbre")},
    FALLING: air("pale_oak_leaves", 0.006),
}
BIOMES = {
    "kami_foret": biome(FOREST, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_train": biome(CARRIAGE, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_fuite": biome(FLEEING, "#4a3a36", "#544640", "#201010", dry="#5a3a30"),
    "kami_route": biome(RIDING, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_terrier": biome(BURROW, "#4a3a36", "#544640", "#201010", dry="#5a3a30"),
    "kami_village": biome(HAMLET, "#4a4438", "#4f5240", "#181420", dry="#54452f"),
    "kami_clinique": biome(WARD, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_arbre": biome(CROWN, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
}
