"""Murder: one killer, one detective, and everybody else."""

JEU = dict(
    id="murder",
    family="secret",
    first=5,
    arena="Murder",
    name="Murder",
    color="dark_red",
    hexa="#e8577e",
    game="murder",  # our own rules in an inn; below four players, a visit
    least=1,
    players=4,
    minutes=12,  # a visit, then a whole game: each stops by itself after five minutes
    x=1100,
    half=70,
    layers=[],
    icon="iron_sword",
    pill=("dague", "#ff85a8"),
    glass="pink_stained_glass",
    floor="black_concrete",
    map="Auberge",
    draw="jeux.murder.ryokan:ryokan",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Un tueur, un détective et des innocents : chacun ne connaît que son rôle.",
        "10 lingots donnent un arc et une flèche ; tuer un innocent te tue aussi.",
        "Le tueur a 5 minutes pour éliminer tout le monde.",
        "À moins de 4, tu visites l'auberge et tu essaies les armes.",
    ],
    flies=True,
    alive="tag=mj_mu_vivant",
    placed="mj_mu_classe",
    record=("Tueurs démasqués", "nombre"),
)
