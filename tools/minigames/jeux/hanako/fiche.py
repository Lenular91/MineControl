"""Hanako: all together in an abandoned school, at night."""

JEU = dict(
    id="hanako",
    family="secret",
    arena="Hanako",
    name="Hanako",
    color="light_purple",
    hexa="#cbbcf2",
    game="hanako",  # our own rules in an abandoned school; everybody together
    least=1,
    most=8,  # nobody is afraid in a crowd
    minutes=20,  # a safety only: a game ends by itself within seventeen minutes
    x=-3100,
    half=70,
    layers=[],
    icon="soul_lantern",
    pill=("fantome", "#cbbcf2"),
    glass="black_stained_glass",
    floor="black_concrete",
    map="École",
    draw="jeux.hanako.ecole:ecole",
    sky="ecole",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Tous ensemble, enfermés la nuit dans une vieille école. Trouvez les talismans et fuyez !",
        "Hanako entend ceux qui courent : marche accroupi, éteins ta lampe, cache-toi dans un casier.",
        "Attrapé une fois, tu finis au cachot : un ami peut t'ouvrir. La deuxième, c'est fini.",
        "Les poupées de la vieille aile ne bougent que si personne ne les regarde.",
        "De 1 à 8 joueurs. Âmes sensibles, passez votre chemin.",
    ],
    textures=("jeux.hanako.fantome",),
    flies=True,
    resets=True,
    alive="tag=mj_hn_vivant",
    placed="mj_hn_classe",
    together="mj_hn_sorti",
    lasts="tag=!mj_hn_sorti",
    counts={"a": "pose", "b": "but"},
    record=("Sortie la plus rapide", "secondes"),
)
