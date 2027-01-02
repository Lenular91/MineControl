"""BedWars: four islands, four beds."""

JEU = dict(
    id="bedwars",
    family="duel",
    first=1,
    arena="BedWars",
    name="BedWars",
    color="light_purple",
    hexa="#ff8fa8",
    game="bedwars",  # our own rules over an archipelago
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3, 4),  # players in a team
    rooms=2,  # games at the same time
    minutes=90,  # a safety only: a training, then a game of twenty minutes
    x=-1900,
    half=110,
    layers=[],
    icon="red_bed",
    pill=("lit_rouge", "#ff8fa8"),
    glass="pink_stained_glass",
    floor="red_concrete",
    map="Archipel",
    draw="jeux.bedwars.iles:iles",
    sky="archipel",
    shovel=False,
    rock=[("deepslate", 1.0)],
    rules=[
        "Quatre équipes, une île et un lit chacune. Casse les lits des autres !",
        "Tant que ton lit tient, tu reviens. Sans lui, la prochaine mort est la dernière.",
        "Achète blocs, armes et pièges avec le fer, l'or, les diamants et les émeraudes.",
        "Seul contre tous, ou à 2, 3 ou 4 par équipe.",
    ],
    flies=True,
    record=("Éliminations en une partie", "nombre"),
)
