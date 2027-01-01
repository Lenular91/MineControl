"""Loup-garou: the werewolves choose at night, the village votes by day."""

JEU = dict(
    id="loup_garou",
    family="secret",
    arena="LoupGarou",
    name="Loup-garou",
    color="gold",
    hexa="#ffb35c",
    game="loup",  # our own rules in a hamlet; below six players, a visit
    least=1,
    players=6,
    minutes=90,  # a safety only: twenty players need close to an hour
    x=-1100,
    half=70,
    layers=[],
    icon="wolf_armor",
    pill=("loup", "#ffb35c"),
    glass="orange_stained_glass",
    floor="orange_concrete",
    map="Hameau",
    draw="jeux.loup_garou.hameau:hameau",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "La nuit, les loups choisissent une victime ; le jour, on débat autour du feu et on vote.",
        "Voyante, sorcière, chasseur... chaque carte est secrète.",
        "Le village gagne sans loups, les loups gagnent dès qu'ils sont aussi nombreux que les autres.",
        "À moins de 6, tu visites le hameau.",
    ],
    flies=True,
    resets=True,
    alive="tag=mj_lg_vivant",
    placed="mj_lg_classe",
    record=("Victoires de suite", "nombre"),
)
