"""The sky of the arenas: a night that never moves and, over each duel, its own light, leaves and air.

The arenas share one dimension. Its type stops the clock: the values below are those of the game at the hour
the older arenas were made for. A biome is laid over each map of a duel and replaces what it names.
"""

HOUR = 13000


def bezier(x, x1=0.362, y1=0.241, x2=0.638, y2=0.759):
    """The game moves the sun and the stars along this curve."""
    at = lambda t, a, b: 3 * a * t * (1 - t) ** 2 + 3 * b * t * t * (1 - t) + t**3
    low, high = 0.0, 1.0
    for _ in range(40):
        t = (low + high) / 2
        low, high = (t, high) if at(t, x1, x2) < x else (low, t)
    return at(low, y1, y2)


TURN = round(360 * bezier((HOUR - 6000) / 24000), 2)
NIGHT = {
    "visual/sky_color": "#2d3e5f",
    "visual/fog_color": "#4e586d",
    "visual/cloud_color": "#cc6e6e77",
    "visual/cloud_height": 192.33,
    "visual/ambient_light_color": "#0a0a0a",
    "visual/sky_light_color": "#8484ff",
    "visual/sky_light_factor": 0.297,
    "visual/star_brightness": 0.389,
    "visual/sun_angle": TURN,
    "visual/star_angle": TURN,
    "visual/moon_angle": round(180 + TURN, 2),
    "visual/moon_phase": "full_moon",
    "visual/sunrise_sunset_color": "#efd35333",
    "audio/firefly_bush_sounds": True,
    "gameplay/eyeblossom_open": True,
    "gameplay/creaking_active": False,
    "gameplay/sky_light_level": 8.09,
    "gameplay/bed_rule": {"can_set_spawn": "never", "can_sleep": "never"},  # beds are to be defended
}
named = lambda values: {f"minecraft:{k}": v for k, v in values.items()}


def dimension_type():
    return {
        "ambient_light": 0.0,
        "coordinate_scale": 1.0,
        "has_ceiling": False,
        "has_skylight": True,
        "has_ender_dragon_fight": False,
        "height": 384,
        "min_y": -64,
        "logical_height": 384,
        "infiniburn": "#minecraft:infiniburn_overworld",
        "monster_spawn_block_light_limit": 0,
        "monster_spawn_light_level": 0,
        "timelines": [],
        "attributes": named(NIGHT),
    }


def air(particle, often, **more):
    return [{"particle": {"type": f"minecraft:{particle}"} | more, "probability": often}]


# Bright enough to fight, whatever the hour the sky shows: only the colours change.
DAY = {
    "visual/sky_light_factor": 1.0,
    "visual/star_brightness": 0.0,
    "audio/firefly_bush_sounds": False,
}
DUSK = DAY | {  # BedWars: the sun touches the clouds
    "visual/sky_color": "#8f7fd6",
    "visual/fog_color": "#ffc4b0",
    "visual/cloud_color": "#ddffd3cf",
    "visual/cloud_height": 72.0,
    "visual/sky_light_color": "#fff1e4",
    "visual/sun_angle": 82.0,
    "visual/moon_angle": 262.0,
    "visual/sunrise_sunset_color": "#e6ff8a5c",
}
MORNING = DAY | {  # Rush: a clear morning over the sea of clouds
    "visual/sky_color": "#79b8ff",
    "visual/fog_color": "#d9ecff",
    "visual/cloud_color": "#e6ffffff",
    "visual/cloud_height": 76.0,
    "visual/sky_light_color": "#ffffff",
    "visual/sun_angle": 318.0,
    "visual/moon_angle": 138.0,
    "visual/sunrise_sunset_color": "#30ffe0b0",
}
AUTUMN = DAY | {  # Shiro: late in an autumn afternoon
    "visual/sky_color": "#7fa9e8",
    "visual/fog_color": "#ffe2bd",
    "visual/cloud_color": "#ccfff0dc",
    "visual/cloud_height": 160.0,
    "visual/sky_light_color": "#fff3dc",
    "visual/sun_angle": 62.0,
    "visual/moon_angle": 242.0,
    "visual/sunrise_sunset_color": "#70ffb45c",
}
EVENING = DAY | {  # The Towers: the last light of a spring evening
    "visual/sky_color": "#6a6fd0",
    "visual/fog_color": "#ffb09a",
    "visual/cloud_color": "#ccffd3dc",
    "visual/cloud_height": 72.0,
    "visual/sky_light_color": "#ffe2d6",
    "visual/star_brightness": 0.25,
    "visual/sun_angle": 78.0,
    "visual/moon_angle": 258.0,
    "visual/star_angle": 78.0,
    "visual/sunrise_sunset_color": "#90ff8f6a",
}
MOON = DAY | {  # Hikabrain: a full moon that lights like the day
    "visual/sky_color": "#1f1c4a",
    "visual/fog_color": "#4b3f7a",
    "visual/cloud_color": "#b0b7a6e6",
    "visual/cloud_height": 70.0,
    "visual/sky_light_color": "#d9dcff",
    "visual/star_brightness": 1.0,
    "visual/sun_angle": 200.0,
    "visual/moon_angle": 20.0,
    "visual/star_angle": 200.0,
    "visual/sunrise_sunset_color": "#00ffffff",
}


def biome(sky, leaves, grass, water="#4fa3d9", dry=None, **more):
    effects = {"foliage_color": leaves, "grass_color": grass, "water_color": water}
    if dry:
        effects["dry_foliage_color"] = dry
    attributes = sky | more
    attributes.pop("gameplay/sky_light_level", None)  # of a whole dimension: refused in a biome
    return {
        "attributes": named(attributes),
        "carvers": [],
        "features": [],
        "downfall": 0.4,
        "temperature": 0.8,
        "has_precipitation": False,
        "effects": effects,
        "spawn_costs": {},
        "spawners": {},
    }


FALLING = "visual/ambient_particles"
SNOW = DAY | {  # the cliff of the Jump: a white winter day
    "visual/sky_color": "#9dbbe0",
    "visual/fog_color": "#dfe9f5",
    "visual/fog_end_distance": 150.0,
    "visual/cloud_color": "#ccf4f8ff",
    "visual/cloud_height": 150.0,
    "visual/sky_light_color": "#f1f6ff",
    "visual/sun_angle": 40.0,
    "visual/moon_angle": 220.0,
    "visual/sunrise_sunset_color": "#00ffffff",
    FALLING: air("snowflake", 0.012),
}
HAUNTED = NIGHT | {  # the maps that frighten: a red fog, ash, and far voices
    "visual/sky_color": "#1d060b",
    "visual/fog_color": "#2b0a10",
    "visual/fog_start_distance": 12.0,
    "visual/fog_end_distance": 120.0,
    "visual/cloud_color": "#aa240a10",
    "visual/sky_light_color": "#ff9a90",
    "visual/star_brightness": 0.0,
    "visual/sunrise_sunset_color": "#00000000",
    "audio/firefly_bush_sounds": False,
    "audio/background_music": {},
    "audio/ambient_sounds": {
        "loop": "minecraft:ambient.soul_sand_valley.loop",
        "additions": {"sound": "minecraft:ambient.soul_sand_valley.additions", "tick_chance": 0.008},
    },
    FALLING: air("ash", 0.012),
}
EMBERS = HAUNTED | {  # the forge of the oni
    "visual/fog_color": "#3a1408",
    "visual/sky_light_color": "#ffb48a",
    "audio/ambient_sounds": {"loop": "minecraft:ambient.basalt_deltas.loop"},
    FALLING: air("white_ash", 0.01),
}
# Hanako: beyond a few steps there is nothing, whatever the brightness of the screen. The windows at the end of
# the corridors show what stands on the horizon: the sun stays under the ground, the moon too high for them.
SCHOOL = HAUNTED | {
    "visual/sky_color": "#000000",
    "visual/fog_color": "#020104",
    "visual/fog_start_distance": 1.5,
    "visual/fog_end_distance": 21.0,
    "visual/sky_fog_end_distance": 21.0,
    "visual/cloud_color": "#00000000",
    "visual/ambient_light_color": "#030304",
    "visual/sky_light_color": "#7a86b8",
    "visual/sky_light_factor": 0.1,
    "visual/sun_angle": 180.0,
    "visual/moon_angle": 30.0,
    "audio/ambient_sounds": {
        "loop": "minecraft:ambient.soul_sand_valley.loop",
        "additions": {"sound": "minecraft:ambient.cave", "tick_chance": 0.0012},
    },
    FALLING: air("white_ash", 0.004),
}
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
STORM = DAY | {  # the sea of the dragon: a night of storm, light enough to see where one flies
    "visual/sky_color": "#141a38",
    "visual/fog_color": "#33406e",
    "visual/cloud_color": "#d0384060",
    "visual/cloud_height": 262.0,
    "visual/sky_light_color": "#c4d2ff",
    "visual/star_brightness": 0.35,
    "visual/sun_angle": 200.0,
    "visual/moon_angle": 20.0,
    "visual/star_angle": 200.0,
    "visual/sunrise_sunset_color": "#00ffffff",
    FALLING: air("rain", 0.02),
}
SUMMIT = SNOW | {  # the race around the Fuji: one sees far
    "visual/sky_color": "#7fa9e6",
    "visual/fog_end_distance": 280.0,
}
VOLCANO = EMBERS | {  # the race of the oni: its smoke, and light enough to drive
    "visual/fog_color": "#5a2210",
    "visual/fog_start_distance": 30.0,
    "visual/fog_end_distance": 190.0,
    "visual/sky_light_color": "#ffc9a4",
    "visual/sky_light_factor": 0.8,
}
DEEP = DAY | {  # the race on the sea bed: blue all around, and no sky
    "visual/sky_color": "#0c3f74",
    "visual/fog_color": "#1b6ea6",
    "visual/fog_start_distance": 14.0,
    "visual/fog_end_distance": 150.0,
    "visual/cloud_color": "#00000000",
    "visual/sky_light_color": "#a9dcff",
    "visual/sun_angle": 180.0,
    "visual/moon_angle": 180.0,
    "visual/sunrise_sunset_color": "#00ffffff",
    "audio/ambient_sounds": {"loop": "minecraft:ambient.underwater.loop"},
    FALLING: air("white_ash", 0.005),
}
SPACE = MOON | {  # the race among the stars: its own moon is large enough
    "visual/sky_color": "#0b0824",
    "visual/fog_color": "#241a52",
    "visual/cloud_color": "#00000000",
    "visual/moon_angle": 180.0,
    FALLING: air("end_rod", 0.0008),
}
EMBER = AUTUMN | {  # the gorge of the maples: early on a morning of November
    "visual/sky_color": "#8db4ee",
    "visual/fog_color": "#ffd9b0",
    "visual/cloud_height": 150.0,
    "visual/sun_angle": 300.0,
    "visual/moon_angle": 120.0,
}
NEON = MOON | {  # Neo-Edo: the sky takes the colour of the signs
    "visual/sky_color": "#160c33",
    "visual/fog_color": "#4a1f63",
    "visual/cloud_color": "#904a2a70",
    "visual/cloud_height": 300.0,
    "visual/sky_light_color": "#b8a6ff",
    "visual/sky_light_factor": 0.55,
    "visual/star_brightness": 0.5,
}
SPRING = MORNING | {  # the garden of the giant: high in the sun
    "visual/sky_color": "#6fb4ff",
    "visual/fog_color": "#dcf2ff",
    "visual/cloud_height": 300.0,
    "visual/sun_angle": 340.0,
    "visual/moon_angle": 160.0,
}
UNDER = EMBERS | {  # the kingdom of Yomi: a red sky without a sun, and light enough to fly
    "visual/sky_color": "#4a0c12",
    "visual/fog_color": "#7c1c1c",
    "visual/fog_start_distance": 40.0,
    "visual/fog_end_distance": 300.0,
    "visual/cloud_color": "#00000000",
    "visual/sky_light_color": "#ffc4b4",
    "visual/sky_light_factor": 0.75,
    "visual/moon_angle": 180.0,
    "visual/sun_angle": 180.0,
    "audio/ambient_sounds": {
        "loop": "minecraft:ambient.soul_sand_valley.loop",
        "additions": {"sound": "minecraft:ambient.soul_sand_valley.additions", "tick_chance": 0.005},
    },
    FALLING: air("crimson_spore", 0.012),
}
MAPS = {  # over the maps that are not those of a duel, by arena
    "dropper_m2": "abysses",
    "dropper_m3": "festin",
    "dropper_m4": "forge",
    "dropper_m5": "cosmos",
    "dropper_m6": "hante",
    "jump_m2": "falaise",
    "jump_m3": "hante",
    "hide_seek_m2": "port",
    "hide_seek_m3": "hante",
    "hanako": "ecole",
    "kamikakushi": "kami_foret",
    "bateaux": "glace",
    "bateaux_m2": "fuji",
    "bateaux_m3": "fete",
    "bateaux_m4": "cratere",
    "bateaux_m5": "fonds",
    "bateaux_m6": "galaxie",
    "elytres": "envol",
    "elytres_m2": "tempete",
    "elytres_m3": "gorge",
    "elytres_m4": "neo",
    "elytres_m5": "geant",
    "elytres_m6": "yomi",
    "block_party": "fete",
    "gun_game": "forges",
    "pictionary": "papier",
    "telephone": "lampions",
    "imposteur": "palais",
}
BIOMES = {
    "abysses": biome(NIGHT, "#3f8f8a", "#3f8f7a", "#1f6fd0"),
    "festin": biome(DUSK, "#e79ac0", "#8fbf5a"),
    "forge": biome(EMBERS, "#8a3a22", "#7a4a30", "#c0502a"),
    "cosmos": biome(MOON, "#b79af0", "#8fa0e0", "#7a6cf0"),
    "hante": biome(HAUNTED, "#5a4038", "#5c5a46", "#3a1020", dry="#6a4a3a"),
    "ecole": biome(SCHOOL, "#3a3630", "#46463c", "#20101a", dry="#4a3a30"),
    "kami_foret": biome(FOREST, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_train": biome(CARRIAGE, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_fuite": biome(FLEEING, "#4a3a36", "#544640", "#201010", dry="#5a3a30"),
    "kami_route": biome(RIDING, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_terrier": biome(BURROW, "#4a3a36", "#544640", "#201010", dry="#5a3a30"),
    "kami_village": biome(HAMLET, "#4a4438", "#4f5240", "#181420", dry="#54452f"),
    "kami_clinique": biome(WARD, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "kami_arbre": biome(CROWN, "#3f4a44", "#4a5446", "#101820", dry="#4a4238"),
    "glace": biome(  # maples under a full moon, and the petals of the cherry trees
        MOON, "#d8432c", "#6f9a86", "#4f7be0", dry="#c8502a", **{FALLING: air("cherry_leaves", 0.004)}
    ),
    "fuji": biome(SUMMIT, "#f2a7c8", "#cfe0e6", "#5fb0e0"),
    "cratere": biome(VOLCANO, "#8a3a22", "#7a4a30", "#c0502a"),
    "fonds": biome(DEEP, "#3f8f8a", "#3f8f7a", "#1f6fd0"),
    "galaxie": biome(SPACE, "#b79af0", "#8fa0e0", "#7a6cf0"),
    "fete": biome(  # the night of the festival
        MOON | {"visual/fog_color": "#5a3a78", "visual/cloud_height": 60.0},
        "#f2a7c8",
        "#7fa55a",
        "#4f7be0",
        **{FALLING: air("cherry_leaves", 0.004)},
    ),
    "forges": biome(  # the smiths work late: embers over the roofs
        EVENING | {"visual/fog_color": "#ff9a6a", "visual/cloud_height": 170.0},
        "#f2a7c8",
        "#8fae5a",
        **{FALLING: air("white_ash", 0.003)},
    ),
    "encre": biome(
        MORNING | {"visual/cloud_height": 60.0}, "#f2a7c8", "#7cc455"
    ),  # white paper, true colours
    "envol": biome(  # the valley: cherry petals in the setting sun
        DUSK, "#6fae4a", "#7fbf55", "#3f8fe0", **{FALLING: air("cherry_leaves", 0.003)}
    ),
    "tempete": biome(STORM, "#3f7a6a", "#4f8a5f", "#1c3f7a"),
    "gorge": biome(
        EMBER,
        "#e0702c",
        "#b4a04a",
        "#4f9fd0",
        dry="#d9762f",
        **{FALLING: air("tinted_leaves", 0.004, color=[0.88, 0.36, 0.14, 1.0])},
    ),
    "neo": biome(NEON, "#f2a7c8", "#6f9f5a", "#4f6be0", **{FALLING: air("cherry_leaves", 0.0015)}),
    "geant": biome(SPRING, "#6fbf45", "#7ccc4a", "#37b4e6", **{FALLING: air("cherry_leaves", 0.003)}),
    "yomi": biome(UNDER, "#7a3a3a", "#6a3a34", "#7a1a20", dry="#6a3a30"),
    # the hour of the paper theatres, and a clear night over the house
    "papier": biome(EVENING, "#f2a7c8", "#8fbf5a", "#5fb0d9", **{FALLING: air("cherry_leaves", 0.003)}),
    "lampions": biome(MOON, "#e79ac0", "#6f9f5a", "#4f7be0", **{FALLING: air("firefly", 0.0015)}),
    "palais": biome(NIGHT, "#e889b4", "#6f8f5a", "#3f6fd0", **{FALLING: air("cherry_leaves", 0.003)}),
    "falaise": biome(SNOW, "#6f9f8f", "#a9c4b0", "#5fb0e0"),
    "port": biome(DUSK, "#5f9f6a", "#7fae5a", "#3f8fc8"),
    "pagodes": biome(EVENING, "#f2a7c8", "#8fbf5a", "#4fc3d9", **{FALLING: air("cherry_leaves", 0.0035)}),
    "erables": biome(DUSK, "#d8432c", "#8fae3c", dry="#c8502a"),
    "vagues": biome(DUSK, "#5f9f7a", "#74b06a", "#3f9fd8"),
    "bambous": biome(DUSK, "#5fae3a", "#6fb845"),
    "ginkgos": biome(DUSK, "#f2b92f", "#a9b83c", dry="#e8b23a"),
    "archipel": biome(DUSK, "#6fae4a", "#7fbf55", **{FALLING: air("cherry_leaves", 0.0035)}),
    "glycines": biome(MORNING, "#a48cf5", "#7cc455", "#37b4e6"),
    "rivages": biome(MORNING, "#5fae4a", "#7cc455", "#37b4e6"),
    "donjons": biome(AUTUMN, "#e0702c", "#b4b04a", dry="#d9762f"),
    "momiji": biome(AUTUMN, "#d8432c", "#aeae48", dry="#c8502a"),
    "yuki": biome(  # the other bank of the river, already in winter
        AUTUMN
        | {"visual/sky_color": "#9fbfe8", "visual/fog_color": "#e6eef8", "visual/sky_light_color": "#f4f6ff"},
        "#e9f4ff",
        "#dfe9ee",
        "#5f9fd6",
        **{FALLING: air("snowflake", 0.006)},
    ),
    "icho": biome(AUTUMN, "#f2b92f", "#b6b24a", dry="#e8b23a"),
    "passerelle": biome(MOON, "#7d8fd0", "#6f9a86", "#5a6be0", **{FALLING: air("cherry_leaves", 0.004)}),
}
