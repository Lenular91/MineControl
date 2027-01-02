"""Capture the banner, between two seasons."""

JEU = dict(
    id="banniere",
    family="duel",
    arena="Banniere",
    name="Vol de bannière",
    short="Bannière",
    color="red",
    hexa="#ff8a5c",
    game="banniere",  # our own rules in a valley of two seasons
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3, 4),  # players in a team
    rooms=3,  # games at the same time
    minutes=90,  # a safety only: a training, then a game of twelve minutes
    x=-7800,
    half=70,
    layers=[],
    icon="white_banner",
    pill=("banniere", "#ff8a5c"),
    stand=("shroomlight", "red_stained_glass"),
    glass="orange_stained_glass",
    floor="orange_concrete",
    map="Les deux saisons",
    draw="jeux.banniere.saisons:saisons",
    sky="momiji",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Deux forts, deux bannières : vole celle des autres et rapporte-la sur ta terrasse !",
        "Pour marquer, la tienne doit être chez toi. Touche-la au sol pour la renvoyer au fort.",
        "Le voleur brille à travers les murs. Trois bannières rapportées et c'est gagné.",
        "Du 1v1 au 4v4.",
    ],
    flies=True,
    record=("Bannières rapportées en une partie", "nombre"),
)
