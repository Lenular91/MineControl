"""The skies of the boat race: see moteur/ciel.py. « fete » is over the dance floor too: it stays there."""

from moteur.ciel import DAY, EMBERS, FALLING, MOON, SNOW, air, biome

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
BIOMES = {
    "glace": biome(  # maples under a full moon, and the petals of the cherry trees
        MOON, "#d8432c", "#6f9a86", "#4f7be0", dry="#c8502a", **{FALLING: air("cherry_leaves", 0.004)}
    ),
    "fuji": biome(SUMMIT, "#f2a7c8", "#cfe0e6", "#5fb0e0"),
    "cratere": biome(VOLCANO, "#8a3a22", "#7a4a30", "#c0502a"),
    "fonds": biome(DEEP, "#3f8f8a", "#3f8f7a", "#1f6fd0"),
    "galaxie": biome(SPACE, "#b79af0", "#8fa0e0", "#7a6cf0"),
}
