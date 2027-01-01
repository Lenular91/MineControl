"""Dé à coudre: jump into the pool, where each jump leaves less water."""

JEU = dict(
    id="de_a_coudre",
    family="last",
    first=10,
    arena="DeACoudre",
    name="Dé à coudre",
    color="dark_aqua",
    hexa="#5fe0c8",
    game="dac",  # our own rules at a hot spring; alone, a training
    least=1,
    players=2,
    minutes=90,  # a safety only: the pool gets smaller and smaller
    x=1900,
    half=36,
    layers=[],
    icon="heart_of_the_sea",
    pill=("goutte", "#5fe0c8"),
    stand=("sea_lantern", "cyan_stained_glass"),
    glass="cyan_stained_glass",
    floor="cyan_concrete",
    map="Source",
    draw="jeux.de_a_coudre.bassin:bassin",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Chacun saute à son tour du plongeoir : ta couleur prend la place de l'eau.",
        "Une seule chance : si tu rates l'eau, tu es éliminé. Le dernier en vie gagne !",
        "Tomber dans un trou d'une seule case est un dé à coudre : une vie de plus.",
        "Seul, tu t'entraînes en attendant un ami.",
    ],
    peaceful=True,
    alive="tag=mj_dc_joue",
    placed="mj_dc_classe",
    record=("Sauts réussis en une partie", "nombre"),
)
