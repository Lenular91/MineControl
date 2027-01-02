"""The paint battle: two teams, one giant sheet of paper."""

JEU = dict(
    id="peinture",
    family="duel",
    first=9,
    arena="Peinture",
    name="Bataille de peinture",
    short="Peinture",
    color="light_purple",
    hexa="#ff9ad5",
    game="peinture",  # our own rules on the desk of a giant
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3, 4),  # players in a team
    rooms=3,  # games at the same time
    minutes=90,  # a safety only: a training, then a game of three minutes
    x=-7400,
    half=70,
    layers=[],
    icon="pink_dye",
    pill=("pinceau", "#ff9ad5"),
    stand=("pearlescent_froglight", "pink_stained_glass"),
    glass="white_stained_glass",
    floor="pink_concrete",
    map="L'Écritoire",
    draw="jeux.peinture.encre:encre",
    sky="encre",
    shovel=False,
    rock=[("calcite", 1.0)],
    rules=[
        "Deux équipes et trois minutes : peins la feuille géante à ta couleur, l'autre fait pareil !",
        "Sur ta couleur, tu cours vite et ton pinceau se remplit. Sur l'autre, tu traînes.",
        "Tes tirs blessent aussi, et le seau fait une grande tache. Le plus de papier peint gagne.",
        "Du 1v1 au 4v4.",
    ],
    flies=True,
    record=("Cases peintes en une partie", "nombre"),
)
