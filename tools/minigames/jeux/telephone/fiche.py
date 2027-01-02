"""The drawn telephone: a sentence, a drawing, a sentence..."""

JEU = dict(
    id="telephone",
    family="craft",
    arena="Telephone",
    name="Téléphone dessiné",
    short="Téléphone",
    color="yellow",
    hexa="#ffb38a",
    game="telephone",  # our own rules in the house of the painters
    least=1,
    players=3,  # fewer: free canvases
    most=8,
    minutes=90,  # a safety only
    x=-8600,
    half=146,
    layers=[],
    icon="writable_book",
    pill=("combine", "#ffb38a"),
    stand=("ochre_froglight", "orange_stained_glass"),
    glass="orange_stained_glass",
    floor="orange_concrete",
    map="Maison des peintres",
    draw="jeux.telephone.maison:maison",
    sky="lampions",
    shovel=False,
    rock=[("stone", 1.0)],
    rules=[
        "Écris une phrase. Le joueur suivant la dessine, le suivant décrit le dessin, et ainsi de suite !",
        "Personne ne voit plus loin que l'étape d'avant : les phrases finissent rarement comme prévu.",
        "À la fin, le théâtre raconte chaque histoire. Donne tes coups de cœur aux meilleures.",
        "De 3 à 8 joueurs. Moins nombreux, chacun dessine librement.",
    ],
    flies=True,
    peaceful=True,
    alive="tag=mj_te_joue",
    placed="mj_te_classe",
    counts={"a": "pas", "b": "n", "c": "h"},
    record=("Coups de cœur en une partie", "nombre"),
)
