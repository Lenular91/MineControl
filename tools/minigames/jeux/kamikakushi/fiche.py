"""Kamikakushi: a story of fear in six chapters, all together."""

JEU = dict(
    id="kamikakushi",
    family="secret",
    arena="Kamikakushi",
    name="Kamikakushi",
    short="Kami-kakushi",
    color="aqua",
    hexa="#b9c8e8",
    game="kamikakushi",  # a story in a night train and a forest; all together
    least=1,
    most=8,  # nobody is afraid in a crowd
    minutes=180,  # a safety only: the story ends by itself
    x=-3500,
    half=112,
    layers=[],
    icon="creaking_heart",
    pill=("sapin", "#b9c8e8"),
    glass="gray_stained_glass",
    floor="deepslate_tiles",
    map="Forêt",
    draw="jeux.kamikakushi.carte:carte",
    sky="kami_foret",
    skies="jeux.kamikakushi.ciel",
    shovel=False,
    rock=[("deepslate", 0.6), ("stone", 0.4)],
    rules=[
        "Une histoire d'horreur, tous ensemble. Le dernier train s'arrête en pleine forêt, et il n'y a plus personne.",
        "Fouille, lis, écoute, et suis le chemin. Parfois, il vaut mieux éteindre sa lampe.",
        "Ce qui te cherche ne voit pas toujours, mais entend parfois. Lis ce qui est écrit, et cache-toi.",
        "Six chapitres, deux fins. Un ami disparu peut être retrouvé. Tous pris, vous reprenez au début du passage.",
        "La forêt sait imiter vos amis : un message sous leur nom peut être faux.",
        "De 1 à 8 joueurs, 6 au plus de préférence. Prends ton temps. Beaucoup de cris et de visages : baisse le son.",
    ],
    textures=(
        "jeux.kamikakushi.avis",
        "jeux.kamikakushi.sons",
        "jeux.kamikakushi.visages",
    ),
    flies=True,
    resets=True,
    alive="tag=mj_km_vivant",
    placed="mj_km_classe",
    together="mj_km_sorti",
    lasts="tag=!mj_km_sorti",
    counts={"a": "pose", "b": "but"},
    record=("Sortie la plus rapide", "secondes"),
)
