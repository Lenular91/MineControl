"""Block Party: dance, then run to the colour."""

JEU = dict(
    id="block_party",
    family="last",
    first=8,
    arena="BlockParty",
    name="Block Party",
    color="light_purple",
    hexa="#ff8fe0",
    game="party",  # our own rules on the dance floor of a festival; alone, a training
    least=1,
    players=2,
    minutes=90,  # a safety only: the rounds get shorter and shorter
    x=-4300,
    half=48,
    layers=[],
    icon="jukebox",
    pill=("musique", "#ff8fe0"),
    stand=("pearlescent_froglight", "magenta_stained_glass"),
    glass="magenta_stained_glass",
    floor="magenta_concrete",
    map="Festival",
    draw="jeux.block_party.estrade:estrade",
    sky="fete",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Danse tant que la musique joue. Quand elle s'arrête, cours sur la couleur affichée !",
        "Le reste du sol disparaît : si tu tombes, tu es éliminé. Le dernier debout gagne.",
        "Chaque manche va plus vite. À partir de la cinquième, méfie-toi des pièges.",
        "Seul, tu t'entraînes en attendant un ami.",
    ],
    peaceful=True,
    alive="tag=mj_bp_joue",
    placed="mj_bp_classe",
    counts={"a": "manche"},
    record=("Manches réussies en une partie", "nombre"),
)
