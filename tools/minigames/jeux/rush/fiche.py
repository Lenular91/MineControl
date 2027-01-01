"""Rush: two teams, and beds that only TNT destroys."""

JEU = dict(
    id="rush",
    family="duel",
    arena="Rush",
    name="Rush",
    color="gold",
    hexa="#ffa45c",
    game="rush",  # our own rules over two shrines on the water
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3, 4),  # players in a team
    rooms=3,  # games at the same time
    minutes=90,  # a safety only: a training, then a game of fourteen minutes
    x=-2300,
    half=108,
    layers=[],
    icon="tnt_minecart",
    pill=("eclair", "#ffa45c"),
    stand=("shroomlight", "orange_stained_glass"),
    glass="orange_stained_glass",
    floor="orange_concrete",
    map="Rivages",
    draw="jeux.rush.rivages:rivages",
    sky="rivages",
    shovel=False,
    rock=[("deepslate", 1.0)],
    rules=[
        "Deux équipes, un lit chacune. Seule la TNT le détruit : pose-la, puis allume-la au briquet !",
        "Bronze et fer à ta forge, or sous le grand torii, diamants sur les îlots. Quatre marchands.",
        "Tant que ton lit tient, tu reviens, mais chaque mort te prend tout ce que tu as acheté.",
        "Du 1v1 au 4v4.",
    ],
    flies=True,
    record=("Éliminations en une partie", "nombre"),
)
