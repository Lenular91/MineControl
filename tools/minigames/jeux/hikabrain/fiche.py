"""Hikabrain: two teams, one narrow bridge, and the bed of the others to touch."""

JEU = dict(
    id="hikabrain",
    family="duel",
    arena="Hikabrain",
    name="Hikabrain",
    color="blue",
    hexa="#9fa8ff",
    game="hikabrain",  # our own rules over the clouds
    least=1,
    players=2,  # alone, a training
    modes=(1, 2, 3),  # players in a team
    rooms=5,  # games at the same time
    crowd=2,  # the most in a team when an evening shares everybody out: the bridge is narrow
    minutes=90,  # a safety only: a training, then a game of twelve minutes
    x=2700,
    half=62,
    layers=[],
    icon="sandstone",
    pill=("pont", "#9fa8ff"),
    glass="purple_stained_glass",
    floor="blue_concrete",
    map="Passerelle",
    draw="jeux.hikabrain.passerelle:passerelle",
    sky="passerelle",
    shovel=False,
    rock=[("deepslate", 1.0)],
    pitch="Touche le lit d'en face pour marquer !",  # on the small board of its window
    rules=[
        "Deux équipes, un pont de grès : touche le lit adverse pour marquer.",
        "Bloque, casse, pousse les autres dans le vide. Première équipe à 5 points !",
        "Du 1v1 au 3v3.",
    ],
    flies=True,
    record=("Éliminations en une partie", "nombre"),
)
