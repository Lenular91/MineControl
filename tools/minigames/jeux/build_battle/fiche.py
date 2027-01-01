"""Build Battle: one theme, five minutes, then everybody gives marks."""

JEU = dict(
    id="build_battle",
    family="craft",
    arena="BuildBattle",
    name="Build Battle",
    color="yellow",
    hexa="#ffd65c",
    game="build",  # our own rules in a garden of plots; below three, free building
    least=1,
    players=3,
    minutes=60,  # a safety only: half an hour of free building, then a whole game
    x=1500,
    half=88,
    layers=[],
    icon="brush",
    pill=("pinceau", "#ffd65c"),
    glass="yellow_stained_glass",
    floor="yellow_concrete",
    map="Jardins",
    draw="jeux.build_battle.jardins:jardins",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Un thème tiré au hasard, 5 minutes et tous les blocs : construis dans ta salle, sans être vu.",
        "À la fin, on découvre les constructions salle par salle et on les note.",
        "La meilleure moyenne gagne !",
        "À moins de 3, tu construis ce que tu veux.",
    ],
    flies=True,
    alive="tag=mj_bb_joue",
    placed="mj_bb_classe",
    counts={"a": "voix", "b": "votants"},
    options=(  # to take back a frame or an armor stand
        "block-break{enabled=true}",
        "block-place{enabled=true}",
        "damage-entities{option=always}",
    ),
    record=("Victoires de suite", "nombre"),
)
