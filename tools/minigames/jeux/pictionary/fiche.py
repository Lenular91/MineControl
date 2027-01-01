"""Pictionary: one draws, the others guess."""

JEU = dict(
    id="pictionary",
    family="craft",
    arena="Pictionary",
    name="Pictionary",
    color="yellow",
    hexa="#8fe3b0",
    game="pictionary",  # our own rules in a paper theatre; alone, a free canvas
    least=1,
    players=2,
    minutes=90,  # a safety only: every player draws once to three times
    x=-8200,
    half=96,
    layers=[],
    icon="painting",
    pill=("palette", "#8fe3b0"),
    stand=("verdant_froglight", "lime_stained_glass"),
    glass="lime_stained_glass",
    floor="lime_concrete",
    map="Kamishibai",
    draw="jeux.pictionary.theatre:kamishibai",
    sky="papier",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Chacun son tour, dessine un mot sur la toile géante : les autres le devinent !",
        "Pour répondre, tape /d ta réponse. Plus tu trouves vite, plus tu gagnes de points.",
        "Celui qui dessine choisit son mot : plus il est difficile, plus il rapporte.",
        "Garde le clic droit pour peindre, vise les pots pour changer de couleur.",
    ],
    flies=True,
    peaceful=True,
    alive="tag=mj_pi_joue",
    placed="mj_pi_classe",
    counts={"a": "tour", "b": "tours"},
    record=("Points en une partie", "nombre"),
)
