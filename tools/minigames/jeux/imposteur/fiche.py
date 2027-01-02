"""The impostor: tasks on a flying ship, and one player who lies."""

JEU = dict(
    id="imposteur",
    family="secret",
    arena="Imposteur",
    name="L'imposteur",
    short="Imposteur",
    color="red",
    hexa="#ff7a7a",
    game="imposteur",  # our own rules on a flying ship; below four players, a visit
    least=1,
    players=4,
    most=12,  # a seat, a colour
    minutes=90,  # a safety only
    x=-9000,
    half=95,
    layers=[],
    icon="ender_eye",
    pill=("masque", "#ff7a7a"),
    stand=("shroomlight", "red_stained_glass"),
    glass="red_stained_glass",
    floor="red_concrete",
    map="Le Dragon volant",
    draw="jeux.imposteur.navire:navire",
    sky="palais",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Sur un navire volant, chacun a ses tâches. L'un de vous fait semblant, et élimine les autres.",
        "Clique sur un corps pour réunir tout le monde : on discute, on vote, et l'exilé part vers la lune.",
        "Les innocents gagnent en finissant leurs tâches ou en chassant l'imposteur.",
        "L'imposteur sabote le navire et passe derrière les paravents dorés. À moins de 4, visite libre.",
    ],
    textures=(
        "jeux.imposteur.mobilier",
        "jeux.imposteur.epreuves",
        "jeux.imposteur.annonces",
        "jeux.imposteur.ombres",
    ),
    flies=True,
    alive="tag=mj_im_vivant",
    placed="mj_im_classe",
    options=(  # a left click on what one uses
        "damage-entities{option=always}",
    ),
    record=("Tâches en une partie", "nombre"),
)
