"""Gun Game: each opponent brought down gives the next weapon."""

JEU = dict(
    id="gun_game",
    family="duel",
    arena="GunGame",
    name="Gun Game",
    color="gold",
    hexa="#ffb03b",
    game="gun",  # our own rules in the quarter of the smiths; no teams
    least=1,
    players=2,  # alone, a training
    minutes=90,  # a safety only: a training, then a game of ten minutes
    x=-7000,
    half=62,
    layers=[],
    icon="crossbow",
    pill=("eventail", "#ffb03b"),
    stand=("shroomlight", "orange_stained_glass"),
    glass="gray_stained_glass",
    floor="orange_concrete",
    map="Quartier des forges",
    draw="jeux.gun_game.forges:forges",
    sky="forges",
    shovel=False,
    rock=[("deepslate", 1.0)],
    rules=[
        "Chacun pour soi, dix armes. Chaque adversaire éliminé te donne l'arme suivante !",
        "Battu au corps à corps, tu perds une arme.",
        "La dernière est un simple éventail : la première victoire avec lui gagne la partie.",
        "Seul, tu t'entraînes sur des mannequins, contre la montre.",
    ],
    textures=("jeux.gun_game.armurerie",),
    flies=True,
    peaceful=True,
    counts={"a": "tete"},
    options=(  # the straw dummies of the training
        "damage-players{option=always}",
        "damage-entities{option=always}",
    ),
    record=("Éliminations en une partie", "nombre"),
)
