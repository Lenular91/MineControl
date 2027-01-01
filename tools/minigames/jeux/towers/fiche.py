"""The Towers: jump into the pool of the other base."""

JEU = dict(
    id="towers",
    family="duel",
    arena="LesTours",  # « Towers » is the arena of Shiro, which had this name before
    name="The Towers",
    color="aqua",
    hexa="#8fd9c4",
    game="towers",  # our own rules between two gardens over the void
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3, 4),  # players in a team
    rooms=3,  # games at the same time
    minutes=90,  # a safety only: a training, then a game of twenty-five minutes
    x=-2700,
    half=112,
    layers=[],
    icon="water_bucket",
    pill=("pagode", "#8fd9c4"),
    stand=("sea_lantern", "cyan_stained_glass"),
    glass="cyan_stained_glass",
    floor="cyan_concrete",
    map="Pagodes",
    draw="jeux.towers.pagodes:pagodes",
    sky="pagodes",
    shovel=False,
    rock=[("deepslate", 1.0)],
    rules=[
        "Deux bases au-dessus du vide : saute dans le bassin au fond de celle d'en face !",
        "Chaque plongeon vaut un point, la première équipe à 10 gagne. Mourir te prend tout.",
        "Pas de marchand : coffres, établis et table d'enchantement, et les métaux des trois pagodes.",
        "Du 1v1 au 4v4.",
    ],
    flies=True,
    record=("Éliminations en une partie", "nombre"),
)
