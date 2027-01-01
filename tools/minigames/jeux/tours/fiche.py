"""Shiro: two castles, and a pool at the top of each tower."""

JEU = dict(
    id="tours",
    family="duel",
    arena="Towers",
    name="Shiro",
    color="yellow",
    hexa="#d8e06a",
    game="tours",  # our own rules between two castles
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3, 4),  # players in a team
    rooms=3,  # games at the same time
    minutes=90,  # a safety only: a training, then a game of twenty minutes
    x=2300,
    half=108,
    layers=[],
    icon="beacon",
    pill=("donjon", "#d8e06a"),
    stand=("ochre_froglight", "yellow_stained_glass"),
    glass="orange_stained_glass",
    floor="lime_concrete",
    map="Donjons",
    draw="jeux.tours.donjons:donjons",
    sky="donjons",
    shovel=False,
    rock=[("deepslate", 1.0)],
    rules=[
        "Deux châteaux face à face : monte en haut de la tour adverse et plonge dans son bassin !",
        "Chaque plongeon vaut un point, la première équipe à 10 gagne. Mourir ne coûte que ton équipement.",
        "Fer et or à ta forge, or sur le pont, diamants sur les îlots de la rivière.",
        "Du 1v1 au 4v4.",
    ],
    flies=True,
    record=("Éliminations en une partie", "nombre"),
)
