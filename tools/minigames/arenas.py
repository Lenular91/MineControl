"""Hub island and arenas, drawn as {(x,y,z): block}."""

import math

G = 100


def hsh(x, z, s=0):
    n = (x * 374761393 + z * 668265263 + s * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535


def noise(x, z, scale, s=0):
    x /= scale
    z /= scale
    i, j = math.floor(x), math.floor(z)
    f, g = x - i, z - j
    f = f * f * (3 - 2 * f)
    g = g * g * (3 - 2 * g)
    a, b, c, d = hsh(i, j, s), hsh(i + 1, j, s), hsh(i, j + 1, s), hsh(i + 1, j + 1, s)
    return (a + (b - a) * f) * (1 - g) + (c + (d - c) * f) * g


def pick(r, *w):
    t = 0
    for b, p in w:
        t += p
        if r < t:
            return b
    return w[-1][0]


def crystal(B, cx, cz, y0, h, r):
    for k in range(h):
        t = k / (h - 1)
        rr = r * math.sin(math.pi * min(1, max(0.03, t)) ** 0.8)
        tx, _tz = cx + math.sin(t * 3) * 1.2, cz
        for x in range(-r - 2, r + 3):
            for z in range(-r - 2, r + 3):
                d = abs(x) + abs(z) * 0.95
                if d <= rr * 1.25:
                    B[round(tx) + x, y0 + k, cz + z] = pick(
                        hsh(x + k * 5, z + k * 3, 9),
                        ("amethyst_block", 0.5),
                        ("purple_stained_glass", 0.28),
                        ("magenta_stained_glass", 0.12),
                        ("pearlescent_froglight", 0.10),
                    )


def arena(g):
    """Play area walled by themed rock, open sky, with a balcony on the north side."""
    B = {}
    cx, h = g["x"], g["half"]
    o = h + 1
    top = max(g["layers"]) + 9
    P = g["rock"]
    for x in range(-o - 16, o + 17):
        for z in range(-o - 16, o + 17):
            m = max(abs(x), abs(z))
            d = math.hypot(x, z)
            if m <= h:
                B[cx + x, 65, z] = g["rock"][0][0]
                B[cx + x, 66, z] = g["glow"]
                B[cx + x, 67, z] = g["bottom"]
                continue
            lim = o + 7 + 7 * noise(x + 200, z + 200, 7, g["x"]) - max(0, d - o * 1.2) * 0.35
            if m > lim:
                continue
            t = (m - o) / max(1, lim - o)
            hi = (
                top
                + int((g["peak"] * noise(x + 90, z + 90, 6, 3)) * (1 - t) * (0 if m == o else 1))
                - int(26 * t**2)
            )
            for y in range(60 + int(16 * t), hi + 1):
                b = pick(hsh(x * 3 + y * 17, z * 5 - y * 11, 4), *P)
                if m == o and (y - 68) % 8 == 0 and 66 < y < top:
                    b = g["trim"]
                B[cx + x, y, z] = b
    # balcony cut in the north wall
    y = top - 1
    z0, z1 = -o - 6, -o
    for x in range(-8, 9):
        for z in range(z0, z1 + 1):
            for k in range(1, 26):
                B.pop((cx + x, y + k, z), None)
            B[cx + x, y, z] = g["deck"] if (x + z) % 4 else g["trim"]
        B[cx + x, y + 1, z1] = g["glass"]
        B[cx + x, y + 2, z1] = g["glass"]
        for k in range(3, 6):
            B[cx + x, y + k, z1] = "barrier"
        for k in range(1, 5):
            B[cx + x, y + k, z0 - 1] = pick(hsh(x, k, 8), *P)
    for z in range(z0, z1 + 1):
        for s in (-9, 9):
            for k in range(0, 6):
                B[cx + s, y + k, z] = pick(hsh(z, k + s, 8), *P) if k < 4 else "barrier"
    for x in (-8, 8):
        for z in (z0, z1 - 1):
            B[cx + x, y + 1, z] = "polished_blackstone_wall"
            B[cx + x, y + 2, z] = g["lamp"]
    g["wait"] = (cx, y + 1, z0 + 3)
    g["span"] = (z0 - 1, y + 8)
    for ly in g["layers"]:
        for x in range(-h + 3, h, 6):
            for z in range(-h + 3, h, 6):
                B[cx + x, ly + 4, z] = "light[level=13]"
        for x in range(-h, h + 1):
            for z in range(-h, h + 1):
                B[cx + x, ly, z] = g["block"]
    return B


# The rows of the compass, by what one comes for: (name, picture of hud.py, colour)
FAMILIES = {
    "duel": ("PvP", "epees", "#ff6b7e"),
    "last": ("Élimination", "tnt", "#ffa45c"),
    "course": ("Parcours", "torii", "#7fd8ff"),
    "secret": ("Mystère", "loup", "#c58bff"),
    "craft": ("Création", "pinceau", "#ffd65c"),
}
GAMES = [
    dict(
        id="tnt_run",
        family="last",
        arena="TNTRun",
        name="TNT Run",
        color="red",
        hexa="#ff5555",
        game="decay",
        x=300,
        half=12,
        layers=[100, 92, 84],
        block="tnt",
        icon="tnt",
        glass="red_stained_glass",
        floor="red_concrete",
        wall="red_concrete",
        map="Volcan",
        shovel=False,
        rock=[
            ("blackstone", 0.42),
            ("basalt", 0.25),
            ("polished_blackstone_bricks", 0.18),
            ("magma_block", 0.08),
            ("cracked_polished_blackstone_bricks", 0.07),
        ],
        glow="lava",
        bottom="orange_stained_glass",
        trim="shroomlight",
        deck="polished_blackstone",
        lamp="shroomlight",
        peak=16,
        rules=["Le sol disparaît sous tes pieds.", "Cours sans t'arrêter : le dernier debout gagne !"],
    ),
    dict(
        id="spleef",
        family="last",
        arena="Spleef",
        name="Spleef",
        color="aqua",
        hexa="#55ffff",
        game="classic",
        x=-300,
        half=10,
        layers=[100, 92],
        block="snow_block",
        icon="diamond_shovel",
        glass="light_blue_stained_glass",
        floor="light_blue_concrete",
        wall="light_blue_concrete",
        map="Glacier",
        shovel=True,
        rock=[("packed_ice", 0.45), ("snow_block", 0.27), ("blue_ice", 0.18), ("calcite", 0.10)],
        glow="sea_lantern",
        bottom="light_blue_stained_glass",
        trim="sea_lantern",
        deck="stripped_spruce_wood",
        lamp="sea_lantern",
        peak=18,
        rules=[
            "Casse la neige sous les autres avec ta pelle.",
            "Clic droit : lance une boule de neige, elle casse le bloc touché.",
            "Le dernier qui n'est pas tombé gagne !",
        ],
    ),
    dict(
        id="jump",
        family="course",
        arena="Jump",
        name="Jump",
        color="green",
        hexa="#9be37a",
        game="course",  # a race: first to the top (jump.py), playable alone
        least=1,
        minutes=8,
        x=700,
        half=70,
        layers=[],
        icon="feather",
        glass="lime_stained_glass",
        floor="lime_concrete",
        map="Ascension",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Grimpe jusqu'à la pagode, d'étape en étape.",
            "Une chute te ramène à la dernière étape : le premier en haut gagne !",
            "Quand 30 % des joueurs sont en haut, il reste une minute aux autres.",
        ],
        about="La montagne aux cerisiers, jusqu'à la pagode du sommet.",
        maps=[
            dict(
                map="Falaise",
                about="Une paroi gelée en lacets, du lac de glace à la tempête.",
                minutes=10,
                best="mj_record_jump_2",
            ),
            dict(
                map="Squelette",
                about="Un gashadokuro sort du marais noir : grimpe sur ses os, sous la lune rouge.",
                minutes=10,
                best="mj_record_jump_3",
            ),
        ],
    ),
    dict(
        id="hide_seek",
        family="secret",
        arena="HideSeek",
        name="Hide and Seek",
        color="light_purple",
        hexa="#d59bff",
        game="hide",  # our own rules (hide.py) in a village (village.py); alone, a visit
        least=1,
        players=2,
        minutes=12,  # a visit alone, then a whole game: each stops by itself after five and a half
        x=-700,
        half=70,
        layers=[],
        icon="spyglass",
        glass="magenta_stained_glass",
        floor="purple_concrete",
        map="Village",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Change-toi en objet du décor et ne bouge plus.",
            "Les chercheurs ont 5 minutes ; un joueur trouvé cherche avec eux.",
            "Seul, tu visites la carte en attendant un ami.",
        ],
        about="Un village sous les cerisiers, avec ses maisons, son temple et ses bains.",
        maps=[
            dict(map="Port", about="Un port de pêche au couchant : quais, bateaux, marché et phare."),
            dict(
                map="Maudit",
                about="Un village abandonné sous la lune rouge. Quelque chose vit au fond du puits.",
            ),
        ],
    ),
    dict(
        id="murder",
        family="secret",
        arena="Murder",
        name="Murder",
        color="dark_red",
        hexa="#e8577e",
        game="murder",  # our own rules (murder.py) in an inn (ryokan.py); below four players, a visit
        least=1,
        players=4,
        minutes=12,  # a visit, then a whole game: each stops by itself after five minutes
        x=1100,
        half=70,
        layers=[],
        icon="iron_sword",
        glass="pink_stained_glass",
        floor="black_concrete",
        map="Auberge",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Un tueur, un détective et des innocents : chacun ne connaît que son rôle.",
            "10 lingots donnent un arc et une flèche ; tuer un innocent te tue aussi.",
            "Le tueur a 5 minutes pour éliminer tout le monde.",
            "À moins de 4, tu visites l'auberge et tu essaies les armes.",
        ],
    ),
    dict(
        id="loup_garou",
        family="secret",
        arena="LoupGarou",
        name="Loup-garou",
        color="gold",
        hexa="#ffb35c",
        game="loup",  # our own rules (loup.py) in a hamlet (hameau.py); below six players, a visit
        least=1,
        players=6,
        minutes=90,  # a safety only: twenty players need close to an hour
        x=-1100,
        half=70,
        layers=[],
        icon="wolf_armor",
        glass="orange_stained_glass",
        floor="orange_concrete",
        map="Hameau",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "La nuit, les loups choisissent une victime ; le jour, on débat autour du feu et on vote.",
            "Voyante, sorcière, chasseur... chaque carte est secrète.",
            "Le village gagne sans loups, les loups gagnent dès qu'ils sont aussi nombreux que les autres.",
            "À moins de 6, tu visites le hameau.",
        ],
    ),
    dict(
        id="build_battle",
        family="craft",
        arena="BuildBattle",
        name="Build Battle",
        color="yellow",
        hexa="#ffd65c",
        game="build",  # our own rules (batir.py) in a garden of plots (jardins.py); below three, free building
        least=1,
        players=3,
        minutes=60,  # a safety only: half an hour of free building, then a whole game
        x=1500,
        half=88,
        layers=[],
        icon="brush",
        glass="yellow_stained_glass",
        floor="yellow_concrete",
        map="Jardins",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Un thème tiré au hasard, 5 minutes et tous les blocs : construis dans ta salle, sans être vu.",
            "À la fin, on découvre les constructions salle par salle et on les note.",
            "La meilleure moyenne gagne !",
            "À moins de 3, tu construis ce que tu veux.",
        ],
    ),
    dict(
        id="dropper",
        family="course",
        arena="Dropper",
        name="Dropper",
        color="blue",
        hexa="#7fb2ff",
        game="course",  # the race of the Jump, down six wells (puits.py), playable alone
        least=1,
        minutes=15,
        x=-1500,
        half=44,
        layers=[],
        icon="water_bucket",
        glass="blue_stained_glass",
        floor="blue_concrete",
        map="Puits",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Saute dans le puits, évite les obstacles et tombe dans l'eau.",
            "Raté ? Tu repars en haut du même puits. Le premier en bas des 6 gagne !",
            "Quand 30 % des joueurs ont fini, il reste une minute aux autres.",
        ],
        words=dict(
            go="SAUTE !",
            hurry="vite, jusqu'au dernier puits",
            minute="Plus qu'une minute pour finir les puits !",
            stage="puits",
            done="tous les puits !",
            top=" au bout",
        ),
        best="mj_record_puits",
        about="Lanternes, bambous et rochers : les six puits du jardin.",
        maps=[
            dict(
                map="Abysses",
                about="Du récif jusqu'aux profondeurs, entre les méduses et une épave.",
                best="mj_record_puits_2",
            ),
            dict(
                map="Festin",
                about="Dango, sushis et baguettes géantes : ne finis pas dans le bol.",
                best="mj_record_puits_3",
            ),
            dict(
                map="Forge",
                about="La forge des oni : chaînes, marteaux et crocs au-dessus de la lave.",
                best="mj_record_puits_4",
            ),
            dict(
                map="Cosmos",
                about="À ciel ouvert : nuages, grues en papier et carpes volantes.",
                best="mj_record_puits_5",
            ),
            dict(
                map="Manoir",
                about="Un manoir hanté : escaliers sans fin, lanternes vivantes et mains pâles.",
                best="mj_record_puits_6",
            ),
        ],
    ),
    dict(
        id="de_a_coudre",
        family="last",
        arena="DeACoudre",
        name="Dé à coudre",
        color="dark_aqua",
        hexa="#5fe0c8",
        game="dac",  # our own rules (plongeon.py) at a hot spring (bassin.py); alone, a training
        least=1,
        players=2,
        minutes=90,  # a safety only: the pool gets smaller and smaller
        x=1900,
        half=36,
        layers=[],
        icon="heart_of_the_sea",
        glass="cyan_stained_glass",
        floor="cyan_concrete",
        map="Source",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Chacun saute à son tour du plongeoir : ta couleur prend la place de l'eau.",
            "Une seule chance : si tu rates l'eau, tu es éliminé. Le dernier en vie gagne !",
            "Tomber dans un trou d'une seule case est un dé à coudre : une vie de plus.",
            "Seul, tu t'entraînes en attendant un ami.",
        ],
    ),
    dict(
        id="bedwars",
        family="duel",
        arena="BedWars",
        name="BedWars",
        color="light_purple",
        hexa="#ff8fa8",
        game="bedwars",  # our own rules (bedwars.py, duels.py, boutique.py) over an archipelago (iles.py)
        least=1,
        players=2,  # alone, a training
        modes=(1, 2, 3, 4),  # players in a team
        rooms=2,  # games at the same time
        minutes=90,  # a safety only: a training, then a game of twenty minutes
        x=-1900,
        half=110,
        layers=[],
        icon="red_bed",
        glass="pink_stained_glass",
        floor="red_concrete",
        map="Archipel",
        shovel=False,
        rock=[("deepslate", 1.0)],
        rules=[
            "Quatre équipes, une île et un lit chacune. Casse les lits des autres !",
            "Tant que ton lit tient, tu reviens. Sans lui, la prochaine mort est la dernière.",
            "Achète blocs, armes et pièges avec le fer, l'or, les diamants et les émeraudes.",
            "Seul contre tous, ou à 2, 3 ou 4 par équipe.",
        ],
    ),
    dict(
        id="rush",
        family="duel",
        arena="Rush",
        name="Rush",
        color="gold",
        hexa="#ffa45c",
        game="rush",  # our own rules (rush.py, duels.py, boutique.py) over two shrines on the water (rivages.py)
        least=1,
        players=2,  # alone, a training
        modes=(1, 2, 3, 4),  # players in a team
        rooms=3,  # games at the same time
        minutes=90,  # a safety only: a training, then a game of fourteen minutes
        x=-2300,
        half=108,
        layers=[],
        icon="tnt_minecart",
        glass="orange_stained_glass",
        floor="orange_concrete",
        map="Rivages",
        shovel=False,
        rock=[("deepslate", 1.0)],
        rules=[
            "Deux équipes, un lit chacune. Seule la TNT le détruit : pose-la, puis allume-la au briquet !",
            "Bronze et fer à ta forge, or sous le grand torii, diamants sur les îlots. Quatre marchands.",
            "Tant que ton lit tient, tu reviens, mais chaque mort te prend tout ce que tu as acheté.",
            "Du 1v1 au 4v4.",
        ],
    ),
    dict(
        id="tours",
        family="duel",
        arena="Towers",
        name="Shiro",
        color="yellow",
        hexa="#d8e06a",
        game="tours",  # our own rules (tours.py, duels.py, boutique.py) between two castles (donjons.py)
        least=1,
        players=2,  # alone, a training
        modes=(1, 2, 3, 4),  # players in a team
        rooms=3,  # games at the same time
        minutes=90,  # a safety only: a training, then a game of twenty minutes
        x=2300,
        half=108,
        layers=[],
        icon="beacon",
        glass="orange_stained_glass",
        floor="lime_concrete",
        map="Donjons",
        shovel=False,
        rock=[("deepslate", 1.0)],
        rules=[
            "Deux châteaux face à face : monte en haut de la tour adverse et plonge dans son bassin !",
            "Chaque plongeon vaut un point, la première équipe à 10 gagne. Mourir ne coûte que ton équipement.",
            "Fer et or à ta forge, or sur le pont, diamants sur les îlots de la rivière.",
            "Du 1v1 au 4v4.",
        ],
    ),
    dict(
        id="hikabrain",
        family="duel",
        arena="Hikabrain",
        name="Hikabrain",
        color="blue",
        hexa="#9fa8ff",
        game="hikabrain",  # our own rules (hikabrain.py, duels.py) over the clouds (passerelle.py)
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
        glass="purple_stained_glass",
        floor="blue_concrete",
        map="Passerelle",
        shovel=False,
        rock=[("deepslate", 1.0)],
        rules=[
            "Deux équipes, un pont de grès : touche le lit adverse pour marquer.",
            "Bloque, casse, pousse les autres dans le vide. Première équipe à 5 points !",
            "Du 1v1 au 3v3.",
        ],
    ),
    dict(
        id="towers",
        family="duel",
        arena="LesTours",  # « Towers » is the arena of Shiro, which had this name before
        name="The Towers",
        color="aqua",
        hexa="#8fd9c4",
        game="towers",  # our own rules (towers.py, duels.py) between two gardens over the void (pagodes.py)
        least=1,
        players=2,  # alone, a training
        modes=(1, 2, 3, 4),  # players in a team
        rooms=3,  # games at the same time
        minutes=90,  # a safety only: a training, then a game of twenty-five minutes
        x=-2700,
        half=112,
        layers=[],
        icon="water_bucket",
        glass="cyan_stained_glass",
        floor="cyan_concrete",
        map="Pagodes",
        shovel=False,
        rock=[("deepslate", 1.0)],
        rules=[
            "Deux bases au-dessus du vide : saute dans le bassin au fond de celle d'en face !",
            "Chaque plongeon vaut un point, la première équipe à 10 gagne. Mourir te prend tout.",
            "Pas de marchand : coffres, établis et table d'enchantement, et les métaux des trois pagodes.",
            "Du 1v1 au 4v4.",
        ],
    ),
    dict(
        id="hanako",
        family="secret",
        arena="Hanako",
        name="Hanako",
        color="light_purple",
        hexa="#cbbcf2",
        game="hanako",  # our own rules (hanako.py) in an abandoned school (ecole.py); everybody together
        least=1,
        most=8,  # nobody is afraid in a crowd
        minutes=20,  # a safety only: a game ends by itself within seventeen minutes
        x=-3100,
        half=70,
        layers=[],
        icon="soul_lantern",
        glass="black_stained_glass",
        floor="black_concrete",
        map="École",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Tous ensemble, enfermés la nuit dans une vieille école. Trouvez les talismans et fuyez !",
            "Hanako entend ceux qui courent : marche accroupi, éteins ta lampe, cache-toi dans un casier.",
            "Attrapé une fois, tu finis au cachot : un ami peut t'ouvrir. La deuxième, c'est fini.",
            "Les poupées de la vieille aile ne bougent que si personne ne les regarde.",
            "De 1 à 8 joueurs. Âmes sensibles, passez votre chemin.",
        ],
    ),
    dict(
        id="kamikakushi",
        family="secret",
        arena="Kamikakushi",
        name="Kamikakushi",
        color="aqua",
        hexa="#b9c8e8",
        game="kamikakushi",  # a story (kamikakushi.py) in a night train and a forest (foret.py); all together
        least=1,
        most=8,  # nobody is afraid in a crowd
        minutes=180,  # a safety only: the story ends by itself
        x=-3500,
        half=112,
        layers=[],
        icon="creaking_heart",
        glass="gray_stained_glass",
        floor="deepslate_tiles",
        map="Forêt",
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
    ),
    dict(
        id="bateaux",
        family="course",
        arena="Bateaux",
        name="Course de bateaux",
        color="aqua",
        hexa="#8fe0ff",
        game="course",  # the race of the Jump, in a boat (bateaux.py), on six tracks (pistes.py)
        least=1,
        minutes=10,
        x=-3900,
        half=100,
        asleep=True,
        layers=[],
        icon="cherry_boat",
        glass="light_blue_stained_glass",
        floor="light_blue_concrete",
        map="Jardin de glace",
        shovel=False,
        rock=[("stone", 0.6), ("tuff", 0.4)],
        rules=[
            "Trois tours sur la glace : le premier à passer la ligne gagne !",
            "Tombé de la piste ? Tu repars à la dernière porte."
            " Coincé contre un mur ? Descends avec la touche S'accroupir.",
            "La bande bleu foncé va plus vite. Lâche l'accélérateur avant le virage.",
            "Quand 30 % des joueurs ont fini, il reste une minute aux autres.",
        ],
        words=dict(
            go="PARTEZ !",
            hurry="vite, jusqu'à la ligne",
            minute="Plus qu'une minute pour finir la course !",
            stage="porte",
            done="arrivée !",
            top=" arrivés",
        ),
        best="mj_record_bateaux",
        about="Un jardin japonais sous la lune : un lac, un pont sans bordure et un tunnel de torii.",
        maps=[
            dict(
                map="Mont Fuji",
                about="Une journée de neige : un lac gelé, une grotte sous la montagne et un château de glace.",
                best="mj_record_bateaux_2",
                at=-9600,
            ),
            dict(
                map="Nuit des lanternes",
                about="Une ville en fête : cent échoppes, des guirlandes, des tambours et un feu d'artifice.",
                best="mj_record_bateaux_3",
                at=-10100,
                glass="orange_stained_glass",
            ),
            dict(
                map="Cratère de l'oni",
                about="Un volcan, de la lave au bord de la glace, et un démon qui avale la piste.",
                best="mj_record_bateaux_4",
                at=-10600,
                glass="red_stained_glass",
            ),
            dict(
                map="Palais sous la mer",
                about="Des coraux, des méduses, un abîme et le squelette d'une baleine, jusqu'au palais du roi dragon.",
                best="mj_record_bateaux_5",
                at=-11100,
            ),
            dict(
                map="Voie lactée",
                about="Une route arc-en-ciel entre les étoiles. En ligne droite, pas de bordure : rien que le vide.",
                best="mj_record_bateaux_6",
                at=-11600,
                glass="purple_stained_glass",
                half=104,
            ),
        ],
    ),
    dict(
        id="elytres",
        family="course",
        arena="Elytres",
        name="Course en élytres",
        color="aqua",
        hexa="#a8d8ff",
        game="course",  # the race of the Jump, with wings (voltige.py), on six maps (atelier.py)
        least=1,
        minutes=10,
        x=-5000,
        half=236,
        asleep=True,  # drawn, then loaded only where somebody is
        layers=[],
        icon="elytra",
        glass="light_blue_stained_glass",
        floor="light_blue_concrete",
        map="Vallée",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Deux tours en volant, d'anneau en anneau : le premier à passer la ligne gagne !",
            "Saute dans le vide, puis appuie encore sur la touche de saut pour ouvrir tes ailes.",
            "Un anneau doré te propulse là où tu regardes, un anneau bleu te fait remonter.",
            "Posé, tombé à l'eau ou anneau manqué : tu repars au dernier anneau. S'accroupir aussi.",
        ],
        words=dict(
            go="VOLE !",
            hurry="vite, jusqu'à la ligne",
            minute="Plus qu'une minute pour finir la course !",
            stage="anneau",
            done="arrivée !",
            top=" arrivés",
        ),
        best="mj_record_elytres",
        about="Un mont enneigé, une gorge, des cerisiers et un village sur l'eau, au soleil couchant.",
        maps=[
            dict(
                map="Mer du dragon",
                about="Un orage en mer : rochers volants, flotte fantôme, volcan et dragon géant.",
                best="mj_record_elytres_2",
                at=-6000,
            ),
            dict(
                map="Gorge des érables",
                about="Une forêt rouge, un canyon plein de cascades, un renard géant et un gouffre rond.",
                best="mj_record_elytres_3",
                at=-12600,
                glass="orange_stained_glass",
            ),
            dict(
                map="Néo-Edo",
                about="Une mégapole la nuit : des néons, un robot, un chat géant et un immeuble percé d'un trou.",
                best="mj_record_elytres_4",
                at=-13600,
                glass="magenta_stained_glass",
            ),
            dict(
                map="Jardin du géant",
                about="Tu es grand comme une abeille : herbes hautes, théière, chat endormi et bonsaï immense.",
                best="mj_record_elytres_5",
                at=-14600,
            ),
            dict(
                map="Royaume de Yomi",
                about="Le pays des morts : une lanterne qui rit, le juge Enma et les côtes d'un squelette géant.",
                best="mj_record_elytres_6",
                at=-15600,
                glass="red_stained_glass",
            ),
        ],
    ),
    dict(
        id="block_party",
        family="last",
        arena="BlockParty",
        name="Block Party",
        color="light_purple",
        hexa="#ff8fe0",
        game="party",  # our own rules (bal.py) on the dance floor of a festival (estrade.py); alone, a training
        least=1,
        players=2,
        minutes=90,  # a safety only: the rounds get shorter and shorter
        x=-4300,
        half=48,
        layers=[],
        icon="jukebox",
        glass="magenta_stained_glass",
        floor="magenta_concrete",
        map="Festival",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Danse tant que la musique joue. Quand elle s'arrête, cours sur la couleur affichée !",
            "Le reste du sol disparaît : si tu tombes, tu es éliminé. Le dernier debout gagne.",
            "Chaque manche va plus vite. À partir de la cinquième, méfie-toi des pièges.",
            "Seul, tu t'entraînes en attendant un ami.",
        ],
    ),
    dict(
        id="gun_game",
        family="duel",
        arena="GunGame",
        name="Gun Game",
        color="gold",
        hexa="#ffb03b",
        game="gun",  # our own rules (armes.py, duels.py) in the quarter of the smiths (forges.py); no teams
        least=1,
        players=2,  # alone, a training
        minutes=90,  # a safety only: a training, then a game of ten minutes
        x=-7000,
        half=62,
        layers=[],
        icon="crossbow",
        glass="gray_stained_glass",
        floor="orange_concrete",
        map="Quartier des forges",
        shovel=False,
        rock=[("deepslate", 1.0)],
        rules=[
            "Chacun pour soi, dix armes. Chaque adversaire éliminé te donne l'arme suivante !",
            "Battu au corps à corps, tu perds une arme.",
            "La dernière est un simple éventail : la première victoire avec lui gagne la partie.",
            "Seul, tu t'entraînes sur des mannequins, contre la montre.",
        ],
    ),
    dict(
        id="peinture",
        family="duel",
        arena="Peinture",
        name="Bataille de peinture",
        color="light_purple",
        hexa="#ff9ad5",
        game="peinture",  # our own rules (peinture.py, duels.py) on the desk of a giant (encre.py)
        least=1,
        players=2,  # alone, a training
        modes=(1, 2, 3, 4),  # players in a team
        rooms=3,  # games at the same time
        minutes=90,  # a safety only: a training, then a game of three minutes
        x=-7400,
        half=70,
        layers=[],
        icon="pink_dye",
        glass="white_stained_glass",
        floor="pink_concrete",
        map="L'Écritoire",
        shovel=False,
        rock=[("calcite", 1.0)],
        rules=[
            "Deux équipes et trois minutes : peins la feuille géante à ta couleur, l'autre fait pareil !",
            "Sur ta couleur, tu cours vite et ton pinceau se remplit. Sur l'autre, tu traînes.",
            "Tes tirs blessent aussi, et le seau fait une grande tache. Le plus de papier peint gagne.",
            "Du 1v1 au 4v4.",
        ],
    ),
    dict(
        id="banniere",
        family="duel",
        arena="Banniere",
        name="Vol de bannière",
        color="red",
        hexa="#ff8a5c",
        game="banniere",  # our own rules (etendard.py, duels.py) in a valley of two seasons (saisons.py)
        least=1,
        players=2,  # alone, a training
        modes=(1, 2, 3, 4),  # players in a team
        rooms=3,  # games at the same time
        minutes=90,  # a safety only: a training, then a game of twelve minutes
        x=-7800,
        half=70,
        layers=[],
        icon="white_banner",
        glass="orange_stained_glass",
        floor="orange_concrete",
        map="Les deux saisons",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Deux forts, deux bannières : vole celle des autres et rapporte-la sur ta terrasse !",
            "Pour marquer, la tienne doit être chez toi. Touche-la au sol pour la renvoyer au fort.",
            "Le voleur brille à travers les murs. Trois bannières rapportées et c'est gagné.",
            "Du 1v1 au 4v4.",
        ],
    ),
    dict(
        id="pictionary",
        family="craft",
        arena="Pictionary",
        name="Pictionary",
        color="yellow",
        hexa="#8fe3b0",
        game="pictionary",  # our own rules (pictionary.py) in a paper theatre (peintres.py); alone, a free canvas
        least=1,
        players=2,
        minutes=90,  # a safety only: every player draws once to three times
        x=-8200,
        half=96,
        layers=[],
        icon="painting",
        glass="lime_stained_glass",
        floor="lime_concrete",
        map="Kamishibai",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Chacun son tour, dessine un mot sur la toile géante : les autres le devinent !",
            "Pour répondre, tape /d ta réponse. Plus tu trouves vite, plus tu gagnes de points.",
            "Celui qui dessine choisit son mot : plus il est difficile, plus il rapporte.",
            "Garde le clic droit pour peindre, vise les pots pour changer de couleur.",
        ],
    ),
    dict(
        id="telephone",
        family="craft",
        arena="Telephone",
        name="Téléphone dessiné",
        color="yellow",
        hexa="#ffb38a",
        game="telephone",  # our own rules (telephone.py) in the house of the painters (peintres.py)
        least=1,
        players=3,  # fewer: free canvases
        most=8,
        minutes=90,  # a safety only
        x=-8600,
        half=146,
        layers=[],
        icon="writable_book",
        glass="orange_stained_glass",
        floor="orange_concrete",
        map="Maison des peintres",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Écris une phrase. Le joueur suivant la dessine, le suivant décrit le dessin, et ainsi de suite !",
            "Personne ne voit plus loin que l'étape d'avant : les phrases finissent rarement comme prévu.",
            "À la fin, le théâtre raconte chaque histoire. Donne tes coups de cœur aux meilleures.",
            "De 3 à 8 joueurs. Moins nombreux, chacun dessine librement.",
        ],
    ),
    dict(
        id="imposteur",
        family="secret",
        arena="Imposteur",
        name="L'imposteur",
        color="red",
        hexa="#ff7a7a",
        game="imposteur",  # our own rules (imposteur.py) on a flying ship (navire.py); below four players, a visit
        least=1,
        players=4,
        most=12,  # a seat, a colour
        minutes=90,  # a safety only
        x=-9000,
        half=95,
        layers=[],
        icon="ender_eye",
        glass="red_stained_glass",
        floor="red_concrete",
        map="Le Dragon volant",
        shovel=False,
        rock=[("stone", 1.0)],
        rules=[
            "Sur un navire volant, chacun a ses tâches. L'un de vous fait semblant, et élimine les autres.",
            "Clique sur un corps pour réunir tout le monde : on discute, on vote, et l'exilé part vers la lune.",
            "Les innocents gagnent en finissant leurs tâches ou en chassant l'imposteur.",
            "L'imposteur sabote le navire et passe derrière les paravents dorés. À moins de 4, visite libre.",
        ],
    ),
]

# The duels are played in several rooms at once: the first one is the game itself, the others its copies
ROOMS = [
    dict(g, id=f"{g['id']}_s{k}", of=g["id"], arena=f"{g['arena']}{k}", x=0)
    for g in GAMES
    for k in range(2, g.get("rooms", 1) + 1)
]
# Other maps of a game: each one is an arena too, with its own times. « level » says which drawing.
ROOMS += [
    {**g, **more, "id": f"{g['id']}_m{k}", "of": g["id"], "arena": f"{g['arena']}{k}", "level": k}
    for g in GAMES
    for k, more in enumerate(g.get("maps", ()), 2)
]
# Where those that do not say it (« at ») are drawn, in a row. An arena never moves: its map would have to be drawn again
# on every server, and the old one would stay there. New ones go at the end, whatever their game.
ROW = [
    *("bedwars_s2", "rush_s2", "rush_s3", "tours_s2", "tours_s3"),
    *("hikabrain_s2", "hikabrain_s3", "hikabrain_s4", "hikabrain_s5", "towers_s2", "towers_s3"),
    *("peinture_s2", "peinture_s3", "banniere_s2", "banniere_s3", "jump_m2", "jump_m3"),
    *("hide_seek_m2", "hide_seek_m3", "dropper_m2", "dropper_m3", "dropper_m4", "dropper_m5", "dropper_m6"),
]
for room in ROOMS:
    assert "at" in room or room["id"] in ROW, f"add {room['id']} at the end of ROW"
    room["x"] = room["at"] if "at" in room else 3100 + 400 * ROW.index(room["id"])
ALL = GAMES + ROOMS  # in the order of the numbers the console prints
GAP = 100  # blocks between two arenas: nobody sees the next one, nor hears it
_line = sorted(ALL, key=lambda g: g["x"])
for one, two in zip(_line, _line[1:]):
    assert one["x"] + max(70, one["half"]) + GAP <= two["x"] - max(70, two["half"]), (one["id"], two["id"])
