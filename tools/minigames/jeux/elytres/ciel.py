"""The skies of the race with wings: see moteur/ciel.py."""

from moteur.ciel import AUTUMN, DAY, DUSK, EMBERS, FALLING, MOON, MORNING, air, biome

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
BIOMES = {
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
}
